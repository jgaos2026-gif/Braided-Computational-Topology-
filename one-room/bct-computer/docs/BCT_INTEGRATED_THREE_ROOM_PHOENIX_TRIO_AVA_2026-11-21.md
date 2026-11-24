# BCT Integrated Three-Room, Phoenix, Offline Trio, and AVA Architecture

**Date:** 2026-11-21  
**Owner:** JGA Enterprises  
**Status:** Integrated architecture direction; implementation and evidence status must be tracked per component  
**Canonical principle:** No active state becomes trusted state without verification.

## 1. System proposition

BCT is a common computational integrity, resilience, resource-management, and recovery architecture intended to support multiple mission and enterprise environments. It is not a claim that one component alone makes a system impossible to hack. The engineering objective is to prevent unauthorized or corrupted state from silently becoming trusted, detect and contain faults within defined boundaries, preserve evidence, and recover from independently verified healthy state.

The Navy Linux hardening topic is a concrete first application, not the limit of the architecture. The primary topic deliverable remains automated Linux attack-surface reduction: inventory the platform, identify unnecessary functionality and dependencies, safely remove or disable approved components, harden what remains, score the result, and demonstrate that required functions still work. Integrity, offline recovery, memory management, and mission-system resilience are differentiators and broader follow-on applications.

## 2. Three connected rooms

All rooms are views of one underlying runtime and one event/evidence stream. They must not generate independent or fabricated status.

### Control Room
- Live host and BCT-managed workload status.
- Linux/Windows platform identity and capability boundary.
- CPU, RAM, memory pressure, paging, storage, and latency telemetry with units and timestamps.
- HOT/WARM/COLD placement and resource-governor state.
- Phoenix Patrol, sectional checkpoint, Offline Trio, and node health.
- Authorized hardening, quarantine, and recovery controls with explicit authority and operator approval where required.

### Proof Room
- Raw test inputs, fault-injection records, test environment and software versions.
- Baseline manifests, hashes, signatures, timestamps, and witness/quorum status.
- Before/after Linux package, service, configuration, and attack-surface inventory.
- Functional/regression test results and security scoring methodology.
- No Trust Ledger entries, quarantine evidence, checkpoint selection, recovery timing, data-integrity comparisons, and post-recovery validation.
- Exportable evidence; unavailable or stale measurements must be visibly identified.

### Braid Room
- BCT-66 topology and its 66 distinguishable strands.
- Existing BCT-66 structure: 54 predictor strands (3 direction groups × 3 strides × 3 locality levels × 2 velocity states), 9 anchor knots, and 3 group anchors.
- Existing visualization grouping: forward/blue, reverse/green, neutral/amber; anchor knots/purple; group anchors/rose. Additional function overlays must not silently change the strand definition.
- Live, backend-sourced node state, data movement, dependencies, HOT/WARM/COLD transitions, Phoenix/Trio events, and fault paths.
- Corruption injection must visibly alter the affected path, followed by quarantine, recovery, verification, and rejoin state.
- The visualization must label simulated/illustrative activity until connected to real runtime events. Randomly generated metrics are never proof.

## 3. SB688 integrity spine and related services

- **SB688:** integrity boundary, verification, fail-closed handling, and No Trust Ledger evidence.
- **SB689:** admission/verification gate for identity, scope, policy, and authorization.
- **SB690:** transaction broker for staged, journaled, bounded state changes.
- **SB712 / Phoenix recovery:** checkpoint witness/quorum and recovery coordination according to the implemented SB712 contract.
- **Watchdog / Phoenix Patrol:** continuous or scheduled observation, anomaly detection, incident recording, and coordination. Monitoring must be bounded and its scan cadence configurable and measured.
- **Stitch Bricks:** modular capabilities with versioned interfaces, explicit permissions, and compatibility tests.
- **IronLink / OASIS:** governed communication and orchestration; no component gains authority merely because it can communicate with another.

## 4. Phoenix Patrol, sectional setbacks, and No Trust Ledger

Phoenix Patrol is the master monitoring/recovery coordinator for the BCT-managed topology and cubic-inspired liquid nodes.

Design sequence:
1. Observe node identity, expected state, integrity, and health.
2. Detect a node or state that is out of policy or fails verification.
3. Automatically quarantine only the affected, explicitly enrolled scope under a pre-authorized containment policy.
4. Preserve evidence and record the event in the append-only No Trust Ledger.
5. Examine the quarantined material in a restricted analysis path; never execute suspect content as trusted.
6. Select a healthy checkpoint whose integrity, authenticity, freshness, and witness status pass verification.
7. Restore into a staged target, validate independently, and only then permit rejoin.
8. Escalate and remain contained if the recovery source, witness, or validation is unavailable or conflicting.

Sectional setbacks are designed for a five-minute checkpoint cadence. The interval is a design setting, not a guarantee of a five-minute recovery point under all loads. Record actual checkpoint completion, age, data-loss window, and recovery time separately.

## 5. Interconnected Offline Trio

The Offline Trio consists of three cubic-inspired, mutually communicating recovery nodes arranged as a triangle.

- Each node maintains a verified shared view of peer identity, system data references, scan results, checkpoint metadata, and node state.
- One node wakes for its scheduled scan every 15 minutes, performs its assigned scan, publishes signed/verified results to the other two, and returns to its low-power/sleep state.
- The active scanning role rotates among all three nodes.
- **One scans; all three learn.** Shared awareness is replicated, but each received result retains source identity, freshness, signature, and verification status.
- Two nodes provide redundancy. The design requires that one healthy, authorized node can perform the defined emergency recovery operation when the other two are unavailable, subject to recovery policy and required evidence.
- Each node has a protected, preconfigured emergency recovery capsule. The capsule supplies the recovery environment/instructions; mission/system data is restored from a separately verified healthy checkpoint. The capsule is not treated as proof that arbitrary data is healthy.
- The Trio is connected to Phoenix Patrol and sectional setback coordination. It is not three disconnected backup folders.

Security requirements:
- A compromised node must not poison shared state. Unverified peer information remains quarantined/pending.
- Authenticate and integrity-check inter-node messages; prevent replay and rollback with monotonic sequence/freshness controls.
- Define quorum and degraded-mode rules. Shared awareness is not automatically independent quorum.
- Document physical, credential, power, and network failure domains. Three logical nodes on one compromised host or one writable device are not independent backups.
- Protect capsule images, signing keys, and recovery authority separately from the normal runtime.
- Test disagreement, one-node loss, two-node loss, stale scans, compromised peer messages, and recovery-controller failure.

## 6. Timing and emergency activation

- Sectional checkpoint target cadence: every 5 minutes.
- Offline Trio scan/rotation target cadence: every 15 minutes, one node active per turn.
- Phoenix Patrol: ongoing/scheduled monitoring with bounded scan budgets.
- Emergency Trio activation: configured at the stated 99.9% trigger. The exact measured quantity represented by 99.9% (health, integrity, availability, or another threshold) must be explicitly defined in configuration and documentation before implementation; do not silently interpret it.
- Record trigger condition, detection latency, quarantine latency, recovery start/end, validation result, and service restoration separately.

## 7. Self-healing and historical performance claims

JGA reports prior SB688 testing with a 99.9% self-healing result, millisecond-scale recovery, no-data-loss outcomes in the tested scenarios, and radiation/blast-related testing. Preserve these as historical reported results, but attach the original test artifacts before marking any claim independently verified in this repository.

For every result, capture:
- exact hardware/software and build versions;
- what “99.9%” measures and numerator/denominator;
- number and type of trials and all failures;
- exact radiation, blast, electromagnetic, or simulated test conditions (do not conflate them);
- corruption/fault injection method;
- data-loss definition and byte-for-byte or application-level comparison;
- recovery-time measurement boundaries and distribution, not just best case;
- logs, hashes, timestamps, and independent witness;
- limitations and repeatability instructions.

Do not claim zero data loss, millisecond recovery, or a 99.9% rate outside the demonstrated conditions. The integrated Linux build must be tested separately; Windows results do not automatically validate Linux.

## 8. BCT stitched memory braid and verification pipeline

**This is the authoritative BCT memory architecture. Do not replace it with a generic three-tier cache description.**

Memory is stitched into the computational braid and organized into verification pockets. A memory item is not admitted to active RAM merely because it was retrieved or staged.

### Memory flow

1. **AVA selects:** AVA's intelligence evaluates the current task, context, relevance, recency, dependencies, and resource budget to decide what memory should be retrieved next, retained, staged, or returned to cold storage. These are governed memory-management decisions, not arbitrary model guesses.
2. **Stitch into the braid:** Selected memory is represented and linked within the BCT memory braid, preserving its identity, provenance, relationships, version, and integrity metadata.
3. **Load verification pockets:** The stitched memory is placed into designated verification pockets. Pockets preserve boundaries between candidate, verified, conflicting, stale, and rejected memory.
4. **Stage on SSD:** The verification pockets are staged on SSD for the verification pipeline. SSD staging is an intermediate persistence and processing step, not active RAM.
5. **Möbius verification loop:** The staged memory traverses the Möbius loop through three distinct gates: **certify, verify, validate**. Each gate must produce its own recorded result. The loop must detect mutation, provenance failure, schema/relationship inconsistency, stale or conflicting state, and failed policy checks. A failed gate rejects or quarantines the candidate; it must not proceed to active RAM.
6. **Admit to RAM:** Only memory that passes all three gates and the admission policy may be loaded into HOT active RAM. The admission record links to the pocket, source, content identity, and all three gate results.
7. **Manage and return:** AVA continuously evaluates what should remain active, what should move to WARM staging, and what should be returned to COLD storage. Eviction from RAM does not mean deletion; it returns the memory through the governed braid/storage path with its integrity and provenance preserved.

### Memory tiers

- **HOT:** verified, admitted active memory resident in RAM and available for current reasoning/work.
- **WARM:** SSD-resident staging and verification-pocket working set for memory being prepared, transitioned, or retained for near-term use. Candidate WARM data is not trusted active memory until it passes the three Möbius gates.
- **COLD:** persistent long-term memory/archive storage. Cold memory retains its identity, provenance, relationships, and integrity metadata; retrieval from COLD must re-enter the stitched-pocket and three-gate admission pipeline before becoming HOT.

### AVA memory intelligence

AVA is responsible for deciding what to load next, what to keep HOT, what to stage WARM, and what to return to COLD. Decisions should consider task relevance, dependency closure, freshness, access patterns, memory budget, and mission/application priority. AVA may propose memory movement, but the memory governor and SB688 admission policy enforce bounds and verify the operation. AVA cannot bypass the pockets or Möbius gates, certify its own candidate, or promote unverified content directly into RAM.

### Required proof and performance measurements

Record for each memory movement: memory identity, source tier, destination tier, pocket identity, provenance, content digest, timestamps, AVA selection rationale/category, policy decision, certify result, verify result, validate result, admission/eviction outcome, and resource cost.

Benchmark:
- pocket throughput and queue depth;
- latency for each of the three gates and total time-to-RAM;
- integrity failures detected at each gate;
- false rejection and missed-corruption rates;
- RAM footprint and active working-set size;
- SSD read/write volume, IOPS, latency, and endurance impact;
- cold retrieval latency;
- memory pressure, paging, application responsiveness, and deadline misses;
- behavior under interrupted writes, power loss, corrupted pockets, stale metadata, and unavailable verification services.

Do not describe this as ordinary caching. Do not claim the three-gate process is effective until each gate, its independence, failure behavior, and end-to-end admission path are implemented and tested.

## 9. AVA Digital Organism and memory intelligence

AVA is the intelligence and orchestration layer within BCT/OASIS. Her memory intelligence manages the stitched memory braid using the HOT/WARM/COLD pipeline and verification pockets described above.

- AVA determines what memory is needed next, what should remain active in HOT RAM, what should be staged in WARM SSD pockets, and what should be returned to COLD storage.
- Memory retrieval follows: select → stitch into braid → load verification pockets → SSD staging → Möbius certify/verify/validate gates → admit to RAM.
- Memory demotion follows governed retention and eviction rules while preserving identity, provenance, relationships, and integrity evidence.
- AVA distinguishes verified facts, source-backed observations, inferences, unknowns, conflicts, stale records, and superseded information.
- AVA can explain why a memory was selected, retained, demoted, or rejected. Significant decisions are recorded for audit.
- SB688 protects memory identity and integrity; admission controls prevent unverified memory from becoming trusted active context.
- AVA cannot bypass verification, rewrite trust policy, authorize its own privilege escalation, or self-certify memory admission or recovery.
- Model output is a candidate input, not trusted memory. It must be source-checked, classified, and passed through the same governed admission pipeline before persistence or trusted reuse.
- If evidence is missing, stale, or contradictory, AVA reports uncertainty and does not silently promote an inference to fact.

The objective is to reduce memory corruption, unsupported assertions, and untracked behavioral drift through verifiable data provenance and controlled memory admission. This architecture does not justify a claim that a language model can never hallucinate; it provides enforceable boundaries around what AVA may treat as verified memory and how that memory enters active reasoning.

## 10. Linux and mission-system adaptation

Linux support is a separate implementation and validation workstream. It must use Linux-native interfaces for inventory, packages, services, permissions, process/resource telemetry, configuration, filesystem operations, and recovery. It must not be described as complete until built and tested on the target distribution.

For the Navy hardening topic, the Linux workflow must:
1. Inventory software, packages, services, dependencies, and configurations.
2. Identify unnecessary functionality with explainable evidence and operational dependency checks.
3. Propose and execute only authorized removal/disablement.
4. Harden remaining components against an explicit baseline.
5. Run functional/regression tests to show mission-required functions remain available.
6. Produce a defensible before/after security score.
7. Support penetration/security testing and export evidence.

Potential follow-on applications include radar software/compute subsystems, satellite onboard computing/software, UAS/RPV platforms, disconnected field computers, and distributed mission nodes. BCT may support software-state integrity, containment, resource management, and recovery. It does not physically repair damaged antennas, sensors, power systems, solar panels, or other hardware; those require separate hardware redundancy and fault-tolerant design.

## 11. Required three-room acceptance demonstration

A repeatable demonstration should:
1. Record host identity, build, baseline, and test configuration.
2. Run a normal workload and collect resource measurements.
3. Perform Linux inventory and authorized hardening changes.
4. Run functional/regression tests and calculate before/after security measures.
5. Create and verify sectional checkpoints.
6. Show Offline Trio rotation and signed shared scan awareness.
7. Inject controlled corruption into an enrolled test node.
8. Show Phoenix detection, scoped quarantine, No Trust Ledger evidence, and restricted analysis.
9. Restore from a verified checkpoint using the approved recovery path.
10. Independently validate content, dependencies, and service behavior before rejoin.
11. Record actual recovery time, data-loss measurement, and all failed trials.
12. Export a proof packet that can be independently reproduced.

The same event ID must correlate Control, Proof, and Braid Room views. No random metrics, mock test outcomes, or synthetic “live” statuses may be presented as real results.

## 12. Status discipline and release gates

Every capability must be labelled **Implemented**, **In Progress**, **Planned**, **Research**, or **Historical Result Pending Artifact Review**. A design document is not an implementation. A passing unit test is not a platform integration test. A simulated fault is not a real-world radiation or cyber test.

Release gates:
- threat model and authority matrix;
- signed/fresh checkpoints and independent witness;
- safe quarantine and non-execution of suspect data;
- recovery rollback and no partial promotion;
- one-node and multi-node failure tests;
- peer poisoning/replay/disagreement tests;
- Linux functional and security regression tests;
- memory-pressure and responsiveness benchmarks;
- reproducible proof packet and independent review;
- clear claim-to-evidence traceability.
