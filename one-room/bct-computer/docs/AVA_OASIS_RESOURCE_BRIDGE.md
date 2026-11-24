# AVA / OASIS Resource Bridge Integration Contract

**Status:** Adapter API implemented in the BCT Computer feature branch. The existing OASIS/AVA runtime has not yet been wired to call it.

## Placement in the JGA architecture

- **AVA** remains the intelligence and workload planner.
- **SBT800** owns resource policy and admission budgets.
- **SB712 Memory Braid** is represented by the explicit `BraidStore` API: bounded HOT RAM cache, bounded WARM SSD cache, and durable COLD content-addressed objects.
- **SB689** remains the authorization/admission boundary for state-changing operations.
- **SB690** remains the transaction coordinator.
- **SB688** remains the integrity and containment boundary.
- **Phoenix** remains the approval-gated recovery coordinator.
- **SB670** remains the evidence ledger.
- **IronLink 3** remains the governed control/telemetry plane.

The Resource Bridge does not replace or bypass any of these controls. It supplies resource facts and an AVA-side budget API.

## Long-lived AVA integration

Create one bridge when AVA starts. Use a persistent state directory owned by AVA. The bridge samples the host and chooses a conservative starting profile:

```python
from pathlib import Path
from bct_computer.ava_bridge import AVAResourceBridge

resources = AVAResourceBridge.for_host(
    state_root=Path.home() / ".local" / "share" / "JGA" / "AVA" / "braid"
)
print(resources.profile)
```

Before launching an optional or memory-heavy AVA workload, estimate its peak working set and request admission:

```python
decision = resources.request_capacity(
    task_id="ava-embedding-batch-0007",
    estimated_peak_bytes=160 * 1024 * 1024,
)
if not decision["admitted"]:
    enqueue_for_later(decision["reason"])
else:
    try:
        run_task()
    finally:
        resources.complete("ava-embedding-batch-0007")
```

The estimate is a conservative peak-memory reservation, not the model file size. Always release the reservation in a `finally` block. The gate is in-process accounting; it is not an OS-enforced limit and reservations are not durable across AVA restarts. AVA must reconcile any child processes before resuming task admission after a crash.

## AVA memory placement

Use the BraidStore API only for state AVA explicitly owns and can serialize:

- `put_memory(key, value)`: write durable COLD content first, then populate bounded WARM/HOT caches.
- `get_memory(key)`: read HOT, then WARM, then verified COLD.
- `delete_memory(key)`: remove the logical key and HOT reference; COLD content is retained.
- `braid_status()`: report tier occupancy.
- `cache_put/cache_get`: use only for reconstructible transient data.
- `pressure_response()`: return policy advice and release the bridge's reconstructible transient cache plus BraidStore HOT cache under critical pressure; COLD state remains available for reload.

Do not put secrets, cryptographic keys, classified information, or sole copies of mission/user data into this unencrypted prototype. Do not move original files into the braid as an automatic optimization. Enroll/copy only under explicit policy and preserve originals by default.

## Required OASIS integration sequence

1. Start the BCT resource observer in read-only mode.
2. AVA obtains the detected host profile and current sample.
3. AVA classifies tasks by priority, deadline, estimated peak RAM, and whether work is optional.
4. AVA requests a budget reservation before starting work.
5. If denied, AVA queues/defer optional work; it does not kill unrelated processes.
6. AVA stores reconstructible long-lived context via BraidStore rather than unbounded in-process collections.
7. On critical pressure, AVA pauses optional work and releases only reconstructible bridge cache entries.
8. Every state-changing data movement must pass OASIS authorization and transaction gates.
9. AVA records the admission decision, task completion, tier movement, and failures through the existing OASIS evidence path once a governed adapter is wired.
10. On restart, AVA verifies BraidStore COLD objects and rebuilds only its bounded HOT/WARM caches.

## Current integration gap

The OASIS repository currently contains PowerShell storage commands and a documented SBT800 role, but its current runtime does not yet instantiate this Python bridge or automatically route AVA memory/task execution through it. A separate OASIS integration change is required. Do not describe the two repositories as one live connected runtime until that integration and its end-to-end tests exist.

## Next implementation gates

- Authenticated local IPC contract between OASIS/AVA and the Python bridge, with strict request schemas and owner/policy checks.
- Windows Job Objects and Linux cgroups v2 for enforceable limits on AVA-launched child workloads.
- Restart reconciliation for child processes and reservations.
- Encryption at rest using OS-protected key management; signed manifests and independent SB712 witness.
- Transactional dependency-aware HOT/WARM/COLD movement and measured storage accounting.
- End-to-end AVA task planner tests under memory pressure, link loss, process restart, and corrupted cache.


## Install the Python bridge into AVA's environment

The BCT repository is now an editable-installable Python package. From the BCT checkout, using the same Python environment that runs `ava-merged`:

```powershell
python -m pip install -e .
python -c "from bct_computer.ava_bridge import AVAResourceBridge; print('BCT bridge import OK')"
```

```bash
python3 -m pip install -e .
python3 -c "from bct_computer.ava_bridge import AVAResourceBridge; print('BCT bridge import OK')"
```

The AVA integration still needs to instantiate and call the bridge inside AVA's runtime. Installing the package alone does not wire it into the orchestrator or memory path.
