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
- `docs/BCT_COMPUTER_NEXT_GENERATION_SPEC.md`: proposed next-generation architecture, authority boundaries, Resource Governor, transactional Braid Scheduler, recovery, witness, room, and release specifications.
- `windows/Install-BCTComputer.ps1`: non-destructive developer bootstrap.
- `tests/`: deterministic unit tests for the reference runtime.

## New experimental computation: TMBR-1

The research branch `research/triaxial-mobius-routing-v1` adds the **Triaxial Möbius-style Braid Router (TMBR-1)**:
- a finite 3 × 3 × 3 cell graph with bidirectional movement;
- a reversible X-boundary seam that reflects Y and flips orientation parity;
- ordered anchor checkpoints and blocked-cell logic constraints;
- breadth-first shortest-path routing and a separate route verifier.

This is an experimental graph computation, not a production scheduler or security feature. See [the model specification](docs/TMBR1_TRIAXIAL_MOBIUS_ROUTER.md) and [initial graph experiment](docs/TMBR1_INITIAL_GRAPH_EXPERIMENT.md). Reproduce with `python -m unittest tests.test_triaxial -v` and `python experiments/benchmark_tmbr1.py`.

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
