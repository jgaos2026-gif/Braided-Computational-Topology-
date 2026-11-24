# BCT Computer: Navy-Relevant Edge Computing Profile

**Status:** Proposed engineering profile for evaluation, not a statement of Navy requirements, endorsement, authorization, or certification.

## Mission problem

BCT Computer is being developed for constrained, heterogeneous computers that must keep useful workloads available when RAM is limited, storage is stressed, networks are intermittent, and data must remain verifiable through failures. These are relevant engineering problems for edge and shipboard computing, but this document does not claim that a Navy program has adopted this architecture.

## Problems this architecture is intended to address

| Engineering problem | BCT/AVA response | Evidence still required |
|---|---|---|
| Limited RAM and competing workloads | AVA workload admission, bounded HOT cache, pressure-aware deferral, WARM/COLD persistence | Same-hardware memory, commit, page-fault, latency, and throughput comparisons |
| Windows/Linux fleet differences | OS-specific telemetry adapters behind one policy and evidence schema | Supported-version matrix and hardware integration tests |
| Intermittent or disconnected links | Local-first operation, durable event queue, delayed authenticated synchronization | Network partition, replay, duplicate, reordering, and reconnect tests |
| Data corruption or unauthorized change | Content hashes, enrolled-root integrity checks, signed checkpoint target, fail-closed verification | Threat model, adversarial tests, independent key/witness design |
| Recovery after partial failure | Staged snapshots, sectional restore, Phoenix validation, operator approval | Power-loss injection, rollback, partial restore, and witness-loss tests |
| AI inference competing with mission workloads | AVA estimates peak working set, reserves capacity, defers optional jobs, releases reconstructible caches | Model-specific peak memory estimates and real inference trials |
| Evidence and audit requirements | Append-only event records, source hashes, checkpoint lineage, portable evidence exports | External signing, independent witness, clock/freshness policy, retention review |
| Safe updates across mixed nodes | Versioned Stitch Brick contracts and staged rollout/rollback | Signed packages, compatibility tests, canary rollout, recovery rehearsal |

## Target architecture

1. **Windows/Linux host adapter:** read-only telemetry and supported OS interfaces. The host OS retains kernel, scheduler, paging, driver, and security authority.
2. **AVA Intelligence:** plans and prioritizes work using measured pressure, task priority, estimated peak memory, deadlines, and offline/connected state. AVA cannot grant itself privileges.
3. **SBT800 Resource Governor:** bounded resource budgets and pressure policy. Observe and recommend first; execution is limited to explicitly enrolled AVA/BCT workloads.
4. **AVA Memory Braid:** AVA selects memory; the candidate is stitched into the braid, loaded into WARM verification pockets, staged on SSD, and passed through certify/verify/validate Möbius gates before HOT RAM admission. Failed candidates are quarantined; COLD retrieval re-enters the same path. VAULT is a separate sealed evidence-anchor tier.
5. **SB689 Admission Gate:** validates identity, scope, freshness, policy, and approval for state-changing requests.
6. **SB690 Transaction Broker:** stages, journals, commits, or rolls back approved operations.
7. **SB688 Integrity/Containment Spine:** verifies enrolled state and records/contains only within authorized scope.
8. **Phoenix Recovery:** selects verified checkpoints, restores affected sections in staging, validates independently, and rejoins only after approval and checks.
9. **SB712 Witness:** independent checkpoint attestation across genuinely separate failure domains. Multiple local labels are not a quorum.
10. **IronLink 3 / OASIS:** governed local control and inter-component messaging. Disconnected operation must not depend on a cloud service.

## Operating modes

- **Connected:** normal local operation; synchronize authenticated evidence and permitted state.
- **Degraded link:** keep local work running within policy; queue outbound events; prevent stale remote instructions from overriding newer local state.
- **Disconnected:** local-only operation; no silent trust downgrade; preserve monotonic local sequence and record that external witness confirmation is unavailable.
- **Recovery:** stop affected promotion; preserve evidence; verify checkpoint freshness and provenance; restore only approved sections; validate before rejoin.

The disconnected mode must be useful without pretending it has independent witness confirmation. If a policy requires an unavailable witness, the protected action remains blocked or enters an explicitly approved degraded mode.

## Memory policy

- AVA intelligence decides what memory is needed next, what remains HOT, what is staged in WARM, and what returns to COLD.
- A candidate must traverse braid -> verification pockets -> SSD -> Möbius certify/verify/validate gates before HOT admission.
- A failed gate quarantines the candidate; no bypass or self-certification.
- COLD retrieval re-enters the same gates; durable COLD data is not automatically trusted.
- VAULT holds sealed evidence anchors separately from memory tiers.
- Reserve an OS headroom floor configurable per hardware profile.
- Assign per-class budgets for AVA reasoning, model runtime, interactive services, background indexing, proof scans, and synchronization.
- Admit work using conservative peak working-set estimates, not model-file size.
- Queue or reduce concurrency before memory pressure becomes critical.
- Never evict original user or mission data as a memory optimization.
- Do not promise that SSD staging makes an oversized model fit in RAM.

## Security and deployment boundary

This prototype is not approved for classified, controlled unclassified, operational technology, weapons, navigation, safety-of-life, or mission-critical networks. Before any such use, the system would need an approved threat model, secure boot and update integration, key management, independent security assessment, access control, audit/retention policy, vulnerability process, platform compatibility review, and all applicable government authorization and accreditation. No Navy endorsement or ATO is implied.

## Minimum acceptance program

1. Windows 11 and supported Windows Server builds; supported Linux distributions and kernels.
2. Memory profiles at 4 GB, 8 GB, 16 GB, and target mission hardware.
3. Same workload with governor disabled/enabled: available RAM, commit, page faults/swap, CPU, disk I/O, p50/p95 task latency, throughput, and hangs.
4. 24-hour and 7-day endurance with bounded memory, log rotation, and restart recovery.
5. Network partition, delayed/replayed messages, duplicate delivery, reordering, clock drift, and reconnect.
6. Cold-object corruption, warm-cache corruption, interrupted transfer, database recovery, power-loss simulation, and rollback.
7. Witness unavailable, stale, disagreeing, or compromised; no automatic quorum downgrade.
8. AVA crash while tasks are reserved; reservations must be reconciled before new work is admitted.
9. Operator stop, least privilege, and no side effects outside enrolled workload scope.
10. Independent red-team and platform security review before any operational claim.

## Current implementation boundary

The current feature branch provides host memory sampling, recommendations, conservative AVA task admission, bounded AVA cache, and an explicit HOT/WARM/COLD BraidStore API. It does not yet implement cgroups v2, Windows Job Objects, automatic dependency-aware tier scheduling, distributed witnesses, offline authenticated synchronization, or Navy deployment controls. Those remain release gates, not implied features.


## Navy DON27BZ02-NV010: primary problem mapping

The Navy topic's central work is automated Linux attack-surface reduction and hardening: inventory software/services/dependencies; determine what is unnecessary against a mission profile; remove/disable only approved components; harden what remains; regression-test mission functions; produce before/after scoring and penetration-test evidence; retain baselines, drift detection, and controlled rollback.

The current BCT Computer code includes read-only package/service inventory and profile review only. Automated dependency analysis, approved removal/disablement, Linux hardening, mission regression, defensible security scoring, and penetration testing remain unimplemented. BCT integrity, evidence, memory, and recovery are differentiators around that central deliverable, not substitutes for it.
