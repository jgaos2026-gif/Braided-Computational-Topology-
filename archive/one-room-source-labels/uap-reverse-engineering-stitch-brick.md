> **Archived note (2026-12-17).** This page documents a local adapter that reused hash-ledger, HMAC-envelope, checkpoint and verification modules from a third-party zip. The zip arrived with the source label below; that label is unverified, is kept here only as provenance, and makes no claim about the code. Nothing in this page is part of the Navy evidence material (`one-room/navy-evidence-sheet.md`, `docs/NAVY_*`). Moved out of `one-room/app/docs/` so it is not read as evidence.

# UAP Reverse-Engineering Stitch Brick Adapter

## Source

- Package: `%USERPROFILE%\Downloads\IronLink3_SBT800_TwoNode.zip`
- Source label: `UAP_REVERSE_ENGINEERING_SOURCE_ZIP`
- Origin status: `UNVERIFIED_SOURCE_LABEL_ONLY`
- Install decision: `ADAPT_SAFE_LOCAL_MODULES_ONLY`

## Used

- `app/common.py`: hash ledger, HMAC envelope, quarantine folder model.
- `app/sbt800.py`: schema, event policy, signature, and clock-skew validation model.
- `app/stitchbrick.py`: checkpoint, manifest, and verification model.

## Reference Only

- `app/controller.py`: API shape only. The original binds to `0.0.0.0`, so it is not auto-started.
- `app/node_agent.py`: heartbeat envelope shape only. Node pairing requires explicit owner enrollment.
- `requirements.txt`: dependency inventory only. The installed adapter uses Python stdlib.
- `test-system.ps1`: test intent only. The original `C:\JGA\IronLink3` path is not assumed.

## Not Run Directly

- `install-controller.ps1`: requires admin, edits firewall, and prepares an inbound service.
- `install-node.ps1`: requires admin and machine environment changes.

## Installed Boundary

The adapter installs to `C:\IRONLINK3\STITCH_BRICK_UAP_RE` and mirrors proof status into `C:\JGA_ENTERPRISE\Proof\IRONLINK3`. It does not enable external actions, public listeners, connector actions, hack-back, stealth persistence, kernel hooks, payments, SMS, email, or deployment.
