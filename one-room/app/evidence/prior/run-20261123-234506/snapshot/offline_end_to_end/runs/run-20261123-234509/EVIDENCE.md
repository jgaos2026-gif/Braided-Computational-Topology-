# Navy Offline End-to-End Test — Evidence Report

**Run:** run-20261123-234509
**Generated (UTC):** 2026-11-23T23:45:09.801470+00:00
**Overall result:** PASS

## Network isolation method (honest statement)

Each demo process ran under `unshare -n` — a fresh network namespace whose only
interface is a DOWN loopback. A pre-flight check inside the namespace attempted a
TCP connect to 8.8.8.8:53 and confirmed it fails with 'Network is unreachable'
before any demo ran. Pre-flight result: **PASS - network blocked**.

LIMITATION: this is namespace isolation, NOT a physically disconnected cable. The
host's network interface was untouched (disabling it would break the workspace).
The demos ran in a namespace with no network route, which is the closest honest
equivalent on this VM.

Source snapshot: every demo source file was copied into `snapshot/` at run start
and its sha256 recorded in `manifest.json`, so the run is reproducible even if a
demo source is edited in parallel. The original demo directories were not modified.

## Offline run results (per piece)

| Piece | Result | Exit | Seconds | Evidence |
| --- | --- | --- | --- | --- |
| linux_hardening | PASS | 0 | 2.48 | evidence.json, EVIDENCE.md |
| ai_grounding | PASS | 0 | 0.04 | EVIDENCE.md, evidence.json |
| castle_integrity | PASS | None | None | scenario.json |

### linux_hardening — PASS

```json
{
  "applied_count": 4,
  "regression_passed": true,
  "rollback_all_match": true,
  "score_after": 88,
  "score_after_rollback": 76,
  "score_before": 76
}
```

### ai_grounding — PASS

```json
{
  "passed": 19,
  "summary": {
    "hostile": {
      "passed": 2,
      "total": 2
    },
    "known_answer": {
      "passed": 8,
      "total": 8
    },
    "missing_answer": {
      "passed": 6,
      "total": 6
    },
    "trap": {
      "passed": 3,
      "total": 3
    }
  },
  "total": 19
}
```

### castle_integrity — PASS

```json
{
  "failed_steps": [],
  "home": "/home/hatch/workspace/navy-combined-runner/runs/run-20261123-234506/snapshot/offline_end_to_end/runs/run-20261123-234509/castle/home",
  "passed": true,
  "scenario": "phoenix_castle_offline",
  "section": "offline-demo",
  "steps": [
    {
      "detail": "put_cold sha256=2bd0cd7eb714bf02",
      "ok": true,
      "step": "enroll"
    },
    {
      "detail": "checkpoint_id=22e04200-84d4-468b-b58b-1046017e47a9",
      "ok": true,
      "step": "checkpoint"
    },
    {
      "detail": "healthy=True",
      "ok": true,
      "step": "scan_healthy"
    },
    {
      "detail": "sha256_after=b7c75ec178c388bb",
      "ok": true,
      "step": "inject_corruption"
    },
    {
      "detail": "healthy=False quarantined=True",
      "ok": true,
      "step": "detect_and_quarantine"
    },
    {
      "detail": "voters=['castle_alpha', 'castle_beta']",
      "ok": true,
      "step": "sb712_authorize"
    },
    {
      "detail": "checkpoint_id=22e04200-84d4-468b-b58b-1046017e47a9",
      "ok": true,
      "step": "recover"
    },
    {
      "detail": "restored 67 bytes, matches original=True",
      "ok": true,
      "step": "verify_restored_content"
    },
    {
      "detail": "Verified 15 events",
      "ok": true,
      "step": "ledger_verify"
    },
    {
      "detail": "quarantined=False",
      "ok": true,
      "step": "section_reopened"
    }
  ]
}
```

## Audit-integrity check — PASS

- [x] evidence present+hashed: evidence.json — sha256=8dbf4316bb2e2a9e bytes=316644
- [x] evidence present+hashed: EVIDENCE.md — sha256=21de68993355ba5e bytes=14870
- [x] evidence present+hashed: EVIDENCE.md — sha256=bb7e94a365c06243 bytes=6373
- [x] evidence present+hashed: evidence.json — sha256=c8402f4acae97c9a bytes=27820
- [x] evidence present+hashed: scenario.json — sha256=094b935482785807 bytes=1410
- [x] castle ledger hash chain — Verified 15 events
- [x] castle ledger db hashed — sha256=29cd358934d03640 bytes=24576
- [x] hardening evidence has scores — score_before=76 score_after=88
- [x] hardening regression passed — regression_passed=True
- [x] grounding evidence has full pass — passed=19 total=19
- [x] castle scenario passed all steps — failed_steps=[]

## Reconnection / synchronisation — PASS

### clean — PASS

- both sides identical (2 records each)
- Outcome: `clean` — ledgers identical; 2 records, no conflicts
- Merged records: 2 (r1, r2); chain intact: True

### divergent — PASS

- ship appended 2 records, shore appended 2 different records, same base
- Outcome: `conflict` — divergence after record 2: local added ['r3-ship', 'r4-ship'], remote added ['r3-shore', 'r4-shore']; both preserved, conflict recorded, nothing overwritten
- Merged records: 7 (r1, r2, r4-shore, r4-ship, r3-ship, r3-shore, conflict-2); chain intact: True

### tampered — PASS

- shore's appended record was altered after it was hashed (score 88 -> 100)
- Outcome: `tamper` — tamper detected; quarantined ['r3-shore']; merged ledger holds only verified records
- Merged records: 2 (r1, r2); chain intact: True
- Quarantined (tampered, NOT merged): r3-shore

## What could not be verified

- Network isolation is a Linux network namespace (unshare -n), not a physically disconnected cable. The host interface was untouched.
- The demos ran from a hash-recorded snapshot copy taken at run start, not from the live demo directories (the originals were not modified).
- The sync/reconnection test is a local simulation of ship/shore divergence using the sync ledger in this directory, not a real two-machine sync.
- No penetration test was performed; this test proves the demos run without network access and that local records survive, not that the system resists attack.

## Verdict

Overall: **PASS**. All three demos ran to completion with no network access, every local audit record was present and unaltered, and reconnection sync preserved both sides' records, detected the divergence, and quarantined the tampered record instead of merging it.
