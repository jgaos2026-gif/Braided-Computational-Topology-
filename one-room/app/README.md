# JGAOS2026-GIF One Room Control Room

Local-first OASIS control room with proof controls, owner-gated decisions, Brick 2 Data Integrity leasing, and a separate modular VR world for business Brick rentals.

## What this is

- Interactive control room at `index.html`.
- Node.js backend for topology, subsystem status, proof events, Brick catalog, rental requests, and Supabase persistence.
- Brick 2 Data Integrity leasing room at `brick2.html` for Stitch Brick lease tiers, state/county/town/ZIP lead prep, and owner-gated human/AI call scripts.
- WebXR-capable OASIS open world at `vr.html` with 2D, touch, and cheap phone-cardboard fallbacks.
- Preprogrammed modular Bricks for Retail, Events, Education, Manufacturing, Wellness, and Operations.
- Owner-gated lease and rental requests. No payments, SMS, email, banking, deployment, connector action, calling, delivery, or hack-back behavior is performed automatically.

## API

- `GET /api/topology` returns node and pair topology.
- `GET /api/subsystems` returns the OASIS unity room map.
- `GET /api/program-index` checks local programs.
- `GET /api/brick-one-clip` reports Brick One local evidence.
- `GET /api/brick2-data-integrity` returns Brick 2 Data Integrity lease tiers.
- `POST /api/brick2-scan` creates a local lead research plan and consent-first call scripts for a lease tier.
- `GET /api/brick-catalog` returns rentable modular Brick clips.
- `POST /api/rentals` validates and records a rental request.
- `POST /api/events` records proof events.
- `GET /api/backend-status` reports local JSON or Supabase storage.
- `GET /api/auth/user` validates a Supabase bearer token.
- `GET /api/vr-manifest` exposes the headset-neutral OASIS WebXR connection contract.

## Run

```bash
npm install
npm start
```

Control room: `http://127.0.0.1:3000`

VR world: `http://127.0.0.1:3000/vr.html`

Brick 2 leasing: `http://127.0.0.1:3000/brick2.html`

To build the Brick 2 USB/download lease kit:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Build-Brick2UsbKit.ps1
```

## Headset access

The VR client is a separate front and uses standard WebXR with no vendor lock-in. A headset browser can open the `worldUrl` from `/api/vr-manifest`. For a cheap cardboard viewer, open the world on the phone and press `Phone VR` for split-screen stereoscopic mode. 2D and touch fallbacks work without a headset.

To print a LAN URL, run the `Start-OasisVR.ps1` script from the project directory. For immersive WebXR on another device, use an HTTPS reverse proxy or hosted HTTPS URL; `127.0.0.1` is local to the device opening it.

## Supabase

Copy `.env.example` to `.env`, provide `SUPABASE_URL` and the server-only `SUPABASE_SERVICE_ROLE_KEY`, and apply `supabase/001_brick_one.sql` in the Supabase SQL editor, then apply `supabase/002_one_room_proof_events.sql` after 001 (also in the dashboard SQL editor; it relaxes the action length, adds the event-id unique index, and documents the mirror contract). Never expose the service-role key to browser code. Configured Supabase writes require a valid bearer token.

## Verify

Run `npm test` for the Node suite. Run `Verify-IROONLINK3.ps1` from PowerShell for the full Python and Node verification suite.

The `tests` directory contains the automated verification suites. Brick 2 lease prep and VR rental requests remain requests until owner review and an independently configured payment/deployment system is added.
