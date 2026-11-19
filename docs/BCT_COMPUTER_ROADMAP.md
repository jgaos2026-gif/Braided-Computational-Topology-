# BCT Computer Engineering Roadmap

## Product boundary
BCT Computer is a Windows-resident layer built on top of Windows. It is not an OS replacement, kernel, hypervisor, antivirus replacement, or guarantee against all failures. First milestone: least-privilege user-mode runtime and observable proof harness.

## Desktop rooms
- Control Room: machine status, workload selection, and human approval.
- Proof Room: timestamped tests, measurements, ledger verification, fault-injection evidence.
- Braid Room: HOT/WARM/COLD placement, manifests, dependencies, staged transfers, checkpoints.
These are intended as separate launchable entry points. They are not separate security domains until identities and permissions are actually isolated.

## Memory plan
1. Measure RAM availability, commit pressure, page faults, CPU, disk latency, and process working sets.
2. Keep the supervisor and in-memory cache bounded.
3. Keep manifests, indexes, checkpoints, and cold objects on SSD.
4. Stage only dependencies required by the selected workload.
5. Evict reconstructible cache entries before increasing paging pressure.
6. Never claim SSD is equivalent to RAM or that an arbitrary model fits in 8 GB.
7. Compare identical workloads on the same machine with and without BCT over repeated runs.

## Integrity and recovery
Enroll only explicitly selected folders. Create baseline manifests and separate snapshots. Hash in bounded chunks. Append timestamped evidence. Quarantine copies rather than deleting or modifying originals during detection. Require human approval for restore. Verify the recovery source and restored target. Preserve incident records.

## Windows integration gates
Before privileged services or system-wide protection claims: threat model; signed binaries and verified updates; service ACL and IPC review; documented Windows APIs; Defender coexistence tests; Safe Mode, disk-full, power-loss and interrupted-update tests; independent security review.

## Offline recovery
A separate folder or partition on the same SSD is not an independent backup. Prefer disconnected or write-protected recovery media with credentials unavailable to the normal runtime.

## Acceptance criteria
- No unapproved writes outside enrolled roots and BCT state.
- Detection does not mutate source files.
- Restore blocked when manifest or source hash fails.
- Ledger tampering detected.
- Memory use bounded and measured.
- Installer validates repository, branch, commit, and test result.
- Public claims linked to reproducible evidence.
