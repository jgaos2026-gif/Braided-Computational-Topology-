# JGA One Room — Cloud Mirror

**This is a public demo mirror. The HP copy is the record.**

The One Room system (Control Room, Proof Room, Braid Room, AVA, BCT Rooms
Console) runs on John's HP all-in-one as a local system: its own ledger, its
own proof runs, offline-capable. This cloud copy exists for one reason: so
someone — including the Navy — can open a link and look at the rooms without
installing anything.

## What this mirror is

- The **same verified code** as the HP package (`jga-one-room-apps.zip`,
  900 files, verified Nov 23: server + live proof 27/27 + BCT suite 73/73
  on the build machine).
- Hosted on Render (free tier), the same way the phone apps (Talent Agent
  Plus, Jay's Graphic Arts) are hosted.
- One banner across every page says **CLOUD MIRROR** and that the HP copy
  is the record. That banner is part of the app, not a note beside it.

## What is different from the HP copy — read before you show it

1. **Separate ledger, starts fresh.** The mirror's ledger is created at
   first boot (genesis-only). It is NOT the HP ledger. Nothing written
   here reaches the HP, and nothing on the HP appears here.
2. **Ephemeral disk.** Render's free tier has no persistent disk. The
   ledger, any live proof result, and any ledger event written while the
   service runs **vanish when the service restarts or sleeps**. After a
   sleep, the mirror is genesis-only again. This is expected. It is not
   data loss on the HP — the HP copy is untouched.
3. **Free tier sleeps.** After ~15 minutes with no traffic, Render spins
   the service down. The first visit after a sleep takes ~30–50 seconds
   to wake — same as the phone apps. Warm it up before a demo: open the
   link once, wait for it to answer, then share it.
4. **Proof Room: prior evidence is real, live runs are limited.**
   The shipped prior evidence (the Nov 23 build-machine rehearsal,
   27/27) shows as **previously-reported** — it is not an HP run and not
   a run on this host. Whether the **Run live proof test now** button
   works on Render depends on Python: see "Live proof on Render" below.
5. **AVA is local-only here.** No Gemini key is set on the mirror, so
   AVA answers from the local grounded module (citations or refusal).
   Live Gemini answers are HP-only until keys are entered on the HP.
6. **BCT Rooms Console:** see "BCT Rooms Console" below — it may be
   HP-only.

## Live proof on Render

**Finding (verified Nov 24, 2026): the live proof CAN run on Render — no
code change needed.** `server.js` already branches on platform: on
Windows it spawns `py -3 proof.py`, on Linux it spawns `python3
proof.py` (server.js lines 1714–1717). The proof is stdlib-only Python
(no third-party deps), and the same run was verified live on a Linux
host here: `POST /api/proof/run` → `ok:true`, exit 0. Two things are
still empirical, not proven until the first deploy:

1. **`python3` on Render:** Render's Node images run Debian 12 and
   list `python3-dev`/`python3-pip` as available — `python3` itself is
   near-certain present but not literally named in Render's docs.
   Confirm once with `python3 --version` in the Render shell (or watch
   the first live proof run).
2. **RAM:** the proof peaks at ~321 MB RSS; the Node server adds
   ~60–150 MB. On a 512 MB free instance that fits, with a thin margin.
   If it runs out of memory, the run fails honestly (`ok:false`, exit
   code in the response) — never a fake pass.

The Proof Room is built to fail honestly either way: if Python is
missing, `POST /api/proof/run` reports the run unavailable and
`GET /api/proof/live` returns `available: false` ("No live proof run
yet on this machine"). **A live proof result is never faked on the
mirror.** One UI gap to know: before any live run, the live-results
area is empty — it does not spell out "not yet run" (the API message
exists; the page does not display it). After any sleep, the live result
is gone (ephemeral disk) and must be re-run; the prior 27/27 stays,
labeled previously-reported.

## BCT Rooms Console

**Decision: HP-ONLY.** The BCT Computer's three-room console does not
ship on Render in this version. Ranked reasons:

1. **Hard blocker, by design:** `bct_computer/rooms_server.py`
   binds loopback only and **refuses any non-loopback host** ("Only
   loopback binding is permitted by this reference server"). Render
   requires `0.0.0.0:$PORT`; the server cannot start there as shipped.
2. **Wrong data even if unblocked:** the console is a read-only view
   of its own host's ledger and memory dirs. On Render those are empty
   and ephemeral, so it would show 0 records and Render's container
   RAM/CPU under a "BCT Computer" banner that implies the HP.
3. **Ephemeral state:** every sleep/redeploy wipes whatever ledger
   accumulated — the "proof" would reset to zero constantly.
4. **Hours budget:** two free services kept awake exceed Render's
   shared 750 free instance-hours/month, risking suspension of both.
5. **No private link + no CORS + no auth:** the main service cannot
   reach it over Render's private network (free tier), the browser
   cannot fetch it cross-origin (no CORS header), and it ships with no
   auth — publishing it would expose unauthenticated host telemetry.

**Fix applied in this mirror (Nov 24):** the shipped
`bct-rooms.html` ignored the server's `available:false` and printed
"LIVE LOCAL SAMPLE" over empty fields. It now checks
`s.available === false` first and shows **"NOT AVAILABLE ON THIS
MIRROR"** (amber) with the server's message. The same defect exists in
the HP package before the BCT Computer is installed — the hardened
build should carry this fix there too. The console's install flow
(`Install-BCTComputer-HP.ps1`, venv, Windows paths) is HP-oriented.

Possible follow-up (NOT built here): the BCT Python package itself is
stdlib-only and cross-platform, so a later version could bundle
`bct-computer/` into the Render service for `/api/bct-state` alone
(state via `scripts/bct_state.py`, no public console server). That is
a new build decision — the state would still be ephemeral on Render,
and the console itself would stay HP-only.

## Expected URL

`https://jga-one-room.onrender.com` — the exact URL is confirmed when
the service is created (Render assigns `<service-name>.onrender.com`;
if that name is taken, Render picks the next free one and the README is
updated). Shareable links:

- Control Room: `https://jga-one-room.onrender.com/`
- Proof Room: `https://jga-one-room.onrender.com/proof.html`
- Braid Room: `https://jga-one-room.onrender.com/braid.html`
- AVA: `https://jga-one-room.onrender.com/#ava-conversation-title`
- BCT Rooms: `https://jga-one-room.onrender.com/bct-rooms.html`
  (page loads; the console itself is HP-only — the page says so via
  `/api/bct-state`)

## Deploy (dashboard path — the supported one)

1. Push `one-room/` to the BCT Computer repo (see `PUSH-CHECKLIST.md`).
2. In Render: New → Web Service → pick the repo → Root Directory
   `one-room/app` → Runtime Node → Build Command `npm install` →
   Start Command `node server.js` → Plan Free → Create.
3. Set **no** secret env vars. `NODE_ENV=production` optional.
   `PORT` is set by Render.
4. Wait for deploy, open the URL, confirm the CLOUD MIRROR banner,
   `/api/health` answers, and the Proof Room shows the prior 27/27 as
   previously-reported.
5. Warm the link before sharing (free tier sleeps).

## What this mirror does NOT prove

- It does not prove anything about the HP system beyond "the same code
  runs in the cloud." The HP's ledger, proof runs, and hardware are
  separate.
- It is not accredited, certified, or pen-tested. The compliance and
  pen-test readiness work is a separate package.
- The mirror's ledger resetting on sleep is a property of Render's
  free tier, not a defect in the system.
