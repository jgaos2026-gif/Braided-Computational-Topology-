# Braided Computation Topology (BCT) / BCT Computer

**JGA Enterprises | Research, architecture, and BCT Computer engineering**

This repository is the research and reference-implementation home for **Braided Computation Topology (BCT)**. **BCT Computer** is a cross-platform, user-mode reference runtime for supported Windows and Linux hosts. It is intended to improve host observability, AVA-owned workload admission, integrity monitoring, controlled recovery, and evidence quality. It does not replace either operating system or its kernel.

## Repository map

- `braid_field_engine.py`: transactional simulation/research engine, not a host resource manager.
- `ARCHITECTURE_SPEC.md`, `README_OMEGA72_SEED.md`: broader BCT/OASIS research and architecture material.
- `bct_computer/core.py`: enrolled-directory integrity manifests, hash-chain evidence, quarantine copies, snapshots, and operator-approved file restore.
- `bct_computer/governor.py`: read-only Windows/Linux host telemetry, pressure recommendations, and AVA-owned workload admission budgets.
- `bct_computer/tier_store.py`: bounded HOT/WARM/COLD storage API for AVA-owned reconstructible values.
- `bct_computer/memory_braid.py`: stricter AVA memory pipeline: COLD persistence, SSD verification pockets, distinct certify/verify/validate gates, fail-closed HOT RAM admission, quarantine, and ledger events.
- `bct_computer/linux_hardening.py`: read-only Linux package/service/socket inventory, explicit-policy compliance assessment, and non-executing dependency-review plans.
- `bct_computer/rooms_api.py` and `web/`: local API and initial three-room browser console.
- `windows/` and `linux/`: user-scoped developer and Resource Governor installers.
- `tests/`: unit and adversarial regression tests.
- `vercel.json`: static frontend deployment configuration.

## Core boundaries

BCT Computer runs in user mode. The host OS retains kernel, scheduling, paging, driver, and platform-security authority. The current Resource Governor observes host telemetry and manages only explicitly AVA-owned workload budgets/caches. It does not impose global memory ceilings, reclaim memory from unrelated processes, or control the OS memory manager.

The enrolled-directory integrity prototype hashes only explicitly enrolled roots. Quarantine currently preserves an evidence copy; it does not isolate the original file. Restore requires explicit operator approval. The local hash chain detects ordinary record edits when its trusted head is retained, but it is not independently signed and does not defeat a privileged attacker who can rewrite the full ledger.

## AVA memory braid

The authoritative pipeline is:

**AVA selects → stitch into braid → verification pockets → SSD staging → Möbius loop (certify, verify, validate) → HOT RAM**

- **HOT:** verified active memory resident in RAM.
- **WARM:** SSD staging and verification-pocket working set. Candidate WARM data is not trusted active memory.
- **COLD:** persistent long-term content-addressed memory with provenance.

All three gates must pass before HOT admission. Failed candidates are quarantined and recorded. AVA is intended to decide what to load, retain, stage, or return to COLD; policy enforces the boundary. COLD retrieval re-enters the same pipeline.

Set `BCT_MEMORY_VERIFY_KEY` to a protected, externally managed verifier key if the local API should report memory-braid status. The current `MemoryBraid` implementation verifies an externally prepared HMAC certificate; the store does not sign its own candidate. HMAC is symmetric, however, so the verifier key can also create certificates if compromised. Separate signer/verifier custody or asymmetric signatures are still required for a genuine independent trust boundary. This is not an independent witness or full AVA model/orchestration integration. The existing `tier_store.BraidStore` remains a separate bounded storage API; it must not be confused with the stricter gate-controlled admission path.

SSD is not equivalent to RAM and cannot make an arbitrary large model fit into 8 GB. Performance improvement requires same-machine, same-workload measurement.

## Three rooms

All rooms read the same local runtime and evidence stream.

1. **Control Room:** host telemetry, platform identity, memory pressure, and disclosed authority boundaries.
2. **Proof Room:** local hash-chain evidence, event history, and an isolated corruption test that checks failed memory verification, quarantine, and blocked HOT admission.
3. **Braid Room:** BCT-66 structural view: 54 predictor strands, 9 anchor knots, and 3 group anchors.

The current Braid Room is a structural map, not a live hardware wiring diagram. Live per-strand activity is not claimed until backend events carry actual strand identifiers. The current Proof Room's local hash-chain validity is not an independent witness or penetration-test result. Missing API data is displayed as disconnected, not fabricated.

### Start the local API

From the repository root:

```bash
python -m bct_computer.rooms_api
```

The API binds to `127.0.0.1:8765` by default. Keep it on loopback.

### Serve the static dashboard

In a second terminal:

```bash
python -m http.server 8080 --directory web
```

Open `http://127.0.0.1:8080`. Allowlist that exact origin on the API host:

Windows PowerShell:
```powershell
$env:BCT_ALLOWED_ORIGINS = "http://127.0.0.1:8080"
```

Linux:
```bash
export BCT_ALLOWED_ORIGINS="http://127.0.0.1:8080"
```

Restart the API after changing environment variables.

### Run the isolated corruption test

```bash
python -m bct_computer.rooms_api --fault-demo
```

For the interactive Proof Room button, also set `BCT_ENABLE_DEMO_INJECTION=1` and a long random `BCT_CONTROL_TOKEN` in the API process environment. Enter that token only in the local dashboard when running the test. The test uses a temporary fixture and does not touch enrolled user files. Do not bind the API to a network interface or expose it remotely without a separate security review.

## Linux Navy hardening profile

The Navy FY-27 SBIR topic discussed for this work is **DON27BZ02-NV010, Automated Hardening for Cyber Secure Operating Systems**.

The current Linux module provides:
- package inventory through dpkg or rpm;
- enabled systemd unit-file inventory;
- listening socket inventory through `ss`;
- explicit policy checks for required packages/services, prohibited enabled services, and allowed listening ports;
- a transparent, policy-specific compliance score;
- a review plan for explicitly named candidate packages/services.

It does **not** automatically remove packages, disable services, infer mission necessity, harden every OS control, or run a penetration test. Package removal and service disabling remain non-executing recommendations pending mission dependency analysis, package-manager simulation, operator authorization, rollback, and mission functional regression. The policy score is not a universal security score.

See [the Navy demonstration matrix](docs/NAVY_DON27BZ02_NV010_DEMO_MATRIX.md) for requirement mapping, room-by-room demonstration, and gaps.

## Quick start and tests

Python 3.10+ is required. The core runtime uses the standard library.

```bash
python -m unittest discover -s tests -v
python -m bct_computer.cli --help
python -m bct_computer.rooms_api --fault-demo
```

Run the Windows user-scoped installer with `windows/Install-AVA-ResourceGovernor.ps1` and the Linux installer with `linux/install-ava-resource-governor.sh`. These installers do not install kernel modules or claim OS-level memory enforcement.

GitHub Actions is configured to run the test suite on Linux and Windows with Python 3.12 and 3.14, plus the isolated fault-injection check and frontend/config syntax validation. A workflow result is required before describing this branch's CI as passing.

## Vercel

The repository includes `vercel.json` and a static frontend in `web/`. Connect this GitHub repository to Vercel and deploy the repository root; Vercel serves the `web/` output directory. The hosted static frontend defaults to a browser connection to `http://127.0.0.1:8765`. The machine running the local API must allowlist the exact deployed Vercel origin in `BCT_ALLOWED_ORIGINS`.

Vercel hosts the dashboard only. It does not host or replace the local BCT runtime, and a public dashboard is not a secure remote control plane. No Vercel project connection, deployment URL, or production deployment is claimed until independently verified.

## Navy and operational-use boundary

This repository is an engineering reference implementation, not a certified security product. It is not approved for classified, CUI, weapons, navigation, safety-of-life, operational technology, or mission-critical networks. No Navy endorsement, SBIR award, ATO, certification, or operational acceptance is implied.

Do not claim “hacker-proof,” “no freezes,” “zero data loss,” autonomous system-wide self-healing, or a security score without the specific threat model, platform, test method, raw evidence, denominator, failures, and limitations that support that claim. Windows results do not prove Linux behavior. Unit tests and controlled corruption tests are not penetration tests.

## Key engineering documents

- [BCT Computer Master Integration Specification](docs/BCT_COMPUTER_MASTER_INTEGRATION_SPEC.md)
- [Integrated Three-Room, Phoenix, Offline Trio, and AVA Architecture](docs/BCT_INTEGRATED_THREE_ROOM_PHOENIX_TRIO_AVA_2026-11-21.md)
- [BCT Computer Next-Generation Specification](docs/BCT_COMPUTER_NEXT_GENERATION_SPEC.md)
- [BCT Computer Roadmap](docs/BCT_COMPUTER_ROADMAP.md)
- [Claims and Validation Register](docs/CLAIMS_AND_VALIDATION.md)
- [Navy DON27BZ02-NV010 Demonstration Matrix](docs/NAVY_DON27BZ02_NV010_DEMO_MATRIX.md)
- [Three-Room Implementation and Vercel](docs/THREE_ROOM_IMPLEMENTATION_AND_VERCEL.md)
- [Navy Edge Compute Profile](docs/NAVY_EDGE_COMPUTE_PROFILE.md)
- [Install Runbook](docs/INSTALL_RUNBOOK_2026-11-21.md)
