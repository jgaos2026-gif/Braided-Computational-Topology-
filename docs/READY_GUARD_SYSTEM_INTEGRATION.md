# Ready Guard System — BCT Computer Integration

**Status:** Integration contract and implementation backlog. This document does not claim that all listed behavior is implemented.
**Date:** 2026-11-21
**Target:** Entire `jgaos2026-gif/Braided-Computational-Topology-` repository
**Branch:** `ready-guard-system-2026-11-21`

## 1. Purpose

Ready Guard is the repository-wide readiness, integrity, fault-response, and recovery coordination system for BCT Computer. It is not a second application and not a replacement for AVA, SB688, SB689, SB690, SB712, Phoenix, Watchdog, or the three rooms. It connects those existing components through explicit contracts.

The goal is to answer, continuously and with evidence:

1. Is the host and BCT runtime healthy enough to accept work?
2. Is each enrolled data object intact, authentic where signatures are configured, and fresh?
3. Are required services, adapters, storage tiers, and Clip Bricks available within their declared authority?
4. If a fault occurs, what is the smallest safe containment boundary?
5. Is there a verified recovery source, valid authorization, and a separate post-recovery check?
6. Can an operator inspect the event chain and reproduce the decision?

## 2. Non-negotiable authority boundaries

| Component | Ready Guard role | Must not do |
|---|---|---|
| AVA / OASIS | Orchestrate tasks, show readiness, request governed actions | Self-authorize, bypass gates, self-certify |
| IronLink 3 | Carry authenticated, allowlisted requests | Grant authority merely because a message authenticated |
| SB689 | Admit/reject identity, scope, policy, and authorization | Treat monitoring output as approval |
| SB690 | Stage, journal, commit, or roll back bounded transactions | Commit a request rejected by admission |
| SB688 | Fail-closed containment inside enrolled/protected scope | Claim OS-wide containment from a user-mode monitor |
| Watchdog / Patrol | Observe, correlate, detect, record, request safe mode | Rewrite baselines, silently delete data, terminate unrelated processes |
| Phoenix | Coordinate authorized recovery from verified checkpoints | Restore from an unverified or same-failure-domain-only source |
| SB712 | Compare independent witness attestations/quorum | Call three copies in one process an independent quorum |
| BCT Computer | Run least-privilege user-mode services and adapters | Replace Windows/Linux kernel, scheduler, paging, drivers, or security authority |

A detection result is not an authorization. A hash match is not authenticity. A local hash chain is not an independent witness. A successful restore write is not proof that the application is healthy.

## 3. System lifecycle

`OBSERVE → CLASSIFY → VERIFY → DECIDE → ADMIT → CONTAIN → RECOVER → VALIDATE → RELEASE`

Every transition produces a structured event with:
- schema version and unique event/incident ID;
- UTC timestamp and monotonic sequence where available;
- component identity and version;
- subject/resource ID and explicit scope;
- observed value, expected value, and evidence references;
- status: `DESIGNED`, `IMPLEMENTED`, `TESTED`, `INDEPENDENTLY_VERIFIED`, `BLOCKED`, or `UNRESOLVED`;
- policy decision, authorization identity, expiry, and reason for state-changing operations;
- result, rollback/escalation outcome, and postcondition evidence.

Missing required evidence means `UNRESOLVED`. Never promote status based on prose, a dashboard label, or a test that did not run.

## 4. Readiness domains

### A. Host and resource readiness
Sources: `bct_computer/governor.py`, `bct_computer/ava_bridge.py`, `docs/AVA_RESOURCE_GOVERNOR_V0_1.md`.
- Observe CPU, memory, commit/paging indicators, disk pressure, and BCT-owned workload budgets where supported.
- Record sample age, units, source, missing fields, and observer overhead.
- Distinguish host readiness from BCT workload readiness.
- Pressure policy: defer optional AVA work and reduce only BCT-owned caches/workloads under explicit policy.
- No global process killing, page-file manipulation, Defender changes, or kernel authority claims.

### B. Data and storage integrity
Sources: `bct_computer/core.py`, `bct_computer/tier_store.py`, `bct_computer/memory_pipeline.py`.
- Enrolled-file manifests, content hashes, snapshot manifests, WARM candidate admission, COLD object verification, and quarantine evidence must share a common object/incident reference.
- Keep source data unchanged during detection and evidence capture.
- A recovery candidate must be verified against a trusted manifest before any write.
- The existing `IntegrityStore.restore_file` checks the snapshot manifest and post-write digest, but the manifest itself is not cryptographically signed or independently witnessed in this path. Do not describe this as authenticated recovery.
- **Priority adversarial check:** tamper with a snapshot payload and verify that restore rejects it before modifying the target. Also test manifest tampering, path traversal, symlinks, interrupted writes, and concurrent mutation.

### C. Memory braid readiness
Sources: `bct_computer/memory_pipeline.py`, `bct_computer/tier_store.py`, `bct_computer/supabase_memory.py`.
- HOT contains only candidates admitted by the three local gates.
- WARM is staging, not trusted memory.
- COLD retrieval re-enters admission.
- VAULT is a separate evidence-anchor tier, not a cache.
- Current certify metadata completeness, SHA-256 verification, and validation gates are not three independent trust authorities; signature verification and independent witnessing remain separate obligations.
- Never load all COLD/Supabase rows into RAM just because they are available.

### D. Watchdog and incident readiness
Sources: `bct_computer/watchdog.py`, `bct_computer/cli.py`, `docs/WATCHDOG_IRONLINK3.md`.
- Run bounded scans with configurable cadence and bounded event retention.
- Correlate resource pressure, ledger failures, BraidStore integrity faults, and component health.
- A fault enters safe mode: stop/defer optional AVA work, preserve evidence and COLD objects, block trust promotion, and request an authorized recovery workflow.
- Unknown monitor exceptions must fail closed and be recorded as monitor failures, not silently treated as healthy.
- Watchdog does not independently perform privileged containment or recovery.

### E. Admission, transaction, and recovery readiness
Sources: `bct_computer/ironlink3.py`, `bct_computer/core.py`, SB688/SB689/SB690/SB712 design documents.
- Every state-changing operation has an operation ID, principal, target scope, action, policy decision, approval where required, expiry, precondition digest, expected postcondition, and rollback/escalation plan.
- SB689 rejects unauthenticated, stale, replayed, unauthorized, or out-of-scope requests.
- SB690 stages and journals before commit; failure leaves the prior known-good state intact.
- SB688 applies fail-closed containment only within explicitly enrolled scope.
- Phoenix selects only verified checkpoints and requires explicit authorization.
- SB712 independence must be demonstrated by separate identities, keys, storage, administration, and failure domains. Local replicas are not quorum evidence.

### F. Three-room operator readiness
Source: `bct_computer/rooms_server.py`, `rooms/index.html`.
- Control Room: current host/runtime sample, BCT service state, freshness, readiness by domain, and safe-mode state.
- Proof Room: incident timeline, raw event references, ledger verification, missing evidence, gate decisions, authorization, and recovery validation.
- Braid Room: measured HOT/WARM/COLD/quarantine counts and object/transfer status. Static topology art must remain labelled as static.
- Rooms remain loopback-only and read-only until authentication, roles, CSRF protections, and server-side authorization are implemented and tested. Browser controls must never be trusted as an authority boundary.

### G. External evidence and sync
Sources: `bct_computer/supabase_sync.py`, `bct_computer/supabase_memory.py`, Supabase migrations.
- Separate local evidence from remote mirror state.
- A successful upload is not an independent witness.
- Secrets stay in trusted process environment, never browser code, logs, or committed files.
- Record sync cursor, remote response, and local verified head without promoting remote data until local verification succeeds.

## 5. Current implementation inventory (repository evidence, not assumptions)

| Area | Existing source | Current boundary |
|---|---|---|
| Host sampling / recommendations | `governor.py` | Read-only observe/recommend prototype; not OS-wide resource enforcement |
| Workload bridge | `ava_bridge.py` | AVA-owned workload admission/cache adapter; full OASIS wiring remains separate |
| File integrity / snapshots | `core.py` | Explicitly enrolled directories, hash manifests, local ledger, operator-approved restore |
| Memory gates / tiers | `memory_pipeline.py`, `tier_store.py` | Local gates and storage implementation; no independent cryptographic witness |
| Watchdog | `watchdog.py` | Bounded monitor and local event log; not a privileged containment agent |
| IronLink 3 | `ironlink3.py` | In-process authenticated allowlist; not authenticated IPC or network transport |
| Three rooms | `rooms_server.py`, `rooms/index.html` | Loopback read-only dashboard; static 66-strand drawing |
| Supabase | adapters and migrations | Integration code exists; live migration/remote state must be verified separately |
| Phoenix / Offline Trio | design and partial prototypes | Independent nodes, scheduled quorum, capsule restore, and full recovery validation remain incomplete |
| Navy Linux hardening | `linux_inventory.py` and docs | Inventory/profile review prototype; approved removal/hardening workflow not implemented |

## 6. Required test matrix before calling Ready Guard implemented

1. **Integrity:** altered bytes, altered manifest, truncated ledger, invalid predecessor, duplicate sequence, symlink swap, traversal, hardlink, concurrent file mutation.
2. **Restore:** corrupted snapshot rejected before target write; wrong root rejected; approval absent rejected; post-write mismatch detected; rollback/target preservation verified.
3. **Upload and transfer:** truncated upload, interrupted transfer, duplicate chunks, wrong digest, wrong object identity, retry/replay, quarantine retention, verified reconstruction.
4. **Watchdog:** pressure warning/critical, missing telemetry, stale sample, BraidStore corruption, ledger unavailable, event-log write failure, callback failure, unexpected exception, safe-mode persistence and restart.
5. **Memory:** each gate independently fails; failed candidate never reaches HOT; COLD retrieval re-runs gates; concurrent admission; bounded cache; no bulk RAM promotion.
6. **Admission/transactions:** invalid identity, wrong scope, expired approval, replay, policy denial, crash before commit, crash after stage, rollback, idempotent retry.
7. **Quorum/recovery:** one witness missing, conflicting witnesses, shared failure domain, stale checkpoint, revoked key, capsule corruption, independent post-restore validation.
8. **Rooms:** state schema, stale/partial service, XSS-safe event display, loopback binding, no secret exposure, no browser-authorized state changes.
9. **Platform:** Windows 10/11 and supported Linux distributions; ordinary user privileges; low-memory host; disk-full; abrupt process termination; restart and endurance.
10. **Performance:** measured observer overhead, scan duration, storage amplification, recovery time, false positives, and baseline comparisons on named hardware.

Every test record must include exact command, commit SHA, OS/version, Python version, fixture, expected result, actual result, raw output, and status. No simulated pass counts.

## 7. Implementation order

### P0 — Correctness and fail-closed behavior
- Audit and fix snapshot/manifest trust boundary; add tamper-before-restore regression tests.
- Make Watchdog record unexpected monitor failures and enter safe mode for any integrity/ledger/storage fault.
- Ensure failure to append evidence cannot be reported as a healthy scan.
- Validate path handling and symlink/concurrent mutation behavior.

### P1 — Shared incident contract
- Add versioned incident/readiness event schema and stable IDs.
- Connect governor, IntegrityStore, tier store, memory pipeline, and Watchdog to one event vocabulary without collapsing their authority.
- Add a read-only readiness aggregator that reports per-domain status, freshness, blockers, and evidence references.

### P2 — Governed actions
- Wire requests through IronLink → SB689 → SB690 → SB688 with explicit scopes and idempotent operation IDs.
- Add Phoenix recovery orchestration only after verified source selection and authorization exist.
- Keep unsupported actions unavailable, not cosmetically enabled.

### P3 — Independent evidence and witness
- Signed manifests and key lifecycle.
- Durable anti-replay state.
- Independent SB712 witnesses across real failure domains.
- External timestamp/anchor and separate post-recovery validation.

### P4 — Operator surface and release
- Populate all three rooms from the shared readiness/incident schema.
- Add authenticated operator roles before any remote or state-changing UI.
- Windows/Linux hardware tests, performance baselines, adversarial review, release notes, and claim register.

## 8. Release gate

Ready Guard may be called **implemented** only when P0 and P1 are implemented and tested in the same commit, with raw evidence. It may be called **operational** only after P2/P3 authorization, witness, and recovery gates pass in supported deployment environments. It may be called **independently verified** only after a separate reviewer reproduces the evidence.

Until then, use: **“Ready Guard integration in progress; current components and limitations are documented here.”**

## 9. Change-control rule

This branch is a reviewable integration change. Do not merge to `main` until:
- all changed files are reviewed;
- the full unit suite and new adversarial tests are run on the branch;
- test output is attached to the PR;
- documentation and implementation statuses agree;
- no unsupported certification, Navy approval, zero-loss, zero-freeze, or OS-wide protection claims remain.


## 10. Current branch implementation notes (2026-11-22)

The following code increments are present on this review branch. They are implementation changes, not a claim of successful test execution or independent security verification.

| Area | Branch change | Remaining boundary |
|---|---|---|
| Baseline integrity | Enrollment manifest digest is anchored in the local evidence ledger; scans reject a modified or unanchored manifest; replacement requires explicit operator approval and a reason, preserves the prior manifest, and rolls back if the new baseline evidence commit fails | The ledger is local and can be rewritten by an attacker with control of the state directory |
| Snapshot restore | Snapshot manifest digest must match a recorded snapshot event; foreign/unanchored snapshots and symlinked generation paths are rejected | Legacy snapshots without an anchor are rejected; migration tooling is not implemented |
| Filesystem operations | Private POSIX evidence directories/files, regular-file/no-follow ledger and hash reads, symlink checks, streaming atomic quarantine/restore copies, rollback after failed restore evidence commit, symlink findings in managed roots | Windows reparse-point and race-resistant handle-relative traversal still require native Windows validation |
| Watchdog | Unexpected monitor exceptions, missing durable event log, log write failures, and notification failures enter safe mode; safe-mode latch is reconstructed from the event log on restart | Event log is local JSONL, not independently signed; deleting or rewriting it can defeat restart persistence |
| IronLink 3 | Strict envelope fields and canonical JSON payload; replay history is not evicted when the bounded in-process window fills | Replay state is not durable across process restart and is not a cross-process/network security boundary |
| BraidStore | HOT cache stores canonical immutable bytes and verifies digest/metadata on reads; COLD object and shard symlinks are rejected | SQLite/database and directory race hardening still needs platform-specific review |
| Memory Braid | Admission transitions serialize; caller-owned objects are detached; one memory ID cannot silently bind to conflicting content; COLD digest format is validated | Certify remains provenance completeness, not signature verification or independent witness |
| Resource Governor | Rejects malformed/non-finite telemetry ratios and non-integer resource budgets | Observe/recommend prototype; no OS-wide process control or measured freeze-prevention claim |
| Supabase evidence mirror | Complete local hash chain is verified before any remote upload | Remote mirror is not an independent witness; credentials/retention/admin separation remain external obligations |
| CLI | Watchdog command now creates the bridge, runs the monitor, closes storage, and returns nonzero in safe mode | No privileged SB688 containment or Phoenix restore is invoked |
| Three rooms | API reports conservative per-domain readiness and never marks Ready Guard ready while critical domains are missing; empty ledgers are not shown as verified evidence | Loopback read-only console only; no authenticated remote controls |

### Validation state

- New regression tests cover the listed changes.
- The connected GitHub Actions interface showed failed runs for an earlier PR head. Workflow job logs were unavailable, and no successful run for the current branch head has been established.
- No tests should be described as passing until a fresh full Windows/Linux CI run completes and the raw job results are reviewed.
- The pull request remains draft and must not be merged on the strength of documentation or source inspection alone.
