# BCT Computer Improvement Register and Test Upgrade Plan

This document separates **what the current reference runtime does**, **what the expanded tests check**, and **what still requires implementation**. A planned control is not an active protection feature.

## 1. Immediate test upgrades

The expanded regression suite adds coverage for:

| Test area | What it checks | Why it is needed |
|---|---|---|
| Missing files | A file removed after enrollment is reported as MISSING | Silent deletion must be visible |
| Unexpected files | A new file absent from the baseline is reported as UNEXPECTED | Unapproved additions must not blend into the baseline |
| Snapshot tampering | A changed snapshot payload is rejected during restore | Recovery must not trust a damaged backup |
| Ledger record tampering | Modified evidence records fail verification | Detects ordinary edits to recorded events |
| Ledger truncation | Removing a record from a multi-record chain breaks the next predecessor link | Detects incomplete or truncated history |
| Malformed ledger | Invalid JSON is rejected rather than treated as valid evidence | Corrupt evidence must fail closed |
| Restore traversal | A restore path escaping the enrolled directory is rejected | Prevents path traversal outside the protected root |
| Quarantine traversal | A quarantine request outside the enrolled root is rejected | Prevents evidence-copy operations escaping their boundary |
| Snapshot round trip | A created snapshot contains the enrolled file contents | Confirms the basic copy path |
| Non-mutating scan | Scan findings do not modify the source file | Detection must not destroy evidence |

These tests exercise the current reference implementation. They do not prove resistance to a privileged attacker, malicious administrator, kernel compromise, or a complete rewrite of the ledger.

## 2. Engineering improvements, priority order

### P0: Safe filesystem boundaries
**Change:** Reject symbolic links and Windows reparse points before resolving paths; validate relative paths component by component; use race-resistant file operations where supported; re-check file identity around reads and writes.

**Solves:** Symlink/reparse-point escapes, path traversal, and some time-of-check/time-of-use (TOCTOU) races.

**Why needed:** A path that looked safe when checked can point somewhere else by the time it is opened. Windows junctions and reparse points need explicit handling, not only Python's is_symlink().

**Acceptance tests:** Parent traversal, absolute paths, symlinked files, symlinked directories, junction/reparse-point cases on Windows, and a swap-between-check-and-open race harness.

### P0: Transactional snapshots and restore
**Change:** Build each snapshot in a temporary generation directory; verify every copied object; write a manifest and completion marker last; flush file and directory metadata where the platform supports it; atomically promote the completed generation. Restore through a staged temporary file, verify it, then replace the destination.

**Solves:** Half-written snapshots, partially restored files, and ambiguous recovery state after a crash.

**Why needed:** A snapshot folder existing does not mean its contents are complete or trustworthy.

**Acceptance tests:** Inject failures during copy, manifest write, flush, and promotion; simulate process termination; verify incomplete generations are never accepted as recovery sources.

### P0: Protect the baseline
**Change:** Make baseline replacement an explicit versioned operation with operator confirmation, previous-manifest retention, and a reason recorded in the evidence log. Normal scans must never silently enroll changed content.

**Solves:** Accidental or malicious replacement of the known-good baseline.

**Why needed:** If an attacker can change the baseline without a separate approval path, later scans can label the attacker's files as normal.

**Acceptance tests:** Unauthorized re-enrollment is denied; approved re-enrollment creates a new version and preserves the prior baseline; rollback to an older baseline is auditable.

### P0: Ledger concurrency and external checkpoints
**Change:** Add process-safe append locking and strict record validation. Periodically sign checkpoints with a key stored outside the writable evidence directory and send or copy checkpoint digests to an independent witness.

**Solves:** Concurrent writers corrupting order, and a local attacker rewriting the entire hash chain.

**Why needed:** A hash chain detects edits only when a trusted earlier head is available. Someone who can rewrite every record can recompute every hash. A local hash chain alone is not independent proof.

**Acceptance tests:** Concurrent append stress test; malformed/duplicate sequence rejection; altered-history detection against a separately stored signed checkpoint; key-unavailable and witness-unavailable fail-safe behavior.

### P1: Quarantine evidence quality
**Change:** Record source path, source hash, copy hash, timestamps, file metadata, and incident identifier. Mark the original as suspect in the runtime state; do not claim the original is isolated unless a separate containment mechanism actually prevents access.

**Solves:** Weak chain-of-custody and confusion between copying evidence and containing a threat.

**Why needed:** A verified copy preserves evidence, but it does not stop an application from continuing to use the original file.

**Acceptance tests:** Copy hash mismatch, source mutation during copy, duplicate incidents, and evidence metadata consistency.

### P1: Windows resource governor
**Change:** Add read-only telemetry first: available/committed memory, commit limit, page faults, CPU, disk latency/queue, and selected process working sets. Only then add bounded controls for BCT-managed workloads using documented Windows APIs and Job Objects.

**Solves:** Lack of visibility into why an 8 GB computer slows down and resource contention caused by BCT-managed work.

**Why needed:** The current Braid Room is a policy display, not a memory manager. Windows still owns paging, scheduling, and physical memory. Blindly trimming unrelated processes can make performance worse.

**Acceptance tests:** Repeatable telemetry sampling, bounded supervisor memory, workload throttling under pressure, no control of unrelated processes, and same-machine before/after latency measurements.

### P1: Real HOT/WARM/COLD movement
**Change:** Implement a scheduler with explicit object states, dependency tracking, bounded RAM cache, SSD staging, content-addressed cold objects, and a durable transfer journal. Verify source and destination hashes before committing a move.

**Solves:** The gap between describing a memory braid and actually moving workload data safely.

**Why needed:** SSD is not RAM. Staging may reduce repeated downloads or preparation, but it cannot remove storage latency or make arbitrary models fit into physical memory.

**Acceptance tests:** Interrupted transfer recovery, duplicate object handling, dependency ordering, cache eviction, exact storage accounting, and source/destination hash parity.

### P1: Independent recovery and quorum
**Change:** Place recovery copies and witness keys on separate devices or services with independent credentials. Define SB712 quorum membership, freshness, failure behavior, and what happens when witnesses disagree.

**Solves:** A same-disk backup being lost with the computer, and one compromised runtime declaring its own recovery source trusted.

**Why needed:** Three folders checked by one process are not three independent witnesses. A quorum must have separate failure domains and enforceable identities.

**Acceptance tests:** One witness compromised, one unavailable, conflicting checkpoints, stale witness, disconnected recovery media, and quorum timeout.

### P2: Interactive rooms
**Change:** Build Control, Proof, and Braid Rooms as separate views backed by a local authenticated service and role-based actions. Include emergency stop, explicit restore approval, live telemetry, and exportable evidence.

**Solves:** Current room shortcuts are command-line entry points, not interactive dashboards.

**Why needed:** Operators need to see what the system is doing and distinguish observation from actions that modify data.

**Acceptance tests:** Permission boundaries, stale-data indicators, action audit trail, emergency stop, accessibility, and dashboard/service disconnect behavior.

### P2: Signed deployment and rollback
**Change:** Sign release artifacts, verify update provenance, use least-privilege service accounts, protect configuration ACLs, and support rollback to a known-good release.

**Solves:** A compromised or interrupted update becoming the new trusted runtime.

**Why needed:** An installer that checks a Git branch is not equivalent to a signed software supply chain.

**Acceptance tests:** Invalid signature rejection, interrupted update, rollback, tampered package, least-privilege checks, and Defender coexistence on supported Windows versions.

## 3. Required test layers

1. **Unit tests:** deterministic functions and boundary validation.
2. **Adversarial tests:** malformed input, traversal, symlink/reparse points, tampering, concurrency.
3. **Fault-injection tests:** process crash, disk full, permission denied, short write, power-loss approximation.
4. **Windows integration tests:** supported Windows versions, ACLs, junctions, file locking, Defender coexistence, service behavior.
5. **Performance tests:** same machine, same workload, repeated runs, baseline and BCT overhead.
6. **Long-duration tests:** memory growth, ledger growth, repeated scans, repeated recovery, and resource leaks.

Every test report should record commit SHA, OS build, Python version, hardware, test command, start/end UTC timestamps, pass/fail counts, and raw output. Do not publish a performance or security claim from a test that did not measure that claim.

## 4. Current limitations that remain explicit

- The ledger is hash-chained, not independently signed or externally witnessed.
- Snapshots are not yet transactionally promoted or protected by an independent trust domain.
- Re-enrollment does not yet have a separate authorization/version workflow.
- Filesystem traversal and Windows reparse-point handling need hardening.
- There is no process-safe ledger lock.
- Quarantine copies preserve evidence but do not isolate the original.
- There is no autonomous RAM manager, automatic HOT/WARM/COLD migration, kernel driver, privileged service, or system-wide protection.
- The three desktop launchers are starter CLI views, not finished interactive rooms.

## 5. Release gates

Do not label a release self-healing, tamper-proof, hacker-proof, freeze-proof, or zero-data-loss. Use the narrowest accurate description supported by reproducible tests. Advance a feature only when its implementation, tests, Windows validation, and evidence artifacts are all present.

## 6. Integrated next-generation architecture decisions

The proposal has been incorporated as a **proposed specification**, not as proof that the features exist. See [BCT_COMPUTER_NEXT_GENERATION_SPEC.md](BCT_COMPUTER_NEXT_GENERATION_SPEC.md).

Additional design requirements:

- **Authority separation:** AVA coordinates but cannot authorize itself. SB689 admits operations, SB690 brokers transactions, SB688 enforces scoped containment, SB712 supplies genuinely independent witness agreement, and Phoenix coordinates approval-gated recovery. Windows retains OS authority.
- **Resource Governor modes:** Observe-only → Recommend → Controlled execution. Controlled execution is limited to BCT-owned or explicitly enrolled workloads. No indiscriminate termination, unrelated-process trimming, or paging-file manipulation.
- **Transactional braid movement:** source verification → staged destination → destination verification → durable journal → commit → source release only when retention policy allows.
- **Failure-domain independence:** separate device/service, credentials, signing keys, and checkpoint witnesses. Multiple folders or processes sharing one administrator account are not independent.
- **Stitch Brick contracts:** versioned schemas, narrow authority, resource budgets, timeout/cancellation, failure isolation, health reporting, audit events, migration rules, and conformance tests.
- **Evidence metadata:** each run records commit SHA, OS build, Python/runtime version, hardware, workload, command, UTC timestamps, pass/fail/skip counts, raw output, and artifact digests.

The development sequence is now V0.2 foundation hardening; V0.3 observe-only Resource Governor; V0.4 transactional Braid Scheduler; V0.5 sectional recovery and independent witnesses; V0.6 authenticated interactive rooms; V1.0 signed deployment and independent security review. Observe-only telemetry can be developed alongside V0.2, but workload control is blocked until its safety gates pass.
