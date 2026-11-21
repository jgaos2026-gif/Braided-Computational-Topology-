"""Bounded AVA watchdog: observe, verify owned storage, and apply safe cache policy.

No arbitrary process termination, filesystem-wide repair, or automatic ledger rewrite.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable

from .ava_bridge import AVAResourceBridge
from .tier_store import TierIntegrityError


class AVAWatchdog:
    def __init__(
        self,
        bridge: AVAResourceBridge,
        *,
        interval_seconds: float = 5.0,
        verify_every: int = 12,
        event_log: Path | None = None,
        on_event: Callable[[dict[str, Any]], None] | None = None,
    ):
        if interval_seconds < 1.0 or verify_every < 1:
            raise ValueError("interval_seconds must be >= 1 and verify_every >= 1")
        self.bridge = bridge
        self.interval_seconds = interval_seconds
        self.verify_every = verify_every
        self.event_log = Path(event_log) if event_log else None
        self.on_event = on_event
        self._scans = 0
        self.safe_mode = False

    def _record(self, event: dict[str, Any]) -> None:
        if self.event_log:
            self.event_log.parent.mkdir(parents=True, exist_ok=True)
            if self.event_log.exists() and self.event_log.stat().st_size > 2 * 1024 * 1024:
                rotated = self.event_log.with_suffix(self.event_log.suffix + ".1")
                if rotated.exists():
                    rotated.unlink()
                self.event_log.replace(rotated)
            with self.event_log.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(event, sort_keys=True, default=str) + "\n")
                stream.flush()
        if self.on_event:
            self.on_event(event)

    def scan_once(self) -> dict[str, Any]:
        self._scans += 1
        result: dict[str, Any] = {
            "component": "AVAWatchdog",
            "scan": self._scans,
            "timestamp_ns": time.time_ns(),
            "safe_mode": self.safe_mode,
        }
        try:
            pressure = self.bridge.pressure_response()
            result["pressure"] = pressure
            result["health"] = "PRESSURE" if any(
                item["level"] in ("warning", "critical")
                for item in pressure["recommendations"]
            ) else "OK"
            if self.bridge.state_store and (self._scans == 1 or self._scans % self.verify_every == 0):
                result["braid_verification"] = self.bridge.state_store.verify()
        except (TierIntegrityError, OSError, ValueError) as exc:
            self.safe_mode = True
            result.update({
                "health": "INTEGRITY_FAULT",
                "safe_mode": True,
                "error_type": type(exc).__name__,
                "error": str(exc),
                "action": "HALT_OPTIONAL_AVA_WORK; PRESERVE_COLD_DATA; REQUIRE_AUTHORIZED_RECOVERY",
            })
        self._record(result)
        return result

    def run(self, *, scans: int = 0) -> None:
        if scans < 0:
            raise ValueError("scans cannot be negative")
        completed = 0
        try:
            while scans == 0 or completed < scans:
                self.scan_once()
                completed += 1
                if scans == 0 or completed < scans:
                    time.sleep(self.interval_seconds)
        except KeyboardInterrupt:
            return
