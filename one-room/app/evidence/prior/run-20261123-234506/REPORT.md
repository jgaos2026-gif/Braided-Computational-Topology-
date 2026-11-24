# Combined demonstration run — Navy SBIR Nov 30

**Run:** `run-20261123-234506`  
**Runner:** combined_runner.py v1.0.0  
**Overall result: PASS**

## Environment

| Field | Value |
| --- | --- |
| hostname | htch-runtime |
| os | Linux 7.0.0-44-generic |
| kernel | #1 SMP PREEMPT_DYNAMIC Fri Nov  6 01:23:31 UTC 2026 |
| machine | x86_64 |
| python | 3.12.3 |

## Demonstrations (freshly reproduced in this run)

| Demo | Result | Exit | Time (s) | Evidence |
| --- | --- | ---: | ---: | --- |
| linux_hardening | **PASS** | 0 | 2.58 | linux_hardening/run-20261123-234506/EVIDENCE.md, linux_hardening/run-20261123-234506/analysis_before.json, linux_hardening/run-20261123-234506/apply.json, linux_hardening/run-20261123-234506/baseline_before.json, linux_hardening/run-20261123-234506/checkpoint.json, linux_hardening/run-20261123-234506/evidence.json, linux_hardening/run-20261123-234506/login.defs.backup, linux_hardening/run-20261123-234506/plan.json, linux_hardening/run-20261123-234506/resource_usage.json, linux_hardening/run-20261123-234506/rollback.json, linux_hardening/run-20261123-234506/verification_after.json, linux_hardening/run-20261123-234506/verification_rollback.json |
| ai_grounding | **PASS** | 0 | 0.14 | ai_grounding/run-20261123-234509/EVIDENCE.md, ai_grounding/run-20261123-234509/evidence.json |
| castle_integrity | **PASS** | 0 | 0.25 | log only |
| offline_end_to_end | **PASS** | 0 | 3.66 | offline_end_to_end/run-20261123-234509/EVIDENCE.md, offline_end_to_end/run-20261123-234509/castle/home/castle_offline/checkpoints/offline-demo-22e04200-84d4-468b-b58b-1046017e47a9.json, offline_end_to_end/run-20261123-234509/castle/home/castle_offline/payloads/offline-demo/22e04200-84d4-468b-b58b-1046017e47a9/a.txt, offline_end_to_end/run-20261123-234509/castle/home/checkpoints/offline-demo-22e04200-84d4-468b-b58b-1046017e47a9.json, offline_end_to_end/run-20261123-234509/castle/home/data_nest/cold/offline-demo/a.txt, offline_end_to_end/run-20261123-234509/castle/home/evidence/ledger.sqlite3, offline_end_to_end/run-20261123-234509/castle/home/quarantine/sections.json, offline_end_to_end/run-20261123-234509/castle/scenario.json, offline_end_to_end/run-20261123-234509/evidence.json, offline_end_to_end/run-20261123-234509/grounding/EVIDENCE.md, offline_end_to_end/run-20261123-234509/grounding/evidence.json, offline_end_to_end/run-20261123-234509/hardening/EVIDENCE.md, offline_end_to_end/run-20261123-234509/hardening/analysis_before.json, offline_end_to_end/run-20261123-234509/hardening/apply.json, offline_end_to_end/run-20261123-234509/hardening/baseline_before.json, offline_end_to_end/run-20261123-234509/hardening/checkpoint.json, offline_end_to_end/run-20261123-234509/hardening/evidence.json, offline_end_to_end/run-20261123-234509/hardening/login.defs.backup, offline_end_to_end/run-20261123-234509/hardening/plan.json, offline_end_to_end/run-20261123-234509/hardening/resource_usage.json, offline_end_to_end/run-20261123-234509/hardening/rollback.json, offline_end_to_end/run-20261123-234509/hardening/verification_after.json, offline_end_to_end/run-20261123-234509/hardening/verification_rollback.json, offline_end_to_end/run-20261123-234509/manifest.json, offline_end_to_end/run-20261123-234509/snapshot/castle/ava_bct/__init__.py, offline_end_to_end/run-20261123-234509/snapshot/castle/ava_bct/__main__.py, offline_end_to_end/run-20261123-234509/snapshot/castle/ava_bct/core.py, offline_end_to_end/run-20261123-234509/snapshot/castle/ava_bct/desktop.py, offline_end_to_end/run-20261123-234509/snapshot/castle/tests/test_core.py, offline_end_to_end/run-20261123-234509/snapshot/grounding/docs/DOC-01.txt, offline_end_to_end/run-20261123-234509/snapshot/grounding/docs/DOC-02.txt, offline_end_to_end/run-20261123-234509/snapshot/grounding/docs/DOC-03.txt, offline_end_to_end/run-20261123-234509/snapshot/grounding/evidence/run-20261123-234512/EVIDENCE.md, offline_end_to_end/run-20261123-234509/snapshot/grounding/evidence/run-20261123-234512/evidence.json, offline_end_to_end/run-20261123-234509/snapshot/grounding/grounding_harness.py, offline_end_to_end/run-20261123-234509/snapshot/grounding/questions.json, offline_end_to_end/run-20261123-234509/snapshot/grounding/run_test.py, offline_end_to_end/run-20261123-234509/snapshot/grounding/tests/test_harness.py, offline_end_to_end/run-20261123-234509/snapshot/hardening/jga_harden.py, offline_end_to_end/run-20261123-234509/snapshot/hardening/mission_profile.json, offline_end_to_end/run-20261123-234509/snapshot/hardening/tests/test_jga_harden.py |

Overall rule: PASS only if every critical demonstration is PASS. Any FAIL or NOT RUN makes the overall result FAIL. A failure is never hidden by the other demonstrations passing.

### linux_hardening — PASS

- Title: Linux automated hardening (NV010)
- Command: `bash run_demo.sh`
- Run in: snapshot copy `snapshot/linux_hardening`
- Git commit: none — Unversioned workspace directory -- no Git commit exists. Source identity is the sha256 snapshot manifest, not a commit.
- Started (UTC): 2026-11-23T23:45:06Z
- Finished (UTC): 2026-11-23T23:45:09Z
- Duration: 2.58 s
- Exit code: 0
- Verdict basis: exit code 0 and the demo's own PASS marker present
- Full log (verbatim): `logs/linux_hardening.log`
- Demo's own evidence copied into this package:
  - `linux_hardening/run-20261123-234506/EVIDENCE.md`
  - `linux_hardening/run-20261123-234506/analysis_before.json`
  - `linux_hardening/run-20261123-234506/apply.json`
  - `linux_hardening/run-20261123-234506/baseline_before.json`
  - `linux_hardening/run-20261123-234506/checkpoint.json`
  - `linux_hardening/run-20261123-234506/evidence.json`
  - `linux_hardening/run-20261123-234506/login.defs.backup`
  - `linux_hardening/run-20261123-234506/plan.json`
  - `linux_hardening/run-20261123-234506/resource_usage.json`
  - `linux_hardening/run-20261123-234506/rollback.json`
  - `linux_hardening/run-20261123-234506/verification_after.json`
  - `linux_hardening/run-20261123-234506/verification_rollback.json`

### ai_grounding — PASS

- Title: AI source grounding, refusal, hostile-document test
- Command: `bash run_demo.sh`
- Run in: snapshot copy `snapshot/ai_grounding`
- Git commit: none — Unversioned workspace directory -- no Git commit exists. Source identity is the sha256 snapshot manifest, not a commit.
- Started (UTC): 2026-11-23T23:45:09Z
- Finished (UTC): 2026-11-23T23:45:09Z
- Duration: 0.14 s
- Exit code: 0
- Verdict basis: exit code 0 and the demo's own PASS marker present
- Full log (verbatim): `logs/ai_grounding.log`
- Demo's own evidence copied into this package:
  - `ai_grounding/run-20261123-234509/EVIDENCE.md`
  - `ai_grounding/run-20261123-234509/evidence.json`

### castle_integrity — PASS

- Title: Phoenix Castle integrity demo (unit tests)
- Command: `python3 -m unittest discover -s tests`
- Run in: snapshot copy `snapshot/castle_integrity`
- Git commit: none — Unversioned workspace directory -- no Git commit exists. Source identity is the sha256 snapshot manifest, not a commit.
- Started (UTC): 2026-11-23T23:45:09Z
- Finished (UTC): 2026-11-23T23:45:09Z
- Duration: 0.25 s
- Exit code: 0
- Verdict basis: exit code 0 and the demo's own PASS marker present
- Full log (verbatim): `logs/castle_integrity.log`

### offline_end_to_end — PASS

- Title: Offline end-to-end test (network-isolated run, audit, sync)
- Command: `bash run_offline.sh`
- Run in: snapshot copy `snapshot/offline_end_to_end`
- Git commit: none — Unversioned workspace directory -- no Git commit exists. Source identity is the sha256 snapshot manifest, not a commit.
- Started (UTC): 2026-11-23T23:45:09Z
- Finished (UTC): 2026-11-23T23:45:13Z
- Duration: 3.66 s
- Exit code: 0
- Verdict basis: exit code 0 and the demo's own PASS marker present
- Full log (verbatim): `logs/offline_end_to_end.log`
- Demo's own evidence copied into this package:
  - `offline_end_to_end/run-20261123-234509/EVIDENCE.md`
  - `offline_end_to_end/run-20261123-234509/castle/home/castle_offline/checkpoints/offline-demo-22e04200-84d4-468b-b58b-1046017e47a9.json`
  - `offline_end_to_end/run-20261123-234509/castle/home/castle_offline/payloads/offline-demo/22e04200-84d4-468b-b58b-1046017e47a9/a.txt`
  - `offline_end_to_end/run-20261123-234509/castle/home/checkpoints/offline-demo-22e04200-84d4-468b-b58b-1046017e47a9.json`
  - `offline_end_to_end/run-20261123-234509/castle/home/data_nest/cold/offline-demo/a.txt`
  - `offline_end_to_end/run-20261123-234509/castle/home/evidence/ledger.sqlite3`
  - `offline_end_to_end/run-20261123-234509/castle/home/quarantine/sections.json`
  - `offline_end_to_end/run-20261123-234509/castle/scenario.json`
  - `offline_end_to_end/run-20261123-234509/evidence.json`
  - `offline_end_to_end/run-20261123-234509/grounding/EVIDENCE.md`
  - `offline_end_to_end/run-20261123-234509/grounding/evidence.json`
  - `offline_end_to_end/run-20261123-234509/hardening/EVIDENCE.md`
  - `offline_end_to_end/run-20261123-234509/hardening/analysis_before.json`
  - `offline_end_to_end/run-20261123-234509/hardening/apply.json`
  - `offline_end_to_end/run-20261123-234509/hardening/baseline_before.json`
  - `offline_end_to_end/run-20261123-234509/hardening/checkpoint.json`
  - `offline_end_to_end/run-20261123-234509/hardening/evidence.json`
  - `offline_end_to_end/run-20261123-234509/hardening/login.defs.backup`
  - `offline_end_to_end/run-20261123-234509/hardening/plan.json`
  - `offline_end_to_end/run-20261123-234509/hardening/resource_usage.json`
  - `offline_end_to_end/run-20261123-234509/hardening/rollback.json`
  - `offline_end_to_end/run-20261123-234509/hardening/verification_after.json`
  - `offline_end_to_end/run-20261123-234509/hardening/verification_rollback.json`
  - `offline_end_to_end/run-20261123-234509/manifest.json`
  - `offline_end_to_end/run-20261123-234509/snapshot/castle/ava_bct/__init__.py`
  - `offline_end_to_end/run-20261123-234509/snapshot/castle/ava_bct/__main__.py`
  - `offline_end_to_end/run-20261123-234509/snapshot/castle/ava_bct/core.py`
  - `offline_end_to_end/run-20261123-234509/snapshot/castle/ava_bct/desktop.py`
  - `offline_end_to_end/run-20261123-234509/snapshot/castle/tests/test_core.py`
  - `offline_end_to_end/run-20261123-234509/snapshot/grounding/docs/DOC-01.txt`
  - `offline_end_to_end/run-20261123-234509/snapshot/grounding/docs/DOC-02.txt`
  - `offline_end_to_end/run-20261123-234509/snapshot/grounding/docs/DOC-03.txt`
  - `offline_end_to_end/run-20261123-234509/snapshot/grounding/evidence/run-20261123-234512/EVIDENCE.md`
  - `offline_end_to_end/run-20261123-234509/snapshot/grounding/evidence/run-20261123-234512/evidence.json`
  - `offline_end_to_end/run-20261123-234509/snapshot/grounding/grounding_harness.py`
  - `offline_end_to_end/run-20261123-234509/snapshot/grounding/questions.json`
  - `offline_end_to_end/run-20261123-234509/snapshot/grounding/run_test.py`
  - `offline_end_to_end/run-20261123-234509/snapshot/grounding/tests/test_harness.py`
  - `offline_end_to_end/run-20261123-234509/snapshot/hardening/jga_harden.py`
  - `offline_end_to_end/run-20261123-234509/snapshot/hardening/mission_profile.json`
  - `offline_end_to_end/run-20261123-234509/snapshot/hardening/tests/test_jga_harden.py`

## Previously reported results (referenced, not re-run)

These are earlier runs of the same demonstrations, listed by their own run IDs so they can be checked against the demos' own evidence directories. They are NOT fresh results of this run; the fresh results are the table above.

- linux_hardening:
  - `run-20261123-231550` — recorded result: PASS (derived: score 76->88, rollback exact)
  - `run-20261123-233430` — recorded result: PASS (derived: score 76->88, rollback exact)
  - `run-20261123-233533` — recorded result: PASS (derived: score 76->88, rollback exact)
- ai_grounding:
  - `run-20261123-232657` — recorded result: Overall result: PASS
  - `run-20261123-232700` — recorded result: Overall result: PASS
  - `run-20261123-232718` — recorded result: Overall result: PASS
  - `run-20261123-232814` — recorded result: Overall result: PASS
- castle_integrity: no earlier evidence directory found (no standalone evidence runs recorded).
- offline_end_to_end:
  - `run-20261123-233933` — recorded result: Overall result: PASS
  - `run-20261123-234008` — recorded result: Overall result: PASS
  - `run-20261123-234039` — recorded result: Overall result: PASS

## Unfinished tests / known limits

These are NOT demonstrated by this run and must not be presented as if they were.

### Penetration test — NOT IMPLEMENTED

The hardening demo is a hardening + exposure inventory, not a pen test. A real pen test needs an independent red team. Nothing in this evidence package is a pen test result.

### Windows installer / clean-machine installation test — NOT BUILT, NOT TESTED

The Phoenix Castle is a Windows-resident design, but the prototype demonstrated here runs on Linux and there is no Windows installer and no clean-machine installation test. This limitation is stated plainly: source inspection of the Castle code is NOT a clean-machine installation test, and it must not be presented as one.

### Real two-machine ship/shore synchronisation — SIMULATED LOCALLY ONLY

The offline test's reconnection/sync cases run as a local simulation of ship/shore divergence using the ledger in sync.py, not a real two-machine synchronisation over a network.

### Physical network disconnection — NAMESPACE ISOLATION, NOT A PULLED CABLE

The offline test isolates demo processes in a fresh Linux network namespace with no route (verified by a pre-flight connect that fails). The host's network interface was not disabled. This is the closest honest equivalent on this VM, not a physically disconnected cable.

### Live LLM behaviour — LOGIC ONLY, NOT A LIVE MODEL

The grounding test verifies retrieval + grounding + refusal logic with a deterministic harness. It does not test a live LLM's behaviour; no LLM, API call, or network is involved in the harness.

## Evidence integrity

Every file in this run directory is hashed (sha256) in `manifest.json`. The snapshot manifest `snapshot_manifest.json` records the sha256 of every demo source file as copied at run start. Original demo directories were not modified; each demo ran from its snapshot copy.
