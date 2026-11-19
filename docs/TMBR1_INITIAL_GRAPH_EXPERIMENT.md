# TMBR-1 Initial Exhaustive Graph Comparison

**Status:** Small finite-graph experiment; not a computer-performance benchmark.
**Model:** TMBR-1, 3 × 3 × 3 cells with the reversible X-seam reflection and orientation parity.
**Comparison:** Ordinary non-wrapping 3 × 3 × 3 grid using Manhattan shortest-path distance.
**Workload:** Every ordered start/end cell pair, including same-cell pairs: 27 × 27 = 729 pairs. No blocked cells or required anchors.

## Observed result

| Measure | TMBR-1 | Plain grid |
|---|---:|---:|
| Mean route steps | 2.2963 | 2.6667 |
| Maximum route steps | 4 | 6 |
| Pairs with shorter TMBR route | 198 | — |
| Pairs with equal route length | 531 | — |
| Pairs with longer TMBR route | 0 | — |

The observed mean route length is 13.9% lower than the plain-grid mean for this exact endpoint set (calculated as 1 - 2.2963 / 2.6667). The difference is expected from the extra wraparound X-seam edges in the TMBR graph. It is a graph-distance result, not evidence of faster execution, lower memory use, better recovery, or an advantage on real workloads.

## Reproduction

From repository root:

```powershell
python experiments/benchmark_tmbr1.py
python -m unittest tests.test_triaxial -v
```

The benchmark enumerates all 729 endpoint pairs. The unit suite additionally checks route validity, seam reversibility, anchor ordering, blocked-cell exclusion, and invalid input rejection.

## Interpretation and limits

- This experiment establishes a narrow property: adding the specified reversible seam can shorten or preserve graph paths for the tested finite endpoint set.
- It does not compare equal edge sets. The plain grid lacks the TMBR wraparound seam by definition.
- It does not establish computational speedup. Both route search and baseline distance are tiny graph computations.
- It does not show that the topology is better for resource scheduling, memory placement, security, AI inference, or fault recovery.
- The next fair experiment must compare implementations on the same graph and same constraints, then compare against a conventional scheduler on a representative workload with end-to-end metrics.
