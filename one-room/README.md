# one-room/ — JGA One Room (cloud mirror) for the BCT Computer repo

This directory holds the **cloud mirror** of the JGA One Room system:
Control Room, Proof Room, Braid Room, AVA, and the BCT Rooms page, as a
Render-ready Node app.

- `app/` — the rooms app (from the verified `jga-one-room-apps.zip`,
  Nov 23). No `node_modules` (Render runs `npm install`), no secrets,
  no ledger (created genesis-only at first boot).
- `render.yaml` — Render blueprint for service `jga-one-room` (free
  tier). Render reads blueprints from the repo root; see CLOUD-README
  for the dashboard path, which is the supported one.
- `CLOUD-README.md` — what the mirror is, how it differs from the HP
  copy, the expected URL, and the deploy steps. Read it before sharing
  the link.

**The HP copy is the record.** This mirror is a demo copy with its own
separate ledger. Nothing here is the HP system.

Version: verified package, Nov 23, 2026 (server + live proof 27/27 +
BCT suite 73/73 on the build machine). The hardened build in progress
replaces these files in place (same paths) when it is verified — do not
create a second directory for it.
