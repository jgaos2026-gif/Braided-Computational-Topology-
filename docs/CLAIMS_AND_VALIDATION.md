# BCT Computer Claims and Validation Register

This register distinguishes implemented behavior, architectural intent, and unproven targets. A roadmap item or passing documentation check is not evidence that a capability is implemented.

| Claim | Current status | Evidence required before stronger claim |
|---|---|---|
| Cross-platform Windows/Linux user-mode runtime | Windows runtime prototype; Linux inventory/telemetry prototype; no kernel authority | Supported OS/distro/kernel matrix and hardware integration tests |
| Lower memory pressure | AVA-side workload admission and bounded reconstructible caches are implemented in a prototype; host-level memory control is not implemented and reduction is unmeasured | Repeated same-machine baseline comparison of RAM, commit, page faults/swap, CPU, disk latency, task throughput, and application responsiveness |
| Fewer freezes / improved responsiveness | Unproven target | Long-duration controlled workload trials with hangs, latency distributions, and failure counts |
| AVA memory braid admission | Local reference stages candidates in WARM SSD pockets, runs certify/verify/validate, quarantines failures, admits all-pass candidates to process-local HOT, persists COLD, and records gate decisions in a local hash chain. Supabase shared-memory client code added; no live sync verified. | Cryptographic certification, independent witness, AVA selection integration, bounded HOT scheduler, Supabase migration/live sync tests, interrupted-transfer and concurrency tests |
| Better data integrity | Limited reference prototype | Adversarial mutation, path traversal, symlink/reparse-point, concurrency, crash, and Windows integration tests |
| Independently authenticated evidence | Local hash-chain ledgers are now process-locked across threads/processes; no signing key or external witness | Signed checkpoints, protected signing keys, external witness, freshness/rollback tests |
| Transactional snapshots | Not implemented; current snapshot path is not fully transactional | Crash/fault injection proving incomplete generations are never accepted |
| Protected baseline history | Not implemented; re-enrollment needs authorization/versioning | Unauthorized re-enrollment rejection and auditable version/rollback tests |
| Quarantine containment | Evidence-copy behavior only; original is not isolated | Separate enforcement mechanism and tests proving access is restricted within authorized scope |
| Self-healing | Narrow, operator-approved file restore only | Fault injection, independent recovery-source verification, sectional validation, approval gates, and rollback tests |
| Independent SB712 quorum | Architecture proposal only | Separate identities/failure domains, witness compromise/unavailability/conflict tests |
| AVA authority separation | Architecture proposal only | Authenticated requests, SB689 policy enforcement, SB690 transaction checks, least-privilege tests |
| Interactive Control/Proof/Braid Rooms | Read-only loopback dashboard implemented with one state response, verified local event ledgers, and static topology reference. Not yet a full authenticated interactive runtime; BCT-66 drawing is static. | Authenticated local service, live runtime event bus, role checks, authorized controls, fault injection, stale-data behavior, emergency stop |
| Post-quantum cryptographic primitives | FIPS 204 ML-DSA-65 + Ed25519 mandatory dual signatures; FIPS 203 ML-KEM-768 + HKDF-SHA-256 + AES-256-GCM envelope API; downgrade checks and unit tests added. Not yet wired through all components; no FIPS 140 validation or independent interoperability test. | Actual CI run, end-to-end signed ledger/checkpoint/memory integrations, protected key custody, rotation/revocation, replay tests, independent implementation interoperability, and security audit. |\n| Protection from hackers | Not established | Threat model, penetration test, Windows hardening review, independent security audit |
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


- Linux profile assessment is read-only; its score is explicitly profile alignment, not security effectiveness. Package removal, dependency resolution, host hardening, mission regression, and penetration testing remain unimplemented.
- The Supabase AVA memory adapter uses the existing ava schema and a database-locked cursor snapshot RPC; client code checks entry IDs/hashes and a local prior-head ledger before archiving to COLD. Live credentials, migration application, and live database verification are not confirmed.
- Phoenix Patrol / Offline Trio full runtime, 5-minute sectional scheduler, 15-minute rotating scan, emergency capsules, and independent SB712 quorum remain unimplemented.
- GitHub Actions Windows/Linux × Python 3.12/3.14 jobs were created. The earlier run failed before job steps because no runner was assigned. A new run after dependency/PQC changes is required; no CI test result is available until steps execute and finish.


- The Supabase AVA memory adapter uses the existing ava schema and cursor RPC migration. Live credentials, migration application, and live database verification are not confirmed.
- Phoenix Patrol / Offline Trio full runtime, 5-minute sectional scheduler, 15-minute rotating scan, emergency capsules, and independent SB712 quorum remain unimplemented.
- GitHub Actions Windows/Linux × Python 3.12/3.14 jobs were created, but the attempted run failed before any job steps because no runner was assigned. No CI test result is available; do not report a pass.
