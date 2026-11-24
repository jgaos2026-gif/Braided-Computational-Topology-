# IRONLINK3 Watch Room and Hardening Subsystem

## Watch Room

The Watch Room is a local observation room installed at:

```text
C:\IRONLINK3\WATCH_ROOM
```

It records configured local targets, hashes sampled files, writes a knowledge map, explains the current state, and generates its own room page at:

```text
C:\IRONLINK3\WATCH_ROOM\room\index.html
```

It is connected to the existing IRONLINK3/JGA evidence surface by mirrored status files:

```text
C:\JGA_ENTERPRISE\Proof\IRONLINK3\watch_room_status.json
C:\JGA_ENTERPRISE\Modules\IRONLINK3\WATCH_ROOM\status.json
```

## Hardening Subsystem

The hardening subsystem is installed at:

```text
C:\IRONLINK3\HARDENING_SUBSYSTEM
```

It verifies critical files, compares mirrors, validates known hash chains, and records review items such as unexpected scripts inside the UAP/Stitch adapter. It does not clean up automatically.

## Boundaries

These subsystems do not perform keylogging, credential capture, deletion, moving, firewall changes, public listener creation, external connector actions, or hack-back behavior. Any cleanup or persistent background service should remain owner-approved.
