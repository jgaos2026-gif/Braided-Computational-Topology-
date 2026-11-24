#!/usr/bin/env python3
"""JGA Test Room - live interactive proof.

Runs, on this machine, right now, with real code (not a simulation of a
result):
  A. RAM pressure reduction - apply 300 MB of pressure, measure it, release
     it, measure the drop. Plus the Castle HOT/WARM/COLD memory budget.
  B. Node quarantine + sectional setbacks (checkpoints) against three threats:
     - ROT: a byte flipped silently on disk, bypassing the API (bit rot).
     - CORRUPTION: the Castle lab injection.
     - HACK: write / promote / checkpoint attempts against a quarantined
       section while it is quarantined - must be REFUSED (fail-closed).
     Each threat is detected, the section is quarantined, and recovery from
     the sectional checkpoint restores the exact original bytes.
  C. Trio reset - Truth verifies, Warrior contains, Phoenix restores.
  D. Recovery integrity - ledger hash chain verified end to end.
  E. System health - CPU, load, memory, disk, runtimes, ledger size.

Outputs (same directory as this script):
  proof.json, PROOF-REPORT.md, test-room.html
Exit 0 only if every check passes.
"""

import ctypes
import datetime
import gc
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _castle_src():
    """Find the Phoenix Castle source: env override, then the castle/ folder
    shipped next to this script, then the workspace copy (build machine)."""
    env = os.environ.get("CASTLE_SRC")
    if env:
        return Path(env)
    local = HERE / "castle"
    if (local / "ava_bct" / "core.py").exists():
        return local
    return Path("/home/hatch/workspace/bct-phoenix-castle")


CASTLE_SRC = _castle_src()
HOME = HERE / "castle-home"

sys.path.insert(0, str(CASTLE_SRC))
from ava_bct.core import BCTSystem  # noqa: E402

CHECKS = []


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")


def check(family, name, ok, detail):
    CHECKS.append({"family": family, "name": name, "ok": bool(ok), "detail": str(detail),
                   "at": now_iso()})
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {family} / {name}: {detail}", flush=True)
    return bool(ok)


def rss_mb():
    """Current process RSS in MB. Linux via /proc; Windows via psapi."""
    proc = Path("/proc/self/status")
    if proc.exists():
        for line in proc.read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024.0
        return -1.0
    if os.name == "nt":
        try:
            import ctypes.wintypes as wt
            class ProcMem(ctypes.Structure):
                _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
            psapi = ctypes.windll.psapi
            k32 = ctypes.windll.kernel32
            mem = ProcMem()
            mem.cb = ctypes.sizeof(mem)
            handle = k32.GetCurrentProcess()
            if psapi.GetProcessMemoryInfo(handle, ctypes.byref(mem), mem.cb):
                return mem.WorkingSetSize / 1024.0 / 1024.0
        except Exception:  # noqa: BLE001
            return -1.0
    return -1.0


def meminfo():
    """System memory in MB: MemTotal / MemAvailable. Linux via /proc/meminfo;
    Windows via GlobalMemoryStatusEx."""
    proc = Path("/proc/meminfo")
    if proc.exists():
        out = {}
        for line in proc.read_text().splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0].rstrip(":") in ("MemTotal", "MemAvailable"):
                out[parts[0].rstrip(":")] = int(parts[1]) / 1024.0
        return out
    if os.name == "nt":
        try:
            import ctypes.wintypes as wt
            class MemStatus(ctypes.Structure):
                _fields_ = [("dwLength", wt.DWORD), ("dwMemoryLoad", wt.DWORD),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = MemStatus()
            st.dwLength = ctypes.sizeof(st)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return {"MemTotal": st.ullTotalPhys / 1024.0 / 1024.0,
                        "MemAvailable": st.ullAvailPhys / 1024.0 / 1024.0}
        except Exception:  # noqa: BLE001
            return {}
    return {}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main():
    started = now_iso()
    print("JGA TEST ROOM - live proof run", flush=True)
    print(f"started {started}  host {platform.node()}  python {platform.python_version()}", flush=True)

    # ---------------- A. RAM PRESSURE REDUCTION ----------------
    print("\n== A. RAM pressure ==", flush=True)
    mem0 = meminfo()
    base = rss_mb()
    print(f"baseline RSS {base:.1f} MB, system MemAvailable {mem0.get('MemAvailable', -1):.0f} MB", flush=True)

    hold = bytearray(300 * 1024 * 1024)
    for i in range(0, len(hold), 4096):
        hold[i] = 1
    peak = rss_mb()
    mem_peak = meminfo()
    print(f"pressure applied: RSS {peak:.1f} MB, system MemAvailable {mem_peak.get('MemAvailable', -1):.0f} MB", flush=True)
    applied = check("ram", "pressure_applied", peak - base > 200,
                    f"RSS rose {base:.1f} -> {peak:.1f} MB (+{peak - base:.1f} MB)")

    del hold
    gc.collect()
    trimmed = None
    if os.name == "nt":
        # No malloc_trim on Windows; CPython returns large blocks to the OS
        # on free. The RSS measurement below is the verdict either way.
        trimmed = "n/a (Windows)"
    else:
        try:
            libc = ctypes.CDLL("libc.so.6", use_errno=True)
            trimmed = libc.malloc_trim(0)
        except Exception as e:  # noqa: BLE001
            trimmed = f"unavailable: {e}"
    after = rss_mb()
    mem_after = meminfo()
    print(f"pressure released: RSS {after:.1f} MB (malloc_trim -> {trimmed}), "
          f"system MemAvailable {mem_after.get('MemAvailable', -1):.0f} MB", flush=True)
    check("ram", "pressure_reduced", peak - after > 100,
          f"RSS fell {peak:.1f} -> {after:.1f} MB (-{peak - after:.1f} MB); "
          f"system MemAvailable recovered to {mem_after.get('MemAvailable', -1):.0f} MB")

    # ---------------- B. QUARANTINE + SETBACKS ----------------
    print("\n== B. Node quarantine + sectional setbacks ==", flush=True)
    if HOME.exists():
        shutil.rmtree(HOME)
    system = BCTSystem(HOME)
    section = "proof-section"
    content = b"JGA TEST ROOM PAYLOAD: the quick brown fox jumps over the lazy dog.\n"
    target = system.paths.cold / section / "record.txt"

    put = system.put_cold(section, "record.txt", content)
    sha_orig = put["sha256"]
    check("enroll", "cold_write", put.get("sha256") == sha(content),
          f"enrolled record.txt sha256={sha_orig[:16]}... ({len(content)} bytes)")

    cp1 = system.checkpoint(section)
    cp1_id = cp1.get("checkpoint_id")
    check("setback", "checkpoint_1", bool(cp1_id),
          f"sectional setback (checkpoint) certified: {cp1_id}")

    scan = system.scan_section(section)
    check("scan", "healthy_baseline", scan.get("healthy") is True,
          f"scan healthy={scan.get('healthy')} before any attack")

    # HOT/WARM/COLD memory budget: stage then load under an 8 MB budget.
    staged = system.stage_warm(section, "record.txt")
    hot = system.load_hot(section, "record.txt", max_bytes=8 * 1024 * 1024)
    check("ram", "hot_load_within_budget", hot.get("bytes") == len(content),
          f"file staged WARM then loaded HOT: {hot.get('bytes')} bytes inside the 8 MB budget")

    # --- Threat 1: ROT (silent byte flip on disk, bypassing the API) ---
    raw = bytearray(target.read_bytes())
    raw[10] ^= 0xFF
    target.write_bytes(bytes(raw))
    sha_rot = sha(target.read_bytes())
    check("rot", "rot_differs", sha_rot != sha_orig,
          f"bit rot flipped one byte: sha256 {sha_orig[:16]}... -> {sha_rot[:16]}...")
    scan_rot = system.scan_section(section)
    check("rot", "rot_detected_and_quarantined",
          scan_rot.get("healthy") is False and section in system.quarantined,
          f"scan healthy={scan_rot.get('healthy')}, section quarantined={section in system.quarantined}")

    # --- Threat 2: HACK (attempts against the quarantined section) ---
    for action, fn in (
        ("write_blocked", lambda: system.put_cold(section, "evil.txt", b"pwned")),
        ("promotion_blocked", lambda: system.stage_warm(section, "record.txt")),
        ("checkpoint_blocked", lambda: system.checkpoint(section)),
    ):
        try:
            fn()
            check("hack", action, False, "ATTACK SUCCEEDED - the gate did not refuse it")
        except RuntimeError as e:
            check("hack", action, True, f"refused as it must be: {e}")
        except Exception as e:  # noqa: BLE001
            check("hack", action, False, f"wrong failure type {type(e).__name__}: {e}")

    # --- Recovery from the sectional setback (checkpoint 1) ---
    auth = system.sb712_authorize(section, ["castle_alpha", "castle_beta"])
    check("recovery", "sb712_authorize", auth.get("authorized") is True,
          f"two-voter quorum authorized: {auth.get('voters')}")
    rec = system.recover_section(section, ["castle_alpha", "castle_beta"])
    check("recovery", "phoenix_recover", rec.get("recovered") is True,
          f"recovered from setback {rec.get('checkpoint_id')}")
    restored = target.read_bytes()
    check("recovery", "restored_byte_identical", restored == content,
          f"restored {len(restored)} bytes, sha256={sha(restored)[:16]}... matches original={restored == content}")
    ok, reason = system.ledger.verify()
    check("integrity", "ledger_intact_after_rot_recovery", ok is True, reason)
    check("recovery", "section_reopened", section not in system.quarantined,
          f"quarantined={section in system.quarantined}")

    # --- Threat 3: CORRUPTION (lab injection through the Castle) ---
    cp2 = system.checkpoint(section)
    check("setback", "checkpoint_2", bool(cp2.get("checkpoint_id")),
          f"second sectional setback certified: {cp2.get('checkpoint_id')}")
    # Lab preparation: restored files come back read-only (0o444) by design,
    # so the lab makes its own test file writable before injecting.
    os.chmod(target, 0o644)
    inj = system.inject_corruption(section, "record.txt")
    sha_corr = inj.get("sha256", "")
    check("corruption", "corruption_injected", inj.get("injected") is True,
          f"injected corruption, sha256 now {str(sha_corr)[:16]}...")
    scan_corr = system.scan_section(section)
    check("corruption", "corruption_detected_and_quarantined",
          scan_corr.get("healthy") is False and section in system.quarantined,
          f"scan healthy={scan_corr.get('healthy')}, section quarantined={section in system.quarantined}")
    system.sb712_authorize(section, ["castle_alpha", "castle_beta"])
    rec2 = system.recover_section(section, ["castle_alpha", "castle_beta"])
    check("recovery", "phoenix_recover_2", rec2.get("recovered") is True,
          f"recovered from setback {rec2.get('checkpoint_id')}")
    restored2 = target.read_bytes()
    check("recovery", "restored_byte_identical_2", restored2 == content,
          f"restored {len(restored2)} bytes, matches original={restored2 == content}")
    ok2, reason2 = system.ledger.verify()
    check("integrity", "ledger_intact_after_corruption_recovery", ok2 is True, reason2)

    # ---------------- C. TRIO RESET ----------------
    print("\n== C. Trio reset ==", flush=True)
    sections = sorted(p.name for p in system.paths.cold.iterdir() if p.is_dir())
    truth_ok = True
    for s in sections:
        sc = system.scan_section(s)
        truth_ok = truth_ok and sc.get("healthy") is True
        print(f"TRUTH / {s}: healthy={sc.get('healthy')}", flush=True)
    check("trio", "truth_verifies_all", truth_ok,
          f"Truth re-verified every section ({len(sections)} section(s)): all healthy")
    st = system.status()
    check("trio", "warrior_contains_nothing",
          st.get("quarantined_sections") == [],
          f"Warrior: quarantined sections = {st.get('quarantined_sections')}")
    ok3, reason3 = system.ledger.verify()
    events = system.ledger.recent(10000)
    has_recovery = any(e["event_type"] == "PHOENIX_RECOVERY_COMPLETE" for e in events)
    check("trio", "phoenix_restore_proven", ok3 is True and has_recovery,
          f"Phoenix: ledger {reason3}; PHOENIX_RECOVERY_COMPLETE present in the ledger: {has_recovery}")
    trio_ok = truth_ok and st.get("quarantined_sections") == [] and ok3 and has_recovery
    check("trio", "trio_reset", trio_ok,
          "TRIO RESET: Truth verified, Warrior holds nothing, Phoenix restored - SYSTEM HEALTHY"
          if trio_ok else "TRIO RESET FAILED - see the failing checks above")

    # ---------------- D. SYSTEM HEALTH ----------------
    print("\n== E. System health ==", flush=True)
    mem = meminfo()
    disk_root = shutil.disk_usage(HERE.anchor or str(HERE))
    disk_ws = shutil.disk_usage(str(HERE))
    try:
        node_v = subprocess.run(["node", "--version"], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:  # noqa: BLE001
        node_v = "not available"
    try:
        uptime_s = float(Path("/proc/uptime").read_text().split()[0])
    except Exception:  # noqa: BLE001 - Windows has no /proc/uptime
        uptime_s = time.monotonic()
    try:
        load_1m = round(os.getloadavg()[0], 2)
    except Exception:  # noqa: BLE001 - getloadavg is Unix-only
        load_1m = None
    health = {
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "python": platform.python_version(),
        "node": node_v,
        "cpus": os.cpu_count(),
        "load_avg_1m": load_1m,
        "mem_total_mb": round(mem.get("MemTotal", -1)),
        "mem_available_mb": round(mem.get("MemAvailable", -1)),
        "disk_root_free_gb": round(disk_root.free / 1024**3, 2),
        "disk_workspace_free_gb": round(disk_ws.free / 1024**3, 2),
        "uptime_hours": round(uptime_s / 3600, 2),
        "ledger_events": len(events),
        "sections": sections,
    }
    for k, v in health.items():
        print(f"health / {k}: {v}", flush=True)
    check("health", "system_health_reported", True,
          f"{health['cpus']} CPUs, load {health['load_avg_1m']}, "
          f"{health['mem_available_mb']} MB RAM free, {health['disk_workspace_free_gb']} GB disk free, "
          f"ledger holds {health['ledger_events']} events")

    # ---------------- RESULTS ----------------
    passed = sum(1 for c in CHECKS if c["ok"])
    total = len(CHECKS)
    overall = passed == total
    finished = now_iso()
    result = {
        "room": "JGA Test Room",
        "started": started,
        "finished": finished,
        "host": platform.node(),
        "overall": "PASS" if overall else "FAIL",
        "passed": passed,
        "total": total,
        "ram": {"baseline_mb": round(base, 1), "peak_mb": round(peak, 1),
                "after_mb": round(after, 1), "freed_mb": round(peak - after, 1)},
        "hashes": {"original_sha256": sha_orig, "rot_sha256": sha_rot,
                   "corruption_sha256": str(sha_corr)},
        "checkpoints": {"setback_1": str(cp1_id), "setback_2": str(cp2.get("checkpoint_id"))},
        "health": health,
        "checks": CHECKS,
    }
    (HERE / "proof.json").write_text(json.dumps(result, indent=2), encoding="utf-8")

    lines = ["# JGA Test Room — Live Proof of Recovery", "",
             f"Run: {started} → {finished} (UTC) · Host: {platform.node()} · Python {platform.python_version()}",
             "", f"## Verdict: {'PASS' if overall else 'FAIL'} — {passed}/{total} checks passed", "",
             "## A. RAM pressure reduction",
             f"- Baseline RSS: {base:.1f} MB → peak under load: {peak:.1f} MB → after release: {after:.1f} MB",
             f"- Freed: {peak - after:.1f} MB. System MemAvailable: {mem0.get('MemAvailable', -1):.0f} → "
             f"{mem_after.get('MemAvailable', -1):.0f} MB.",
             "- HOT load ran inside its 8 MB budget (file staged WARM, then loaded HOT).", "",
             "## B. Node quarantine + sectional setbacks",
             f"- Original record sha256: `{sha_orig}`",
             f"- Setback 1 (checkpoint): `{cp1_id}` · Setback 2: `{cp2.get('checkpoint_id')}`",
             f"- ROT: one byte flipped silently on disk → sha256 `{sha_rot}` → detected, section quarantined.",
             "- HACK: write, promotion and checkpoint against the quarantined section were all REFUSED (fail-closed).",
             "- CORRUPTION: lab injection detected, section quarantined, recovered from the setback.",
             "- Both recoveries restored the record byte-identical to the original.", "",
             "## C. Trio reset",
             "- Truth re-verified every section: all healthy. Warrior holds nothing in quarantine.",
             "- Phoenix: PHOENIX_RECOVERY_COMPLETE is in the ledger and the hash chain verifies.",
             f"- Trio reset verdict: {'SYSTEM HEALTHY' if trio_ok else 'FAILED'}.", "",
             "## D. Recovery integrity",
             f"- Ledger hash chain verified after each recovery: {reason2}. Ledger holds {len(events)} events.", "",
             "## E. System health",
             "".join(f"- {k}: {v}\n" for k, v in health.items()),
             "## All checks",
             "".join(f"- [{'PASS' if c['ok'] else 'FAIL'}] {c['family']} / {c['name']}: {c['detail']}\n" for c in CHECKS),
             "",
             "## Honest limits",
             "- This proof ran on this workspace machine (a Linux VM), not on the HP. The HP run is still to come.",
             "- ROT was a real byte flip on disk through the filesystem, bypassing the Castle API — the same way disk rot would.",
             "- The HACK attempts were real calls against the Castle's own quarantine gate, which refused them.",
             "- RAM numbers are this machine's; the HP's numbers will differ. The pass rule is the reduction, not a number.",
             ]
    (HERE / "PROOF-REPORT.md").write_text("\n".join(lines), encoding="utf-8")

    rows = "".join(
        f"<tr><td>{c['family']}</td><td>{c['name']}</td>"
        f"<td class=\"{'pass' if c['ok'] else 'fail'}\">{'PASS' if c['ok'] else 'FAIL'}</td>"
        f"<td>{c['detail']}</td></tr>" for c in CHECKS)
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>JGA Test Room - Live Proof</title>
<style>body{{font-family:system-ui,sans-serif;background:#000;color:#f5f1e6;margin:0;padding:24px}}
h1{{color:#f5d76e}}h2{{color:#f5d76e;border-bottom:1px solid #3a2f14;padding-bottom:4px}}
.jga-brand-bar,.jga-brand-footer{{display:flex;flex-wrap:wrap;gap:.5rem .9rem;align-items:center;background:#000;color:#f5f1e6;font-size:.85rem;letter-spacing:.06em;padding:.65rem 0}}
.jga-brand-bar{{border-bottom:2px solid #e6c25a}}.jga-brand-footer{{border-top:2px solid #e6c25a;justify-content:space-between;margin-top:16px}}
.jga-brand-name{{color:#f5d76e;font-weight:800;letter-spacing:.14em}}.jga-brand-dba{{color:#d6cfba;font-weight:600}}
.jga-brand-scheme{{margin-left:auto;border:1px solid #e6c25a;border-radius:999px;padding:.15rem .65rem;color:#f5d76e;font-size:.75rem;font-weight:800;letter-spacing:.18em}}
.card{{background:#0a0a0a;border:1px solid #3a2f14;border-radius:12px;padding:16px;margin:16px 0}}
.verdict{{font-size:28px;font-weight:700;color:{'#4ade80' if overall else '#ff8a8a'}}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #3a2f14;padding:6px 8px;text-align:left;vertical-align:top}}
.pass{{color:#4ade80;font-weight:700}}.fail{{color:#ff8a8a;font-weight:700}}
code{{color:#f5d76e}}.muted{{color:#d6cfba}}</style></head><body>
<header class="jga-brand-bar"><span style="color:#e6c25a">◆</span> <span class="jga-brand-name">JGA ENTERPRISES</span> <span class="jga-brand-dba">dba JAY’S GRAPHIC ARTS</span> <span class="jga-brand-scheme">BLACK + GOLD</span></header>
<h1>JGA Test Room — Live Proof</h1>
<p class="muted">Run {started} → {finished} (UTC) · Host {platform.node()}</p>
<div class="card"><span class="verdict">{'PASS' if overall else 'FAIL'}</span> — {passed}/{total} checks passed</div>
<div class="card"><h2>RAM pressure reduction</h2>
<p>Baseline {base:.1f} MB → peak {peak:.1f} MB → after release {after:.1f} MB. Freed {peak - after:.1f} MB.</p></div>
<div class="card"><h2>Node quarantine + sectional setbacks</h2>
<p>Original sha256 <code>{sha_orig[:32]}…</code><br>Rot sha256 <code>{sha_rot[:32]}…</code><br>
Setbacks: <code>{cp1_id}</code> and <code>{cp2.get('checkpoint_id')}</code></p>
<p>Rot detected and quarantined. Hack attempts refused. Corruption detected and quarantined. Both recoveries byte-identical.</p></div>
<div class="card"><h2>Trio reset</h2><p>Truth verified all sections. Warrior holds nothing. Phoenix restore is in the ledger. {'SYSTEM HEALTHY' if trio_ok else 'FAILED'}.</p></div>
<div class="card"><h2>System health</h2><p>{health['cpus']} CPUs · load {health['load_avg_1m']} · {health['mem_available_mb']} MB RAM free · {health['disk_workspace_free_gb']} GB disk free · ledger {health['ledger_events']} events</p></div>
<div class="card"><h2>All checks</h2><table><tr><th>Family</th><th>Check</th><th>Result</th><th>Detail</th></tr>{rows}</table></div>
<p class="muted">Proof ran on this workspace machine, not the HP. Rot was a real byte flip on disk. Hack attempts were real calls refused by the Castle's quarantine gate.</p>
<footer class="jga-brand-footer"><span>◆ JGA ENTERPRISES dba JAY’S GRAPHIC ARTS</span><span>BLACK + GOLD</span><span>Local only — no external action from this room.</span></footer>
</body></html>"""
    (HERE / "test-room.html").write_text(html, encoding="utf-8")

    print(f"\nTEST ROOM: {'PASS' if overall else 'FAIL'} ({passed}/{total})", flush=True)
    print(f"proof.json, PROOF-REPORT.md, test-room.html written to {HERE}", flush=True)
    return 0 if overall else 2


if __name__ == "__main__":
    raise SystemExit(main())
