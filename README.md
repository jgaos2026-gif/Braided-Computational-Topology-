# Braided Computation Topology (BCT)

**JGA Enterprises | Research, architecture, and BCT Computer engineering**

This repository is the research and reference-implementation home for **Braided Computation Topology (BCT)**. The product workstream is **BCT Computer**: a Windows-resident layer intended to help resource-constrained computers run workloads more predictably while improving integrity monitoring and recoverability. It does not replace Windows.

## Repository contents

- `braid_field_engine.py`: transactional simulation/research engine, not a Windows resource manager.
- `ARCHITECTURE_SPEC.md`: wider BCT/OASIS architecture specification.
- `README_OMEGA72_SEED.md`: OMEGA-72 research seed.
- `bct_computer/`: local reference runtime for resource status, hash manifests, append-only evidence, quarantine copies, verified restoration, and bounded TIE-1 topology analysis.
- `bct_computer/topology.py`: experimental Artin braid action, TES/ETH fingerprints, and bounded abstract simplicial-complex validation. Analysis only; not a trust or cryptographic authority.
- `docs/BCT_COMPUTER_NEXT_GENERATION_SPEC.md`: proposed next-generation architecture, authority boundaries, Resource Governor, transactional Braid Scheduler, recovery, witness, rooms, and TIE-1 integration.
- `docs/BCT_TOPOLOGICAL_INTEGRITY_ENGINE.md`: TIE-1 mathematical model, integration flow, hard limits, tests, and non-claims.
- `windows/Install-BCTComputer.ps1`: non-destructive developer bootstrap.
- `tests/`: deterministic unit tests for the reference runtime and TIE-1.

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

## TIE-1 topology analysis

TIE-1 is an experimental analysis layer, not an admission gate or security boundary. It checks bounded Artin braid relations, derives TES from the canonical Artin action plus state/policy digests, derives ETH from the exact ordered trace, and validates finite abstract simplicial complexes used to model higher-order relationships.

Run the Proof Room topology check:

```powershell
python -m bct_computer.cli topology --strands 3 --crossing 1:1 --crossing 2:-1
```

The command is analysis-only. It does not authorize operations, sign evidence, establish independent quorum, or promote state.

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
.\\.venv\\Scripts\\Activate.ps1
python -m unittest discover -s tests -v
python -m bct_computer.cli --help
```

Run the Windows bootstrap from the repository root:

```powershell
.\\windows\\Install-BCTComputer.ps1
```

The bootstrap creates an isolated environment, runs tests, and creates starter desktop entry points. It does not install kernel drivers, register privileged services, change Defender policy, or claim system-wide protection.

## Evidence status

This is an engineering reference implementation, not a certified security product. The tests cover only the behavior represented in the test suite. No claim of “no freezes,” “no hackers,” or zero data loss is made. Those outcomes require threat modeling, Windows integration, adversarial testing, independent review, and measured baseline comparisons.

See [docs/BCT_COMPUTER_NEXT_GENERATION_SPEC.md](docs/BCT_COMPUTER_NEXT_GENERATION_SPEC.md) for the integrated architecture. See [docs/BCT_TOPOLOGICAL_INTEGRITY_ENGINE.md](docs/BCT_TOPOLOGICAL_INTEGRITY_ENGINE.md) for TIE-1. Also see [docs/BCT_COMPUTER_ROADMAP.md](docs/BCT_COMPUTER_ROADMAP.md), [docs/CLAIMS_AND_VALIDATION.md](docs/CLAIMS_AND_VALIDATION.md), and [docs/IMPROVEMENTS_AND_TEST_UPGRADES.md](docs/IMPROVEMENTS_AND_TEST_UPGRADES.md) for delivery phases, claim status, test coverage, engineering rationale, and release gates.
