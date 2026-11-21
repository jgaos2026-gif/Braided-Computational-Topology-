# Braided Computation Topology (BCT)

**JGA Enterprises | Research, architecture, and BCT Computer engineering**

This repository is the research and reference-implementation home for **Braided Computation Topology (BCT)**. The product workstream is **BCT Computer**: a Windows-resident layer intended to help resource-constrained computers run workloads more predictably while improving integrity monitoring and recoverability. It does not replace Windows.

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
- `bct_computer/tier_store.py`: explicit AVA-owned HOT/WARM/COLD storage with bounded RAM and SSD caches plus content-addressed COLD objects. It is not a transparent system-wide memory manager and does not encrypt stored values.\n- `docs/BCT_COMPUTER_NEXT_GENERATION_SPEC.md`: proposed next-generation architecture, authority boundaries, Resource Governor, transactional Braid Scheduler, recovery, witness, room, and release specifications.
- `windows/Install-BCTComputer.ps1`: non-destructive developer bootstrap.
- `tests/`: deterministic unit tests for the reference runtime.

## Product boundary

BCT Computer sits **on top of Windows**. Windows remains the operating system, scheduler, memory manager, security boundary, and driver environment. This project does not replace the Windows kernel or claim privileged control of all memory.

The initial reference runtime observes state, hashes only explicitly enrolled folders, records timestamped hash-chained events, copies suspicious content into quarantine evidence, and restores only from a verified snapshot after explicit operator approval. It does not silently delete or overwrite user files, disable Microsoft Defender, or expose a network listener.

## Memory braid

| Tier | Backing | Role |
|---|---|---|
| HOT | RAM | Small active working set and bounded cache |
| WARM | SSD | Staged, dependency-aware working set |
| COLD | SSD / external protected storage | Content-addressed objects, manifests, snapshots, recovery history |

This is a data-placement architecture. SSD is not equivalent to RAM, and the design does not make an arbitrary large model fit into 8 GB. Performance claims require same-machine, same-workload baseline comparisons.

## Security and recovery rules

- No trust promotion based on a single self-reported status.
- No recovery from a source that has not passed integrity verification.
- Preserve the last known-good checkpoint and all incident evidence.
- Three copies checked by one process are not an independent quorum.
- A second folder or partition on the same SSD is not an independent backup.
- Human approval is required before restoring protected files.

## Silence Mesh and Liquid Nodes

The BCT reference runtime now includes a hardened single-process Silence Mesh and
Liquid Node engine in `bct_computer.silence_mesh`. It provides directed authenticated
membranes, freshness and replay checks, silent rejection, edge-scoped quarantine,
quarantine-aware routing, bounded load-flow simulation, isolation/evacuation, and a
hash-chained ledger with optional JSONL persistence.

Run its focused adversarial suite:

```powershell
py -3 -m unittest discover -s tests -p "test_silence_mesh.py" -v
```

The dedicated GitHub Actions matrix runs the suite three consecutive times on Windows
and Ubuntu with Python 3.11 and 3.12. This is a single-process reference engine, not a
kernel firewall, distributed transport, OS memory migration system, or independent
quorum. See [Silence Mesh and Liquid Nodes](docs/SILENCE_MESH_LIQUID_NODES.md) for
security behavior, usage, test scope, and limitations.

## Quick start

Python 3.10+ is recommended. Core integrity functions use the standard library.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m unittest discover -s tests -v
python -m bct_computer.cli --help
```

Run the Windows bootstrap from the repository root:

```powershell
.\windows\Install-BCTComputer.ps1
```

The bootstrap creates an isolated environment, runs tests, and creates starter desktop entry points. It does not install kernel drivers, register privileged services, change Defender policy, or claim system-wide protection.

## Evidence status

This is an engineering reference implementation, not a certified security product. The tests cover only the behavior represented in the test suite. No claim of “no freezes,” “no hackers,” or zero data loss is made. Those outcomes require threat modeling, Windows integration, adversarial testing, independent review, and measured baseline comparisons.

See [docs/BCT_COMPUTER_NEXT_GENERATION_SPEC.md](docs/BCT_COMPUTER_NEXT_GENERATION_SPEC.md) for the integrated architecture. Also see [docs/BCT_COMPUTER_ROADMAP.md](docs/BCT_COMPUTER_ROADMAP.md), [docs/CLAIMS_AND_VALIDATION.md](docs/CLAIMS_AND_VALIDATION.md), and [docs/IMPROVEMENTS_AND_TEST_UPGRADES.md](docs/IMPROVEMENTS_AND_TEST_UPGRADES.md) for delivery phases, claim status, test coverage, engineering rationale, and release gates.


## AVA Resource Governor (cross-platform prototype)

The main branch includes a first observe/admission layer for Windows and Linux:
- `python -m bct_computer.cli governor sample` for a read-only host sample.
- `python -m bct_computer.cli governor recommend` for pressure recommendations.
- `python -m bct_computer.cli governor profile` for conservative host-sized AVA budgets.
- `python -m bct_computer.cli governor watch --interval 5 --samples 12` for bounded sampling.\n- `python -m bct_computer.cli watchdog --interval 5 --scans 12` for AVA Watchdog / Phoenix Patrol, including Braid verification and bounded event logging.\n- `bct_computer.ironlink3.IronLink3` for allowlisted, authenticated in-process AVA control messages.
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


## AVA OS workload containment (V1, opt-in)

The follow-on containment increment adds `bct_computer/process_limits.py`:
- Windows Job Objects for explicit AVA-launched child processes.
- Linux cgroup-v2 scopes under an explicitly delegated user-owned root.
- No system-wide process control, kernel driver, root daemon, Defender changes, or automatic fallback from enforced to uncontained mode.

This is the next enforcement boundary above the existing read-only Resource Governor. It is not enabled by default. The companion AVA integration is proposed separately in [ava-unified PR #2](https://github.com/jgaos2026-gif/ava-unified/pull/2); the combined launcher has not yet passed end-to-end OS-containment tests. See [AVA OS Workload Containment V1](docs/AVA_OS_WORKLOAD_CONTAINMENT_V1.md) for exact semantics, platform requirements, and validation gates. See [AVA + BCT Computer: Windows/Linux Host Layer V1](docs/AVA_BCT_WINDOWS_LINUX_SYSTEM_V1.md) for the integrated system map, memory policy, Navy-relevant operating modes, evidence boundaries, and delivery sequence.
