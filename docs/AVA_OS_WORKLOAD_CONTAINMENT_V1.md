# AVA OS Workload Containment V1

**Status:** implementation increment under review. This is an opt-in user-mode boundary for processes explicitly launched by AVA. It is not a system-wide RAM manager and does not control unrelated applications.

## Why this layer exists

The merged BCT Resource Governor already observes Windows/Linux memory pressure, derives conservative host profiles, admits AVA-owned work against estimates, and bounds reconstructible HOT/WARM caches. AVA's current launcher still starts its service processes without OS-enforced per-workload ceilings. The in-process admission ledger alone cannot stop an admitted child from exceeding its estimate.

This increment adds native OS containment primitives:

- **Windows:** a Windows Job Object with a job-wide committed-memory ceiling. Children launched through `WindowsJobObject.launch()` are created suspended, assigned to the job, then resumed. The job does not set `KILL_ON_JOB_CLOSE`.
- **Linux:** a cgroup-v2 scope beneath an explicitly delegated user-owned cgroup directory. It applies `memory.high`, `memory.max`, and `pids.max`, with optional `cpu.max`. A small shell wrapper moves itself into the cgroup before `exec` starts the requested program.

## Authority and safety boundaries

- No kernel module, root daemon, Windows service, Defender change, global scheduler change, or machine-wide policy change.
- No attempt to attach to or modify arbitrary unrelated processes.
- Windows Job Object assignment is scoped to processes explicitly launched or attached by the caller.
- Linux requires a delegated cgroup-v2 directory where `memory` and `pids` controllers are already enabled. The code refuses the system cgroup root and does not modify parent controller settings.
- `attach_pid()` is a late attachment and has a race before assignment. Prefer `launch()` for a child that must start inside the boundary.
- A Linux `memory.max` breach can cause the kernel to OOM-kill a process in that cgroup. Set limits only after measuring the workload and preserve host headroom.
- A Windows Job Object memory limit constrains job commit, not a guaranteed resident working-set target. It can cause allocation failures.
- Closing the Windows Job Object handle does not intentionally terminate assigned processes. Linux cgroup scope cleanup refuses to remove a populated scope.
- This does not guarantee lower total machine RAM use. It constrains only the explicit child workload domain.

## API sketch

```python
from bct_computer.process_limits import WindowsJobObject

with WindowsJobObject(512 * 1024 * 1024) as scope:
    child = scope.launch(["python", "-m", "your_ava_worker"])
    return_code = child.wait()
```

Linux requires an administrator/operator-provisioned delegated path, for example a user systemd slice with memory and pids controllers delegated. The caller passes that exact path:

```python
from pathlib import Path
from bct_computer.process_limits import LinuxCgroupV2Scope

scope = LinuxCgroupV2Scope(
    Path("/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service/app.slice"),
    "ava-worker-01",
    memory_high_bytes=384 * 1024 * 1024,
    memory_max_bytes=512 * 1024 * 1024,
    pids_max=32,
)
child = scope.launch(["python3", "-m", "your_ava_worker"])
```

The Linux example is illustrative: the actual delegated path and controller availability vary by distribution and systemd configuration. Do not create or modify cgroups under the system root to make this example work.

## Integration with AVA

The next integration change should replace AVA's unmanaged child-process launch path with a supervisor that:
1. classifies each AVA service by criticality and estimated peak memory;
2. asks `AVAResourceBridge.request_capacity()` before admitting optional/background work;
3. launches only explicitly enrolled child workloads inside a native OS scope where configured;
4. pauses/defer optional indexing, embeddings, sync, and proof scans under pressure;
5. releases the admission reservation when the child exits;
6. records the decision, process exit, resource profile, and containment mode in the evidence log.

Required core services must not silently disappear when budgets are exhausted. The supervisor must distinguish required services from deferrable jobs and fail visibly if a requested hard OS limit cannot be established. No automatic fallback from enforced mode to uncontained mode is allowed.

## Validation gates

- Windows 11 and supported Windows Server versions: create job, launch suspended child, assign before resume, observe exit, verify memory-limit configuration, and test nested-job restrictions.
- Linux cgroup v2: delegated controller detection, scope creation, pre-exec placement, memory.high throttling, memory.max behavior, pids.max, populated-scope cleanup, and no changes outside the delegated root.
- Process restart, AVA crash, scope cleanup, child crash, and host pressure tests.
- Same machine/workload baseline comparison: physical available memory, commit, page faults/swap, CPU, I/O, throughput, p50/p95 latency, and UI responsiveness.

## Security status

This is a process-containment primitive, not an independent security certification. BCT's current BraidStore still compresses but does not encrypt its values. Local SHA-256 content addressing is not independent authentication against a privileged local attacker. Keep secrets, keys, classified information, and mission-critical data out of this prototype.
