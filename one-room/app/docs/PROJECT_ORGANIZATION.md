# IROONLINK3 Project Organization

This workspace is organized around local defensive proof, topology modeling, and verification.

## Source Files

- `index.html` — static control room entrypoint.
- `server.js` — local Node backend for health, topology, OASIS unity subsystem status, program inventory, event ledger, and adapter status.
- `package.json` — Node test/start commands.
- `WATCHDOG.ps1` — local-only watchdog heartbeat and proof writer.
- `Verify-IROONLINK3.ps1` — full local verification entrypoint.
- `Start-ControlRoom.ps1` — static local server launcher.
- `Start-ProtectionNode.ps1` — protection-node patrol launcher.
- `Install-UAPStitchBrick.ps1` — local-only UAP Stitch Brick adapter installer.

## Source Directories

- `scripts/` — Python and browser runtime modules.
- `tests/` — Python and Node test suites.
- `styles/` — control room CSS.
- `docs/` — architecture and operating notes.
- `data/` — source topology plus ignored generated ledgers.
- `archives/` — preserved zip/backups kept out of the root.

## Generated Or Local-State Directories

- `state/` — watchdog/protection runtime output, ignored.
- `.pytest_cache/` — test cache, ignored.
- `__pycache__/` — Python bytecode cache, ignored.
- `node_modules/` — npm dependencies, ignored.

## Track Versus Ignore

Track source topology:
- `data/jgaos_node_topology.json`

The source topology also records the OASIS unity map for OASIS, OASIS Prime, AVA BrickOS, Phenox Trio, StitchBridge, and the local programs that support the room.

Ignore generated ledger/state:
- `data/ledger.json`
- `data/ledger.json.lock`
- `data/test-ledger.json`
- `data/test-ledger.json.lock`
- `data/uap_reverse_engineering_status.json`
- `state/`

## Verification

Run all local checks:

```powershell
.\Verify-IROONLINK3.ps1
```

That runs the Python verification suite and, when Node.js is available, `npm test`.
