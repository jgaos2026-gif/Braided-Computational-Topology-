# AVA Resource Governor V0.1

**Status:** Implemented prototype on the feature branch; not a validated performance product.

## Purpose

Provide a low-overhead, cross-platform observation and workload-admission layer for AVA/BCT on Windows and Linux. The first release is deliberately conservative: it observes host memory, reports pressure, admits or defers AVA-owned work against explicit budgets, and bounds AVA's reconstructible cache.

## Components

- `bct_computer/governor.py`: Windows GlobalMemoryStatusEx and Linux /proc memory telemetry, Linux CPU/load and disk counters, pressure recommendations, `WorkloadGate`, and `BoundedCache`.
- `bct_computer/ava_bridge.py`: AVA-facing adapter for resource assessment, task admission/release, bounded cache operations, and critical-pressure cache release.
- `bct_computer/cli.py`: `governor sample`, `governor recommend`, and `governor watch` commands.
- `tests/test_resource_governor.py`: unit and host smoke tests.

## Quick use

```powershell
python -m bct_computer.cli governor sample
python -m bct_computer.cli governor recommend
python -m bct_computer.cli governor watch --interval 5 --samples 12 --output .\state\governor.jsonl
```

```bash
python -m bct_computer.cli governor sample
python -m bct_computer.cli governor recommend
python -m bct_computer.cli governor watch --interval 5 --samples 12 --output ./state/governor.jsonl
```

## AVA integration contract

AVA should instantiate one `AVAResourceBridge` for its managed workload domain:

```python
from bct_computer.ava_bridge import AVAResourceBridge

resources = AVAResourceBridge(
    workload_budget_bytes=512 * 1024 * 1024,
    host_reserve_bytes=1024 * 1024 * 1024,
    cache_budget_bytes=128 * 1024 * 1024,
)
decision = resources.request_capacity("embedding-batch-001", 160 * 1024 * 1024)
if decision["admitted"]:
    try:
        run_ava_task()
    finally:
        resources.complete("embedding-batch-001")
else:
    queue_for_later(decision["reason"])
```

Estimates must be conservative peak working-set estimates, not model file size. AVA must call `complete()` in a `finally` path. Cache entries must be reconstructible; do not place sole copies of user data, keys, or irreplaceable state in the evictable cache.

## Safety boundaries

- OS telemetry is read-only. No unrelated process is killed, trimmed, reprioritized, or modified.
- Workload admission is an AVA-side accounting gate, not an OS-enforced memory limit.
- The cache releases only objects explicitly stored in this bridge's bounded cache.
- Critical pressure may release that reconstructible cache; it does not erase durable data.
- The optional JSONL sample log is bounded and is not an independently authenticated evidence ledger.
- Missing telemetry fails closed for workload admission.
- Windows remains in control of scheduling, paging, kernel memory, drivers, and OS security.

## What this release does not yet do

- It does not reclaim arbitrary Windows/Linux RAM or guarantee a percentage reduction.
- It does not yet use Windows Job Objects or Linux cgroups to enforce child-process memory ceilings.
- It does not yet move HOT/WARM/COLD objects transactionally.
- It does not provide independent SB712 witnesses, remote attestation, a privileged service, kernel driver, or Navy accreditation.
- Windows disk latency/queue telemetry is not implemented in this first release; Linux disk counters are cumulative counters, not latency measurements.
- CPU telemetry is currently platform-specific load/counter data, not a complete cross-platform utilization time series.

## Validation required

Run the test suite on both Windows and Linux. Then compare the same workload with and without AVA admission/cache policy, recording physical memory available, commit, page faults/swap, CPU, disk latency, task throughput, p50/p95 task latency, and application responsiveness. Include idle and sustained-load runs, cold/warm cache runs, and failure/restart cases.

A reduction claim is valid only for the measured hardware, OS build, workload, and configuration. The next engineering increment is enforced resource ceilings for AVA-launched child workloads: Windows Job Objects and Linux cgroups v2, each with a fail-safe fallback and integration tests.
