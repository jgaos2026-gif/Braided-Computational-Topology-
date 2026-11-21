# BCT Computer: Three-Room Implementation and Evidence Status

**Updated:** 2026-11-21  
**Repository:** Braided-Computational-Topology-  
**Status:** Incremental reference implementation. Not a Navy-ready or security-certified product.

## Three-room application

The local dashboard is served by `python -m bct_computer.rooms_server --port 8765` and is deliberately loopback-only.

- **Control Room:** samples the host through the existing read-only resource adapter and displays platform, Python runtime, available memory, and Supabase configuration presence.
- **Proof Room:** verifies the local hash-chain ledger, the separate memory-gate decision ledger, and displays the actual Watchdog event log. A valid local hash chain is not an external signature, trusted timestamp, independent witness, or penetration-test result.
- **Braid Room:** displays HOT/WARM/COLD/quarantine counts from the local AVA memory-pipeline directories and a static 66-strand topology reference. The static drawing is not a measurement of live strand-level data movement.

The rooms consume one JSON state schema from one local service. This is a read-only first increment. There are no privileged control actions in the dashboard, no browser-to-Supabase secret, and no fabricated test metrics.

## AVA memory admission increment

`bct_computer.memory_pipeline.MemoryBraidPipeline` implements:
1. AVA/application supplies candidate identity, payload, provenance, and dependencies.
2. Candidate is atomically staged in WARM verification pockets. Each gate decision is appended to a local hash-chained gate ledger before promotion. Each gate decision is appended to a local hash-chained gate ledger before promotion.
3. Certify gate checks required provenance metadata completeness.
4. Verify gate recomputes SHA-256 and checks optional expected digest.
5. Validate gate checks JSON object shape, timezone-aware freshness, and duplicate dependencies.
6. Any failed gate moves the candidate to quarantine and prevents HOT admission.
7. All gates passing permits a durable content-addressed COLD archive. HOT admission is a separate AVA-selected operation; bulk Supabase sync never loads every row into RAM.
8. AVA can select a COLD object by memory ID; cold retrieval re-enters all three gates before HOT admission. Demotion removes only HOT residency.

**Important limitation:** the current certify gate does not verify a digital signature, and the three gates do not yet constitute independent trust authorities. The implementation is a local reference pipeline, not the full cryptographic Möbius/witness system. Gate decisions are written to a separate process-safe local hash-chained ledger before promotion. The HOT view is exposed as a read-only snapshot; the memory root and its directories must be private on POSIX. The HOT dictionary is process-local RAM, not a managed OS memory region. The caller currently provides AVA selection decisions; autonomous AVA intelligence is not implemented by this module.

## Navy Linux hardening increment

`bct_computer.linux_inventory` collects package/service inventory using dpkg or rpm and systemd when available. Profile assessment returns unexpected and missing items for human review. It does not remove packages, disable services, alter kernel settings, or claim a vulnerability score.

The returned score is explicitly `profile_alignment_not_security_score`. A real Navy workflow still needs a signed mission profile, dependency graph, authorized change execution, functional/regression tests, security baseline scoring, and penetration testing.

## Supabase

Two distinct Supabase paths are present:

1. **AVA shared memory:** `bct_computer.supabase_memory.SupabaseAVAMemory` uses the existing `ava.memories` chain and the service-role-only `ava_verify_memory_chain` / `ava_append_memory` RPCs. The cursor RPC `ava_recall_memory_after` is added by `supabase/migrations/20261121_ava_memory_cursor.sql`. Each page is fetched in one database-locked snapshot that returns both the verified chain head and cursor rows. The client checks sequence ordering, predecessor linkage, entry IDs, and entry hashes locally against a prior-head hash-chained witness ledger, then archives verified rows into COLD. AVA must explicitly select and retrieve a COLD entry to re-run the gates before HOT admission.
2. **BCT runtime evidence mirror:** `supabase/migrations/20261121_bct_events.sql` and `python -m bct_computer.supabase_sync --ledger PATH` mirror BCT event-ledger records.
- Required environment variables: `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`.
- The service-role key must remain on the trusted machine/server and must never be placed in the browser, GitHub source, or a committed .env file.
- For AVA memory, apply the existing AVA repository migrations 001, 002, and 003 first, then `20261121_ava_memory_cursor.sql`. Apply `20261121_bct_events.sql` separately for the BCT event mirror. The live database migration state has not been checked from this repository.
- The AVA shared-memory chain is not application-layer encrypted by this adapter. Supabase database administrators and anyone holding the service-role key can read its payloads. Never put secrets or owner-room private content in it.
- The local hash-chained witness ledger detects divergence from a previously recorded head after the first sync. It is not an independent external witness, and a consistent rewrite before the first sync remains undetectable without an external anchor.
- Supabase event mirroring is not independent witnessing unless access, signing, retention, and administrative failure domains are separately designed and tested.

## Local commands

```powershell
python -m unittest discover -s tests -v
python -m bct_computer.rooms_server --port 8765
```

Open `http://127.0.0.1:8765`.

Linux inventory is callable from Python:
```python
from bct_computer.linux_inventory import collect_inventory, inventory_json, assess_profile
inventory = collect_inventory()
print(inventory_json(inventory))
print(assess_profile(inventory, {"allowed_packages": [], "allowed_services": []}))
```

## Still not implemented

- Complete Offline Trio shared-awareness and independent node identity/failure domains.
- Phoenix quarantine enforcement, capsule restore, verified checkpoint selection, and independent post-restore validation.
- Five-minute sectional checkpoint scheduler and 15-minute rotating Trio scan scheduler.
- SB689 authorization service and SB690 transactional operation broker as complete end-to-end services.
- Cryptographic certification/signature verification and external SB712 witness quorum.
- Complete live event correlation across all 66 strands; the dashboard currently shows a static topology.
- Full Navy Linux hardening execution, dependency analysis, functional preservation tests, defensible security scoring, and penetration test.
- Browser authentication, user roles, remote dashboard exposure, deployment hardening, and live Supabase sync verification.
- End-to-end Windows and Linux hardware tests, resource-pressure benchmarks, endurance runs, and independent security review.

A passing unit suite cannot close these gaps. All claims must remain tied to a commit, environment, exact test, and raw evidence.


## Supabase shared-memory adapter

- Project: `jga-apps`, URL recorded in the AVA repository as `https://hnczbvhlhzfwscfpltoe.supabase.co`.
- The client uses only `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` from the environment; the key is never written to browser code, logs, or committed files.
- `python -m bct_computer.supabase_memory verify` verifies the database chain.
- `python -m bct_computer.supabase_memory sync --witness PATH` verifies a cursor page locally, then stages it through the local three-gate memory pipeline and advances the local witness only after admission.
- The first sync establishes a local prior-head checkpoint. A consistent rewrite before first sync is not detectable without an external anchor. The local witness is not independent.
- The shared memory rows are plaintext at the application layer. Supabase/database administrators and the service-role key holder can read them. Never put secrets or owner-room private content in the shared chain.


## Supabase shared-memory adapter

- Project: jga-apps, URL recorded in the AVA repository as https://hnczbvhlhzfwscfpltoe.supabase.co.
- The client uses only SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY from the environment; the key is never written to browser code, logs, or committed files. Requests are restricted to HTTPS Supabase project hosts.
- python -m bct_computer.supabase_memory verify verifies the database chain.
- python -m bct_computer.supabase_memory sync --witness PATH verifies a cursor page locally, then stages it through the local three-gate memory pipeline and advances the local witness only after admission.
- The first sync establishes a local prior-head checkpoint. A consistent rewrite before first sync is not detectable without an external anchor. The local witness is not independent.
- Shared memory rows are plaintext at the application layer. Supabase/database administrators and the service-role key holder can read them. Never put secrets or owner-room private content in the shared chain.

## Phoenix Patrol and Offline Trio

The design specifies a triangular three-node Offline Trio, authenticated bidirectional shared awareness, a 15-minute rotating scan, 5-minute sectional checkpoints, per-node recovery capsules, and Phoenix-controlled quarantine/restore/validation. The "99.9" activation threshold remains undefined and must not be implemented by assumption. These schedulers and the full three-node runtime are not implemented in this repository increment.


## Supabase shared-memory adapter

- Project: jga-apps, URL recorded in the AVA repository as https://hnczbvhlhzfwscfpltoe.supabase.co.
- The client uses only SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY from the environment; the key is never written to browser code, logs, or committed files. Requests are restricted to HTTPS Supabase project hosts.
- python -m bct_computer.supabase_memory verify verifies the database chain.
- python -m bct_computer.supabase_memory sync --witness PATH verifies a cursor page locally, then stages it through the local three-gate memory pipeline and advances the local witness only after admission.
- The first sync establishes a local prior-head checkpoint. A consistent rewrite before first sync is not detectable without an external anchor. The local witness is not independent.
- Shared memory rows are plaintext at the application layer. Supabase/database administrators and the service-role key holder can read them. Never put secrets or owner-room private content in the shared chain.

## Phoenix Patrol and Offline Trio

The design specifies a triangular three-node Offline Trio, authenticated bidirectional shared awareness, a 15-minute rotating scan, 5-minute sectional checkpoints, per-node recovery capsules, and Phoenix-controlled quarantine/restore/validation. The "99.9" activation threshold remains undefined and must not be implemented by assumption. These schedulers and the full three-node runtime are not implemented in this repository.

## Test execution status

The GitHub Actions matrix is configured for Windows/Linux and Python 3.12/3.14. The attempted run failed before any step executed because GitHub assigned no runner (runner_id 0; empty step list). This is an infrastructure blockage, not a passing test result or a demonstrated code failure. The full repository test suite has not been verified by CI yet.
