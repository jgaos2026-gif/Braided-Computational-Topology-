# BCT Computer — Navy DON27BZ02-NV010 Demonstration Runbook

**Topic:** Automated Hardening for Cyber Secure Operating Systems  
**Status:** Demonstration plan for prototype review. Not Navy-approved, accredited, or production-ready.

## The Navy problem we must answer first

The central deliverable is an automated Linux attack-surface reduction workflow for a heterogeneous UAS/RPV/COTS platform, including systems with incomplete documentation or source availability:

1. Inventory installed packages, services, versions, dependencies, configuration, and observed runtime behavior.
2. Determine which components are mission-required, optional, unnecessary, or unknown using a mission profile and evidence, not guesses.
3. Identify removal/disablement candidates and show dependency and mission impact.
4. Apply only authorized changes, with pre-change checkpoint and rollback.
5. Harden the remaining operating system and services.
6. Regression-test required mission functions and produce before/after results.
7. Score the hardening using a published methodology and support independent penetration/security testing.
8. Maintain lifecycle baseline/version, detect authorized and unauthorized drift, and preserve controlled rollback.

BCT's integrity, memory, offline operation, and Phoenix recovery are value-add layers around this primary workflow. They do not replace it.

## Three-room presentation

### 1. Control Room

Show only actual host telemetry and actual connected component states:
- OS/platform, Python/runtime version, memory availability and commit/paging indicators where supported.
- Resource Governor mode: observe, recommend, or controlled. Do not imply controlled mode if no workload controls are active.
- Supabase credential configuration separately from successful Supabase verification.
- Phoenix Patrol, Offline Trio, 5-minute sectional checkpoints, and 15-minute rotating scans as **not implemented** until executable schedulers and nodes are connected.
- Emergency stop and approval controls only after server-side authorization is implemented and tested.

### 2. Proof Room

Demonstrate:
- Local evidence hash-chain verification and record count.
- Separate memory-gate evidence ledger and its verification result.
- A controlled candidate-memory fault: wrong expected digest or missing provenance; show the failed gate, quarantine result, and absence of HOT admission.
- Supabase database chain verification and local client-side page verification only after the existing AVA migrations and cursor migration have been applied and a live connection succeeds.
- Raw test output, commit SHA, OS build, Python version, timestamps, and exact fault-injection command.

Do not call a local hash chain an independent witness. Do not call a unit test a penetration test.

### 3. Braid Room

Show:
- HOT/WARM/COLD/quarantine counts from actual local store state.
- VAULT as not implemented until sealed anchors and independent witness retention exist.
- The 66-line drawing as a static topology reference only.
- The three distinct 66-element schemas in the project papers: AVA's 22 triads; BCT-66's 54+9+3; and the Trinium 6×11 Prime Shift 11 form. Do not merge them into one unproven mapping.
- Actual transaction/event IDs and gate outcomes when connected. No randomized movement or invented metrics.

## Safe live fault demonstration

Use a disposable test directory and synthetic data only.

1. Start the local rooms server on loopback.
2. Confirm the baseline local ledger verifies.
3. Submit a memory candidate with complete provenance and matching digest. Confirm three gate results pass and the candidate enters the test process's HOT map.
4. Submit a second candidate with a deliberately incorrect expected digest. Confirm VERIFY fails, the pocket moves to quarantine, and the memory ID is absent from HOT.
5. Verify the memory-gate evidence ledger again and show the failed attempt is recorded.
6. Tamper with a disposable copy of a gate-ledger record. Confirm a subsequent gate append fails closed and the candidate is quarantined, not admitted.
7. Restore the disposable test fixture from a clean test setup, not by rewriting the evidence log.
8. If Supabase staging is available, verify the remote AVA chain, fetch one cursor page, and verify entry IDs, hashes, sequence ordering, and predecessor linkage locally. Never inject corruption into production memory.

## Current implementation matrix

| Navy / BCT capability | Current state | What closes the gap |
|---|---|---|
| Linux package/service inventory | Read-only prototype | Version/config/dependency/runtime inventory and distro coverage |
| Mission profile comparison | Simple allowlist review score | Signed mission profiles, explainable necessity analysis, dependency closure |
| Automated removal/disablement | Not implemented | Approval-gated transaction engine, rollback, safety guards |
| Linux hardening | Not implemented | Baseline templates, configuration enforcement, secure defaults |
| Mission-function regression | Not implemented | Platform-specific test harness and operator acceptance |
| Before/after security scoring | Not implemented | Published scoring model and independent validation |
| Penetration testing | Not implemented | Independent red-team campaign and raw findings |
| Lifecycle baseline and drift | Partial file-integrity prototype | Package/config/runtime baseline and authorized-change policy |
| Controlled rollback | File-level prototype only | Full OS/package/config rollback with staged validation |
| AVA memory admission | Local reference pipeline | Signature/witness gates, AVA policy integration, bounded HOT scheduler |
| Supabase AVA shared memory | Client and SQL cursor migration added | Apply migrations and verify live project state |
| Phoenix / Offline Trio | Architecture and Watchdog prototypes | Three-node runtime, shared awareness, independent domains, schedulers, capsules, fault tests |
| Three interactive rooms | Read-only local dashboard | Authenticated local service, unified live event bus, controls, live BCT topology |
| Independent witness / SB712 quorum | Not implemented end-to-end | Separate credentials, storage, host/failure domains, quorum tests |

## Evidence package for every demonstration

- Repository URL and commit SHA.
- Runtime version and install method.
- OS distribution/version/kernel and hardware.
- Python version and dependencies.
- Exact mission profile and inventory snapshot.
- Exact command, start/end UTC time, and test seed.
- Pass/fail/skip counts and raw output.
- Before/after artifacts and SHA-256 digests.
- Fault injected, expected behavior, observed behavior, and recovery result.
- Explicit list of what was not tested.

## Presentation boundary

The current prototype does **not** yet fulfill the full Navy topic. It demonstrates building blocks: host observation, local integrity/evidence, a fail-closed memory-admission reference, profile-based Linux inventory review, and a three-room read-only view. The primary Linux removal/hardening/scoring/penetration-test workflow remains to be built and independently tested. Present this as the technical baseline and proposed Phase I engineering plan, not a finished solution.
