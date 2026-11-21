# JGA Component Identifier Registry

**Registry version:** 1.0-draft  
**Status:** Provisional architecture authority; code migration is not yet complete  
**Owner:** JGA Enterprises  
**Last reconciled:** 2026-11-20

This registry prevents one SB number from naming different components in different repositories. A component number is an identity, not a marketing label. Implementations must not silently redefine it.

## Canonical functional assignments

| Identifier | Canonical name | Responsibility | Current implementation status |
|---|---|---|---|
| SB670 | Evidence Ledger | Append-only event records, hash chaining, evidence export | Local hash-chain prototypes exist; not independently authenticated |
| SB688 | Integrity and Containment Spine | Integrity policy, scoped fail-closed containment, trust-state enforcement | Multiple prototypes exist; containment is not uniformly enforced |
| SB689 | Admission and Verification Gate | Authenticate/validate operation identity, scope, policy, freshness, and authorization before crossing | Architecture contract; repository names and APIs still need reconciliation |
| SB690 | Transaction Broker | Journaled, staged, approval-aware commit/rollback of admitted operations | Architecture contract; implementation coverage must be audited |
| SB712 | Triad X3 / Independent Witness Quorum | Three separately identified witness roles/failure domains for checkpoint agreement and trust promotion | Architecture target; not an independent quorum until identities, keys, storage, and failure domains are separate and tested |
| SBT800 | Resource Governor | Observe, recommend, and optionally control only explicitly enrolled BCT workloads | Current systems mainly observe/classify pressure; system-wide RAM management is not implemented |

## Unnumbered functional components

- **Memory Braid:** HOT/RAM, WARM/SSD staging, COLD/persistent content-addressed storage. This is a storage and workload-placement subsystem, not SB712.
- **Phoenix:** recovery coordinator and sectional restore workflow. It cannot authenticate its own recovery source.
- **IronLink 3:** governed health/control transport. It is not an unrestricted message bus.
- **AVA:** OASIS coordinator. AVA cannot grant itself authority or bypass admission, transaction, integrity, or witness gates.
- **Watchdog / Patrol:** observation and incident recording. Observation is not containment.
- **Pavilion Proof Room:** independent verification surface. A separate screen or process is not an independent trust domain unless its identity, keys, and data source are independently controlled.
- **Clip Bricks:** applications that use the foundation; turning a Clip Brick off retires it to the corridor and does not delete it.

## Known legacy conflicts

| Repository / artifact | Legacy label or behavior | Required treatment |
|---|---|---|
| OASIS README | SB712 = Memory Braid | Legacy conflict. Memory Braid is unnumbered; SB712 is reserved for Triad X3 witness quorum |
| OASIS README and runtime | SB689 = Stitchbridge | Legacy label. Stitchbridge is a governed crossing/interface; admission authority belongs to SB689 |
| OASIS checkpoint flow | “Certified” based on local repeated hash checks | Not independent certification. Treat as locally hash-checked until a protected signature and independent witness are implemented |
| Older SB688 / SB689 repositories | Historical names and APIs may differ | Preserve history; add explicit version and migration mapping rather than rewriting old evidence |
| BCT Computer claims | Local hash chain described near broader proof language | Hash chaining detects ordinary edits against a trusted head; it does not authenticate against an attacker able to rewrite the full state directory |

## Compatibility and migration rules

1. Never reuse an identifier for a different responsibility.
2. Every component contract must declare identifier, canonical_name, contract_version, implementation_version, status, and supersedes.
3. Legacy names remain readable in historical evidence; new writes use canonical names.
4. A migration must include a mapping table, compatibility tests, and a deprecation notice.
5. A repository name, README, dashboard label, or passing unit test does not establish that the component is implemented.
6. SB712 quorum claims require separate witness identities and keys, separate failure domains, freshness/rollback protection, and compromise/unavailability/disagreement tests.
7. A hash, HMAC key, or certificate stored under the same administrator-writable state directory is not an independent witness.
8. Do not claim formal BCT proof, security certification, military certification, or external validation without the corresponding independent evidence.

## Release gate

Before a public or customer-facing OASIS/BCT release:
- scan all repositories for SB670, SB688, SB689, SB690, SB712, and SBT800 labels;
- reconcile every active code contract and UI label to this registry;
- document historical aliases without rewriting prior ledger records;
- run cross-repository contract tests;
- publish a migration report listing unresolved conflicts.

Until that migration is complete, runtime displays should show the functional component name and mark conflicting SB identifiers as **legacy / unresolved** rather than silently choosing a number.
