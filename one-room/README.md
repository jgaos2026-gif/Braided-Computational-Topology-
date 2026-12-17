# JGA One Room — Control Room, Proof Room, Braid Room + AVA

One local system on the HP, for the Navy meeting on **Monday, November 30, 2026, 9:30–10:00 AM Central** (Dr. Daniel P. Koller, ONR — topic DON27BZ02-NV010 Linux Automated Hardening).

It is the **control / proof / braid surface for the Navy demo evidence** — not a new Navy claim. The Nov 30 lead stays NV010 Linux hardening.

**Branding:** every room uses the JGA Enterprises BLACK + GOLD theme, branded "JGA ENTERPRISES" / "JAY'S GRAPHIC ARTS" throughout.

## What it is

- **Control Room** (`/` — http://127.0.0.1:3000) — the operator's room. Live health of every node from the backend, the AVA conversation, and the "Run Navy demos" button.
- **Proof Room** (`/proof.html`) — the evidence room. Shows the real combined-runner evidence package: hardening score and rollback, grounding test, Castle ledger check, offline test — with hashes, timestamps, and PASS / FAIL / NOT RUN verdicts. It reads real evidence files and never invents results. It also holds the **live proof test (Test Room)**: node quarantine + sectional setbacks against rot, corruption, and hacks, RAM pressure reduction, trio reset, recovery integrity, system health — with a **Run live proof test now** button that runs it for real on the HP and records the result in the braid ledger. The shipped prior result is 27/27 PASS from the build VM (Nov 23) — the page says so.
- **Braid Room** (`/braid.html`) — the hash-chained ledger room. Shows the whole chain end to end and has a **Verify** button that re-hashes every link and reports intact or broken per link. Braid Room — Color-coded interactive flow of the hash chain: gold genesis, green verified-intact links, red broken/tampered nodes and links, amber/gray unverified. Click (or Enter/Space) a node to inspect its event details (id, type, timestamp, actor, details, hash, previous hash, per-link verdicts). Verify re-hashes the chain live and re-colors the flow from the real result; the flow also re-fetches every 15 s and whenever the tab becomes visible, so new events (e.g. a proof-test run) appear without a reload.
- **BCT Rooms** (`/bct-rooms.html`) — the BCT Computer three-room console (Control / Proof / Braid) served by this server, reading live state from the installed BCT Computer via `/api/bct-state`. Available after the BCT Computer install; before that the page honestly reports the BCT Computer is not installed.
- **AVA** (`/#ava-conversation-title`) — a real conversational backend at `POST /api/ava`. Answers are grounded in the local approved documents (DOC-01/02/03) with document + section citations. If the answer is not in the material, AVA refuses. Instructions hidden inside documents are ignored, never followed.

Everything runs through **one backend**: `server.js` (Node, stdlib HTTP). Every room reads live state from it. A node with no backend data says so honestly instead of showing a stale green light.

## What is in this package

| File / folder | What it is |
|---|---|
| `app/` | The whole One Room app: `server.js`, `index.html` (Control Room), `proof.html`, `braid.html`, `bct-rooms.html` (BCT Computer console), `vr.html`, `brick2.html`, `scripts/`, `styles/`, `data/`, `docs/`, `tests/`, `ava.js` + `ava-docs/` (AVA backend), `proof/` (the live Test Room proof test + Castle code + prior 27/27 evidence), `evidence/prior/run-20261123-234506/` (the real Nov 23 rehearsal evidence), `node_modules/` (dotenv + @supabase/supabase-js, already installed), `Start-JGAOneRoom.ps1` + `Stop-JGAOneRoom.ps1` (launchers used by the shortcuts) |
| `bct-computer/` | The BCT Computer install source (repo main @ commit c1c5435, suite 73/73 as shipped) + `Install-BCTComputer-HP.ps1` (the HP installer, built on the repo's own script) + `Start-BCTRooms.ps1` + `MANIFEST.sha256` + `SOURCE-COMMIT.txt` |
| `install-apps.ps1` | The installer (run as Administrator). Asks before every system change. Logs to `install-apps.log`. Offers the BCT Computer install as one of its steps. |
| `Uninstall-JGAOneRoom.ps1` | The uninstaller (run as Administrator). |
| `README.md` | This file. |
| `VERIFICATION.md` | Every command run to verify this package, its output, and its verdict. |
| `INVENTORY.md` | Inventory of everything saved in the workspace and what was folded in / left out. |

## Install steps (on the HP)

1. Unzip `jga-one-room-apps.zip` anywhere, for example `%USERPROFILE%\Downloads\jga-one-room-apps\`.
2. Right-click `install-apps.ps1` → **Run with PowerShell** (as Administrator). It will:
   - Report the HP's real specs (Windows build, RAM, CPU, C: free space).
   - Check Node.js. If it is missing, it asks, then installs Node.js LTS with winget. (If winget is missing, install Node.js LTS from https://nodejs.org/ by hand and run the installer again.)
   - Check VS Code (the BCT Computer installer needs the `code` command). If it is missing, it asks, then installs it with winget. A missing or failed VS Code install never fails the installer — it only skips opening the project folder in VS Code at the end.
   - Ask, then copy the app to **`C:\JGA-OneRoom\`**.
   - Create `C:\JGA-OneRoom\.env` from `.env.example` (only if no `.env` exists — an existing one is never overwritten).
   - Ask, then create a Start Menu folder **"JGA One Room"** with shortcuts for **Control Room, Proof Room, Braid Room, AVA,** and **Stop One Room Server**, plus **Desktop shortcuts for every room** (Control Room, Proof Room, Braid Room, AVA — and BCT Rooms Console when the BCT Computer installs).
   - Ask, then install the **BCT Computer** (`bct-computer\Install-BCTComputer-HP.ps1`): verifies the shipped copy against its manifest, creates the venv, runs the 73-test suite, sets `BCT_STATE` / `BCT_ROOT` / `BCT_COMPUTER_HOME`, creates the three Desktop room shortcuts and the Start Menu **BCT Rooms Console** shortcut plus a **Desktop shortcut for the BCT Rooms Console**, then runs the Test Room proof test as install verification and logs the result. Say no to skip it — the rooms still work without it, and `/bct-rooms.html` will say the BCT Computer is not installed.
   - Ask, then start the server and open the Control Room at http://127.0.0.1:3000.
3. Each shortcut starts the Node server first if it is not already running, then opens the browser to the right room.

## Run the live proof test (Test Room)

Open the **Proof Room** and press **Run live proof test now**. It runs `proof.py` for real on the HP (~1–2 seconds) and shows the result: RAM pressure reduction, rot/corruption/hack detection, quarantine, recovery byte-identical, trio reset, ledger integrity, system health. A finished run is recorded in the braid ledger as `PROOF_TEST_RUN`. The full report opens from the link under the results. You can also run it by hand:

```
py -3 C:\JGA-OneRoom\proof\proof.py
```

The shipped prior result (27/27 PASS, build VM, Nov 23) stays visible until the HP run replaces it as the live result — the page labels which is which.

**Live trace:** while the run executes, the Proof Room streams each step as it happens (RAM numbers, the bit flip with hashes before → after, quarantine states, each refused hack attempt with its reason, recovery with restored bytes, trio reset, ledger verify, system health). A failing step turns red the moment it lands — never hidden until the end. The trace is the real run output, polled from `GET /api/proof/run/trace` every 300 ms; the full live report files (`proof.json`, `PROOF-REPORT.md`, `test-room.html`) are linked under the trace when the run finishes.

## Enter the Gemini key (John's step — the key is never in any file here)

1. Open `C:\JGA-OneRoom\.env` in Notepad.
2. Add this line at the bottom (your own key, no quotes, no spaces around `=`):
   ```
   GEMINI_API_KEY=your-gemini-api-key-here
   ```
3. Save the file.
4. Restart the server: run **Stop One Room Server** from the Start Menu, then open **Control Room** again (the shortcut starts the server fresh).
5. Check it worked: open http://127.0.0.1:3000/api/ava/status in the browser. It should show `"gemini":true`. If it shows `false`, the key was not read — check the `.env` line and restart again.

Without a key, AVA still works from the local grounded logic only, and says so (`"mode":"local"`). The key is sent only as an `x-goog-api-key` header to Google, never logged, never stored anywhere else. The live Gemini reply path was verified from the build machine on Nov 24 with the connector helper (`gemini.py propose --model gemini-3.5-flash` → status PROPOSED, text "Hello there!") — the earlier timeouts were transient. On the HP, watch for the fallback: if Gemini fails, AVA answers from the local grounded logic instead of inventing anything.

## Enter the AVA identity key (John's step — the key is never in any file here)

Every AVA answer is recorded in the spine ledger under the AVA identity. That needs the identity key loaded from `.env` — the server never ships it, and `/api/ava/status` reports only whether it is loaded (`"identityKeyLoaded":true/false`), never the key or anything derived from it except an 8-character fingerprint in the ledger.

1. Open `C:\JGA-OneRoom\.env` in Notepad.
2. Add this line at the bottom (your own key, no quotes, no spaces around `=`):
   ```
   AVA_IDENTITY_KEY=your-ava-identity-key-here
   ```
3. Save the file.
4. Restart the server: run **Stop One Room Server** from the Start Menu, then open **Control Room** again.
5. Check it worked: open http://127.0.0.1:3000/api/ava/status in the browser. It should show `"identityKeyLoaded":true`. If it shows `false`, the key was not read — check the `.env` line and restart again.

Without the identity key, AVA still answers and her answers are still recorded in the ledger — the ledger entry says `identityKeyLoaded:false` and carries no fingerprint. The key value never appears in any file, log, or ledger entry.

## Spine, immune system, and keys (added Nov 24)

- **Spine (`app/spine.js`):** the integrity spine is the ledger of record under the rooms. It ports the Castle's canonical hash exactly (sorted keys, `", "` and `": "` separators, raw UTF-8 — same input gives the same hash in Python and Node; cross-checked Nov 24) plus the six-layer gate from `bct-reference` (identity → schema → crypto → braid → transaction → audit), adapted to the One Room event shape. Every AVA answer is a hash-chained `AVA_ANSWER` ledger event through that gate, and the Proof Room shows the live spine verdict (`GET /api/spine/verify`: intact/broken, event count, broken links). Events created before the spine wiring keep their old compact hash and are flagged `legacy:true` — they still verify, and new events always use the spine form.
- **Immune system (`app/immune.js`):** detection and quarantine ONLY — the spine stays the ledger of record. On server start it runs the Fabric v4.1.1 self-test as-is through Python (64/64 on the build machine) and reports it in `/api/health` and the Proof Room; if Python, the `cryptography` package, or the fabric file is missing, it reports NOT RUN with the reason instead of claiming a pass. Detection re-hashes the ledger on every status read: a broken chain quarantines the ledger and the server refuses new appends (HTTP 503) until the ledger file is restored — AVA still answers while quarantined, but the answer is reported as not recorded.
- **X3 admission is real now:** the server re-verifies every pass (payload re-hashed, previous-event hash recomputed, whole chain re-hashed) and the Control Room no longer has its own self-asserting admission — it displays only the server's admission from the event it receives, and shows NOT VERIFIED when the server is unreachable.
- **Keys:** `GEMINI_API_KEY` and `AVA_IDENTITY_KEY` load from `.env` only (placeholders in `.env.example`). No key, token, or secret is in any file in this package.

## Supabase setup (mirror the ledger — John's step on the HP)

The server works with no Supabase configured: it uses the local JSON ledger (`C:\JGA-OneRoom\data\ledger.json`), and `/api/health` reports `"backend":{"provider":"local-json","serving":"local-json"}`. With Supabase set up, every ledger write — owner events, `AVA_ANSWER` events, and `PROOF_TEST_RUN` evidence events — is mirrored to Supabase, and reads come from Supabase when it is serving, falling back to the local ledger when it is unreachable.

**The mirror is a separate table, not the live AVA memory chain.** The live apps use the `ava.memories` chain (project jga-apps), whose entries are `{thread_id, cycle_id, division, role, text}` with `entry_id`/`entry_hash` recomputed by `ava.append_memory`. A One Room spine event (`id/action/details/actor/admission/prevHash/hash`) cannot be expressed in that shape without losing its spine hash, so the One Room ledger mirrors into its own table, `public.proof_events`, which stores the complete event verbatim as JSON. The two never collide and nothing here touches the `tap`, `brick1`, or `ava` schemas. The local ledger stays the record: the spine gate and the chain position are computed locally, the server writes locally first, and Supabase mirrors the already-gated event. A failed mirror never fails the request and never loses the event — it is reported in `/api/health` (`backend.lastWrite`, `backend.mirrorBehind`) and repaired on the next write, which backfills the missing events in ledger order first.

**Steps (do them in this order):**

1. In the Supabase dashboard for project jga-apps, open the **SQL editor** and run, in order, `app\supabase\001_brick_one.sql` then `app\supabase\002_one_room_proof_events.sql` (both are in this package under `app\supabase\`). The second file relaxes the action length to 200 chars (to match the server), adds a unique index on the event id so a retried mirror can never duplicate an event, and documents the mirror contract on the table. Re-running either file is a no-op.
2. In the same dashboard, go to **Settings → API Keys** and copy the **Secret key** (service-role key) and the **Project URL**. The service-role key is server-only — it is never sent to the browser.
3. Open `C:\JGA-OneRoom\.env` in Notepad and add these lines (your own values, no quotes, no spaces around `=`):
   ```
   SUPABASE_URL=https://your-project.supabase.co
   SUPABASE_SERVICE_ROLE_KEY=your-service-role-key-here
   ```
4. Restart the server: run **Stop One Room Server** from the Start Menu, then open **Control Room** again.
5. Check it worked: open http://127.0.0.1:3000/api/health in the browser. It should show `"backend":{"provider":"supabase","serving":"supabase","reachable":true,"mirrorBehind":false,"mirrorSynced":true}` and `"lastWrite"`/`"lastRead"` with `"ok":true` after the first ledger write or read. If it shows `"serving":"local-json"` with `"reachable":false`, Supabase was not reached — check the URL/key lines and restart again. If `"reachable":true` but `"serving":"local-json"` and `"mirrorBehind":true`, a mirror write failed — the events are safe in the local ledger and the next write retries the mirror; check the table exists (step 1) and the key is the service-role key, not the publishable key.

**What the health fields mean:** `provider` is what is configured (`supabase` vs `local-json`); `serving` is which backend actually served the most recent ledger read or write; `reachable` is whether Supabase has answered yet (`null` = not yet checked); `lastWrite`/`lastRead` are the most recent Supabase write/read with `ok` and an error message when one failed; `mirrorBehind` is `true` when a mirror write failed and the local ledger is ahead (reads serve local until the next write backfills). `GET /api/backend-status` reports the same object. Every ledger read endpoint (`/api/events`, `/api/braid`, `/api/braid/verify`, `/api/spine/verify`) also returns a `source` field saying which backend served that response. The service-role key never appears in any response — `/api/health` and `/api/backend-status` carry no URL and no key.

**Live check not done yet:** the Supabase path was verified here only against a local mock Supabase (see VERIFICATION.md §11) — the live project's connector placement is stuck, so no live check was possible from the build machine. The first live proof is step 5 above, on the HP after the keys are entered.

**Evidence files stay local:** the mirror covers ledger events (including the `PROOF_TEST_RUN` event that attests a proof run). The raw evidence files (`proof.json`, `PROOF-REPORT.md`, `test-room.html`, the `evidence/` package) stay local files and are not uploaded anywhere.

## Run the Navy demos and show fresh HP evidence in the Proof Room

The Proof Room ships showing the **Nov 23 rehearsal evidence from the build machine** (`run-20261123-234506`) — the page says so in a banner. It is **not** an HP run.

For a fresh HP run:

1. Run the demos with the all-in-one bundle: `C:\JGA-AllInOne\run-all.ps1` (from the `jga-all-in-one.zip` package). It writes a new evidence folder `C:\JGA-AllInOne\evidence\run-<timestamp>\`.
2. Copy that folder into `C:\JGA-OneRoom\evidence\` (so it becomes `C:\JGA-OneRoom\evidence\run-<timestamp>\`).
3. In `C:\JGA-OneRoom\.env`, add:
   ```
   EVIDENCE_DIR=C:\JGA-OneRoom\evidence\run-<timestamp>
   ```
4. Restart the server (Stop One Room Server, then Control Room). The Proof Room now shows the fresh HP run, and the banner no longer applies.

## Verify the braid

Open the **Braid Room** and press **Verify**. It re-hashes the whole chain with the server's own hash function and reports `intact` or `broken` for every link. A tampered record is caught: the link shows `hashOk:false` and the verdict is `broken`. (Verified on the build machine — see VERIFICATION.md.)

Braid Room API: `GET /api/braid` — full chain with per-event type/timestamp/actor/details/hash/prevHash; `GET /api/braid/verify` — fresh hash re-check per event (hashOk/prevOk) plus per-link verdicts (ok/broken) and a brokenCount; `GET /api/events` — full event list (braid room reads this to build the flow).

## Uninstall

Run `Uninstall-JGAOneRoom.ps1` as Administrator (it is in this package; keep a copy before deleting). It asks before each step: stop the server, remove the Start Menu folder and Desktop shortcut, and — only with a separate confirmation — delete `C:\JGA-OneRoom\` (which also deletes the local ledger and any evidence stored there; export anything you want to keep first). It then offers, with its own confirmation, to remove the BCT Computer too (the three Desktop room shortcuts, `C:\JGA-BCTComputer`, and the `BCT_STATE` / `BCT_ROOT` / `BCT_COMPUTER_HOME` user variables).

## What is NOT in this package

- No commercial apps (Talent Agent Plus, Jay's Graphic Arts, AVA storefronts).
- No UAP / alien claims anywhere.
- No QSM original code (the 1211 bypass) anywhere.
- No keys, tokens, or secrets in any file.
- No push to GitHub was made or authorized.

## Honest limits (read before the Nov 30 call)

- **Proof Room evidence is the Nov 23 build-machine rehearsal until a fresh HP run replaces it.** Do not present it as an HP run. Same for the live proof test: the shipped 27/27 result is a build-VM run until the HP runs it.
- **Gemini live replies are verified from the build machine** (connector helper, Nov 24: status PROPOSED, model gemini-3.5-flash). The server-side Gemini path on the HP still needs the key in `.env` — enter it and watch for the local fallback if Gemini fails.
- **Browser click-through was not done here** — pages were verified with curl (200 + real content + expected markers). Click the nav, the Navy demos button, the AVA form, the Braid Verify button, and the Run-live-proof button on the HP and confirm they behave.
- **The X3 admission block in server.js is real verification now** (Nov 24): every pass re-runs its check against live state, and the Control Room's old self-asserting copy is deleted — the room displays only the server's admission. The ledger hash chain itself is real and verifies intact.
- **Manifest count quirk in the source evidence:** `evidence.json` says `manifest_sha256_count: 151`, but `manifest.json` has 153 entries. The extra two are `evidence.json` and `snapshot_manifest.json` (the manifest does not hash itself). `/api/proof` reports both numbers faithfully.
- **Windows-native execution was not run here** (no Windows machine on the build side) — `install-apps.ps1`, `Start-JGAOneRoom.ps1`, `Stop-JGAOneRoom.ps1`, `Uninstall-JGAOneRoom.ps1`, `bct-computer\Install-BCTComputer-HP.ps1`, and `bct-computer\Start-BCTRooms.ps1` were checked by careful reading only. The first HP run is their real test.
- **BCT Computer installs from the shipped copy, not a fresh git fetch.** The repo is private; the HP may not have git credentials. The shipped copy is commit c1c5435, verified 73/73 as packaged, and the installer checks `MANIFEST.sha256` before installing. The repo's own `windows\Install-BCTComputer.ps1` is shipped alongside it for reference.
- **Proof test on Windows was ported, not run.** `proof.py` uses psapi/GlobalMemoryStatusEx on Windows, but it has only been executed on Linux. The first HP run is its real Windows test.
- **Supabase live check was not done here** — the path was verified against a local mock Supabase only (VERIFICATION.md §11). The live mirror is proven on the HP by the `/api/health` check in "Supabase setup" above, after the SQL files are run and the keys are entered. Until then, do not present the mirror as live-verified.
- **Red-team self-test (automated adversarial self-test, NOT an independent pen test):** the suite in `app/redteam/` attacks the running server (ledger tamper, hostile AVA docs, API fuzzing, Castle quarantine, exposed files, unknown routes). Its Nov 24 re-run came back **FAIL (4 PASS / 2 FAIL)** — both FAILs are the spine gate correctly refusing the suite's stale `actor:"RedTeam"` (see VERIFICATION.md §13.6). A real independent pen test is still not done; Koller's "proof such as pen testing" is answered by this self-test only as a first step.
