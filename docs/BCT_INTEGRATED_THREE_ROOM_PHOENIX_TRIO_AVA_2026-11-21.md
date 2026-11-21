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

## 8. HOT/WARM/COLD resource management

- **HOT:** bounded active working set/cache in RAM.
- **WARM:** staged dependencies, indexes, and intermediate data on SSD.
- **COLD:** persistent content-addressed objects, manifests, snapshots, and recovery history on SSD and/or independent protected media.

The Resource Governor measures pressure and applies only scoped, policy-authorized actions to BCT-owned or explicitly enrolled workloads. SSD staging is not RAM. Do not claim system-wide memory reclamation or guaranteed elimination of freezes without measured OS-specific implementation and workload testing.

Required benchmarks: peak/average RAM, commit/paging, CPU, disk I/O/latency, application responsiveness, deadline misses, scan overhead, recovery overhead, and failure behavior under memory pressure. Compare same hardware, OS, workload, and duration.

## 9. AVA Digital Organism

AVA is the intelligence and orchestration layer within the BCT/OASIS environment, not an unrestricted administrator and not a substitute for independent verification.

- SB688 integrity controls protect memory records, provenance, and governed state transitions.
- HOT/WARM/COLD memory follows explicit tiering and bounded resource policy.
- Memory records distinguish verified facts, source-backed observations, inference, unknowns, conflicts, and superseded information.
- Each significant answer/action can expose source provenance, retrieved memory references, inference status, authorization decision, tool request, and observed result.
- AVA must not silently promote inference to fact, rewrite its own trust policy, authorize its own privilege escalation, or self-certify recovery.
- When evidence is missing, stale, or contradictory, AVA reports uncertainty and blocks actions requiring stronger assurance.
- Model changes are versioned and evaluated; model output remains untrusted input until checked against policy and evidence.
- Human approval remains required for consequential actions unless a narrowly scoped, tested policy explicitly authorizes automation.

The goal is strong resistance to memory corruption, unsupported assertions, and untracked behavioral drift. Do not promise that any language model can never hallucinate.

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
