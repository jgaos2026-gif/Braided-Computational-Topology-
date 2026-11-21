# BCT Computer Engineering Roadmap

**Status:** Engineering plan. Roadmap items are not implemented merely because they are listed here.

## Product boundary

BCT Computer is a user-mode layer on top of Windows. Windows retains kernel, scheduling, physical-memory, paging, driver, and OS-security authority. Initial work must be least-privilege, observable, and reversible. No Defender disablement, kernel replacement, unrelated-process termination, or global paging manipulation.

The authoritative next-generation design is [BCT Computer Next-Generation Architecture Specification](BCT_COMPUTER_NEXT_GENERATION_SPEC.md).

## System architecture

- **AVA:** Orchestration and operator interface. AVA requests actions; it cannot bypass authorization.
- **SB689:** Admission gate for identity, scope, policy, and approval.
- **SB690:** Transaction broker for staged, journaled operations.
- **SB688:** Fail-closed containment within explicitly granted scope.
- **SB712:** Independent witness quorum across separate failure domains.
- **Phoenix:** Approval-gated, sectional recovery coordinator.
- **Scouts / Watchdog:** Observe system and workload health.
- **Sentinels:** Verify content, manifests, and evidence.
- **Validation:** Independently test recovered components.
- **Witness:** Attest checkpoint and event evidence using separate identity/failure domain.

No component receives unrestricted authority merely because it coordinates another component.

## Resource Governor

1. **Observe-only:** Measure available RAM, committed memory/limit, page faults/paging, CPU, disk throughput/latency, and selected BCT-managed workload usage.
2. **Recommend:** Explain proposed changes, expected benefit, risk, expiry, and rollback without changing workloads.
3. **Controlled execution:** Apply bounded controls only to BCT-owned or explicitly enrolled workloads, using documented Windows interfaces such as Job Objects where appropriate.

The observer must have a bounded resource budget. Never indiscriminately terminate or trim unrelated processes or manipulate Windows paging as a shortcut.

## HOT / WARM / COLD Braid Scheduler

- **HOT / RAM:** Active working set and bounded reconstructible cache.
- **WARM / SSD:** Staged dependencies, indexes, intermediate data, and checkpoints.
- **COLD / SSD or independent media:** Content-addressed objects, manifests, snapshots, and recovery history.

Tier movement is transactional: identify object and dependencies, verify source, stage destination, verify destination, journal, commit, and release the old copy only when policy permits. SSD is not equivalent to RAM. Exact storage accounting includes data, replicas, metadata, and journals.

## Integrity and recovery priorities

- Reject path traversal, symbolic links, and Windows reparse points at protected boundaries.
- Use race-resistant file operations where supported.
- Add process-safe ledger append coordination, signed checkpoints, and independent witnesses.
- Version and protect baselines; no silent re-enrollment.
- Create snapshots as temporary generations with verified content and completion markers.
- Restore through staged files, explicit approval, verification, and rollback/evidence preservation.
- Treat quarantine as evidence copying, not isolation of the original.
- Fail closed when recovery authenticity, freshness, quorum, or validation cannot be established.

## Development releases

| Release | Scope | Required exit evidence |
|---|---|---|
| V0.2 | Filesystem boundaries, ledger coordination/checkpoints, baseline versioning, transactional snapshots/restores | Adversarial unit tests plus Windows reparse-point, locking, and fault-injection tests |
| V0.3 | Cross-platform observe/recommend Resource Governor, AVA workload admission, bounded AVA cache, explicit BraidStore HOT/WARM/COLD API | Windows/Linux CI, telemetry correctness, concurrent admission tests, cache bounds, cold corruption detection, bounded observer overhead, no unrelated-process side effects |
| V0.4 | Dependency-aware transactional HOT/WARM/COLD scheduler and enforced child-workload limits (Windows Job Objects / Linux cgroups v2) | Interrupted-transfer recovery, dependency correctness, hash parity, storage accounting, process-limit enforcement and safe fallback tests |
| V0.5 | Sectional containment/recovery and independent witness | Fault injection, quorum failure cases, approval and rollback tests |
| V0.6 | Functional Control, Proof, and Braid Rooms | Authenticated IPC, permission checks, audit trail, stale-data handling, emergency stop |
| V1.0 | Signed installer/updates and deployment hardening | Signature verification, rollback, Defender coexistence, independent security review |

Observe-only telemetry may be developed alongside V0.2 to establish baselines. No workload control before its safety gates pass.

## Desktop rooms

- **Control Room:** machine/workload status, governor mode, workload budgets, approvals, emergency stop.
- **Proof Room:** telemetry, tests, raw evidence, ledger/checkpoint status, incidents, recovery history.
- **Braid Room:** tier placement, dependencies, transfers, transaction IDs, verification, storage accounting.

The current launchers are command-line proof-of-concept entry points, not finished interactive rooms. Rooms are not separate security domains unless identities and permissions are actually separated.

## Stitch Brick contract

Every brick must define versioned interfaces, identity/authorization, resource budget, persistence ownership, timeout/cancellation, failure isolation, health reporting, audit schema, compatibility/migration, and conformance tests. A brick replacement must pass contract tests before deployment.

## Test and evidence program

Required layers: unit/schema, adversarial, concurrency/fault injection, Windows integration, same-machine performance comparisons, long-duration stability, and independent security review before system-wide claims.

Every test run records commit SHA, runtime version, OS build, Python version, hardware, workload/configuration, command, UTC timestamps, pass/fail/skip counts, raw output, and artifact digests. A test proves only what it exercises.

## Claims discipline

No “no freezes,” “hacker-proof,” “tamper-proof,” “zero data loss,” or system-wide protection claims without a defined threat model and specific reproducible evidence. Publish negative and inconclusive results. Documentation is not implementation evidence.
