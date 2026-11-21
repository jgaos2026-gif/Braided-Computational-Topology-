# BCT Computer Claims and Validation Register

This register distinguishes implemented behavior, architectural intent, and unproven targets. A roadmap item or passing documentation check is not evidence that a capability is implemented.

| Claim | Current status | Evidence required before stronger claim |
|---|---|---|
| Runs on top of Windows | Product boundary/design | Supported Windows integration tests |
| Lower memory pressure | Research target; no Resource Governor control validated | Repeated same-machine baseline comparison of RAM, commit, page faults, CPU, disk latency, and application responsiveness |
| Fewer freezes / improved responsiveness | Unproven target | Long-duration controlled workload trials with hangs, latency distributions, and failure counts |
| HOT/WARM/COLD data placement | Policy description only; automatic scheduler not implemented | Transactional tier movement, dependency tests, interrupted-transfer recovery, and measured performance |
| Better data integrity | Limited reference prototype | Adversarial mutation, path traversal, symlink/reparse-point, concurrency, crash, and Windows integration tests |
| Independently authenticated evidence | Not implemented; local hash chain plus local HMAC key in repair branch is not an independent trust domain | Protected signing keys, external witness, freshness/rollback tests |
| Transactional snapshots | Repair branch stages generations and verifies content before promotion; local HMAC attestation is outside snapshot payload directory | Run regression suite and crash/fault injection; external witness and separate key failure domain remain unimplemented |
| Protected baseline history | Repair branch adds explicit approval, mandatory reason, prior-manifest retention, and ledger event; not yet test-run | Run regression suite; add protected key/ACL and rollback tests before claiming resistance to state-directory compromise |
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
