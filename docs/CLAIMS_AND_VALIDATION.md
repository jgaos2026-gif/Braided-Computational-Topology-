# BCT Computer Claims and Validation Register

This register distinguishes implemented behavior, architectural intent, and unproven targets. A roadmap item or passing documentation check is not evidence that a capability is implemented.

| Claim | Current status | Evidence required before stronger claim |
|---|---|---|
| Runs on top of Windows | Product boundary/design | Supported Windows integration tests |
| Lower memory pressure | AVA-side workload admission and bounded reconstructible caches are implemented in a prototype; host-level memory control is not implemented and reduction is unmeasured | Repeated same-machine baseline comparison of RAM, commit, page faults/swap, CPU, disk latency, task throughput, and application responsiveness |
| Fewer freezes / improved responsiveness | Unproven target | Long-duration controlled workload trials with hangs, latency distributions, and failure counts |
| HOT/WARM/COLD data placement | Explicit BraidStore API now provides bounded HOT cache, bounded WARM SSD cache, and content-addressed COLD files for AVA-owned values; no transparent migration or dependency-aware scheduler | Transactional tier movement, dependency tests, interrupted-transfer recovery, adversarial storage tests, and measured performance |
| Better data integrity | Limited reference prototype | Adversarial mutation, path traversal, symlink/reparse-point, concurrency, crash, and Windows integration tests |
| Independently authenticated evidence | Not implemented; local hash chain only | Signed checkpoints, protected signing keys, external witness, freshness/rollback tests |
| Transactional snapshots | Not implemented; current snapshot path is not fully transactional | Crash/fault injection proving incomplete generations are never accepted |
| Protected baseline history | Not implemented; re-enrollment needs authorization/versioning | Unauthorized re-enrollment rejection and auditable version/rollback tests |
| Quarantine containment | Evidence-copy behavior only; original is not isolated | Separate enforcement mechanism and tests proving access is restricted within authorized scope |
| Self-healing | Narrow, operator-approved file restore only | Fault injection, independent recovery-source verification, sectional validation, approval gates, and rollback tests |
| Independent SB712 quorum | Architecture proposal only | Separate identities/failure domains, witness compromise/unavailability/conflict tests |
| AVA authority separation | Architecture proposal only | Authenticated requests, SB689 policy enforcement, SB690 transaction checks, least-privilege tests |
| Interactive Control/Proof/Braid Rooms | Starter CLI launchers only | Authenticated local service, role checks, audit trail, stale-data behavior, emergency stop |
| Protection from hackers | Not established | Threat model, penetration test, Windows hardening review, independent security audit |
| Zero data loss | Not claimed | Defined failure model and durability testing; absolute zero loss cannot be guaranteed |

## Required evidence discipline

- State the exact commit SHA, runtime version, OS build, hardware, workload, command, and test timestamps.
- Preserve raw output and artifact digests.
- Publish failures, skipped tests, inconclusive results, and known limitations.
- Do not convert simulated pressure into a Windows memory-management claim.
- Do not convert a hash-chain test into a claim of protection against a privileged attacker.
- Do not convert a quarantine copy into a claim that the original file was isolated.
- Do not convert multiple local copies or repeated checks into an independent quorum.
- Do not claim performance improvement without same-machine, same-workload repeated comparisons.

Use precise language: “prototype,” “designed to,” and “measured in this environment.” Never present roadmap work as implemented or claim unhackable, no freezes, or zero data loss.


## 2026-11-21 implementation increment

- AVA memory candidate pipeline: implemented as a local reference; certification currently checks metadata completeness only, not cryptographic signatures.
- Three-room dashboard: implemented as a read-only loopback UI; 66-strand topology is static, not live strand-level telemetry.
- Linux package/service inventory: implemented read-only; profile score is not a security score and no removal is performed.
- Supabase evidence mirror: code and SQL migration added; live credentials, schema application, and remote sync remain unverified.
- GitHub Actions: expanded to Windows/Linux and Python 3.12/3.14 matrix; actual workflow result must be checked after commit.


## 2026-11-21 integration increment

| Capability | Current status | Boundary |
|---|---|---|
| AVA memory braid | New local `MemoryBraid` prototype: COLD object persistence, SSD verification pockets, distinct certify/verify/validate gates, fail-closed HOT admission, quarantine, and event ledger | Certify uses caller-supplied HMAC key; not an independent signature, witness, full AVA selection engine, or multi-process memory service |
| Linux platform inventory | Read-only package, systemd unit-file, and listening-socket inventory | Host command availability/permissions affect completeness; collection errors must remain visible |
| Linux hardening assessment | Explicit policy compliance score and non-executing dependency-review plan | Not a universal security score; no package removal, service disabling, or penetration test |
| Three-room web console | Static Control/Proof/Braid UI and loopback JSON API | Control telemetry is host-sourced; Proof ledger is local hash-chain evidence; Braid is structural until event-linked strand IDs exist |
| Fault injection | Isolated staged-memory corruption test checks failed verification, quarantine, and zero HOT admission | Does not prove physical SSD, kernel, independent witness, or production Linux recovery |
| Vercel | Static deployment configuration and frontend source added | No Vercel project connection, deployment URL, or production build verification until provider connection and deployment succeed |
| Navy Linux hardening topic | Initial inventory and policy assessment code added | Automated removal, mission dependency inference, full hardening, scoring validation, and penetration testing remain open implementation and test gates |



## BCT research and historical benchmark boundaries

- Formal Proof V3 was rejected by outside review on all five examined checkpoints. The V5 group/bijection framing was invalid because idempotent set-union is not injective. V6 reframes the construction as a positive monoid action into endomorphisms; its filed 5/5 checks and 500+ randomized contexts are bounded local reports (word length capped at 16) and require independent mathematical review.
- The ordinary permutation representation satisfies braid relations but is not faithful for n ≥ 3. The recorded XOR and add-mod shear candidates fail the adjacent braid relation in counterexamples and must not be called general braid actions.
- The BCT Everything document reports a local ARC66 benchmark from 19 October 2026 (256 objects, 3,000 operations, seed 688, fault rate 0.002). Its 99.8% fast-path and small-sample fault-detection claims are historical local results with synthetic latency units, not independently reproduced by this repository increment.
- Field Engine V5's 10/10 unit-test result and V4's 6,042-case/rollback campaign are separate application results. The latter is claimant-reported in the fact-check record; only a smaller subset was re-run there. They do not prove the BCT Computer runtime, Linux hardening, or the BCT algebra.
- TES (Topological Execution Signature) and ETH (Exact Trace Hash) remain proposed concepts. TES is not a digital signature or proof of correct execution unless bound to verified evidence. Neither is implemented in this repository increment.
- The AVA Braided Mind (66 strands / 22 triads), the T-66 flux-tube illustration (6 × 11), and the BCT-66 cache topology (54 + 9 + 3) are separate 66-count descriptions until their mapping is formally defined.

