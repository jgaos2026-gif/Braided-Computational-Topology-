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

