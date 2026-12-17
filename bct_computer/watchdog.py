"""Bounded AVA watchdog: observe, verify owned storage, and fail closed.

The watchdog never performs privileged containment, filesystem-wide repair, or
automatic ledger rewrite. Any observer, evidence, or notification failure enters
safe mode. Safe mode is sticky until an explicit operator-controlled reset is
implemented by a separately authorized control plane.
"""
from __future__ import annotations

import json
import os
import stat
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
        max_event_log_bytes: int = 2 * 1024 * 1024,
    ):
        if interval_seconds < 1.0 or verify_every < 1:
            raise ValueError("interval_seconds must be >= 1 and verify_every must be >= 1")
        if max_event_log_bytes < 1024:
            raise ValueError("max_event_log_bytes must be at least 1024")
        self.bridge = bridge
        self.interval_seconds = interval_seconds
        self.verify_every = verify_every
        self.event_log = Path(event_log) if event_log else None
        self.on_event = on_event
        self.max_event_log_bytes = max_event_log_bytes
        self._scans = 0
        self.safe_mode = self._load_safe_mode()

    def _load_safe_mode(self) -> bool:
        if self.event_log is None:
            return False
        if self.event_log.is_symlink() or self.event_log.parent.is_symlink():
            raise ValueError("Watchdog event log path cannot contain a symlink")
        if os.name == "posix" and self.event_log.parent.exists():
            if stat.S_IMODE(self.event_log.parent.stat().st_mode) & 0o077:
                return True
        if not self.event_log.exists():
            return False
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(self.event_log, flags)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_size > self.max_event_log_bytes
                    or (os.name == "posix" and stat.S_IMODE(info.st_mode) & 0o077)):
                return True
            chunks = []
            remaining = self.max_event_log_bytes + 1
            while remaining:
                chunk = os.read(fd, min(65536, remaining))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            raw = b"".join(chunks)
            if len(raw) > self.max_event_log_bytes:
                return True
        finally:
            os.close(fd)
        try:
            records = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
        except (UnicodeDecodeError, json.JSONDecodeError):
            return True
        return any(
            isinstance(item, dict) and (
                item.get("safe_mode") is True
                or item.get("health") in (
                    "WATCHDOG_FAULT", "INTEGRITY_FAULT", "EVIDENCE_OR_NOTIFICATION_FAILURE",
                    "EVIDENCE_UNAVAILABLE", "NOTIFICATION_FAILURE",
                )
            )
            for item in records
        )

    def _append_event(self, event: dict[str, Any]) -> None:
        if self.event_log is None:
            return
        if self.event_log.is_symlink() or self.event_log.parent.is_symlink():
            raise ValueError("Watchdog event log path cannot contain a symlink")
        self.event_log.parent.mkdir(parents=True, exist_ok=True)
        if os.name == "posix" and stat.S_IMODE(self.event_log.parent.stat().st_mode) & 0o077:
            raise PermissionError("Watchdog event directory must be private")
        flags = os.O_CREAT | os.O_APPEND | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(self.event_log, flags, 0o600)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Watchdog event log must be a regular file")
            if os.name == "posix" and stat.S_IMODE(info.st_mode) & 0o077:
                raise PermissionError("Watchdog event log must be private (mode 0600)")
            encoded = (json.dumps(event, sort_keys=True, separators=(",", ":"), default=str) + "\n").encode("utf-8")
            if info.st_size + len(encoded) > self.max_event_log_bytes:
                raise OSError("Watchdog event log reached its safety limit; evidence was not rotated or deleted")
            view = memoryview(encoded)
            while view:
                written = os.write(fd, view)
                if written <= 0:
                    raise OSError("Watchdog event log write made no progress")
                view = view[written:]
            os.fsync(fd)
        finally:
            os.close(fd)

    def _record(self, event: dict[str, Any]) -> None:
        self._append_event(event)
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
                item.get("level") in ("warning", "critical")
                for item in pressure.get("recommendations", [])
            ) else "OK"
            if self.bridge.state_store and (self._scans == 1 or self._scans % self.verify_every == 0):
                verification = self.bridge.state_store.verify()
                result["braid_verification"] = verification
                if not isinstance(verification, dict) or verification.get("valid") is not True:
                    raise TierIntegrityError("BraidStore verification did not return valid=true")
        except Exception as exc:
            self.safe_mode = True
            result.update({
                "health": "WATCHDOG_FAULT",
                "safe_mode": True,
                "error_type": type(exc).__name__,
                "error": str(exc),
                "action": "DEFER_OPTIONAL_AVA_WORK; PRESERVE_COLD_DATA; BLOCK_TRUST_PROMOTION; REQUIRE_AUTHORIZED_RECOVERY",
            })

        result["safe_mode"] = self.safe_mode
        if self.safe_mode and result.get("health") == "OK":
            result["health"] = "SAFE_MODE"
            result["action"] = "SAFE_MODE_REMAINS_LATCHED; REQUIRE_AUTHORIZED_OPERATOR_CLEARANCE"

        if self.event_log is None:
            result["evidence_persisted"] = False
            result["evidence_status"] = "NO_DURABLE_EVENT_LOG"
            if result.get("health") in ("OK", "PRESSURE"):
                self.safe_mode = True
                result.update({
                    "health": "EVIDENCE_UNAVAILABLE",
                    "safe_mode": True,
                    "action": "DO_NOT_REPORT_READY_WITHOUT_DURABLE_EVIDENCE",
                })
        try:
            self._append_event(result)
            result["evidence_persisted"] = self.event_log is not None
        except Exception as exc:
            self.safe_mode = True
            result.update({
                "health": "EVIDENCE_OR_NOTIFICATION_FAILURE",
                "safe_mode": True,
                "evidence_persisted": False if self.event_log is not None else None,
                "record_error_type": type(exc).__name__,
                "record_error": str(exc),
                "action": "DO_NOT_REPORT_HEALTHY; PRESERVE_EXISTING_EVIDENCE; REQUIRE_OPERATOR_REVIEW",
            })
            return result

        if self.on_event:
            try:
                self.on_event(result)
            except Exception as exc:
                self.safe_mode = True
                result.update({
                    "health": "EVIDENCE_OR_NOTIFICATION_FAILURE",
                    "safe_mode": True,
                    "evidence_persisted": self.event_log is not None,
                    "record_error_type": type(exc).__name__,
                    "record_error": str(exc),
                    "action": "DURABLE_EVENT_RECORDED; NOTIFICATION_FAILED; REQUIRE_OPERATOR_REVIEW",
                })
                if self.event_log is not None:
                    try:
                        self._append_event({
                            "component": "AVAWatchdog",
                            "scan": self._scans,
                            "timestamp_ns": time.time_ns(),
                            "health": "NOTIFICATION_FAILURE",
                            "safe_mode": True,
                            "error_type": type(exc).__name__,
                        })
                    except Exception:
                        pass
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
