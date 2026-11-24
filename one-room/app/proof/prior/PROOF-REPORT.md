# JGA Test Room — Live Proof of Recovery

Run: 2026-11-24T02:02:00.543987Z → 2026-11-24T02:02:01.908999Z (UTC) · Host: htch-runtime · Python 3.12.3

## Verdict: PASS — 27/27 checks passed

## A. RAM pressure reduction
- Baseline RSS: 21.3 MB → peak under load: 321.2 MB → after release: 21.2 MB
- Freed: 300.0 MB. System MemAvailable: 1827 → 1870 MB.
- HOT load ran inside its 8 MB budget (file staged WARM, then loaded HOT).

## B. Node quarantine + sectional setbacks
- Original record sha256: `a144c2530e192a008ba39ec3dca71ff7aeb20c05b96cb383a73c18337d71750e`
- Setback 1 (checkpoint): `494bce32-da6f-4d51-8058-ff5d87fcbc3e` · Setback 2: `955c11fb-f5d7-463a-b236-c9b15cb4f4bb`
- ROT: one byte flipped silently on disk → sha256 `7f8bb385928b0d49a26fcaeb7a27b3c24613a919196090094a8b742db4b3599a` → detected, section quarantined.
- HACK: write, promotion and checkpoint against the quarantined section were all REFUSED (fail-closed).
- CORRUPTION: lab injection detected, section quarantined, recovered from the setback.
- Both recoveries restored the record byte-identical to the original.

## C. Trio reset
- Truth re-verified every section: all healthy. Warrior holds nothing in quarantine.
- Phoenix: PHOENIX_RECOVERY_COMPLETE is in the ledger and the hash chain verifies.
- Trio reset verdict: SYSTEM HEALTHY.

## D. Recovery integrity
- Ledger hash chain verified after each recovery: Verified 28 events. Ledger holds 29 events.

## E. System health
- os: Linux 7.0.0-44-generic (x86_64)
- python: 3.12.3
- node: v24.22.1
- cpus: 4
- load_avg_1m: 4.18
- mem_total_mb: 7934
- mem_available_mb: 1857
- disk_root_free_gb: 7.43
- disk_workspace_free_gb: 144.44
- uptime_hours: 0.02
- ledger_events: 29
- sections: ['proof-section']

## All checks
- [PASS] ram / pressure_applied: RSS rose 21.3 -> 321.2 MB (+300.0 MB)
- [PASS] ram / pressure_reduced: RSS fell 321.2 -> 21.2 MB (-300.0 MB); system MemAvailable recovered to 1870 MB
- [PASS] enroll / cold_write: enrolled record.txt sha256=a144c2530e192a00... (68 bytes)
- [PASS] setback / checkpoint_1: sectional setback (checkpoint) certified: 494bce32-da6f-4d51-8058-ff5d87fcbc3e
- [PASS] scan / healthy_baseline: scan healthy=True before any attack
- [PASS] ram / hot_load_within_budget: file staged WARM then loaded HOT: 68 bytes inside the 8 MB budget
- [PASS] rot / rot_differs: bit rot flipped one byte: sha256 a144c2530e192a00... -> 7f8bb385928b0d49...
- [PASS] rot / rot_detected_and_quarantined: scan healthy=False, section quarantined=True
- [PASS] hack / write_blocked: refused as it must be: Section proof-section is quarantined (SB688 fail-closed)
- [PASS] hack / promotion_blocked: refused as it must be: SB688 blocked promotion from quarantined section
- [PASS] hack / checkpoint_blocked: refused as it must be: Cannot certify checkpoint from quarantined section
- [PASS] recovery / sb712_authorize: two-voter quorum authorized: ['castle_alpha', 'castle_beta']
- [PASS] recovery / phoenix_recover: recovered from setback 494bce32-da6f-4d51-8058-ff5d87fcbc3e
- [PASS] recovery / restored_byte_identical: restored 68 bytes, sha256=a144c2530e192a00... matches original=True
- [PASS] integrity / ledger_intact_after_rot_recovery: Verified 16 events
- [PASS] recovery / section_reopened: quarantined=False
- [PASS] setback / checkpoint_2: second sectional setback certified: 955c11fb-f5d7-463a-b236-c9b15cb4f4bb
- [PASS] corruption / corruption_injected: injected corruption, sha256 now 1330d28e44db1467...
- [PASS] corruption / corruption_detected_and_quarantined: scan healthy=False, section quarantined=True
- [PASS] recovery / phoenix_recover_2: recovered from setback 955c11fb-f5d7-463a-b236-c9b15cb4f4bb
- [PASS] recovery / restored_byte_identical_2: restored 68 bytes, matches original=True
- [PASS] integrity / ledger_intact_after_corruption_recovery: Verified 28 events
- [PASS] trio / truth_verifies_all: Truth re-verified every section (1 section(s)): all healthy
- [PASS] trio / warrior_contains_nothing: Warrior: quarantined sections = []
- [PASS] trio / phoenix_restore_proven: Phoenix: ledger Verified 29 events; PHOENIX_RECOVERY_COMPLETE present in the ledger: True
- [PASS] trio / trio_reset: TRIO RESET: Truth verified, Warrior holds nothing, Phoenix restored - SYSTEM HEALTHY
- [PASS] health / system_health_reported: 4 CPUs, load 4.18, 1857 MB RAM free, 144.44 GB disk free, ledger holds 29 events


## Honest limits
- This proof ran on this workspace machine (a Linux VM), not on the HP. The HP run is still to come.
- ROT was a real byte flip on disk through the filesystem, bypassing the Castle API — the same way disk rot would.
- The HACK attempts were real calls against the Castle's own quarantine gate, which refused them.
- RAM numbers are this machine's; the HP's numbers will differ. The pass rule is the reduction, not a number.