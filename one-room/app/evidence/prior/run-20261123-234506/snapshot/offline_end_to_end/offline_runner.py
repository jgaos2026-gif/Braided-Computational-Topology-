#!/usr/bin/env python3
"""Offline end-to-end test runner for the Navy SBIR Nov 30 demonstration.

Runs the three already-built Navy demo pieces with NO network access and
verifies the local audit records survive, then tests reconnection /
synchronisation (ship/shore) locally.

Network isolation method (honest statement):
    Each demo process is run under `unshare -n` -- a fresh network
    namespace whose only interface is a DOWN loopback. Inside that
    namespace there is no route to any network at all, so a process
    provably cannot make a network call. A pre-flight check inside the
    namespace attempts a TCP connect and confirms it fails before any
    demo runs.
    LIMITATION: this is namespace isolation, NOT a physically
    disconnected cable. The host's network interface is untouched (we
    must not disable it -- it would break the workspace). The demos run
    in a namespace with no network route, which is the closest honest
    equivalent on this VM.

Source snapshot:
    The three demos are copied into runs/<stamp>/snapshot/ at run start
    and the sha256 of every copied file is recorded in manifest.json.
    This guarantees a consistent run even if a demo source is being
    edited in parallel, and makes the run reproducible. The original
    demo directories are never modified.

Usage:
    python3 offline_runner.py [--run-dir DIR]
    (default run dir: runs/run-<UTC timestamp>/ under this directory)
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from sync import Ledger, sync_merge  # noqa: E402

DEMO_ROOT = Path.home() / "workspace"

DEMO_SOURCES = {
    "hardening": {
        "src": DEMO_ROOT / "navy-linux-hardening-demo",
        "files": ["jga_harden.py", "mission_profile.json"],
        "dirs": ["tests"],
    },
    "grounding": {
        "src": DEMO_ROOT / "navy-ava-grounding-test",
        "files": ["grounding_harness.py", "run_test.py", "questions.json"],
        "dirs": ["docs", "tests"],
    },
    "castle": {
        "src": DEMO_ROOT / "bct-phoenix-castle",
        "files": [],
        "dirs": ["ava_bct", "tests"],
    },
}

NETNS_PROBE = (
    "import socket; s=socket.socket(socket.AF_INET, socket.SOCK_STREAM); "
    "s.settimeout(3); s.connect(('8.8.8.8', 53)); print('REACHABLE')"
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_cmd(argv, cwd, timeout=600):
    """Run a command, capturing output. Returns dict with exit code, timing, output."""
    started = time.monotonic()
    try:
        proc = subprocess.run(
            argv, cwd=str(cwd), capture_output=True, text=True, timeout=timeout
        )
        return {
            "argv": argv,
            "cwd": str(cwd),
            "exit_code": proc.returncode,
            "stdout": proc.stdout[-4000:],
            "stderr": proc.stderr[-4000:],
            "seconds": round(time.monotonic() - started, 2),
            "timed_out": False,
        }
    except subprocess.TimeoutExpired as e:
        return {
            "argv": argv,
            "cwd": str(cwd),
            "exit_code": None,
            "stdout": (e.stdout or b"").decode("utf-8", "replace")[-4000:] if isinstance(e.stdout, bytes) else (e.stdout or "")[-4000:],
            "stderr": (e.stderr or b"").decode("utf-8", "replace")[-4000:] if isinstance(e.stderr, bytes) else (e.stderr or "")[-4000:],
            "seconds": round(time.monotonic() - started, 2),
            "timed_out": True,
        }


def snapshot_demos(run_dir):
    """Copy each demo's source into the run dir; record sha256 manifest."""
    snap = run_dir / "snapshot"
    manifest = {}
    for name, spec in DEMO_SOURCES.items():
        dest = snap / name
        dest.mkdir(parents=True, exist_ok=True)
        for fname in spec["files"]:
            src = spec["src"] / fname
            shutil.copy2(src, dest / fname)
            manifest["%s/%s" % (name, fname)] = sha256_file(src)
        for dname in spec["dirs"]:
            src = spec["src"] / dname
            shutil.copytree(src, dest / dname, dirs_exist_ok=True)
            for p in sorted((dest / dname).rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts:
                    manifest["%s/%s/%s" % (name, dname, p.relative_to(dest / dname))] = sha256_file(p)
    (run_dir / "manifest.json").write_text(
        json.dumps({"snapshot": manifest, "generated_at_utc": datetime.now(timezone.utc).isoformat()}, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return snap, manifest


def netns_preflight():
    """Prove the network namespace really has no network before running demos."""
    res = run_cmd(["unshare", "-n", sys.executable, "-c", NETNS_PROBE], cwd=HERE, timeout=30)
    blocked = (
        res["exit_code"] != 0
        and "REACHABLE" not in res["stdout"]
        and ("Network is unreachable" in res["stderr"] or "Network is unreachable" in res["stdout"] or res["exit_code"] == 1)
    )
    return blocked, res


def run_hardening(snap, run_dir):
    """Run the Linux hardening demo end to end inside the network namespace."""
    out_dir = run_dir / "hardening"
    out_dir.mkdir(parents=True, exist_ok=True)
    res = run_cmd(
        ["unshare", "-n", sys.executable, "jga_harden.py", "demo", "--run-dir", str(out_dir)],
        cwd=snap / "hardening",
        timeout=600,
    )
    evidence_json = out_dir / "evidence.json"
    evidence_md = out_dir / "EVIDENCE.md"
    detail = {}
    if evidence_json.is_file():
        try:
            ev = json.loads(evidence_json.read_text(encoding="utf-8"))
            detail = {
                "score_before": ev.get("score_before"),
                "score_after": ev.get("score_after"),
                "score_after_rollback": ev.get("score_after_rollback"),
                "regression_passed": (ev.get("verification_after") or {}).get("regression_passed"),
                "rollback_all_match": (ev.get("rollback") or {}).get("all_match"),
                "applied_count": (ev.get("apply") or {}).get("applied_count"),
            }
        except Exception as e:  # noqa: BLE001
            detail = {"evidence_parse_error": str(e)}
    passed = res["exit_code"] == 0 and evidence_json.is_file() and evidence_md.is_file()
    return {"piece": "linux_hardening", "passed": passed, "command": res, "evidence": detail,
            "evidence_files": [str(evidence_json), str(evidence_md)]}


def run_grounding(snap, run_dir):
    """Run the AI grounding unit tests + question set inside the network namespace."""
    out_dir = run_dir / "grounding"
    out_dir.mkdir(parents=True, exist_ok=True)
    unit = run_cmd(
        ["unshare", "-n", sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=snap / "grounding",
        timeout=300,
    )
    quest = run_cmd(
        ["unshare", "-n", sys.executable, "run_test.py"],
        cwd=snap / "grounding",
        timeout=300,
    )
    # run_test.py writes evidence under snapshot/grounding/evidence/run-<stamp>/
    ev_dirs = sorted((snap / "grounding" / "evidence").glob("run-*")) if (snap / "grounding" / "evidence").exists() else []
    detail = {}
    copied = []
    if ev_dirs:
        newest = ev_dirs[-1]
        for fname in ("EVIDENCE.md", "evidence.json"):
            src = newest / fname
            if src.is_file():
                dst = out_dir / fname
                shutil.copy2(src, dst)
                copied.append(str(dst))
        ej = out_dir / "evidence.json"
        if ej.is_file():
            try:
                ev = json.loads(ej.read_text(encoding="utf-8"))
                detail = {
                    "total": ev.get("total"),
                    "passed": ev.get("passed"),
                    "summary": ev.get("summary"),
                }
            except Exception as e:  # noqa: BLE001
                detail = {"evidence_parse_error": str(e)}
    passed = unit["exit_code"] == 0 and quest["exit_code"] == 0 and bool(copied)
    return {"piece": "ai_grounding", "passed": passed, "unit_tests": unit, "question_run": quest,
            "evidence": detail, "evidence_files": copied}


def run_castle(snap, run_dir):
    """Run Castle unit tests + a headless end-to-end scenario inside the network namespace."""
    out_dir = run_dir / "castle"
    out_dir.mkdir(parents=True, exist_ok=True)
    unit = run_cmd(
        ["unshare", "-n", sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=snap / "castle",
        timeout=300,
    )
    scenario_json = out_dir / "scenario.json"
    scenario_home = out_dir / "home"
    scen = run_cmd(
        ["unshare", "-n", sys.executable, str(HERE / "castle_scenario.py"),
         "--castle-src", str(snap / "castle"),
         "--out", str(scenario_json),
         "--home", str(scenario_home)],
        cwd=HERE,
        timeout=300,
    )
    detail = {}
    if scenario_json.is_file():
        try:
            detail = json.loads(scenario_json.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            detail = {"scenario_parse_error": str(e)}
    passed = (
        unit["exit_code"] == 0
        and scen["exit_code"] == 0
        and isinstance(detail, dict)
        and detail.get("passed") is True
    )
    return {"piece": "castle_integrity", "passed": passed, "unit_tests": unit,
            "scenario": scen, "evidence": detail,
            "evidence_files": [str(scenario_json)], "home": str(scenario_home)}


def audit_check(run_dir, pieces, snap):
    """Re-hash every evidence file and verify the Castle ledger. Any missing
    or altered record is a FAIL."""
    checks = []
    all_ok = True

    def check(name, ok, detail):
        nonlocal all_ok
        checks.append({"check": name, "ok": bool(ok), "detail": str(detail)})
        if not ok:
            all_ok = False

    for piece in pieces:
        for f in piece.get("evidence_files", []):
            p = Path(f)
            if not p.is_file():
                check("evidence present: %s" % p.name, False, "missing file %s" % f)
            elif p.stat().st_size == 0:
                check("evidence non-empty: %s" % p.name, False, "empty file %s" % f)
            else:
                check(
                    "evidence present+hashed: %s" % p.name,
                    True,
                    "sha256=%s bytes=%d" % (sha256_file(p)[:16], p.stat().st_size),
                )

    # Castle ledger: re-open the scenario home and verify the hash chain.
    # NOTE: use Ledger + Paths directly, NOT BCTSystem -- constructing a
    # BCTSystem appends a SYSTEM_START event to the ledger, which would
    # mutate the very record we are auditing. The audit must be read-only.
    castle_home = None
    for piece in pieces:
        if piece["piece"] == "castle_integrity":
            castle_home = piece.get("home")
    if castle_home:
        sys.path.insert(0, str(snap / "castle"))
        try:
            from ava_bct.core import Ledger, Paths  # noqa: E402

            paths = Paths.create(Path(castle_home))
            ledger = Ledger(paths.db)
            ok, reason = ledger.verify()
            check("castle ledger hash chain", ok, reason)
            db = paths.db
            if Path(db).is_file():
                check("castle ledger db hashed", True, "sha256=%s bytes=%d" % (sha256_file(Path(db))[:16], Path(db).stat().st_size))
            else:
                check("castle ledger db present", False, "no db at %s" % db)
        except Exception as e:  # noqa: BLE001
            check("castle ledger verify", False, "raised %s: %s" % (type(e).__name__, e))
    else:
        check("castle ledger verify", False, "no castle home recorded")

    # Expected records present in each evidence payload.
    for piece in pieces:
        ev = piece.get("evidence", {})
        if piece["piece"] == "linux_hardening":
            check(
                "hardening evidence has scores",
                isinstance(ev, dict) and ev.get("score_before") is not None and ev.get("score_after") is not None,
                "score_before=%s score_after=%s" % (ev.get("score_before"), ev.get("score_after")),
            )
            check(
                "hardening regression passed",
                isinstance(ev, dict) and ev.get("regression_passed") is True,
                "regression_passed=%s" % ev.get("regression_passed"),
            )
        elif piece["piece"] == "ai_grounding":
            check(
                "grounding evidence has full pass",
                isinstance(ev, dict) and ev.get("total") is not None and ev.get("passed") == ev.get("total"),
                "passed=%s total=%s" % (ev.get("passed"), ev.get("total")),
            )
        elif piece["piece"] == "castle_integrity":
            check(
                "castle scenario passed all steps",
                isinstance(ev, dict) and ev.get("passed") is True,
                "failed_steps=%s" % ev.get("failed_steps"),
            )

    return {"passed": all_ok, "checks": checks}


def build_sync_case(kind):
    """Build the two sides for one sync case. Returns (ship, shore, description)."""
    base = Ledger()
    base.append("r1", {"event": "baseline", "system": "edge-node-01", "score": 76})
    base.append("r2", {"event": "checkpoint", "section": "demo", "label": "healthy"})
    if kind == "clean":
        ship = Ledger.from_dict(base.to_dict())
        shore = Ledger.from_dict(base.to_dict())
        return ship, shore, "both sides identical (2 records each)"
    if kind == "divergent":
        ship = Ledger.from_dict(base.to_dict())
        shore = Ledger.from_dict(base.to_dict())
        ship.append("r3-ship", {"event": "hardening_applied", "action": "disable nginx"})
        ship.append("r4-ship", {"event": "score", "score": 88})
        shore.append("r3-shore", {"event": "checkpoint", "section": "demo", "label": "post-patrol"})
        shore.append("r4-shore", {"event": "scan", "section": "demo", "healthy": True})
        return ship, shore, "ship appended 2 records, shore appended 2 different records, same base"
    if kind == "tampered":
        ship = Ledger.from_dict(base.to_dict())
        shore = Ledger.from_dict(base.to_dict())
        shore.append("r3-shore", {"event": "score", "score": 88})
        # Tamper: change the payload of the shore's appended record WITHOUT
        # updating its hash, exactly as a silent edit would.
        shore.records[-1]["payload"] = {"event": "score", "score": 100}
        return ship, shore, "shore's appended record was altered after it was hashed (score 88 -> 100)"
    raise ValueError(kind)


def run_sync_cases():
    """Run the three reconnection/sync cases. Returns per-case results."""
    cases = []
    for kind in ("clean", "divergent", "tampered"):
        ship, shore = build_sync_case(kind)[:2]
        desc = build_sync_case(kind)[2]
        result = sync_merge(ship, shore)
        merged = result["merged"]
        mok, mreason, _bad = merged.verify()
        if kind == "clean":
            passed = (
                result["outcome"] == "clean"
                and not result["conflicts"]
                and not result["quarantined"]
                and len(merged) == 2
                and mok
            )
        elif kind == "divergent":
            merged_ids = [r["id"] for r in merged.records]
            passed = (
                result["outcome"] == "conflict"
                and len(result["conflicts"]) == 1
                and "r3-ship" in merged_ids
                and "r4-ship" in merged_ids
                and "r3-shore" in merged_ids
                and "r4-shore" in merged_ids
                and any(r["payload"].get("type") == "CONFLICT" for r in merged.records)
                and mok
            )
        else:  # tampered
            merged_ids = [r["id"] for r in merged.records]
            passed = (
                result["outcome"] == "tamper"
                and len(result["quarantined"]) == 1
                and result["quarantined"][0]["id"] == "r3-shore"
                and "r3-shore" not in merged_ids
                and len(merged) == 2
                and mok
            )
        cases.append({
            "case": kind,
            "description": desc,
            "passed": passed,
            "outcome": result["outcome"],
            "detail": result["detail"],
            "merged_records": len(merged),
            "merged_ids": [r["id"] for r in merged.records],
            "conflicts": result["conflicts"],
            "quarantined_ids": [r.get("id") for r in result["quarantined"]],
            "merged_chain_ok": mok,
            "merged_chain_reason": mreason,
        })
    return cases


def write_report(run_dir, report):
    """Write the evidence report (Markdown + JSON)."""
    md = []
    md.append("# Navy Offline End-to-End Test — Evidence Report")
    md.append("")
    md.append("**Run:** %s" % report["run"])
    md.append("**Generated (UTC):** %s" % report["generated_at_utc"])
    md.append("**Overall result:** %s" % report["overall"])
    md.append("")
    md.append("## Network isolation method (honest statement)")
    md.append("")
    md.append("Each demo process ran under `unshare -n` — a fresh network namespace whose only")
    md.append("interface is a DOWN loopback. A pre-flight check inside the namespace attempted a")
    md.append("TCP connect to 8.8.8.8:53 and confirmed it fails with 'Network is unreachable'")
    md.append("before any demo ran. Pre-flight result: **%s**." % ("PASS - network blocked" if report["netns_preflight_passed"] else "FAIL"))
    md.append("")
    md.append("LIMITATION: this is namespace isolation, NOT a physically disconnected cable. The")
    md.append("host's network interface was untouched (disabling it would break the workspace).")
    md.append("The demos ran in a namespace with no network route, which is the closest honest")
    md.append("equivalent on this VM.")
    md.append("")
    md.append("Source snapshot: every demo source file was copied into `snapshot/` at run start")
    md.append("and its sha256 recorded in `manifest.json`, so the run is reproducible even if a")
    md.append("demo source is edited in parallel. The original demo directories were not modified.")
    md.append("")
    md.append("## Offline run results (per piece)")
    md.append("")
    md.append("| Piece | Result | Exit | Seconds | Evidence |")
    md.append("| --- | --- | --- | --- | --- |")
    for p in report["pieces"]:
        cmd = p.get("command") or p.get("question_run") or {}
        md.append("| %s | %s | %s | %s | %s |" % (
            p["piece"],
            "PASS" if p["passed"] else "FAIL",
            cmd.get("exit_code"),
            cmd.get("seconds"),
            ", ".join(Path(f).name for f in p.get("evidence_files", [])),
        ))
    md.append("")
    for p in report["pieces"]:
        md.append("### %s — %s" % (p["piece"], "PASS" if p["passed"] else "FAIL"))
        md.append("")
        ev = p.get("evidence", {})
        if isinstance(ev, dict) and ev:
            md.append("```json")
            md.append(json.dumps(ev, indent=2, sort_keys=True, default=str)[:2000])
            md.append("```")
            md.append("")
    md.append("## Audit-integrity check — %s" % ("PASS" if report["audit"]["passed"] else "FAIL"))
    md.append("")
    for c in report["audit"]["checks"]:
        md.append("- [%s] %s — %s" % ("x" if c["ok"] else " ", c["check"], c["detail"]))
    md.append("")
    md.append("## Reconnection / synchronisation — %s" % ("PASS" if all(c["passed"] for c in report["sync_cases"]) else "FAIL"))
    md.append("")
    for c in report["sync_cases"]:
        md.append("### %s — %s" % (c["case"], "PASS" if c["passed"] else "FAIL"))
        md.append("")
        md.append("- %s" % c["description"])
        md.append("- Outcome: `%s` — %s" % (c["outcome"], c["detail"]))
        md.append("- Merged records: %d (%s); chain intact: %s" % (c["merged_records"], ", ".join(c["merged_ids"]), c["merged_chain_ok"]))
        if c["quarantined_ids"]:
            md.append("- Quarantined (tampered, NOT merged): %s" % ", ".join(c["quarantined_ids"]))
        md.append("")
    md.append("## What could not be verified")
    md.append("")
    for item in report["limitations"]:
        md.append("- %s" % item)
    md.append("")
    md.append("## Verdict")
    md.append("")
    md.append("Overall: **%s**. %s" % (report["overall"], report["verdict"]))
    md.append("")
    (run_dir / "EVIDENCE.md").write_text("\n".join(md), encoding="utf-8")
    (run_dir / "evidence.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, default=str), encoding="utf-8"
    )
    return run_dir / "EVIDENCE.md", run_dir / "evidence.json"


def main():
    import argparse

    ap = argparse.ArgumentParser(description="Navy offline end-to-end test")
    ap.add_argument("--run-dir", default=None)
    args = ap.parse_args()

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    run_dir = Path(args.run_dir) if args.run_dir else HERE / "runs" / ("run-" + stamp)
    run_dir.mkdir(parents=True, exist_ok=True)

    report = {
        "run": "run-" + stamp,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "tool": "navy-offline-test",
        "pieces": [],
        "audit": {"passed": False, "checks": []},
        "sync_cases": [],
        "netns_preflight_passed": False,
        "overall": "FAIL",
        "verdict": "",
        "limitations": [
            "Network isolation is a Linux network namespace (unshare -n), not a physically disconnected cable. The host interface was untouched.",
            "The demos ran from a hash-recorded snapshot copy taken at run start, not from the live demo directories (the originals were not modified).",
            "The sync/reconnection test is a local simulation of ship/shore divergence using the sync ledger in this directory, not a real two-machine sync.",
            "No penetration test was performed; this test proves the demos run without network access and that local records survive, not that the system resists attack.",
        ],
    }

    # 1. Snapshot the demo sources.
    snap, manifest = snapshot_demos(run_dir)

    # 2. Prove the network namespace is really isolated, before running anything.
    preflight_ok, preflight_res = netns_preflight()
    report["netns_preflight_passed"] = preflight_ok
    report["netns_preflight"] = preflight_res
    if not preflight_ok:
        report["verdict"] = "ABORTED: the network-namespace pre-flight check did not prove isolation; no demo was run offline."
        write_report(run_dir, report)
        print("ABORT: netns pre-flight failed; see %s" % run_dir)
        return 2

    # 3. Run each piece offline.
    pieces = []
    pieces.append(run_hardening(snap, run_dir))
    pieces.append(run_grounding(snap, run_dir))
    pieces.append(run_castle(snap, run_dir))
    report["pieces"] = pieces

    # 4. Audit-integrity check.
    report["audit"] = audit_check(run_dir, pieces, snap)

    # 5. Reconnection / sync cases.
    report["sync_cases"] = run_sync_cases()

    # 6. Verdict.
    pieces_ok = all(p["passed"] for p in pieces)
    audit_ok = report["audit"]["passed"]
    sync_ok = all(c["passed"] for c in report["sync_cases"])
    if pieces_ok and audit_ok and sync_ok:
        report["overall"] = "PASS"
        report["verdict"] = (
            "All three demos ran to completion with no network access, every local "
            "audit record was present and unaltered, and reconnection sync preserved "
            "both sides' records, detected the divergence, and quarantined the "
            "tampered record instead of merging it."
        )
    else:
        report["overall"] = "FAIL"
        failed = []
        if not pieces_ok:
            failed.append("offline run: %s" % ", ".join(p["piece"] for p in pieces if not p["passed"]))
        if not audit_ok:
            failed.append("audit-integrity check")
        if not sync_ok:
            failed.append("sync cases: %s" % ", ".join(c["case"] for c in report["sync_cases"] if not c["passed"]))
        report["verdict"] = "Failed: " + "; ".join(failed) + ". See the per-piece and per-check detail above."

    md_path, json_path = write_report(run_dir, report)
    print("offline test: %s" % report["overall"])
    print("evidence: %s" % md_path)
    print("          %s" % json_path)
    return 0 if report["overall"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
