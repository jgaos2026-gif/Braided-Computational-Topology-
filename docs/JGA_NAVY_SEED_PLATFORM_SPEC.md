# JGA Navy Seed — Unified OASIS / BCT Platform Specification

**Status:** Proposed system architecture; not an implementation, certification, or Navy acceptance claim  
**Version:** 1.0-draft  
**Date:** 2026-11-23  
**Primary repository:** `jgaos2026-gif/Braided-Computational-Topology-`  
**Integration host:** `jgaos2026-gif/oasis`

## 1. Product definition

JGA Navy Seed is one governed, local-first software foundation delivered through an authorized removable-media deployment package. The seed inspects an approved host, reports compatibility, installs the common foundation, and admits only the mission modules supported and authorized for that host.

The USB is a delivery mechanism, not a security boundary and not a self-trusting authority. The platform is not one monolithic executable. It is a common foundation with separately permissioned, independently testable modules.

**Product principle:** One foundation. Many branches. Independently governed capabilities. One verifiable operating environment.

## 2. Tree model

- **Seed:** signed deployment manifest, approved packages, compatibility checks, installer, recovery instructions, and evidence report.
- **Trunk:** OASIS operating foundation, service registry, policy surface, Control Room, identity, and lifecycle management.
- **Roots:** approved adapters to host operating systems, databases, maintenance systems, sensors, communications interfaces, and other authorized equipment.
- **Branches:** mission-specific Clip Bricks.
- **Leaves:** operator-facing tools, local procedures, reports, and workflows.
- **Immune system:** SB688-family integrity and containment, admission policy, independent validation, Watchdog, Phoenix, and AI integrity controls.

The tree metaphor does not imply that one component has unrestricted access to all other components. Every branch has a declared identity, version, dependencies, permissions, resource budget, health checks, and removal/recovery procedure.

## 3. Core system responsibilities

| Component | Intended responsibility | Authority boundary |
|---|---|---|
| OASIS | Local-first operating foundation, Control Room, service and module lifecycle | Does not grant privilege merely because a module is installed |
| AVA | Operator assistant, orchestration requests, knowledge retrieval, memory selection | Cannot self-authorize, self-certify, or bypass admission |
| BCT Computer | User-mode resource observation, enrolled-data integrity, bounded caches, local evidence | Host OS retains kernel, scheduler, paging, driver, and security authority |
| SB688 | Fail-closed containment and integrity policy | Only within explicit, approved scope |
| SB689 | Identity, scope, policy, and operation admission | Rejects missing, stale, invalid, or out-of-scope authorization |
| SB690 | Staged and journaled transaction brokerage | Commits only admitted operations |
| SB712 | Independent witness/quorum design | Witnesses must occupy genuinely separate identities and failure domains |
| IronLink 3 | Governed command and communication boundary | Current BCT implementation is in-process; authenticated IPC/network transport remains a separate proof requirement |
| Watchdog / Patrol | Read-only observation, bounded event capture, anomaly reporting | No autonomous destructive repair |
| Phoenix | Authorized recovery coordination | Cannot restore an unverified source or bypass required approval |
| Universal Braid | Machine identity, signed envelopes, authorized continuity and synchronization | A protocol document is not proof of a live certified connection |
| Clip Bricks | Independently admitted applications and mission capabilities | No implicit authority from installation or presence |

## 4. USB seed lifecycle

The seed must perform these stages in order:

1. **Authenticate the package.** Verify a signed manifest against a trust key provisioned independently of the package. Reject unsigned, expired, revoked, malformed, or downgraded packages.
2. **Inspect the host.** Identify OS/version, architecture, CPU, memory, storage, available interfaces, existing JGA/OASIS installations, and relevant dependencies using least privilege.
3. **Report compatibility.** Produce a machine-readable preflight report. Do not install a capability whose prerequisites are unknown or unmet.
4. **Obtain authorization.** Require an authorized operator and explicit approval for protected changes, network configuration, service registration, or data migration.
5. **Preserve existing state.** Create and verify a backup or checkpoint. Refuse to overwrite a non-empty or unrecognized runtime target.
6. **Install the foundation.** Install OASIS and the BCT user-mode runtime using the approved deployment plan.
7. **Admit modules.** Verify each Clip Brick manifest, dependency, signature, policy, permissions, and resource budget independently.
8. **Verify the result.** Run independent post-install checks and record exact versions, digests, test outcomes, and skipped checks.
9. **Seal evidence.** Write an append-only installation report and export a copy to an independent evidence destination when available.
10. **Operate safely offline.** Continue only with locally available, current, authorized data. Mark stale or unavailable sources clearly.
11. **Synchronize on reconnect.** Verify peer identity, message freshness, signatures, lineage, and conflict policy before accepting updates.

The installer must be idempotent only where idempotence is proven. It must not use a broad `-Force`, reset, overwrite, or automatic migration against an existing non-empty runtime without an explicit backed-up deployment plan.

## 5. Mission branches

These are capability targets. Each requires a real adapter, approved test equipment/data, and a branch-specific acceptance suite before it can be represented as operational.

### 5.1 Space, satellite, navigation, and timing information

- Preserve source, timestamp, version, integrity, and receipt context for approved data feeds.
- Queue authorized data during link loss and synchronize after reconnection.
- Distinguish missing, delayed, stale, conflicting, and verified information.
- Support approved failover between available data paths where the host interface permits it.

**Boundary:** This platform does not create satellite capacity, provide GPS, defeat RF jamming, or independently validate the physical truth of a navigation signal.

### 5.2 Radar and sensor information

- Preserve approved sensor records and associated metadata.
- Track source identity, software/configuration version, time context, and integrity.
- Flag conflicting, stale, malformed, or unverifiable records for operator review.
- Keep evidence of data transformations and downstream use.

**Boundary:** File/data integrity does not classify radar returns, identify targets, defeat spoofing, or replace radar signal processing. Those require dedicated sensor algorithms, hardware interfaces, and controlled trials.

### 5.3 Shipboard and field operations

- Deliver approved, version-controlled maintenance instructions.
- Keep local equipment histories and authorized work records available offline.
- Record which procedure version was consulted and when.
- Queue and reconcile records when a trusted connection returns.
- Identify unresolved conflicts rather than silently overwriting them.

### 5.4 Underwater and deep-sea information handling

- Prioritize small, authorized messages for constrained links.
- Stage larger information locally and queue it for later transfer.
- Preserve sequence, integrity, expiry, and acknowledgement state.
- Resume interrupted transfers without treating partial content as complete.

**Boundary:** The platform cannot change underwater acoustic propagation, bandwidth, latency, or physical link availability.

### 5.5 Legacy hardware and software

- Discover host capabilities and supported interfaces.
- Add user-mode monitoring or approved adapters where technically compatible.
- Preserve existing system behavior and data.
- Stage upgrades and configuration changes with rollback and evidence.
- Refuse unsupported driver, firmware, kernel, or safety-critical modifications.

**Boundary:** No universal compatibility claim. Each OS, device, protocol, and legacy application needs a compatibility assessment and test fixture.

### 5.6 Cybersecurity, continuity, and recovery

- Monitor explicitly enrolled assets and approved system state.
- Detect unexpected file/configuration changes within the monitored scope.
- Preserve suspicious material as evidence.
- Quarantine only within authorized enforcement boundaries.
- Restore only from verified, sufficiently fresh, authorized checkpoints.
- Keep failed attempts and prior incident evidence visible.

A quarantine evidence copy does not isolate the original. Isolation requires a separate, tested enforcement mechanism.

## 6. AI integrity and immune protection

AI protection is a core service shared by every AI-enabled branch, not an optional chatbot feature.

### Input and knowledge controls

- Authenticate source identity and access permission.
- Verify integrity, version, freshness, and provenance.
- Distinguish authoritative sources from untrusted user input, retrieved web content, and generated content.
- Label missing, stale, contradictory, or incomplete evidence.
- Prevent unverified content from silently becoming trusted long-term memory.

### Answer controls

- Retrieve from approved knowledge sources where the task requires evidence.
- Attach source references and version metadata to material claims.
- Check whether the cited evidence actually supports the answer.
- Detect contradictions between retrieved sources.
- State uncertainty or abstain when evidence is missing.
- Require human approval for safety-critical, operational, or otherwise high-impact actions.

### Drift controls

- Maintain an approved model/configuration/prompt/tool baseline.
- Record model identity, version, configuration, retrieval corpus version, and tool permissions for each evaluation.
- Run repeatable behavioral evaluations against approved test sets.
- Monitor changes in answer quality, source adherence, refusal behavior, and tool-use boundaries.
- Distinguish model drift, retrieval-corpus drift, prompt/configuration changes, and environmental changes.
- Alert and restrict affected capabilities when thresholds are exceeded; do not silently rewrite the baseline.

### Immune response

1. Detect an anomaly or failed evidence check.
2. Preserve the input, output, source references, model/configuration identity, and event context subject to privacy policy.
3. Assign severity and identify affected scope.
4. Restrict or quarantine the affected AI capability when policy requires.
5. Route consequential decisions to a human.
6. Revert to a previously approved model/configuration only after integrity and compatibility checks.
7. Re-run independent evaluations before restoring trust.

**Critical limitation:** Hashes establish byte integrity, not factual truth. Retrieval and citations do not guarantee correctness. Drift monitors can miss changes. Hallucination reduction must be measured against representative adversarial and operational datasets; no absolute hallucination-prevention claim is allowed.

## 7. Offline-first memory and synchronization

Use the existing BCT memory model as a governed data path:

- HOT: verified active working memory in process RAM.
- WARM: candidate staging and verification pockets on local storage.
- COLD: durable archive; retrieval re-enters admission.
- VAULT: separate protected evidence anchors, not a normal cache tier.

Memory movement is transactional: identify, authorize, verify source, stage destination, verify destination, journal, commit, and release old copy only when policy permits.

Shared Supabase rows are not automatically confidential or an independent witness. Do not put secrets or owner-only data in plaintext shared memory. Offline state must be explicit, and synchronization must not silently overwrite conflicts.

## 8. Security and operational invariants

- NO_BYPASS.
- NO_SELF_CERTIFICATION.
- FAILED_TESTS_REMAIN_VISIBLE.
- VERIFY → VALIDATE → CERTIFY are distinct assurance activities.
- CHECKPOINT_BEFORE_CHANGE.
- QUARANTINE_BEFORE_REPAIR.
- REVERIFY_AFTER_RECOVERY.
- Least privilege and minimum necessary data movement.
- Local data remains local by default.
- Human approval for protected or destructive actions.
- Missing, stale, malformed, or unverifiable proof blocks protected operations.
- A connected status requires current authentication, authorization, and heartbeat evidence.
- A two-node exchange cannot satisfy a three-party independent witness rule merely by having the two nodes certify one another.
- Recovery cannot erase the incident history.

## 9. Required proof gates

| Gate | Required evidence |
|---|---|
| Seed authenticity | Signature verification, revoked-key, downgrade, tamper, and malformed-manifest tests |
| Installation safety | Existing-target refusal, backup/restore, interrupted-install, idempotence, and path-boundary tests |
| Host compatibility | OS/hardware matrix and unsupported-host refusal |
| Offline continuity | Network-loss, stale-data, queued-transfer, restart, and reconnect tests |
| Integrity | Mutation, truncation, replay, path traversal, symlink/reparse-point, concurrency, and crash tests |
| Recovery | Corrupt snapshot rejection, independent source validation, rollback, and power-loss tests |
| Braid federation | Two-machine mutual authentication, replay rejection, disconnect, stale heartbeat, and independent witness tests |
| AI evidence | Citation support precision/recall, unsupported-answer rate, abstention quality, source freshness, and contradiction tests |
| AI drift | Baseline repeatability, model/configuration change detection, false-positive/negative measurement, and rollback validation |
| Mission adapters | Hardware-in-loop or approved simulator tests for each supported interface |
| Security assurance | Threat model, adversarial testing, independent review, and environment-specific approval |

Every proof record must identify claim ID, source repository, exact commit, implementation path, test command, environment, result, limitations, and reviewer. A component test does not prove system integration. A successful install does not prove Navy compatibility.

## 10. Delivery sequence

1. Reconcile repository roles, API contracts, duplicate implementations, and exact source commits.
2. Resolve the OASIS installation-root discrepancy and PowerShell installer safety findings.
3. Complete OASIS Control, Proof, and Braid room state reporting with truthful readiness states.
4. Integrate AVA requests through explicit admission and transaction boundaries.
5. Integrate AI provenance, hallucination controls, drift evaluation, and memory admission.
6. Complete signed USB seed preflight, installation, rollback, and evidence reporting.
7. Prove local/offline operation and safe synchronization.
8. Pilot maintenance and legacy-system adapters in a controlled, non-operational test environment.
9. Add satellite, radar, and underwater data adapters only with approved interface access and dedicated test evidence.

## 11. Claim boundary

This specification describes an intended architecture and test plan. It does not establish that all modules are implemented, integrated, certified, secure against all attacks, compatible with all Navy equipment, or accepted by the U.S. Navy. The current BCT reference runtime remains user-mode and least-privilege; the full Linux hardening workflow, radar processing, satellite resilience, underwater acoustic communications, and Navy hardware integration are not established by this document.
