# Claims and Validation Register

| Claim | Current status | Evidence required |
|---|---|---|
| Runs on top of Windows | Design boundary | Supported Windows integration tests |
| Lower memory pressure | Research target | Repeated same-machine baseline comparison of RAM, commit, page faults and latency |
| Fewer freezes | Unproven target | Long-duration workload trials with hangs and user-visible latency |
| Better data integrity | Limited prototype | Adversarial mutation, path traversal, ledger tamper, crash and power-loss tests |
| Self-healing | Narrow approved restore path only | Fault injection, verified snapshots, approval gates, rollback tests |
| Protection from hackers | Not established | Threat model, penetration test, Windows hardening review and independent audit |
| Zero data loss | Not claimed | Defined failure model and durability testing; absolute zero loss cannot be guaranteed |

Use precise language: designed to, prototype, measured in this test, and not yet validated. Never present roadmap work as implemented or claim unhackable/no freezes/zero data loss.
