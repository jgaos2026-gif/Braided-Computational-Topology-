#!/usr/bin/env python3
"""Headless Phoenix Castle end-to-end scenario (offline).

Runs the full integrity chain without a display (the Castle's own
__main__.py is a tkinter desktop, which cannot run headless):
    enroll -> checkpoint -> scan (healthy) -> inject corruption
    -> scan (detect + quarantine) -> recover with 2 voters
    -> verify restored content -> verify ledger.

Usage:
    python3 castle_scenario.py --castle-src <dir containing ava_bct/>
                                --out <result-json-path>
                                --home <castle-home-dir>

Writes a JSON result with one entry per step (name, ok, detail).
Exits 0 only if every step passes.
"""

import argparse
import json
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description="Headless Phoenix Castle scenario")
    ap.add_argument("--castle-src", required=True, help="directory containing the ava_bct package")
    ap.add_argument("--out", required=True, help="path for the scenario result JSON")
    ap.add_argument("--home", required=True, help="Castle home directory (created fresh)")
    args = ap.parse_args()

    sys.path.insert(0, args.castle_src)
    from ava_bct.core import BCTSystem

    steps = []

    def step(name, ok, detail):
        steps.append({"step": name, "ok": bool(ok), "detail": str(detail)})
        return ok

    home = Path(args.home)
    system = BCTSystem(home)
    section = "offline-demo"
    content = b"OFFLINE TEST PAYLOAD: the quick brown fox jumps over the lazy dog.\n"

    # 1. Enroll a file in cold storage.
    put = system.put_cold(section, "a.txt", content)
    step("enroll", put.get("sha256") is not None, "put_cold sha256=%s" % put.get("sha256", "")[:16])

    # 2. Checkpoint the healthy section.
    cp = system.checkpoint(section)
    step("checkpoint", bool(cp.get("checkpoint_id")), "checkpoint_id=%s" % cp.get("checkpoint_id"))

    # 3. Scan: must be healthy.
    scan = system.scan_section(section)
    step("scan_healthy", scan.get("healthy") is True, "healthy=%s" % scan.get("healthy"))

    # 4. Attack: deliberately corrupt the file.
    inj = system.inject_corruption(section, "a.txt")
    step("inject_corruption", inj.get("injected") is True, "sha256_after=%s" % inj.get("sha256", "")[:16])

    # 5. Detect: scan must now report unhealthy and quarantine the section.
    scan2 = system.scan_section(section)
    step(
        "detect_and_quarantine",
        scan2.get("healthy") is False and section in system.quarantined,
        "healthy=%s quarantined=%s" % (scan2.get("healthy"), section in system.quarantined),
    )

    # 6. Authorize recovery with the SB712 quorum (two distinct voters).
    try:
        auth = system.sb712_authorize(section, ["castle_alpha", "castle_beta"])
        step("sb712_authorize", auth.get("authorized") is True, "voters=%s" % auth.get("voters"))
    except Exception as e:  # noqa: BLE001 - record the failure, do not crash
        step("sb712_authorize", False, "raised %s: %s" % (type(e).__name__, e))

    # 7. Recover: full Phoenix state machine (detect -> verify -> contain
    #    -> authorize -> restore -> validate -> rejoin).
    try:
        rec = system.recover_section(section, ["castle_alpha", "castle_beta"])
        step("recover", rec.get("recovered") is True, "checkpoint_id=%s" % rec.get("checkpoint_id"))
    except Exception as e:  # noqa: BLE001 - record the failure, do not crash
        step("recover", False, "raised %s: %s" % (type(e).__name__, e))

    # 8. Verify the restored content is byte-identical to the original.
    restored = (system.paths.cold / section / "a.txt").read_bytes()
    step("verify_restored_content", restored == content, "restored %d bytes, matches original=%s" % (len(restored), restored == content))

    # 9. Verify the ledger hash chain is intact after the whole run.
    ok, reason = system.ledger.verify()
    step("ledger_verify", ok is True, reason)

    # 10. Confirm the section is reopened (no longer quarantined).
    step("section_reopened", section not in system.quarantined, "quarantined=%s" % (section in system.quarantined))

    passed = all(s["ok"] for s in steps)
    result = {
        "scenario": "phoenix_castle_offline",
        "section": section,
        "home": str(home),
        "steps": steps,
        "passed": passed,
        "failed_steps": [s["step"] for s in steps if not s["ok"]],
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    print("castle scenario: %s (%d/%d steps)" % ("PASS" if passed else "FAIL", sum(s["ok"] for s in steps), len(steps)))
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
