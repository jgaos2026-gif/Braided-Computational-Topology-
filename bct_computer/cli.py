from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path

from .core import HashChainLedger, IntegrityStore
from .governor import recommendations, resource_profile, sample_system
from .ava_bridge import AVAResourceBridge
from .watchdog import AVAWatchdog

if os.name == "nt":
    JGA_DATA_HOME = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "JGA"
else:
    JGA_DATA_HOME = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "JGA"


def _emit(obj):
    print(json.dumps(obj, indent=2, sort_keys=True, default=str))


def _append_bounded(path: Path, record: dict, max_bytes: int = 5 * 1024 * 1024):
    """Optional bounded telemetry log; retain at most three rotated generations."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size >= max_bytes:
        oldest = path.with_suffix(path.suffix + ".3")
        if oldest.exists():
            oldest.unlink()
        for index in (2, 1):
            source = path.with_suffix(path.suffix + f".{index}")
            if source.exists():
                source.replace(path.with_suffix(path.suffix + f".{index + 1}"))
        path.replace(path.with_suffix(path.suffix + ".1"))
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
        stream.flush()


def _governor(args):
    if args.action in ("sample", "recommend", "profile"):
        sample = sample_system()
        result = {"sample": sample}
        if args.action == "recommend":
            result["recommendations"] = recommendations(sample, reserve_ratio=args.reserve_ratio)
        if args.action == "profile":
            result["recommended_profile"] = resource_profile(sample)
        if args.output:
            _append_bounded(args.output, result)
        _emit(result)
        return 0

    count = 0
    try:
        while args.samples == 0 or count < args.samples:
            sample = sample_system()
            result = {"sample": sample, "recommendations": recommendations(sample, reserve_ratio=args.reserve_ratio)}
            if args.output:
                _append_bounded(args.output, result)
            print(json.dumps(result, sort_keys=True, default=str), flush=True)
            count += 1
            if args.samples == 0 or count < args.samples:
                time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nGovernor stopped by operator.", file=sys.stderr)
    return 0


def main():
    p = argparse.ArgumentParser(prog="bct-computer")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="Control Room: read-only runtime identity")
    sub.add_parser("proof", help="Proof Room: verify local evidence ledger")
    sub.add_parser("braid", help="Braid Room: show tier policy and storage paths")
    for name in ("enroll", "scan"):
        q = sub.add_parser(name)
        q.add_argument("--root", required=True, type=Path)
        q.add_argument("--state", required=True, type=Path)
        if name == "enroll":
            q.add_argument("--replace", action="store_true", help="replace an existing baseline; requires --reason")
            q.add_argument("--reason", default=None, help="operator reason for baseline replacement")

    gov = sub.add_parser("governor", help="Cross-platform read-only resource governor")
    gov.add_argument("action", choices=("sample", "recommend", "profile", "watch"))
    gov.add_argument("--interval", type=float, default=5.0, help="watch interval in seconds")
    gov.add_argument("--samples", type=int, default=0, help="watch sample count; 0 means until Ctrl+C")
    gov.add_argument("--reserve-ratio", type=float, default=0.20)
    gov.add_argument("--output", type=Path, default=None, help="optional bounded JSONL telemetry log")

    wd = sub.add_parser("watchdog", help="Run AVA Watchdog / Phoenix Patrol")
    wd.add_argument("--state-root", type=Path, default=JGA_DATA_HOME / "AVA" / "braid")
    wd.add_argument("--interval", type=float, default=5.0)
    wd.add_argument("--scans", type=int, default=0, help="0 runs until Ctrl+C")
    wd.add_argument("--verify-every", type=int, default=12)

    a = p.parse_args()
    if a.cmd == "status":
        _emit({"platform": platform.platform(), "python": sys.version, "mode": "read-only reference runtime"})
        return 0
    if a.cmd == "proof":
        path = Path(os.environ.get("BCT_STATE", JGA_DATA_HOME / "BCTComputer" / "state"))
        result = HashChainLedger(path / "evidence.jsonl").verify()
        _emit({"ledger_path": str(path / "evidence.jsonl"), **result})
        return 0
    if a.cmd == "braid":
        root = Path(os.environ.get("BCT_ROOT", JGA_DATA_HOME / "BCTComputer"))
        _emit({"HOT": "bounded in-process working set (RAM)", "WARM": "staged dependencies and indexes (SSD)", "COLD": "snapshots, manifests and evidence (SSD/external media)", "root": str(root), "status": "policy view only; automatic tier migration is not enabled"})
        return 0
    if a.cmd == "governor":
        if a.interval < 0.5 or a.interval > 3600:
            p.error("--interval must be between 0.5 and 3600 seconds")
        if a.samples < 0:
            p.error("--samples cannot be negative")
        return _governor(a)
    if a.cmd == "watchdog":
        if a.interval < 1.0 or a.interval > 3600:
            p.error("--interval must be between 1 and 3600 seconds")
        if a.scans < 0:
            p.error("--scans cannot be negative")
        if a.verify_every < 1:
            p.error("--verify-every must be positive")
        bridge = AVAResourceBridge.for_host(state_root=a.state_root)
        watchdog = AVAWatchdog(
            bridge,
            interval_seconds=a.interval,
            verify_every=a.verify_every,
            event_log=a.state_root / "watchdog-events.jsonl",
        )
        try:
            watchdog.run(scans=a.scans)
        finally:
            bridge.close()
        return 2 if watchdog.safe_mode else 0

    store = IntegrityStore(a.root, a.state)
    if a.cmd == "enroll":
        _emit({"files": len(store.enroll(approved=a.replace, reason=a.reason)["files"])})
        return 0
    findings = store.scan()
    _emit(findings)
    return 1 if any(x["status"] != "OK" for x in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
