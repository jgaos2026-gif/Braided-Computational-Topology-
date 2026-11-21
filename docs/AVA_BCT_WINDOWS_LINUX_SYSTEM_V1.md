# AVA + BCT Computer: Windows/Linux Host Layer V1

**Owner:** JGA Enterprises  
**Product:** BCT Computer  
**Intelligence/orchestration:** AVA  
**Status:** Integrated reference architecture with cross-platform prototypes and open implementation PRs. Not a production security product, Navy-approved system, ATO, or certified memory manager.

## Mission

Place a bounded, observable, integrity-aware workload layer above Windows and Linux. The host operating system remains authoritative for kernel scheduling, paging, drivers, filesystem permissions, and security. AVA is the intelligence and orchestration layer; BCT provides resource policy, memory placement, integrity evidence, and process boundaries for explicitly enrolled AVA workloads.

The target is constrained computers, including an 8 GB RAM / SSD system, and edge environments where power, memory, storage, and network availability are limited. Navy-relevant use cases include shipboard/edge compute, disconnected operation, heterogeneous Windows/Linux nodes, recoverable local state, and auditable changes. These are engineering targets, not claims about confirmed Navy requirements or adoption.

## System layout

    AVA INTELLIGENCE / OASIS
    task intent • priority • memory estimate • offline state
                         |
                         v
    SBT800 RESOURCE GOVERNOR
    host telemetry • budgets • pressure • admit/defer
                         |
              +----------+----------+
              |                     |
              v                     v
    AVA WORKLOAD GATE        OS PROCESS SCOPE
    reservation accounting  Windows Job Object
    bounded concurrency     Linux cgroup v2
              |                     |
              +----------+----------+
                         |
                         v
                AVA-OWNED WORKLOADS
    embedding • indexing • sync • proof scans • tool workers
                         |
                         v
                  SB712 MEMORY BRAID
               HOT RAM / WARM SSD / COLD SSD
                         |
                         v
                 SB688 INTEGRITY SPINE
    enrolled roots • hashes • evidence • quarantine copies
                         |
                         v
              WATCHDOG / PHOENIX PATROL
    pressure scan • storage verification • safe-mode report
                         |
                         v
               IRONLINK 3 / OASIS CONTROL
        allow-listed component messages and status reports

    SB689 admission / SB690 transaction / SB712 witnesses:
    architecture contracts and separate implementation gates.

## Layer responsibilities

### 1. Host adapters

- Windows memory and commit telemetry through supported Windows APIs.
- Linux memory, CPU, page-fault, swap, and disk counters through kernel interfaces.
- Common JSON evidence schema; unavailable metrics remain null/unknown rather than being guessed.
- Read-only observation. The host OS retains control.

### 2. SBT800 Resource Governor

- Derives conservative profiles from physical RAM.
- Calculates pressure recommendations from available memory and commit headroom.
- Provides in-process WorkloadGate reservations so AVA can admit or defer work using estimated peak working set.
- Uses bounded byte/item LRU caches for reconstructible AVA data.
- Under critical pressure, releases only caches explicitly owned by the AVA bridge. It does not delete user files or kill unrelated applications.

### 3. AVA process containment

- Windows: a shared Windows Job Object for AVA child services, with a job-wide commit ceiling. Children are created suspended, assigned, and resumed.
- Linux: a shared cgroup-v2 scope beneath an operator-delegated directory, with memory.high, memory.max, pids.max, and optional cpu.max.
- Disabled by default. When explicitly requested, inability to establish the boundary stops AVA startup instead of silently running outside it.
- Only child processes launched by AVA are in scope. The AVA parent, unrelated desktop applications, and separately running model servers remain outside unless explicitly launched through the supervisor.

### 4. SB712 Memory Braid / BraidStore

- HOT: bounded in-process RAM cache.
- WARM: bounded compressed SQLite cache on SSD.
- COLD: content-addressed compressed object files on SSD.
- Values are written through a content digest and retrieved only after digest verification.
- This is an explicit API for AVA-owned reconstructible state. It is not transparent migration of arbitrary Python objects or all Windows/Linux memory.
- Current BraidStore compresses but does not encrypt stored values.

### 5. SB688 integrity and recovery boundary

- Hash manifests and verification for explicitly enrolled folders.
- Evidence-copy quarantine and operator-approved restore from a verified snapshot.
- The current local hash chain is tamper-evident against partial edits, not independent authentication against a privileged administrator who can rewrite the same trust domain.
- No system-wide filesystem interception, kernel protection, or malware-prevention claim.

### 6. Watchdog, Phoenix, IronLink 3, and OASIS

- Watchdog samples pressure and periodically verifies BraidStore; known storage-integrity failures enter safe mode and stop optional work.
- IronLink 3 currently provides an in-process authenticated allow-listed dispatch primitive. It is not yet an authenticated cross-process IPC or network transport.
- Phoenix recovery, SB689 admission, SB690 transaction commit, and independent SB712 witnesses remain separately gated. Three identities in one process are not an independent quorum.
- The Control / Proof / Braid console is an operator view and local proof lab, not itself the memory engine or a production recovery authority.

## 8 GB starting profile

The current profile is a conservative starting policy, not a measured optimum:

| Resource | Current 8 GB profile |
|---|---:|
| AVA workload reservation budget | 512 MiB |
| Host available-memory reserve floor | 2 GiB |
| Reconstructible AVA cache | 128 MiB |
| HOT state cache | 32 MiB |
| WARM SSD cache | 256 MiB |
| OS process group hard limit | Operator-configured; no default |

The workload reservation budget is accounting inside AVA. It is not an OS reservation. The OS process group limit is separate and must be configured explicitly. On Linux, the default memory.high is 80% of the configured memory.max unless overridden. On Windows, Job Object memory limits apply to job commit, not a guaranteed resident working-set cap.

A model server running outside the AVA child group can still dominate memory use. Model size on disk is not a reliable estimate of peak working set. AVA must use model-specific measured estimates and avoid concurrent large model loads.

## Navy-relevant operating modes

- Connected: local work proceeds within policy; permitted evidence and state may synchronize through authenticated channels.
- Degraded link: continue authorized local work, queue outbound events, reject stale remote instructions, and record synchronization lag.
- Disconnected: remain useful locally without pretending external witness confirmation is available. Actions that require an unavailable witness remain blocked unless a separately approved degraded policy exists.
- Recovery: halt promotion of affected state, preserve evidence, verify checkpoint provenance/freshness, stage restore, validate, and require operator authorization before rejoin.

The operating-mode policy is an architecture target. Durable disconnected queues, monotonic remote freshness enforcement, independent witnesses, and fleet rollout are not all implemented in the current prototype.

## Security rules

1. Run as a standard user wherever possible.
2. Never disable Defender, firewall, secure boot, or OS protections as an optimization.
3. Do not store secrets, private keys, classified information, or mission-critical data in the current unencrypted BraidStore.
4. Do not let pressure policy delete original user or mission data.
5. Do not silently drop a requested OS process boundary.
6. Preserve a last-known-good checkpoint and incident evidence; do not call a local hash chain independent certification.
7. Treat a second folder on the same SSD as neither offline isolation nor an independent backup.
8. Require external key custody, signed packages, independent witnesses, and platform security review before operational or government deployment.

## Implementation and evidence status

| Capability | Status |
|---|---|
| Windows/Linux host memory and pressure telemetry | Implemented prototype; CI tested |
| Hardware-sized AVA profiles and workload admission | Implemented in BCT reference runtime |
| Bounded AVA embedding cache and critical-pressure trim | Integrated in AVA feature PR; CI tested |
| HOT/WARM/COLD BraidStore | Implemented explicit store; compression only, not encryption |
| Windows Job Object child containment | Implemented opt-in primitive; Windows CI child-launch test passed |
| Linux delegated cgroup-v2 containment | Implemented opt-in primitive; delegated-host enforcement test still required |
| AVA multi-service launcher integration | Implemented in open AVA feature PR; CI tests passed; OS containment disabled by default |
| Control / Proof / Braid console proof cycle | Prototype in open AVA feature PR; local lab scope only |
| System-wide RAM optimization / arbitrary process reclaim | Not implemented |
| Automatic transparent memory migration | Not implemented |
| Independent SB712 witness quorum / remote attestation | Not implemented |
| Navy authorization, ATO, certification, mission deployment | Not claimed |

## Required benchmark program

Before stating that BCT reduces RAM pressure or improves performance, run the same workload on the same machine with BCT disabled and enabled. Record:

- physical memory available, used, and peak;
- commit charge and commit limit;
- page faults and major faults where available;
- swap/pagefile in/out;
- CPU utilization and throttling;
- disk reads/writes and latency where supported;
- AVA service RSS/working set and peak;
- task throughput and p50/p95 latency;
- UI responsiveness, freezes, failed allocations, and service restarts.

Run idle, interactive, sustained, cold-cache, warm-cache, pressure, restart, and 24-hour endurance scenarios. Publish raw outputs, machine/OS/Python versions, commit SHA, exact commands, and failures. A result applies only to the tested hardware and workload.

## Delivery sequence

1. Review and merge the BCT OS containment primitive only after its CI and code review.
2. Review and merge the AVA launcher integration after the BCT dependency is available.
3. Install the BCT package into AVA's exact Python environment; verify the host profile and cache caps.
4. On Windows, run a contained disposable AVA child workload before enabling the full AVA service group.
5. On Linux, provision a delegated cgroup-v2 root, verify controllers, and test a disposable child before AVA launch.
6. Capture a Pavilion baseline, enable AVA-owned cache controls, and compare.
7. Tune workload budgets and process limits only from measured results.
8. Add authenticated IPC, signed checkpoints, independent witnesses, offline queue/replay tests, and adversarial recovery tests before any Navy operational evaluation.
