# JGA Repository Integration Map

**Status:** Working integration map; confirm each path and commit before code migration  
**Date:** 2026-11-23  
**Canonical integration host:** `jgaos2026-gif/oasis`  
**BCT engineering and reference-implementation home:** this repository

## 1. Purpose

This document prevents the unified product from becoming a second set of duplicated repositories. It maps the existing JGA work to one intended product architecture while preserving each repository's independent history.

The map is a starting point, not proof that the repositories are synchronized or that their modules are integrated.

## 2. Known repository roles

| Repository | Intended source responsibility | Integration treatment |
|---|---|---|
| `oasis` | OASIS runtime, user installer, Control Room, Supabase migrations, one-system installation orchestration | Primary integration host and deployment coordinator |
| `Braided-Computational-Topology-` | BCT Computer, resource observation, memory braid reference, local integrity/evidence, Watchdog and IronLink prototypes, architecture and tests | BCT runtime and engineering specification source |
| `JGA-Universal-braid` | Canonical Universal Braid identity, envelope, handshake, state machine, and data-movement contract | Protocol authority; do not redefine in OASIS |
| `ava-unified` | AVA orchestration, memory and reflex-related implementation | AVA implementation source; integrate through explicit OASIS contracts |
| `MULTI-INDUSTRY-DATA-INTEGRITY` | Integrity Fabric / Phoenix Triad product and proof work | Candidate source for AI/integrity modules; reconcile exact implementation and test provenance |
| `multi-industry-data-integrity-and-ai-immune-system` | Universal Integrity Fabric and AI immune-system work | Candidate source; compare with the preceding repository before selecting canonical files |
| `sb688-public` | Public SB688 architecture and verifier work | Public reference; identify exact runtime modules before import |
| `sb688` | SB688 dashboard / implementation work | Reconcile with public SB688 and OASIS admission boundaries |
| `sb689` | Sovereign Stitch / admission boundary work | Map executable code and tests to the OASIS admission contract |
| `resilience-console-sb688` | Monitoring, evidence, resilience console | Integrate as a Clip Brick or control-room view, not as a second authority source |
| `Sovereign-Stitch-JGA` | Earlier enterprise OS and modular architecture | Historical/reference material unless a specific maintained implementation is selected |
| `talent-agent-plus` | Talent Agent Plus application | Application Clip Brick; separate deployable with explicit adapter |
| `jays-graphic-arts-store` | Jay's Graphic Arts storefront | Application Clip Brick; separate deployable with explicit adapter |
| `Jays-Graphic-Arts` | Earlier website/business automation work | Reconcile overlap with current storefront before importing code |
| `jga_copilot_pack` | Earlier architecture and setup material | Supporting reference; not an authority for runtime state |

World Monitor is excluded from this owned-product integration map.

## 3. Rules for choosing canonical implementations

For each capability:

1. Identify all repositories containing a candidate implementation.
2. Record repository, branch, exact commit, file path, language, tests, and dependencies.
3. Compare behavior and interfaces; do not choose based on repository name or README wording alone.
4. Select one canonical implementation or explicitly document why multiple implementations remain separate.
5. Define a versioned API/schema contract.
6. Add an adapter rather than copying implementation code into multiple repositories.
7. Preserve original history and attribution.
8. Record migrations and deprecations in an append-only decision/retraction log.
9. Run the relevant tests on the exact selected commit.
10. Mark integration complete only after an end-to-end test crosses the real component boundary.

## 4. Shared contracts

All modules must use explicit contracts for:

- Component identity and version.
- Signed package manifest.
- Input/output schema and schema version.
- Permission/capability declaration.
- Resource requirements and limits.
- State ownership and persistence location.
- Error and degraded-state vocabulary.
- Evidence and event format.
- Health and readiness reporting.
- Update, rollback, and removal behavior.

Do not let every repository invent its own meaning for `READY`, `TRUSTED`, `CONNECTED`, `CERTIFIED`, or `RECOVERED`.

## 5. Required state vocabulary

At minimum, expose distinct values:

- `NOT_INSTALLED`
- `NOT_CONFIGURED`
- `NOT_IMPLEMENTED`
- `NOT_TESTED`
- `NOT_RUN`
- `READY_LOCAL_ONLY`
- `DEGRADED`
- `QUARANTINED`
- `FAILED`
- `CONNECTED_UNVERIFIED`
- `CONNECTED_AUTHENTICATED`
- `CERTIFIED`

A component must not display `CERTIFIED` unless the required independent certification evidence is present and current. A local heartbeat or HTTP 200 is not certification.

## 6. Integration gates

- **G0 Inventory:** repository and commit inventory complete.
- **G1 Contract:** interface, schema, permissions, and ownership approved.
- **G2 Component:** component tests pass on the selected commit.
- **G3 Adapter:** adapter tests pass with the real component.
- **G4 End-to-end:** full path passes under normal and failure conditions.
- **G5 Deployment:** install, update, rollback, and offline behavior pass on target OS/hardware.
- **G6 Independent review:** evidence and security claims reviewed outside the component authoring path.

Until a gate passes, the integration register must state the current gate and the blocking evidence.

## 7. Immediate reconciliation work

1. Compare OASIS's current installer and BCT installer behavior; establish one canonical installation-root policy.
2. Reconcile OASIS's BCT checkout path and branch/commit preconditions with the current replacement-computer workspace.
3. Map AVA and AI immune-system repositories to exact files and APIs; identify duplicate implementations.
4. Map SB688, SB689, SB690, and SB712 to actual executable modules and independent tests.
5. Reconcile Universal Braid protocol implementation with IronLink transport and Control Room status.
6. Reconcile Supabase shared-memory schema, migration state, privacy boundary, and external-witness claims.
7. Identify which mission branches have real adapters versus design-only documentation.
8. Keep application repositories separate until their Clip Brick contracts and end-to-end tests exist.

## 8. Evidence rule

Repository presence, a README, a passing isolated unit test, an old screenshot, or an HTTP endpoint does not prove integrated capability. Each integration claim must be tied to a same-commit source and test record. Historical screenshots are historical evidence only; they do not prove the replacement computer's current runtime.
