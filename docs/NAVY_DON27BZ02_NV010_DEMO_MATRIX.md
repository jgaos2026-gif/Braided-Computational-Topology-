# Navy DON27BZ02-NV010 Demonstration Matrix

**Topic:** DON27BZ02-NV010, Automated Hardening for Cyber Secure Operating Systems  
**Program context:** Navy FY-27 SBIR topic discussed with ONR Cyber Program Officer Dr. Daniel P. Koller  
**Status:** BCT Computer engineering prototype and proposed response. This document does not imply Navy endorsement, selection, funding, certification, or authorization.

## What the topic is asking for

The central task is to automatically inventory a Linux variant on a UAS/RPV/COTS platform, identify unnecessary functionality and code, remove or disable only components that can be safely removed, harden what remains, score the resulting hardening, and demonstrate security through testing such as penetration testing. The environment may have limited documentation or source code, so the approach must infer installed/runtime behavior and protect mission-required functions.

## Requirement-to-capability matrix

| Navy problem / requirement | BCT Computer response | Current evidence status |
|---|---|---|
| Inventory installed software | Linux package inventory using dpkg or rpm | Implemented as read-only prototype; CI and target-distribution testing required |
| Inventory enabled services | systemd unit-file inventory | Implemented as read-only prototype; runtime process/service behavior not fully profiled |
| Identify exposed network listeners | ss listening-socket inventory | Implemented as read-only prototype; permissions and namespace coverage need validation |
| Determine mission necessity | Explicit mission policy with required packages/services and reviewed candidates | Policy contract only; automated behavioral/dependency inference not implemented |
| Remove unnecessary functionality | Dependency-review plan and package-manager simulation command | Planning only; no package/service changes are executed |
| Harden remaining system | Policy-based compliance checks | Partial prototype; full OS hardening baseline and configuration remediation not implemented |
| Score hardening | Transparent policy-compliance score with individual control results | Implemented as a policy-specific prototype score, not a validated security rating |
| Prove security | Proof Room ledger, reproducible tests, controlled corruption injection | Narrow integrity fault test only; no penetration test or independent red-team report |
| Detect drift / authorized changes | Existing enrolled-root integrity monitor and hash-chain evidence | Limited local prototype; protected baseline lifecycle and authenticated signatures remain gaps |
| Recover after change/failure | Existing operator-approved file restore and memory quarantine | Narrow local reference behavior; not integrated Linux system recovery or independent quorum |
| Constrained / disconnected operation | Local-first user-mode runtime and local evidence | Design and partial host-observation support; disconnected synchronization and independent witness are not implemented |

## Three-room demonstration

### 1. Control Room
Show the real Linux host identity, kernel release, RAM availability, CPU busy percentage, paging indicators where exposed, and the Resource Governor's read-only/recommendation boundary. Display collection errors rather than hiding missing measurements.

### 2. Proof Room
Show the inventory capture timestamp, exact package/service/socket counts, policy ID and version, each policy control result, dependency-review plan, and the append-only event ledger. Run the isolated staged-memory corruption test to demonstrate a real fail-closed memory-admission boundary. Label that test as a local prototype test, not a Linux penetration test.

### 3. Braid Room
Show the BCT-66 structural definition: 54 predictor strands, 9 anchor knots, and 3 group anchors. Show event-linked strand activity only after the runtime emits actual strand IDs and crossing records. Do not animate synthetic activity and call it live proof.

## Safe demonstration sequence

1. Use a disposable Linux VM or non-mission lab image, never an operational UAS/RPV or Navy system.
2. Capture an untouched baseline inventory and preserve its digest.
3. Create a versioned mission policy identifying required packages, required services, prohibited enabled services, allowed listening ports, and explicitly reviewed candidates.
4. Generate the review plan. Run the package-manager simulation separately and preserve the full dependency-removal output.
5. Have a qualified operator review the proposed changes against mission requirements. Do not apply them automatically in this prototype.
6. If an approved lab image is changed manually, capture the post-change inventory and calculate the policy-specific before/after score.
7. Run mission functional regression tests and an independent security assessment. Preserve failures and raw outputs.
8. Demonstrate the isolated memory fault test and show the Proof Room records the rejection/quarantine result.
9. Export the evidence packet with repository commit SHA, OS/kernel, package manager, policy version, commands, timestamps, test outputs, and hashes.

## Gaps that must be closed for a credible full topic response

- Runtime inventory beyond package lists: process tree, open files, loaded kernel modules, scheduled jobs, startup hooks, containers, libraries, capabilities, users/groups, privileges, and network configuration.
- Dependency and mission-function analysis that works when source/documentation is incomplete; require operator confirmation for uncertain components.
- Reversible, transactionally staged package/service changes with package-manager dependency simulation, exact rollback, and pre/post mission functional tests.
- A hardened baseline mapped to an identified standard and target platform profile, with policy versioning and traceable scoring rationale.
- Linux-specific adversarial tests for privilege boundaries, path races, package integrity, service persistence, tampering, update rollback, power interruption, and offline operation.
- A penetration test by an independent qualified tester. Unit tests and memory corruption injection are not substitutes.
- Independent evidence signing and witness design with genuinely separate failure domains.
- Supported distribution/kernel matrix and tests on the actual target COTS/UAS/RPV compute module.

## Honest positioning

BCT Computer can potentially answer more than package minimization: integrity monitoring, resource-aware workload admission, evidence lineage, drift detection, and recovery are useful adjacent capabilities for constrained and disconnected edge computers. But the primary Navy requirement is automated Linux attack-surface reduction. The current code is an initial inventory and policy-assessment foundation, not a completed autonomous hardening product. The strongest next engineering milestone is a safe, reversible Linux hardening pipeline on a representative disposable COTS image, with mission-function regression and independent penetration testing.
