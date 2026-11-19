# TMBR-1: Triaxial Möbius-style Braid Router

**Status:** Experimental reference computation. Not a production scheduler, security boundary, or validated performance improvement.

## Purpose

TMBR-1 is a first executable experiment in BCT's multidimensional, bidirectional-pathway idea. It models a 3 × 3 × 3 cell space (27 spatial cells) with a two-state orientation bit, giving at most 54 routing states. A route can move in either direction along each of three axes.

## The computation

A state is:

`(x, y, z, p)`, where each coordinate is 0, 1, or 2 and orientation parity `p` is 0 or 1.

Ordinary moves change one coordinate by one unit. At the X boundary, the route wraps to the opposite X face, reflects Y (`y := 2-y`), and flips parity (`p := p XOR 1`). This creates a reversible, Möbius-style twisted seam in a finite graph. It is deliberately described as a discrete graph construction, not as a physical Möbius manifold or extra spatial dimension.

### Three computational roles

- **Anchor knots:** ordered required checkpoint cells. The route is computed leg by leg through them.
- **Logic knots:** blocked cells that a route is forbidden to enter. They represent hard constraints, not cryptographic authorization.
- **Möbius-style seam:** a reversible boundary transformation that couples X wraparound to Y reflection and parity inversion.

The router uses breadth-first search over the finite state graph. Each transition has unit cost, so each leg is shortest in this unweighted graph. Tie-breaking is deterministic. The endpoint parity can be constrained.

## What V1 can establish

- The graph and transition rules are executable.
- The X seam is reversible: traversing it backward restores the original cell and parity.
- The route avoids blocked cells and includes ordered anchor checkpoints.
- A separate route verifier checks each transition and endpoint.

## What it does not establish

- It does not prove that this graph improves BCT Computer performance.
- It does not yet implement a braid group representation, multi-agent strand crossings, weighted scheduling, RAM/SSD placement, or SB688/SB712 trust enforcement.
- It does not provide cryptographic security, consensus, or quantum behavior.
- It does not prove that a Möbius topology is computationally superior to an ordinary grid.

## Reproducible tests

From repository root:

```powershell
python -m unittest tests.test_triaxial -v
```

The tests cover route existence, seam reflection/parity flip, reverse traversal, ordered anchors, blocked-cell exclusion, invalid input rejection, and independent route-shape verification. Passing these tests demonstrates only those modeled properties.

## Next experiment

Compare TMBR-1 against an ordinary 3 × 3 × 3 grid router using identical start/end pairs, blocked cells, anchor requirements, and cost rules. Record route length, explored states, runtime, memory, and failure rate. Do not claim an advantage unless repeated measurements show one without weakening correctness.
