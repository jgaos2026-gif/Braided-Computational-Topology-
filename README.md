# Braided Computational Topology (BCT)

**JGA Enterprises | Research, architecture, and BCT Computer engineering**

This repository is the research and reference-implementation home for **Braided Computational Topology (BCT)**. The product workstream is **BCT Computer**: a cross-platform, least-privilege user-mode runtime intended to help resource-constrained computers run workloads more predictably while improving integrity monitoring and recoverability. Windows and Linux retain their own kernel, scheduler, memory-manager, paging, driver, and security authority. Linux hardening is not yet complete.

## Public search and third-party information disclaimer

Search engines and AI-generated search summaries (including Google AI Overviews) may display information about BCT, JGA Enterprises, its projects, or related technologies that is incomplete, outdated, inferred, or inaccurate. Search results can combine this repository with third-party material and may not reflect the current state of the code, architecture, testing, deployment, ownership, or project status.

**Do not treat a search result, AI-generated summary, snippet, ranking, or third-party description as an authoritative statement by JGA Enterprises or as technical validation, certification, endorsement, funding approval, or government recognition.** AI-generated summaries can contain errors and may change without notice.

For the current project description and evidence status, consult the dated documentation and source code in this repository. Where information conflicts, verify against the relevant source, commit history, release notes, and documented test results. Claims about performance, security, recovery, compatibility, or readiness should be treated as unverified unless the repository identifies the specific test method, environment, results, and limitations.

This notice is informational. It does not imply that any particular search result is wrong; it explains that external search content is not controlled or maintained by this project.

## Repository contents

- `braid_field_engine.py`: transactional simulation/research engine, not a Windows resource manager.
- `ARCHITECTURE_SPEC.md`: wider BCT/OASIS architecture specification.
- `README_OMEGA72_SEED.md`: OMEGA-72 research seed.
- `bct_computer/`: local reference runtime for resource status, hash manifests, append-only evidence, quarantine copies, and verified restoration in explicitly enrolled directories.
- `bct_computer/tier_store.py`: explicit AVA-owned HOT/WARM/COLD storage with bounded RAM and SSD caches plus content-addressed COLD objects. It is not a transparent system-wide memory manager and does not encrypt stored values.
- `docs/BCT_COMPUTER_NEXT_GENERATION_SPEC.md`: proposed next-generation architecture, authority boundaries, Resource Governor, transactional Braid Scheduler, recovery, witness, room, and release specifications.
- `windows/Install-BCTComputer.ps1`: non-destructive developer bootstrap.
- `tests/`: deterministic unit tests for the reference runtime.

## Product boundary

BCT Computer runs above the host operating system as a least-privilege user-mode layer. Windows and Linux retain kernel, scheduling, memory management, driver, and security authority. The current runtime has Windows and Linux observation prototypes; the full Linux attack-surface reduction workflow is not implemented.

The reference runtime observes state, hashes only explicitly enrolled folders, records timestamped hash-chained events, copies suspicious content into quarantine evidence, and restores only from a verified snapshot after explicit operator approval. A read-only three-room dashboard listens on loopback only. It does not silently delete or overwrite user files, disable Microsoft Defender, or expose a remote listener.

## Memory braid

| Tier | Backing | Role |
|---|---|---|
AVA selects what memory to retrieve, retain, stage, and return to COLD. Candidates are stitched into the braid, placed in WARM verification pockets, staged on SSD, and passed through the Möbius certify/verify/validate gates before HOT RAM admission. Any failed gate is quarantined. COLD retrieval re-enters the same pipeline. VAULT is a separate sealed evidence-anchor tier.

| Tier | Backing | Role |
|---|---|---|
| HOT | RAM | Verified active memory only |
| WARM | SSD verification pockets | Candidate memory staged for the three admission gates |
| COLD | Durable SSD / Supabase | Long-term archive; retrieval re-enters the gates |
| VAULT | Sealed evidence storage | Immutable/append-only anchor records, separate from memory cache |

The local reference pipeline's certify gate currently checks provenance completeness, not a digital signature or independent witness. Its HOT dictionary is process-local RAM. SSD is not equivalent to RAM, and the design does not make an arbitrary large model fit into 8 GB.

## Security and recovery rules

- No trust promotion based on a single self-reported status.
- No recovery from a source that has not passed integrity verification.
- Preserve the last known-good checkpoint and all incident evidence.
- Three copies checked by one process are not an independent quorum.
- A second folder or partition on the same SSD is not an independent backup.
- Human approval is required before restoring protected files.

## Quick start

For the current Windows and Linux AVA / BCT install sequence, use [the 2026-11-21 install runbook](docs/INSTALL_RUNBOOK_2026-11-21.md).

Python 3.10+ is recommended. Core integrity functions use the standard library.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m unittest discover -s tests -v
# or, in one step: ./scripts/test.sh  (or: make test) — 77 tests, all passing on 2026-12-17
python -m bct_computer.cli --help
```

Run the Windows bootstrap from the repository root:

```powershell
.\windows\Install-BCTComputer.ps1
```

The bootstrap creates an isolated environment, runs tests, and creates starter desktop entry points. It does not install kernel drivers, register privileged services, change Defender policy, or claim system-wide protection.

## Evidence status

This is an engineering reference implementation, not a certified security product. The tests cover only the behavior represented in the test suite. No claim of “no freezes,” “no hackers,” or zero data loss is made. Those outcomes require threat modeling, Windows integration, adversarial testing, independent review, and measured baseline comparisons.

See [docs/BCT_COMPUTER_NEXT_GENERATION_SPEC.md](docs/BCT_COMPUTER_NEXT_GENERATION_SPEC.md) for the integrated architecture. See [BCT Temporal Traversal v1.4](docs/BCT_TEMPORAL_TRAVERSAL_V1_4.md) for the implemented read-only historical replay primitive, authority rules, tests, and deferred fork gates. Also see [docs/BCT_COMPUTER_ROADMAP.md](docs/BCT_COMPUTER_ROADMAP.md), [docs/CLAIMS_AND_VALIDATION.md](docs/CLAIMS_AND_VALIDATION.md), and [docs/IMPROVEMENTS_AND_TEST_UPGRADES.md](docs/IMPROVEMENTS_AND_TEST_UPGRADES.md) for delivery phases, claim status, test coverage, engineering rationale, and release gates.


## AVA Resource Governor (cross-platform prototype)

The main branch includes a first observe/admission layer for Windows and Linux:
- `python -m bct_computer.cli governor sample` for a read-only host sample.
- `python -m bct_computer.cli governor recommend` for pressure recommendations.
- `python -m bct_computer.cli governor profile` for conservative host-sized AVA budgets.
- `python -m bct_computer.cli governor watch --interval 5 --samples 12` for bounded sampling.
- `python -m bct_computer.cli watchdog --interval 5 --scans 12` for AVA Watchdog / Phoenix Patrol, including Braid verification and bounded event logging.
- `bct_computer.ironlink3.IronLink3` for allowlisted, authenticated in-process AVA control messages.
- `bct_computer.ava_bridge.AVAResourceBridge` for AVA-owned workload admission and a bounded reconstructible cache.

This does **not** yet enforce OS-level memory ceilings or reclaim memory from unrelated processes. It is the safe first step toward AVA-managed resource control. See [AVA Resource Governor V0.1](docs/AVA_RESOURCE_GOVERNOR_V0_1.md) for integration, limitations, and performance validation requirements. See [Watchdog / IronLink 3](docs/WATCHDOG_IRONLINK3.md) for command-boundary and recovery limits. See [AVA/OASIS Resource Bridge Integration](docs/AVA_OASIS_RESOURCE_BRIDGE.md) and the [Navy-relevant Edge Computing Profile](docs/NAVY_EDGE_COMPUTE_PROFILE.md) for the integration contract and deployment acceptance gates.


### User-scoped install (feature branch)

Windows PowerShell:

```powershell
.\windows\Install-AVA-ResourceGovernor.ps1
& "$env:LOCALAPPDATA\JGA\BCTComputer\Governor\bct-governor.cmd" governor recommend
```

Linux:

```bash
bash linux/install-ava-resource-governor.sh
"$HOME/.local/share/jga/bct-computer/governor/bct-governor" governor recommend
```

Both installers create a user-level virtual environment, run the repository tests before staging code, and do not require administrator/root access. They do not register services, install kernel modules, alter Defender, or modify global PATH. Existing application code directories are not overwritten.


## Ready Guard system integration

Ready Guard is the repository-wide readiness, integrity, fault-response, and recovery coordination workstream for BCT Computer. It connects existing components without creating a parallel application or bypassing their authority boundaries.

See [Ready Guard System Integration](docs/READY_GUARD_SYSTEM_INTEGRATION.md) for the lifecycle, component responsibilities, current implementation boundaries, adversarial test matrix, and staged release gates.

Baseline replacement is not silent: the first enrollment uses `enroll`; replacing an existing baseline requires `enroll --replace --reason "why this change is approved"`. The previous manifest is retained in `baseline-history`, and a failed evidence commit rolls the manifest back.

**Current status:** integration in progress. The current branch adds anchored enrollment/snapshot manifests, no-follow ledger access, symlink/path checks, streaming atomic restore/quarantine copies, fail-closed Watchdog evidence handling with a persistent safe-mode latch, replay-window saturation protection, verified immutable HOT cache entries, COLD identity validation, serialized memory admission, telemetry input validation, verified-before-sync Supabase evidence export, a wired Watchdog CLI, and conservative readiness reporting in the three-room console.

Regression tests have been added for these changes. **The current-head GitHub Actions runs are failing across the Windows/Linux matrices.** The connected GitHub interface reports failed jobs but does not provide their raw logs or step summaries, so the exact CI failure remains unresolved and no passing test claim is made. Governed SB688 containment, independent SB712 witnesses, complete Phoenix recovery, upload-healing integration, and authenticated remote operator controls remain incomplete.

## BCT Computer three-room runtime (reference increment)

Run the read-only local console:

```powershell
python -m bct_computer.rooms_server --port 8765
```

Open `http://127.0.0.1:8765`. In VS Code, open the repository with `code .`, run the tests, then launch the local dashboard. The Control, Proof, and Braid rooms share one local state response. The dashboard does not execute privileged controls. The 66-strand drawing is a static topology reference; live strand-level flow is not yet implemented.

The AVA memory admission reference pipeline is available in `bct_computer.memory_pipeline`. It stages candidates in SSD verification pockets, writes each gate decision to a local hash-chained gate ledger, runs certify/verify/validate gates, quarantines any failed candidate, and admits only all-gates-passed candidates to its process-local HOT dictionary. Its certify gate currently checks provenance completeness, not digital signatures or an independent witness.

Linux inventory and profile assessment are available in `bct_computer.linux_inventory`. Assessment is read-only and its score is profile alignment, not a security score. It never automatically removes packages or disables services.

See [Three-Room Implementation and Evidence Status](docs/BCT_THREE_ROOM_IMPLEMENTATION_STATUS.md) for exact capability boundaries and remaining work.

## Supabase evidence mirror

Apply `supabase/migrations/20261121_bct_events.sql` in the Supabase SQL editor. Set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` only in the trusted local/server environment, then run:

```powershell
python -m bct_computer.supabase_sync --ledger "$env:LOCALAPPDATA\JGA\BCTComputer\state\evidence.jsonl"
```

Never put the service-role key in browser code, GitHub, or a committed `.env` file. Supabase sync is an evidence mirror, not independent witnessing.


## Supabase shared AVA memory

BCT Computer uses the existing AVA shared memory chain in the JGA jga-apps Supabase project, not a new competing memory store. The project URL recorded in the AVA repository is https://hnczbvhlhzfwscfpltoe.supabase.co. The adapter uses SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY from the trusted local/server environment only.

Apply the existing AVA migrations 001, 002, and 003 first, then apply supabase/migrations/20261121_ava_memory_cursor.sql. The live migration state must be checked before relying on the new cursor RPC. Run:

\`\`\`powershell
python -m bct_computer.supabase_memory verify
python -m bct_computer.supabase_memory sync --witness "$env:LOCALAPPDATA\\JGA\\BCTComputer\\state\\ava-memory-witness.jsonl"
\`\`\`

The client verifies sequence ordering, predecessor linkage, entry IDs, and entry hashes locally against the prior witnessed head before it stages a page through the three-gate memory pipeline. The first sync establishes a local hash-chained baseline; a consistent rewrite before that first sync cannot be detected without an external anchor. The local witness ledger is not independent. The shared memory rows are plaintext at the application layer. Database administrators and anyone with the service-role key can read them. Never store secrets or owner-room private content in the shared chain.

## Navy demonstration

See [docs/NAVY_DEMO_RUNBOOK.md](docs/NAVY_DEMO_RUNBOOK.md) for the topic mapping, three-room demonstration sequence, controlled fault injection, evidence requirements, and the exact implementation gaps. The current code does not yet fulfill the full Linux hardening topic.
