# BCT Computer Master Integration Specification

**Owner:** JGA Enterprises  
**Product:** BCT Computer  
**Architecture:** Braided Computation Topology (BCT) / OASIS  
**Navy application:** DON27BZ02-NV010, Automated Hardening for Cyber Secure Operating Systems  
**Revision:** 2026-11-21  
**Status:** Master integration specification. Each capability below is separately marked as implemented, partial, proposed, or unverified.

## 1. Purpose and governing rule

BCT Computer is the integrated computer/runtime workstream for JGA's BCT architecture. It combines host-resource observation, AVA-governed workload admission, integrity verification, memory placement, fault containment, recovery coordination, and evidence presentation.

**No active state becomes trusted state without verification.** The system must not silently promote corrupted, stale, unauthorized, or unverifiable state. It must preserve evidence and fail closed when required verification or recovery authority is missing.

BCT is not claimed to make a computer impossible to hack, eliminate all freezes, guarantee zero data loss, or inherit quantum topological protection. The engineering objective is bounded, measurable containment and recoverability under a declared threat model.

## 2. System layers and authority

| Layer | Role | Authority boundary |
|---|---|---|
| Host OS | Windows or Linux kernel, scheduler, paging, drivers, device and platform security | Retains system authority; BCT does not replace the OS |
| BCT Computer runtime | Resource telemetry, workload budgets, memory store, integrity and evidence services | User-mode unless a separately reviewed platform component is later approved |
| SB688 integrity spine | Hashing, verification boundary, fail-closed handling, No Trust Ledger | Must not self-certify or rewrite historical evidence |
| SB689 admission/verifier | Identity, scope, freshness, policy and authorization checks | Rejects out-of-scope or unverified operations |
| SB690 transaction broker | Stage, journal, commit, rollback | Commits only admitted and authorized operations |
| SB712 witness / quorum | Independent checkpoint attestation and recovery witness | Cannot claim independence when identities or failure domains are shared |
| Phoenix Patrol | Monitoring, anomaly response, quarantine and recovery orchestration | Narrowly scoped, policy-governed; cannot invent a healthy checkpoint |
| Offline Trio | Three communicating recovery nodes and emergency capsules | Shared awareness is not itself a quorum; peer messages must be authenticated and replay-protected |
| AVA Digital Organism | Intelligence, orchestration, task and memory selection | Cannot bypass gates, self-grant privileges, or certify its own output |
| IronLink 3 / OASIS | Governed communication and orchestration plane | Communication does not imply permission |
| Stitch Bricks | Versioned, replaceable capabilities | Every brick requires explicit identity, permissions, resource budget, schema, and conformance tests |

## 3. The three connected rooms

All three rooms are views of the same runtime, event IDs, and evidence stream. They are not separate mock systems and must not produce independent fabricated status.

### 3.1 Control Room

Purpose: operate and observe the actual BCT Computer host and enrolled workloads.

Required views:
- Host OS, kernel/build, hardware identity, timestamp, and telemetry source.
- Physical RAM total/available/used, commit and paging indicators where supported, CPU busy percentage, disk counters, and sampling overhead.
- AVA workload admission, resource budgets, reserve, deferral and cache-release decisions.
- Memory tier status and current gate/admission state.
- Phoenix Patrol, sectional checkpoints, Offline Trio state, and node identity.
- Operator approvals, policy mode, stop state, and bounded control actions.

Current implementation:
- Existing Resource Governor samples supported Windows/Linux telemetry and recommends AVA-side pressure responses.
- It does not enforce global memory limits, control unrelated processes, or prevent all OS freezes.
- Initial browser Control Room polls the local API and displays host-sourced metrics. A disconnected API must show no live data.

### 3.2 Proof Room

Purpose: show exactly what was tested, what passed or failed, and what evidence supports each statement.

Required views:
- Commit SHA, OS/kernel, Python/runtime version, hardware, test command, UTC start/end, and test artifact digest.
- Before/after Linux inventory and policy version.
- Package/service/listener counts, collection errors, dependency-review plan, and each policy control result.
- Hashes, signed manifests where implemented, ledger verification, source provenance, timestamps, checkpoint identity and witness status.
- Fault-injection inputs, expected result, actual result, quarantine evidence, recovery timing, data comparison, and post-recovery validation.
- Failures, skipped tests, unavailable witnesses, and stale telemetry remain visible.
- Exportable evidence packet with raw logs and provenance.

Current implementation:
- Local hash-chain ledger and enrolled-directory integrity tests exist.
- Initial Proof Room reads the shared local ledger.
- An isolated memory corruption test verifies that a corrupted SSD-stage candidate fails verification, is quarantined, and is not admitted to HOT.
- Linux inventory capture persists a hashed snapshot and records a summary event.
- Local hash-chain validity is not a digital signature, independent witness, or penetration test.

### 3.3 Braid Room

Purpose: show BCT's structural topology and event-linked activity without pretending the picture is the runtime.

Canonical BCT-66 definition:
- 54 predictor strands: 3 direction groups × 3 strides × 3 locality levels × 2 velocity states.
- 9 anchor knots.
- 3 group anchors.
- Total: 66 structural elements.

Established display grouping:
- Forward: blue.
- Reverse: green.
- Neutral: amber.
- Anchor knots: purple.
- Group anchors: rose.

Required live overlays:
- Actual event IDs and transaction IDs.
- Node identity, dependency, and memory movement.
- HOT/WARM/COLD transitions and the three gate results.
- Phoenix Patrol scans, fault detection, quarantine, recovery, and rejoin.
- Offline Trio peer state and authenticated shared-awareness messages.
- Corruption injection path and the exact recovery state.

Current implementation:
- Initial UI renders the static BCT-66 structural topology.
- It does not yet bind live event records to individual strand IDs or crossing operations. Until that exists, the UI must label the drawing as structural, not live topology telemetry.
- The separate B₇ chain visualization in other JGA work must not be conflated with the 66-element BCT-66 model.

## 4. AVA Digital Organism and memory braid

AVA is the intelligence/orchestration layer within BCT/OASIS, not a standalone chatbot bolted onto the dashboard.

- BCT Computer is the host/runtime body.
- SB688 is the integrity foundation.
- Phoenix Patrol observes and coordinates containment/recovery.
- Offline Trio supplies shared awareness and emergency recovery capability.
- AVA selects tasks and memory, while policy and verification enforce admission.

### 4.1 Authoritative memory pipeline

This is not a generic cache-only architecture.

1. **AVA selects:** task relevance, context, dependencies, freshness, priority, and available resource budget determine what memory should be loaded next, retained, staged, or returned to COLD.
2. **Stitch into the braid:** preserve memory identity, provenance, relationships, version, and digest.
3. **Verification pockets:** place the candidate into a distinct pocket so candidate, verified, stale, conflicting, and rejected memory remain separated.
4. **SSD staging:** stage the pocket on SSD. WARM is not active RAM and is not trusted merely because it was retrieved.
5. **Möbius verification loop:** each candidate passes three distinct gates:
   - **Certify:** validate the signed/certified manifest, identity, source and provenance under the configured trust key.
   - **Verify:** recompute content digest and byte count; confirm staged bytes match the certified identity.
   - **Validate:** validate schema, relationships, freshness, policy, and memory-admission limits.
6. **HOT admission:** only an all-three-gates-passed candidate may enter active RAM.
7. **AVA retention:** AVA decides what remains HOT, what is staged WARM, and what returns to COLD. Eviction from RAM is not deletion.

COLD retrieval must re-enter the same pocket and three-gate process. AVA cannot bypass the gates, certify its own candidate, or promote model-generated output directly into HOT.

### 4.2 Tier definitions

- **HOT:** verified active memory resident in RAM.
- **WARM:** SSD staging and verification-pocket working set.
- **COLD:** persistent long-term content-addressed storage with provenance and relationship metadata.

### 4.3 Current implementation boundary

The new `MemoryBraid` reference implementation:
- persists canonical JSON objects in COLD;
- stages candidates into unique SSD verification pockets;
- uses three separately recorded gates;
- verifies an externally prepared HMAC manifest certificate and does not sign its own candidate;
- quarantines failed candidates;
- admits passing candidates into a bounded process-local HOT dictionary;
- records events in a hash-chain ledger.

It is not yet integrated end-to-end with AVA's model/orchestration runtime. HMAC is symmetric, so a verifier holding the HMAC key can also create certificates if compromised. Separate signer/verifier custody or asymmetric signatures, multi-process locking, external key custody, hardware-backed identity, and distributed witness attestation remain release gates.

## 5. Phoenix Patrol, sectional setbacks, and Offline Trio

### 5.1 Phoenix Patrol

Phoenix Patrol is the master monitoring and recovery coordinator for the enrolled BCT topology.

Target sequence:
1. Observe expected node identity, state, health, and integrity.
2. Detect out-of-policy or unverifiable state.
3. Quarantine only the affected enrolled scope under pre-authorized policy.
4. Preserve incident evidence and append a No Trust Ledger event.
5. Analyze suspect material in a restricted path; never execute it as trusted.
6. Select a healthy checkpoint whose digest, authenticity, freshness, and witness state pass.
7. Restore to staging, validate independently, then permit rejoin.
8. If source, witness, or validation is unavailable or conflicting, remain contained and escalate.

The existing Watchdog prototype samples host pressure and checks the AVA-owned store. It is not yet the full Phoenix sectional-recovery controller described above.

### 5.2 Sectional setbacks

Target checkpoint cadence: every 5 minutes. The schedule is a target, not a guaranteed recovery-point objective. Record actual completion time, checkpoint age, protected data scope, data-loss window, and recovery time.

### 5.3 Offline Trio

Three cubic-inspired recovery nodes are arranged as a triangle and communicate bidirectionally.

- One node awakens for its scheduled scan every 15 minutes.
- It scans and publishes signed, freshness-checked results to the other two, then returns to sleep.
- The active role rotates.
- “One scans; all three know” means verified shared awareness, not blind trust in peer claims.
- Each node has a protected, preconfigured emergency recovery capsule.
- The capsule provides the recovery environment and instructions; system/mission data comes from a separately verified healthy checkpoint.
- One healthy, authorized node is intended to perform emergency recovery when the other two are unavailable, subject to policy and evidence requirements.

Security requirements:
- authenticate and integrity-check peer messages;
- enforce monotonic sequence/freshness and replay protection;
- define quorum, degraded mode, disagreement, and loss behavior;
- separate credentials, keys, power, physical device, and storage failure domains;
- prevent a compromised node from poisoning shared state;
- test one-node and two-node loss, stale messages, compromised peer, and recovery-controller failure.

The meaning of the previously stated **99.9% emergency trigger** is unresolved. It must be tied to a named metric and direction (for example, integrity failure threshold or resource-health threshold) before implementation. It must not be guessed.

## 6. Navy FY-27 SBIR topic DON27BZ02-NV010

The primary topic requirement is automated Linux attack-surface reduction on a Linux variant running on a UAS/RPV/COTS platform. The platform may have limited documentation or source code. The system must inventory what is installed and running, infer what functions are required, safely remove unnecessary functionality, harden the remainder, score the result, and demonstrate security through testing.

### 6.1 BCT Computer response

| Topic requirement | BCT response | Current status |
|---|---|---|
| Inventory packages/software | dpkg/rpm package inventory | Initial read-only prototype |
| Inventory services | systemd unit-file inventory | Initial read-only prototype |
| Inventory listening ports | ss listener inventory | Initial read-only prototype |
| Determine mission necessity | versioned mission policy and dependency analysis | Policy contract only; inference engine not implemented |
| Remove unnecessary components | package/service review plan and package-manager simulation | Plan only; no automatic mutation |
| Harden remaining OS | policy checks and evidence | Partial; full baseline remediation not implemented |
| Score hardening | per-control policy compliance score | Prototype score; not validated security rating |
| Demonstrate security | Proof Room, test artifacts, controlled fault injection | Narrow integrity test only; no independent penetration test |
| Detect drift | enrolled-root integrity monitor and event ledger | Limited prototype |
| Recover safely | verified source and operator-approved file restore | Not integrated Linux system recovery |

### 6.2 Differentiators beyond the core topic

Potential additional value includes constrained-memory workload admission, provenance-preserving memory movement, integrity monitoring, evidence lineage, drift detection, offline operation, sectional recovery, and multi-node recovery coordination. These capabilities complement the topic; they do not replace the required Linux hardening deliverable.

### 6.3 Required next Linux milestone

On a representative disposable COTS Linux image:
1. capture complete software, package, service, process, library, module, privilege, startup, container, and network inventory;
2. establish a versioned mission-required policy with an operator-approved dependency map;
3. identify only explicitly reviewed removable components;
4. run package-manager simulations and preserve dependency output;
5. stage changes transactionally with exact rollback;
6. run mission functional regression tests;
7. calculate a transparent before/after score tied to the selected hardening baseline;
8. commission an independent penetration test and preserve raw evidence.

No operational Navy or classified platform should be used for the prototype demonstration.

## 7. Evidence and claims discipline

Historical JGA-reported SB688 claims include a 99.9% self-healing result, millisecond-scale recovery, no-data-loss outcomes in tested scenarios, and radiation/blast-related testing. These remain historical reported claims until original artifacts are attached and independently reviewed. Do not conflate actual radiation exposure, electromagnetic interference, blast testing, and simulation.

Every performance or security result must identify:
- exact build, hardware, OS, and configuration;
- definition and denominator;
- every failure, exclusion, and retry;
- fault-injection method;
- measurement boundaries and latency distribution;
- data comparison and loss definition;
- logs, hashes, timestamps, and witness;
- limitations and repeatable instructions.

## 8. Vercel and deployment boundary

The repository contains a static three-room frontend and `vercel.json`. Vercel is intended to host the dashboard. The Python runtime and host telemetry API remain local on loopback. The hosted page may call the local API only when the exact origin is allowlisted and browser/host network controls permit it.

No Vercel deployment is verified until the Vercel account is connected, the project is created, a build succeeds, and the deployed URL is checked. A public static dashboard is not a secure remote control plane and does not run the local BCT Computer agent.

## 9. Current release gates and gaps

- End-to-end AVA selection and memory admission integration.
- Asymmetric signing, protected key custody, external witness, and monotonic anti-rollback.
- Process-safe evidence ledger writes and recovery after partial ledger append.
- Transactional snapshots and sectional recovery.
- Full Phoenix Patrol state machine and five-minute checkpoint scheduler.
- Three independently isolated Offline Trio nodes, rotating 15-minute scheduler, emergency capsules, and defined quorum.
- Definition and validation of the 99.9% emergency trigger.
- Live event-to-BCT-66 strand/crossing linkage.
- Authenticated local IPC and role separation for all room actions.
- Linux mission dependency analysis, reversible package/service remediation, and functional regression.
- Linux distribution/kernel/hardware support matrix.
- Independent penetration test, red-team review, and same-hardware performance benchmarks.
- Vercel provider connection and verified deployment.
- Long-duration tests, power-loss tests, storage corruption, partition/replay, compromised-peer, and privileged-attacker threat tests.

## 10. Implementation status rule

Every room and every presentation statement must resolve to one of:
- **Implemented and tested:** code exists and repeatable test evidence is attached.
- **Implemented, not yet validated:** code exists; required integration or adversarial tests remain.
- **Partial prototype:** only a bounded subset is implemented.
- **Design / proposed:** specification only.
- **Historical reported result:** founder-reported test; raw artifacts not yet independently verified.
- **Not implemented:** no executable capability.

The user interface must never promote a design or simulated state into a live capability claim.


## 11. Reconciliation of the 66-strand forms

The source documents describe several related 66-count structures. They must remain distinct until a formal mapping is published:

1. **BCT-66 cache/topology form:** 54 predictor strands (3 directions × 3 stride classes × 3 locality classes × 2 velocity classes), plus 9 anchor knots and 3 group anchors. This is the structure used by the current Braid Room.
2. **T-66 / Flux Tube visual:** 6 carriers × 11 sub-strands, with a Prime Shift 11 pattern. It is a second 66-filament drawing in the BCT Everything document. The one-to-one mapping from these filaments to the 54+9+3 cache structure is not formally specified in this repository.
3. **AVA Braided Mind:** 66 strands arranged as 22 triads. This is the AVA intelligence/organization description, not automatically the same as the BCT-66 cache topology.

The count is shared; the decomposition and semantics are not assumed interchangeable. The Braid Room must label which representation it is showing. A future topology registry should define element identity, mapping, crossing semantics, and event linkage across these views.

## 12. Trust-state model and memory-placement model are different axes

The BCT Everything source describes **Gas / Liquid / Solid** as trust/structure states:
- Gas: fast, fragmented, untrusted candidate data.
- Liquid: structured state that circulates and is continuously re-verified, but is not final.
- Solid: certified state admitted for other work to trust.

It separately describes memory placement as **HOT / WARM / COLD / VAULT**:
- HOT: live context in RAM.
- WARM: active/recent working set; older documents allow RAM or fast SSD.
- COLD: long-term history on SSD/durable storage.
- VAULT: sealed anchor records that are never overwritten.

The current BCT Computer memory specification narrows WARM to SSD verification-pocket staging and defines HOT as all-gates-verified active RAM. COLD is persistent long-term content-addressed memory. VAULT remains a separate proposed evidence-anchor tier, not a fourth working-memory cache and not implemented by the current MemoryBraid class. Gas/Liquid/Solid trust status must not be substituted for HOT/WARM/COLD storage location.

## 13. BCT algebra, TES/ETH, and formal-proof status

The source formalism is:

**BCT = (B_n, ρ, S, T, E, C)**

with an extended recovery relation **R**. Here B_n supplies Artin braid words and relations; ρ is the concrete operator action that must be tested for each declared family; S is typed computational state; T is governed trust transition; E is append-only evidence/provenance; C is the non-bypass constitutional constraints; R describes checkpoint selection, quarantine, reconstruction, re-verification, and recertification.

A crossing family is a braid-group action only if its operators satisfy the Artin relations on the declared state space. The existing proof record must be presented accurately:
- The ordinary permutation representation satisfies the braid relations but is not faithful for n ≥ 3.
- The recorded XOR shear and add-mod shear candidates fail the adjacent braid relation in the supplied counterexamples; they are not general braid actions.
- Formal Proof V3 was rejected by outside review on all five examined checkpoints.
- The V5 bijectivity/group-action framing failed because idempotent evidence-set union is not injective.
- V6 reframes the construction as a positive monoid action into endomorphisms, not a group action by automorphisms. The filed 5/5 fix checks and 500+ random-context results are locally reported and bounded (word-length cap 16); independent review is still required.

**TES** (Topological Execution Signature) is a proposed canonical summary of authorized route/crossing classes. **ETH** (Exact Trace Hash) identifies the exact execution history. TES is not a digital signature and is not proof of correct execution unless bound to verified evidence. Simple fingerprints, permutation, exponent sum, or an incomplete invariant must not be presented as a complete braid-equivalence engine. The proposed next step is a proven word-equality procedure such as Garside normal forms, followed by held-out adversarial comparisons against canonical DAG hashes and event traces. TES and ETH are not implemented in the current BCT Computer increment.

The BCT research decision rule remains: compare against a conventional event-sourced state machine and graph/DAG design. If BCT does not improve or formally clarify assurance under fair controlled comparison, keep braid as a visualization/governance language rather than claiming a new computational model.

## 14. Clip Brick admission and OASIS integration

OASIS is AVA's operating hub. Applications and capabilities are Clip Bricks. IronLink 3 is the governed link/control plane; Watchdog/Phoenix Patrol is the monitoring and recovery layer; SB688 and its family provide the integrity boundary.

A Clip Brick must be admitted by a versioned contract, not merely installed. Contract fields include:
- brick identity, version, publisher and artifact digest;
- declared capabilities and typed inputs/outputs;
- permissions, dependencies, secrets, network and data requirements;
- CPU/RAM/storage/network/latency/resource limits;
- failure modes and recovery behavior;
- supply-chain metadata/SBOM and signing identity;
- certification scope, expiry and revocation.

Target handshake: discover → authenticate publisher/artifact → verify manifest/schema → resolve compatibility → evaluate permissions → sandbox/stage → run conformance tests → create rollback checkpoint → issue scoped lease → activate → observe → certify or quarantine. A failed step blocks protected activation. This is a design requirement; the current BCT Computer UI does not yet implement a Clip Brick registry, sandbox, lease manager, or admission handshake.

## 15. Historical bounded results and their limits

The BCT Everything document records a local BCT-66 cache benchmark (19 October 2026): 256 objects, 3,000 operations, seed 688, and fault rate 0.002. It reports ARC66 99.8% fast-path behavior on sequential and thrash workloads and detection of all injected faults in the reported small samples; it also reports poor locality/random performance at smaller hot budgets and synthetic latency units. This is a historical local report, not an independent reproduction, and the current BCT Computer repository has not yet reproduced that benchmark. Do not display these figures as live Control Room telemetry or Navy proof.

The same document records Field Engine V5 at 10/10 local unit tests and earlier V4 campaign figures as claimant-reported. The 6,042-case/rollback claims were not independently reproduced in the fact-check record; only a smaller subset was re-run at that time. Field Engine evidence is a separate application track and does not prove BCT's algebra, Linux hardening, or BCT Computer runtime.

## 16. Shared application memory and external witness boundary

The BCT Everything document describes a hybrid app-memory design: application-side identity/authority gating, a shared memory chain persisted in Supabase/Postgres, and local app verification. It also states that the shared payloads were not encrypted before leaving the app and that a service-role/database-access compromise could read or bypass app-side gating. It records that the local witness fix was workspace-tested but not yet live-proven at that document's date, and that the owner-password cross-app write-and-recall proof remained outstanding.

Therefore:
- shared app memory in Supabase is a separate integration from BCT Computer's local COLD store;
- no Supabase payload confidentiality is assumed without an actual encryption design and key management;
- browser code must never receive the service-role key;
- an app-side gate does not prevent direct privileged database writes;
- external anchoring and independent verification remain open until deployed and tested;
- do not describe the cloud memory chain as local-only or the local hash chain as an independent witness.

The current BCT Computer repository does not yet implement a Supabase memory adapter or independent cloud witness.
