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
- Critical pressure may release the bridge's reconstructible transient cache and BraidStore HOT cache; it does not erase durable COLD data.
- The optional JSONL sample log is bounded and is not an independently authenticated evidence ledger.
- Missing telemetry fails closed for workload admission.
- Windows remains in control of scheduling, paging, kernel memory, drivers, and OS security.

## What this release does not yet do

- It does not reclaim arbitrary Windows/Linux RAM or guarantee a percentage reduction.
- It does not yet use Windows Job Objects or Linux cgroups to enforce child-process memory ceilings.
- It does not yet move HOT/WARM/COLD objects transactionally.
- It does not provide independent SB712 witnesses, remote attestation, a privileged service, kernel driver, or Navy accreditation.
- Windows disk latency/queue telemetry is not implemented in this first release; Linux disk counters are cumulative counters, not latency measurements.
- CPU busy percentage is calculated from deltas after the first sample; Linux also reports load averages. These are host-wide counters, not per-process attribution. Windows disk latency/queue remains unavailable in this release.

## Validation required

Run the test suite on both Windows and Linux. Then compare the same workload with and without AVA admission/cache policy, recording physical memory available, commit, page faults/swap, CPU, disk latency, task throughput, p50/p95 task latency, and application responsiveness. Include idle and sustained-load runs, cold/warm cache runs, and failure/restart cases.

A reduction claim is valid only for the measured hardware, OS build, workload, and configuration. The next engineering increment is enforced resource ceilings for AVA-launched child workloads: Windows Job Objects and Linux cgroups v2, each with a fail-safe fallback and integration tests.


## Explicit AVA memory braid storage

The branch also adds `bct_computer/tier_store.py` with `BraidStore`:
- **HOT:** bounded in-process LRU cache, measured by caller-supplied serialized byte size.
- **WARM:** bounded SQLite SSD cache of compressed objects, evicted by least-recently-used timestamp.
- **COLD:** content-addressed compressed object files, written through a temporary file and atomic replacement before the metadata transaction commits.
- Reads verify the SHA-256 digest after decompression. A corrupt WARM cache entry is discarded and reconstructed from COLD; a corrupt or missing COLD object fails closed.
- Updating a key writes a new content-addressed object and commits its metadata mapping. Old cold blobs are retained; garbage collection is intentionally not automatic.
- Logical delete removes the key mapping and HOT cache entry but retains COLD bytes.

AVA can opt into this store through `AVAResourceBridge(state_root=...)`, then call `put_memory`, `get_memory`, `delete_memory`, and `braid_status`. This is an explicit API: it does not transparently capture or migrate arbitrary AVA Python objects. The AVA memory layer must deliberately route reconstructible state through it.

**Security boundary:** On POSIX, BraidStore requires private 0700 state/cold directories and sets the SQLite database to 0600. On Windows it relies on inherited user-profile ACLs, which this prototype does not independently verify. BraidStore compresses but does not encrypt data. SHA-256 detects accidental corruption when the expected digest is trusted; it does not authenticate a local database that an administrator can rewrite. Do not store credentials, cryptographic keys, classified information, or other sensitive data in this prototype. Encryption with platform-protected keys, signed manifests, and an independent checkpoint witness are separate required work.


## Hardware-sized starting profile

`python -m bct_computer.cli governor profile` reports a conservative profile from detected physical RAM. AVA can use `AVAResourceBridge.for_host(state_root=...)` to initialize those limits.

For an 8 GB host, the initial profile is:
- 512 MB maximum reserved AVA/BCT workload estimate;
- 2 GB host headroom floor;
- 128 MB transient reconstructible AVA cache;
- 32 MB HOT state cache;
- 256 MB WARM SSD cache.

These are starting policy values, not measured optimal settings. They do not reserve physical RAM with the operating system and do not include the memory requirements of a separately running LLM. Tune only after measuring the actual machine and workload.
