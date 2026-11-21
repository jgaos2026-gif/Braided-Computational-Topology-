# Watchdog / Phoenix Patrol and IronLink 3

## Watchdog / Phoenix Patrol
The first release is a bounded user-mode monitor. It samples host pressure through the existing Resource Governor, asks AVA to defer optional work under pressure, and periodically verifies AVA-owned BraidStore COLD objects. It records bounded local events.

On an integrity fault it enters safe mode: stop optional AVA work, preserve COLD objects, and require an explicitly authorized recovery workflow. It does not automatically rewrite a ledger, delete source data, kill arbitrary processes, or claim to repair Windows/Linux itself.

## IronLink 3
The initial implementation is an in-process authenticated command boundary with an explicit action allowlist, canonical message encoding, HMAC authentication, message IDs, replay rejection, and monotonic accepted-message sequence.

This is not yet authenticated IPC, a network transport, or an independent trust quorum. Before separate processes or machines communicate, replace the in-process boundary with OS-authenticated local IPC / mutually authenticated transport, durable replay state, role-based authorization, rate limits, schema version negotiation, and append-only SB670 evidence integration.

## AVA execution order
AVA plans a task -> IronLink 3 validates the allowed command -> SB689/SB688 policy gates state-changing work -> SBT800 admission budget checks capacity -> BraidStore handles AVA-owned state -> Watchdog observes pressure and integrity -> Phoenix recovery requires authorization -> SB670 records evidence.

The current Python prototype wires only its local resource and storage adapter. The full OASIS runtime integration remains a separate gate. No OS-level memory enforcement or system-wide self-healing is claimed.
