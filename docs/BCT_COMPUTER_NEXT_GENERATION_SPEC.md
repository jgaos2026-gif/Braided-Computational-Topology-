# BCT Computer Next-Generation Architecture Specification

**Status:** Proposed engineering specification, not an implementation claim  
**Version:** 0.3-draft  
**Date:** 2026-11-18  
**Product:** BCT Computer  
**Technology:** Braided Computation Topology (BCT)  
**Platform boundary:** Cross-platform, least-privilege user-mode runtime. Windows and Linux retain their own kernel, scheduler, memory-manager, paging, driver, and platform-security authority. Windows runtime work exists; Linux inventory/telemetry are prototype-level, and the full Linux hardening workflow is proposed work.

## 1. Mission

BCT Computer is intended to coordinate five capabilities:

1. Observe and manage BCT-owned workload resource use so Windows remains responsive.
2. Place workload data across HOT, WARM, and COLD tiers with explicit integrity and transaction rules.
3. Detect unexpected changes and preserve evidence.
4. Contain and recover affected components without overwriting healthy work.
5. Produce evidence that can be independently checked.

The initial target includes constrained computers such as systems with 8 GB RAM and a 1 TB SSD. Hardware capacity is a test target, not a performance guarantee. SSD staging is not equivalent to RAM and cannot make every workload fit in physical memory.

## 2. Non-negotiable system boundaries

- BCT does not replace or patch the host operating-system kernel.
- BCT does not claim to control Windows paging or the Linux kernel memory manager.
- Initial runtime is least-privilege and user-mode.
- No automatic termination, trimming, or modification of unrelated processes.
- No disabling Microsoft Defender or weakening Windows security controls.
- No restore, baseline replacement, or destructive action without explicit authorization.
- Detection and evidence collection must not silently modify source files.
- A failed verification blocks trust promotion and recovery.
- If independent verification is unavailable, the system reports the limitation and stops the protected action rather than self-certifying.

## 3. Authority and trust model

Components have narrow authority. Coordination is not equivalent to permission.

| Component | Responsibility | Authority boundary |
|---|---|---|
| AVA | Orchestrate rooms, present status, request actions | Cannot bypass policy gates or grant itself privilege |
| SB689 Admission Gate | Validate identity, scope, policy, and authorization of requested operations | Rejects invalid or out-of-scope requests |
| SB690 Transaction Broker | Coordinate staged, journaled operations | Commits only operations admitted by policy |
| SB688 Containment | Fail-closed handling of confirmed or policy-defined unsafe states | Contains only within explicitly granted scope |
| SB712 Witness Quorum | Compare independently held checkpoint attestations | Cannot claim independence when witnesses share a failure domain |
| Phoenix Recovery Coordinator | Select a verified recovery path and coordinate sectional restore | Cannot promote an unverified source or bypass operator approval |
| Scouts / Watchdog | Collect health and resource observations | Read-only by default |
| Sentinels | Verify content, manifests, and evidence | Report results; do not rewrite baselines |
| Validation | Run post-recovery checks | Must be distinct from the check that selected the recovery source |
| Windows | Own kernel, scheduling, paging, hardware and OS security | BCT operates within documented Windows interfaces |

### 3.1 Authorization envelope

Every state-changing request should carry:
- unique operation ID;
- requesting component and authenticated identity;
- target scope and resource;
- requested action;
- policy decision and reason;
- approval identity when required;
- expiry/timeout;
- precondition state or source digest;
- expected postcondition;
- rollback or escalation plan.

The transaction broker records admission, execution, result, and rollback/escalation as separate events.

### 3.2 Triple verification is not three repeated hashes

The design's triple-mark concept must represent distinct assurance dimensions:
1. **Integrity:** bytes match the expected digest.
2. **Authenticity/provenance:** the manifest or checkpoint is signed by an authorized key and the key trust chain is valid.
3. **Independent validation:** an independent witness or separate validation process confirms freshness, policy, and recovery suitability.

Repeating the same hash operation three times does not create three independent trust checks.

## 4. Resource Governor

### Stage A: Observe-only
Collect supported Windows and Linux telemetry through OS-specific adapters before taking action:
- available physical memory;
- committed bytes and commit limit;
- page-fault and paging indicators;
- CPU utilization;
- disk throughput, queue and latency where available;
- resource use and responsiveness of explicitly selected BCT-managed workloads.

Telemetry records must include sampling interval, source, units, timestamp, missing-data status, and measurement overhead. The observer must have a bounded memory budget.

### Stage B: Recommend
Produce a recommendation with evidence, expected benefit, risk, expiry, and rollback. No workload changes occur in this stage.

### Stage C: Controlled execution
Only manage workloads BCT launched or explicitly enrolled for management. Prefer documented Windows Job Objects or Linux cgroups v2, only for BCT-owned/enrolled workloads and only after platform-specific safety tests. Apply bounded throttling, pause noncritical staging, reduce BCT-owned optional caches, or defer background scans.

Never indiscriminately terminate or trim unrelated processes. Never manipulate the Windows page file as an optimization shortcut.

### Resource Governor acceptance gates
- Observe-only mode has no state-changing side effects.
- Telemetry accuracy and sampling overhead are measured.
- Managed workload limits are enforced only within their assigned scope.
- Pressure responses have hard bounds, timeouts, and recovery behavior.
- Same-machine, same-workload comparisons measure responsiveness and overhead.
- Governor failure defaults to safe observation/stop, not aggressive intervention.

## 5. HOT / WARM / COLD Braid Scheduler

| Tier | Backing | Intended contents | Constraints |
|---|---|---|---|
| HOT | RAM | Active memory admitted only after the full local admission path | Strict memory budget; verified active set only |
| WARM | SSD verification pockets | Candidate memory stitched into the braid and staged for Möbius gate evaluation | Not trusted/HOT until certify, verify, and validate all pass |
| COLD | Durable SSD/Supabase archive | Long-term memory and history; retrieval must re-enter the same gates | Durable source, not automatic trust |
| VAULT | Sealed evidence storage / shared anchor chain | Sealed, append-only anchor records and witness checkpoints | Separate evidence-anchor tier, not a shortcut around memory admission |

### 5.1 AVA memory selection and Möbius admission

AVA intelligence decides which memory is needed next, what remains active, what is staged, and what returns to COLD. It cannot bypass the admission boundary.

1. AVA selects a memory candidate and records its identity, provenance, policy, and dependencies.
2. Stitch the candidate into the memory braid and load it into WARM verification pockets.
3. Stage the candidate on SSD.
4. Run the three distinct Möbius gates in the currently selected order: certify, verify, validate. Each emits its own evidence result.
5. Only a candidate passing all three may enter HOT RAM. Any failure quarantines it and blocks HOT admission.
6. COLD retrieval re-enters the same pipeline. Demotion removes active RAM residency without deleting durable COLD data.
7. VAULT stores sealed evidence anchors separately from the COLD memory archive.

The current local reference implementation has a metadata-completeness certify gate, SHA-256 content verification, freshness/schema/dependency validation, quarantine, and a local hash-chained gate ledger. It does not yet implement signature verification or an independent witness.

### 5.2 Transactional tier movement

1. Assign an object ID and transaction ID.
2. Resolve and record dependencies.
3. Verify source identity and digest.
4. Stage the destination without deleting the source.
5. Verify destination bytes, metadata, and expected policy.
6. Append durable transfer journal evidence.
7. Commit the new placement.
8. Release the old copy only when retention and recovery policy allow it.

A failed or interrupted transfer remains uncommitted and recoverable. An unverified destination is never promoted to trusted/active status.

### 5.2 Scheduler constraints

- Bounded RAM cache and bounded staging concurrency.
- Dependency-aware placement and eviction.
- Exact storage accounting: object bytes, deduplication, replica overhead, metadata, journal, and filesystem overhead where measurable.
- Content-addressed storage must not confuse hash identity with authorization.
- No promise that SSD staging removes memory pressure or makes large models run efficiently on all 8 GB machines.

## 6. Integrity, evidence, containment, and recovery

### 6.1 Evidence
The current JSONL hash chain is useful for detecting ordinary edits when a trusted head is retained. It is not independently authenticated and cannot stop a privileged writer from rewriting the entire chain and recomputing hashes.

Target design:
- strict record schema and sequence validation;
- process-safe append coordination;
- signed periodic checkpoints;
- signing keys outside the writable evidence directory;
- independent checkpoint witness on a separate failure domain;
- explicit unavailable/stale witness states;
- exportable evidence with commit SHA, OS build, runtime version, and UTC timestamps.

### 6.2 Filesystem boundary
Before reading or writing a protected path:
- accept only normalized relative paths for operations inside an enrolled root;
- reject absolute paths, parent traversal, symlinks, and Windows reparse points;
- avoid following links during directory traversal;
- use race-resistant file opening and identity checks where platform APIs permit;
- test junctions, reparse points, and time-of-check/time-of-use races on Windows.

A lexical path check alone is insufficient. A check followed by a later open can race with filesystem changes.

### 6.3 Snapshot and restore transaction
- Build a snapshot in a temporary generation directory.
- Copy and verify every object.
- Write the manifest and completion marker only after content verification.
- Flush file data and required metadata where supported.
- Promote only a complete generation.
- Keep incomplete generations untrusted and distinguishable.
- Restore into a staged temporary target, verify it, then atomically replace where supported.
- Preserve pre-restore content and incident evidence.
- Require explicit operator approval for protected-file restore.

A manifest stored beside snapshot content is not an independent trust anchor. Signatures and independently held checkpoints are required for stronger authenticity.

### 6.4 Sectional recovery state machine

Monitor → Detect anomaly → Verify evidence → Determine whether policy confirms failure → Contain only affected scope → Preserve evidence → Locate checkpoint → Verify signature, freshness, and independent witness → Restore staged section → Validate independently → Rejoin or escalate.

If source authenticity, quorum, or validation fails, stop and escalate. Do not guess a recovery source.

### 6.5 Temporal traversal and point-in-time reconstruction

The evidence ledger supports read-only historical prefix inspection through its local hash-chain verification layer. A caller-supplied deterministic reducer may reconstruct application state at a selected ledger height. The current implementation replays from genesis and reports that no independent anchor is configured; it must not imply nearest-anchor acceleration or external witness validation.

Historical reads verify the entire current local chain, including records after the requested height. This prevents a caller from hiding a tampered suffix by asking for an earlier state. Reads return the prefix head and current head separately and do not alter the ledger, anchor, freeze state, or current canonical head.

Canonical rollback is prohibited. Alternate futures require a separately authorized fork with a new trust root and a genesis record naming the source ledger, height, and head. Fork creation is deferred until owner-key custody, external-anchor policy, and independent fork verification are implemented. Compensating business actions append new records; they do not erase original events.

See docs/BCT_TEMPORAL_TRAVERSAL_V1_4.md for API semantics, trust labels, acceptance tests, and non-claims.

## 7. Independent witness and Offline Castle

Independence must be defined by failure domains, not labels or copy count.

Preferred properties:
- separate physical device or independent remote service;
- separate credentials and access policy;
- signing keys unavailable to the normal runtime;
- immutable or write-protected checkpoint retention where practical;
- freshness and rollback protection;
- documented quorum membership and quorum-loss behavior.

Three folders on one SSD, three processes under one administrator account, or three calls to one verifier do not constitute an independent quorum.

When a witness is missing, stale, or disagrees, the protected action fails closed or requires an explicitly defined degraded-mode approval. It must never silently lower the trust threshold.

## 8. Six service roles

| Role | Function | Default authority |
|---|---|---|
| Scouts | Observe system and workload health | Read-only |
| Sentinels | Verify files, manifests, and state | Read-only |
| Containment | Isolate an affected BCT-managed scope | Narrow, policy-granted |
| Recovery | Stage and coordinate restoration | Approval-gated |
| Validation | Test recovered component and dependencies | Independent test execution |
| Witness | Attest checkpoint and event evidence | Separate identity/failure domain |

Each role must have a versioned interface, bounded resource budget, health state, timeout, and failure behavior. A component failure must not collapse unrelated functions.

## 9. Desktop rooms

### Control Room
- system and workload status;
- observe/recommend/controlled mode indicator;
- workload budgets;
- approvals and emergency stop;
- clear distinction between recommendation and executed action.

### Proof Room
- telemetry with units and sampling metadata;
- test results and raw logs;
- ledger verification and signed checkpoint status;
- incidents, restore history, and exportable evidence;
- stale or unavailable data warnings.

### Braid Room
- live HOT/WARM/COLD object placement;
- dependency graph and tier transfer state;
- transaction IDs and source/destination verification;
- storage and replica accounting;
- failed/incomplete transfer visibility.

Rooms are presentation clients, not separate security domains. They communicate with a local authenticated service using narrow permissions. UI controls cannot bypass service-side policy.

## 10. Stitch Brick modularity contract

Every replaceable brick must define:
- stable versioned input/output schema;
- identity and authorization requirements;
- resource budget and backpressure behavior;
- state ownership and persistence format;
- timeout and cancellation semantics;
- failure isolation and health reporting;
- audit event schema;
- compatibility and migration rules;
- deterministic test harness and conformance tests.

A brick may be replaced only if its contract tests pass. Shared verification rules do not mean shared unrestricted authority.

## 11. Development releases and gates

| Release | Scope | Exit gate |
|---|---|---|
| V0.2 | Filesystem boundaries, ledger locking/checkpoints design, baseline versioning, transactional snapshot/restore | Adversarial unit tests and Windows filesystem integration tests pass |
| V0.3 | Observe-only Resource Governor, then recommendation mode | Telemetry correctness, bounded overhead, no state-changing observer side effects |
| V0.4 | Transactional HOT/WARM/COLD scheduler | Interrupted-transfer recovery, dependency correctness, storage accounting, hash parity |
| V0.5 | Sectional containment/recovery and independent witness | Fault injection, quorum failure cases, approval and rollback tests |
| V0.6 | Functional Control, Proof, and Braid Rooms | Authenticated IPC, role checks, audit trail, stale-data handling, emergency stop |
| V1.0 | Signed installer/updates, service hardening, deployment controls | Supply-chain verification, rollback, Defender coexistence, independent security review |

The Resource Governor may be developed in observe-only mode alongside V0.2 to collect a baseline, but it must not control workloads until its safety gates pass.

## 12. Verification program

Required layers:
1. Unit and schema tests.
2. Adversarial filesystem and authorization tests.
3. Concurrency and fault-injection tests.
4. Windows integration tests for ACLs, reparse points, locking, Job Objects, and supported telemetry.
5. Same-machine performance comparisons with repeated runs.
6. Long-duration stability and resource-leak tests.
7. Independent security review before system-wide protection claims.

Every run records:
- repository commit SHA;
- BCT runtime version;
- Windows edition/build and Python version;
- hardware and storage details;
- exact workload and configuration;
- command and UTC start/end times;
- pass/fail/skip counts;
- raw output and artifact digests.

A test proves only the behavior it actually exercises. Simulated RAM pressure is not a Windows memory-management test. A passing unit test is not a penetration test. A hash-chain test is not proof against a privileged attacker.

## 13. Claims discipline

Do not claim “no freezes,” “hacker-proof,” “tamper-proof,” “zero data loss,” “autonomous self-healing,” or system-wide protection without a defined threat model and evidence that specifically supports the claim.

Use “prototype,” “designed to,” and “measured in this environment” where appropriate. Publish negative and inconclusive results. No release gate is passed by documentation alone.


## 14. OASIS, Stitch, Clip Bricks, and AVA

BCT is the verification/promotion/recovery topology underneath OASIS. OASIS is AVA's governed operating environment; Stitch supplies controlled connectivity; Bricks supply capabilities; Clips are admissible connection contracts. AVA is the orchestration/intelligence hub, not an unrestricted authority. Apps such as Talent Agent Plus, Jay's Graphic Arts, and the Resilience Console are Clip Bricks connected through governed interfaces.

A Clip Brick contract must include identity/version/publisher, declared capabilities, typed inputs/outputs, permissions/dependencies, required strands/junctions, promotion policy, invariants, memory/evidence/recovery policies, failure modes, resource limits, SBOM/build provenance, and certification state. A Brick handshake must authenticate, validate manifest/schema, check compatibility and permissions, stage/sandbox, run conformance tests, create a rollback checkpoint, issue a scoped lease, and only then activate.

## 15. BCT strand and gate schemas

Do not conflate the project's different strand models:
- AVA Braided Mind: 66 strands in 22 triads.
- BCT-66 cache: 54 predictor strands (3 directions × 3 strides × 3 locality classes × 2 velocity states), plus 9 anchor knots and 3 group anchors.
- Trinium visual form: 6 carriers × 11 sub-strands, Prime Shift 11.
- Sovereign field form: 12 strands G/H/R/K/W/F/Q/D/T/E/C/P.

The 66-line room drawing is only a static reference until a specific schema/version and live event mapping are selected. A braid crossing is an evidenced interaction between persistent functional strands; ordinary pipeline handoffs are stage transitions, not crossings.

The six-layer action gate (identity, schema, crypto, braid, transaction, audit) is separate from the memory pipeline's three Möbius admission gates (certify, verify, validate). Supabase's existing AVA append_memory RPC applies the six-layer database gate; the BCT local memory pipeline enforces the separate three-gate RAM admission boundary.

## 16. Navy DON27BZ02-NV010 fit

The primary Navy topic deliverable is Linux attack-surface reduction, not a generic resilience dashboard:
1. Inventory installed packages, services, dependencies, versions, configuration, and runtime behavior.
2. Identify functionality unnecessary for the approved mission profile without breaking required mission functions.
3. Propose removal/disablement with dependency impact and explicit approval.
4. Harden remaining services/configuration.
5. Run required-function regression tests and security/penetration tests.
6. Produce before/after inventory, hardening score methodology, raw evidence, and lifecycle baseline.
7. Detect unauthorized drift and support controlled rollback.

The current BCT increment implements read-only package/service inventory and a profile-alignment review score only. It does not remove or disable packages, resolve full dependency graphs, harden Linux, or perform penetration tests. Linux adaptation and the complete Navy workflow remain engineering work, not an existing capability.


## 17. Phoenix Patrol, Offline Trio, and sectional recovery

The intended design has three cubic-inspired Offline Trio nodes in a triangular arrangement. They communicate bidirectionally and share authenticated awareness: one node performs the scheduled scan and all three receive the result. Shared awareness must not permit one compromised node to poison the others; peer messages require authenticated identity, freshness, replay protection, explicit quorum/degraded-mode policy, and independently held evidence.

- Phoenix Patrol is the monitoring and recovery coordinator for the Offline Trio and sectional setback system.
- Sectional checkpoints are scheduled every five minutes.
- A rotating Offline Trio node wakes every fifteen minutes, scans the enrolled system/data, shares its report with the other two nodes, then returns to its low-power/sleep state. The active role rotates.
- Each node is designed to hold a preconfigured emergency recovery capsule/environment. The capsule supplies the recovery environment and instructions; mission/system data is restored from a separately verified healthy checkpoint.
- Recovery flow: observe → detect → preserve evidence → quarantine the affected scope → analyze without trusting suspect state → select a fresh/authentic checkpoint → stage restore → independently validate → rejoin only after required authorization and verification.
- The three nodes are not independent failure domains merely because they are separate processes. Physical, credential, storage, network, and administrative separation must be tested before quorum or independent-witness claims.
- The founder's stated "99.9" activation condition remains unresolved: the metric and threshold semantics must be defined before implementation. Do not silently interpret it as health, integrity, availability, or probability.

**Current implementation status:** the repository has a Watchdog prototype and recovery-related components/specifications, but it does not yet implement this complete three-node shared-awareness runtime, the 5-minute scheduler, the 15-minute rotating scan, emergency capsules, or verified sectional restore. The three rooms must display these as not implemented until the runtime and fault-injection tests exist.
