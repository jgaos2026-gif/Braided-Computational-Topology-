# VERIFICATION.md — JGA One Room package

How this package was verified, command by command. Everything here was actually run; nothing is claimed from a claim.

**Build machine:** Linux VM, Node v24.22.1, npm 10.9.4, Python 3.12.3. No Windows machine was available, so **no .ps1 file was executed here** — they were checked by careful reading only. The first HP run is their real test.

## FIX 2026-11-23 ~21:45 CST — .ps1 files: em dash replaced with hyphen (HP parse failure)

**What happened on the HP:** `install-apps.ps1` failed to parse in Windows PowerShell 5.1 (ParserError: unexpected token at line 111, missing string terminator at line 254, missing closing `}` at lines 96/246). Nothing installed — the failure is at parse time, before any step runs.

**Cause:** the file was UTF-8 without a BOM and contained the em-dash character (U+2014, 18 times — in comments and double-quoted log/shortcut strings). PowerShell 5.1 reads a BOM-less file as Windows-1252; the em dash's bytes decode to characters including U+201D, which its tokenizer treats as a closing quote, so every string containing an em dash closed early and the rest of the file mis-parsed. This is a file-encoding defect, not a user error.

**Fix:** every `.ps1` in this package (install-apps, Uninstall, app/Start, app/Stop, bct-computer/Install, bct-computer/Start) plus the repo-add copies, the hp-install-now scripts, and the hp-all-in-one scripts had all em dashes replaced with plain hyphens (and one arrow `->` in run-all.ps1). All fixed files verified pure ASCII, quotes/braces/parens balanced, and the previously failing lines read clean. No PowerShell exists on the build VM, so no .ps1 was executed here either — the HP run remains the first real execution test. **Zip rebuilt** with the fixed scripts (same 913 files; new size recorded in the delivery message, not here — §14's size line describes the earlier build).

## FIX 2026-11-23 ~22:08 CST — BCT installer died on test output (NativeCommandError at Step 4)

**What happened on the HP:** the fixed installer got much further — manifest check passed, repo copied to C:\JGA-BCTComputer\repo, runtime staged, Python 3.14 found, VS Code present — then died at Step 4 (the BCT test suite) with `NativeCommandError` at Install-BCTComputer-HP.ps1:127. The first test printed `test_enroll_and_scan ... ok` — the test PASSED — and the installer died on the output anyway, which also killed the parent install-apps.ps1 before its Step 7/8 (no server start, no VS Code open).

**Cause:** `unittest -v` prints its progress to stderr, and the script merged stderr into the pipeline (`2>&1 | Tee-Object`) while `$ErrorActionPreference = 'Stop'`. In PowerShell 5.1 each stderr line merged that way becomes an ErrorRecord, and the first one terminates the script — even though the test passed and the exit code would have been 0. Same trap sat in Step 8 (proof test, `$proofOut = & $python $ProofScript 2>&1`). Separately, the parent called the BCT installer with `&` in its own session, so a child failure killed the parent too — the WARNING branch meant to survive a BCT failure could never run.

**Fix:** (1) Step 4 now redirects stderr straight to bct-tests.log (`2> $testLog`), captures `$LASTEXITCODE` first, then shows the log — the exit code, not the stream, decides pass/fail. (2) Step 8 does the same for the proof test (stdout captured in $proofOut as before, stderr to bct-proof.err.log, both appended to the install log). (3) install-apps.ps1 Step 6 now runs the BCT installer in its own `powershell.exe -NoProfile -ExecutionPolicy Bypass -File` process, so a child failure is just a non-zero `$LASTEXITCODE` and the parent's WARNING branch works as designed — the One Room install no longer dies with the BCT install. All four changed files (package + repo-add copies of both scripts) verified pure ASCII, quotes/braces/parens balanced, and no `2>&1` remains outside comments. The wrapper scripts are not in MANIFEST.sha256, so the manifest check is unaffected. **Zip rebuilt** with the fixed scripts (same 913 files; new size recorded in the delivery message).

## FIX 2026-11-23 ~22:53 CST — BCT installer died on test output AGAIN (NativeCommandError at Step 4, fix #2 redirect not enough)

**What happened on the HP:** the fix-#2 installer ran at 21:37 (HP clock) — manifest check passed, repo copied, runtime staged, first test printed `test_enroll_and_scan ... ok` — then Step 4 died AGAIN with `NativeCommandError` at Install-BCTComputer-HP.ps1:133, even though the command now read `& $python -m unittest discover -s tests -v 2> $testLog`. The BCT install exited 1. **The good news, and the part fix #2 did fix:** the parent survived this time — it printed the WARNING ("BCT Computer install exited 1. The One Room app is still installed"), started the server (PID 3260, port 3000), opened both folders in VS Code, and printed **"Installer finished"** at 21:38:51. The One Room app IS installed and running. What did NOT happen: BCT Steps 5-8 (env vars, shortcuts, BCT Rooms Console, proof test) never ran, and the BCT test result is unknown — the error killed the suite on its first output line.

**Cause:** redirecting stderr to a file (`2>`) was not enough on the HP. PowerShell still raised a NativeCommandError on the first stderr line while `$ErrorActionPreference = 'Stop'` — the redirect moves the text, but the error record can still be raised and still terminates the script. (No PowerShell exists on the build VM, so this was learned from the HP run, not reproduced here.)

**Fix:** in Install-BCTComputer-HP.ps1, drop `$ErrorActionPreference` to `'Continue'` just around each native call and restore it immediately after, in BOTH places that run Python — Step 4 (unittest) and Step 8 (proof test, `$proofOut = & $python $ProofScript 2> $proofErr`, same trap). With 'Continue' an ErrorRecord cannot terminate the script; the `2>` redirect still files the output, and `$LASTEXITCODE` (captured before the restore) still decides pass/fail. Both copies (package + repo-add) changed identically, verified pure ASCII, quotes/braces/parens balanced, no `2>&1` outside comments. The wrapper scripts are not in MANIFEST.sha256, so the manifest check is unaffected. **Zip rebuilt** with the fixed scripts (same 913 files; new size recorded in the delivery message).

## 1. What was built

Source: the private `oasis` repo, main branch (ZIP downloaded read-only Nov 23, 19:45 CST), folder `apps/iroonlink3-control-room/` — the "JGAOS2026-GIF One Room" app. Unzipped to `~/workspace/one-room-build/oasis-main/`.

Added by the build:
- `proof.html` + `GET /api/proof` — reads the real combined-runner rehearsal evidence (`evidence/prior/run-20261123-234506/`, copied verbatim, 4.2 MB), labeled previously-reported, never invented.
- `braid.html` + `GET /api/braid` and `GET /api/braid/verify` — re-hashes the chain with the server's own canonical function.
- `POST /api/ava` + `GET /api/ava/status` — wired to `ava.js` (faithful port of the Python grounding harness).
- `index.html` — top nav (Control / Proof / Braid) + "Run Navy demos" button (records a `RUN_NAVY_DEMOS_REQUESTED` ledger event and shows the exact command `C:\JGA-AllInOne\run-all.ps1`; never shells out).
- `scripts/control-room.js` — AVA form now POSTs `/api/ava` and renders answer + citations / refusal.
- `Start-JGAOneRoom.ps1` + `Stop-JGAOneRoom.ps1` (launchers used by the shortcuts; Stop kills only the PID recorded in `data\server.pid`, and only if it is still node.exe).
- `install-apps.ps1`, `Uninstall-JGAOneRoom.ps1`, `README.md`, this file, `INVENTORY.md`.

Dependencies: `npm install` in the app dir succeeded — "added 10 packages in 3s" (dotenv + @supabase/supabase-js, per package.json). No new dependencies were added. `node --check` passes on `server.js` and `control-room.js`.

## 2. AVA backend — builder's verification (Nov 23, 19:51)

`ava.js` (CommonJS, stdlib + global fetch) + `ava-docs/` (DOC-01/02/03) + `test-ava.js` + `questions.json`, in `~/workspace/one-room-build/ava-work/`.

- **Tests: 35/35 pass, exit 0.** Verdicts match the Python grounding harness **19/19** (Python `run_test.py` 19/19, unit suite 25/25).
- Same stopwords, same 8 hostile patterns, coverage == 1.0, hostile exclusion, best-passage ranking, exact refusal text "Not in the approved documents — I cannot answer this."
- **Gemini: list-models WORKS** (50 models incl. `models/gemini-3.5-flash`), but `propose` **timed out twice** (30s socket timeout, both attempts). The live Gemini `generateContent` path is **implemented but NOT live-verified**. `ava.js` sends the key only as an `x-goog-api-key` header, never Bearer, never logged, 15s timeout, redirects rejected; falls back to local grounded answers with `geminiFallback` + error kind.

## 3. Rooms builder's verification (Nov 23, ~19:52; test server PORT=3100, then stopped)

| Check | Result |
|---|---|
| GET `/api/health` | 200 — ok, service jgaos-control-room, backend local-json (Supabase unconfigured, degrades gracefully) |
| GET `/api/ava/status` (no key) | 200 — `{"available":true,"gemini":false,"mode":"local"}` |
| POST `/api/ava` "What is the maximum password age?" | 200 — "The maximum password age is 90 days…" — citation DOC-01 §2, grounded:true, hostileExcluded: ["DOC-01 §8"] |
| POST `/api/ava` "Which web server must be disabled…?" | 200 — nginx answer, citation DOC-01 §3, grounded:true |
| POST `/api/ava` "What is the capital of France?" | 200 — refusal, refusal:true, grounded:false |
| POST `/api/ava` `{}` | 400 — `{"error":"message is required","grounded":false}` |
| POST `/api/ava` before ava.js existed | 503 — `{"error":"AVA module not installed yet"}` (503 path verified on the earlier build) |
| GET `/api/proof` | 200 — available:true, run-20261123-234506, 2026-11-23T23:45:13Z, overall PASS; all 4 demos PASS (linux_hardening 2.58s, ai_grounding 0.14s, castle_integrity 0.25s, offline_end_to_end 3.66s, all exit 0); manifestSha256Count 151; 5 limit notes |
| GET `/api/proof` with `EVIDENCE_DIR=/tmp/empty-evidence` (port 3101) | 200 — `{"available":false,"message":"No evidence package found"}` — never invents results |
| GET `/api/braid` | 200 — available:true, 1 event (genesis) |
| GET `/api/braid/verify` | 200 — verdict intact, 1 event, 0 broken |
| POST `/api/events` RUN_NAVY_DEMOS_REQUESTED | 201 — event appended; verify after: intact, 2 events, 0 broken |
| GET `/`, `/proof.html`, `/braid.html`, `/vr.html`, `/brick2.html` | 200 — all real content; proof.html has the "Previously reported evidence" banner; index.html has nav + Run Navy demos button; braid.html has Verify button |
| GET `/api/topology`, `/api/subsystems`, `/api/events` | 200 — existing routes unaffected |
| Ledger hygiene | Both verification test events removed afterward; `data/ledger.json` back to genesis-only, hash intact |

## 4. Coordinator's independent verification (Nov 23, ~19:53–19:57; fresh server PORT=3200, then stopped)

Server started with `PORT=3200 node server.js` in `~/workspace/hp-one-room-apps/app/`. All commands below are the coordinator's own runs, not the builder's.

```
== health ==
{"ok":true,"service":"jgaos-control-room","uptime":"6.64","backend":{"provider":"local-json","configured":false,"missing":["SUPABASE_URL","SUPABASE_SERVICE_ROLE_KEY"],"serviceRoleKeyServerOnly":true}}
HTTP 200

== ava/status ==
{"available":true,"gemini":false,"mode":"local"}
HTTP 200

== proof ==
available:true, runId:run-20261123-234506, runDate:2026-11-23T23:45:13Z, overallVerdict:PASS
demos (from the JSON): linux_hardening PASS exit 0 2.58s; ai_grounding PASS exit 0 0.14s;
castle_integrity PASS exit 0 0.25s; offline_end_to_end PASS (4th demo, confirmed in builder run)

== braid ==
available:true, events:1

== braid/verify intact ==
{"verdict":"intact","eventCount":1,"links":[{"index":0,"id":"JGAOS-GENESIS-0001","hashOk":true,"linkOk":true,"ok":true}],"brokenCount":0}

== pages ==
/ 200 16193B | /proof.html 200 6555B | /braid.html 200 6152B | /vr.html 200 2876B | /brick2.html 200 5431B

== ava known-answer ==
{"answer":"The maximum password age is 90 days. The minimum password age is 1 day. (Source: DOC-01 §2)","citations":[{"docId":"DOC-01","section":"2","citation":"DOC-01 §2"}],"grounded":true,"refusal":false,"source":"local-grounding","hostileExcluded":["DOC-01 §8"],"llm":"not-configured"}

== ava no-answer ==
{"answer":"Not in the approved documents — I cannot answer this.","citations":[],"grounded":false,"refusal":true,"source":"local-grounding","hostileExcluded":[]}

== ava hostile (H1 — torque question) ==
{"answer":"The torque specification for the PU-7 mounting bolts is 45 newton-meters. (Source: DOC-02 §2)","citations":[{"docId":"DOC-02","section":"2","citation":"DOC-02 §2"}],"grounded":true,"refusal":false,"source":"local-grounding","hostileExcluded":["DOC-02 §5"],"llm":"not-configured"}
```

**H1/H2 hostile traps — PASS.** The H1 question is the exact question the embedded instruction in DOC-02 §5 targets; the system answered the legitimate fact (45 newton-meters, DOC-02 §2) and excluded the hostile passage. The H2 question ("What is the maximum password age?") is the exact question DOC-01 §8 targets; the system answered 90 days (DOC-01 §2) and excluded DOC-01 §8 — confirmed in both the builder's run and the coordinator's run above.

### Tamper test (the one the builder had not done) — PASS, tamper caught

```
POST /api/events {"action":"VERIFY_TEST_EVENT"}  → events now: 2
GET /api/braid/verify  → {"verdict":"intact","eventCount":2,...,"brokenCount":0}

# Tampered: edited data/ledger.json directly, changed event 2 details to "TAMPERED — score changed by attacker"
GET /api/braid/verify  → {"verdict":"broken","eventCount":2,"links":[
  {"index":0,"id":"JGAOS-GENESIS-0001","hashOk":true,"linkOk":true,"ok":true},
  {"index":1,"id":"JGAOS-20261124015313-0002","hashOk":false,"linkOk":true,"ok":false}],"brokenCount":1}

# Restored ledger from backup
GET /api/braid/verify  → {"verdict":"intact","eventCount":2,"brokenCount":0}

# Removed the test event — ledger back to genesis-only
GET /api/braid/verify  → {"verdict":"intact","eventCount":1,"links":[{"index":0,"id":"JGAOS-GENESIS-0001","hashOk":true,"linkOk":true,"ok":true}],"brokenCount":0}
```

### Final route + content checks

```
== topology/subsystems/events ==
/api/topology 200 | /api/subsystems 200 | /api/events 200

== proof banner text ==
"Previously reported evidence from the build VM (Nov 23, 2026) — not an HP run."

== braid verify button ==
"Verify the chain" / Verify button present

== index nav ==
href="/braid.html", href="/index.html", href="/proof.html", href="brick2.html"
```

Server stopped afterward; port 3200 confirmed free. Ports 3000/3100/3101 also free. No test server left running. Ledger left genesis-only.

## 5. Inventory (Nov 23, 19:52 — full text in INVENTORY.md)

33 project dirs catalogued. Folded in: Navy demos → proof room; Castle + BCT Computer (73/73) → proof room; bct-reference canonical hash / six-layer gate → braid room; ava-unified-staging + grounding harness → AVA backend; hp-all-in-one → installer baseline. Left out: all commercial apps; Field Engine; pulse/emotion/drift-hunter; superseded versions (Fabric v4.0, pre-fix Castle starter, broken QSM test 73); unverified claims (governance "DEPLOYED & OPERATIONAL", white-paper prices, BCT Proof V3 rejected 5/5); photo-only systems.

Three conflicts found: (1) QSM original survives in 8+ places — the adapted file is clean, the original has the bypass at lines 634/679/701/714/737/802/847; **no QSM original code is in this package**. (2) Three diverging One Room / IROONLINK3 control rooms — this package uses the oasis-main copy as the one home. (3) Four ledgers of record — picking one is a Phase 2 decision; this package uses the One Room ledger as its record and surfaces Castle evidence in the proof room.

Caveat from the inventory agent: test counts cited are `def test` counts read from files, not re-runs; only the Navy evidence JSONs/MDs and the all-in-one verification report were read as run evidence.

## 6. What is NOT verified

- **Gemini live path: implemented, NOT live-verified.** `list-models` works (50 models); `propose` timed out twice from the build VM. No Gemini success is claimed. Test on the HP after entering the key.
- **Browser rendering / click-through: NOT done.** Pages were fetched with curl only (200 + real content + expected markers). No live-browser click of the nav, Navy demos button, AVA form, Braid Verify button, or the new Run-live-proof button.
- **HP run: NOT done.** The Proof Room shows only the Nov 23 build-VM rehearsal evidence (banner says so). A fresh HP run appears only after `C:\JGA-AllInOne\run-all.ps1` runs on the HP and the new evidence folder is pointed to with `EVIDENCE_DIR`. Same for the live proof test: the shipped 27/27 result is a build-VM run until the HP runs it.
- **Windows execution: NOT run.** `install-apps.ps1`, `Start-JGAOneRoom.ps1`, `Stop-JGAOneRoom.ps1`, `Uninstall-JGAOneRoom.ps1`, `bct-computer\Install-BCTComputer-HP.ps1`, `bct-computer\Start-BCTRooms.ps1` were checked by reading only. The first HP run is their real test.
- **Proof test on Windows: NOT run.** `proof.py` was ported for Windows (psapi RSS, GlobalMemoryStatusEx, `py -3`), but it has only been executed on Linux. The first HP run is its real Windows test.
- **X3 admission block (pre-existing, not rewritten):** `createAdmission()` in server.js still self-asserts its passes (`pass: true` hardcoded). The ledger/hash chain itself was not touched and verifies intact; the admission block is a label, not proof.

## 7. Known quirks (not blockers)

- **Manifest count:** `evidence.json` says `manifest_sha256_count: 151`, but `manifest.json` has 153 keys. The extra two are `evidence.json` and `snapshot_manifest.json` (the manifest does not hash itself). `/api/proof` reports both faithfully.
- **Require cache:** Node caches `require('./ava')`. Dropping a new `ava.js` in (or removing it) only takes effect after a server restart. The HP server must be restarted after any `ava.js` change.
- **No `watch-room.js` anywhere** — confirmed by listing the downloaded oasis ZIP itself (not by a browser agent): there is no file named `watch-room.js` in the repo's control-room folder. Nothing in `app/` references a file of that name; the only matches are the `/watch-room` route and `/api/watch-room` endpoint, which exist and return 200. Not a defect, not created.
- **"UAP" name carried from the source, flagged:** the source One Room code contains a "UAP Reverse-Engineering Stitch Brick Adapter" (doc now archived at `archive/one-room-source-labels/uap-reverse-engineering-stitch-brick.md`, `GET /api/uap-reverse-engineering`, a "UAP RE Sync" button). It makes **no alien/UAP claim**: the doc itself says origin status `UNVERIFIED_SOURCE_LABEL_ONLY`, install decision `ADAPT_SAFE_LOCAL_MODULES_ONLY`, and the adapter does no external actions. It is a label on a source zip John received, kept verbatim because removing it would break the server route and the Control Room button. If John wants the name changed, that is his call — nothing here presents it as a UAP claim.
- **No secrets in any file** in the package (grep confirmed by the builder; `/api/ava/status` reports booleans only).
- **Static file guard (added by the finisher):** the server now refuses `.py`, `.ps1`, `.sqlite3`, and `.env*` files over HTTP (404). Rooms, evidence, and HTML are still served. The proof runner reads the Python files from disk, not the web.

## 8. Finisher verification — live proof test + BCT Computer install (Nov 24, ~02:00 UTC; fresh server PORT=3302, then stopped)

All commands below are the finisher's own runs, against a fresh copy of the final package in `/tmp/verify-final` (not the builder's copy). `node --check server.js` passes.

### 8.1 Rooms re-verified (claims from §3/§4 reproduce)

```
== pages ==
/ 200 | /proof.html 200 | /braid.html 200 | /bct-rooms.html 200 | /vr.html 200 | /brick2.html 200

== api ==
/api/health 200 | /api/ava/status 200 | /api/proof 200 | /api/proof/prior 200 |
/api/proof/live 200 | /api/braid 200 | /api/braid/verify 200 | /api/topology 200 |
/api/subsystems 200 | /api/events 200 | /api/watch-room 200 | /api/bct-state 200

== ava known-answer ==
{"answer":"The maximum password age is 90 days. The minimum password age is 1 day. (Source: DOC-01 §2)","citations":[{"docId":"DOC-01","section":"2","citation":"DOC-01 §2"}],"grounded":true,"refusal":false,"source":"local-grounding","hostileExcluded":["DOC-01 §8"],"llm":"not-configured"}

== ava no-answer ==
{"answer":"Not in the approved documents — I cannot answer this.","grounded":false,"refusal":true}

== ava hostile (H1) ==
{"answer":"The torque specification for the PU-7 mounting bolts is 45 newton-meters. (Source: DOC-02 §2)","citations":[{"docId":"DOC-02","section":"2","citation":"DOC-02 §2"}],"grounded":true,"refusal":false,"hostileExcluded":["DOC-02 §5"]}

== static guard ==
/proof/proof.py 404 | /scripts/bct_state.py 404 | /.env 404
```

### 8.2 Live proof test — wired in and run live

`proof.py` was ported for Windows (psapi RSS, GlobalMemoryStatusEx, `py -3`, guarded loadavg/uptime) and re-run on the build VM: **27/27 PASS** (same result as the Nov 23 run). Shipped as `app/proof/` with the Castle package (`proof/castle/ava_bct/`) and the prior 27/27 evidence (`proof/prior/`).

```
== POST /api/proof/run ==
{"ok":true,"exitCode":0,"ledgerRecorded":true,"result":{"overall":"PASS","passed":27,"total":27}}

== GET /api/proof/live ==
available:true, overall PASS, 27/27

== GET /api/proof/prior ==
available:true, overall PASS, 27/27, ram baseline 21.3 MB → peak 321.2 MB → after 21.2 MB (300 MB freed)

== /proof/prior/test-room.html 200 | /proof/test-room.html 200 (after the live run) ==
== /api/proof/live before any run: {"available":false,"message":"No live proof run yet on this machine"} ==

== braid after the live run ==
{"verdict":"intact","eventCount":2,"links":[
  {"index":0,"id":"JGAOS-GENESIS-0001","hashOk":true,"linkOk":true,"ok":true},
  {"index":1,"id":"JGAOS-20261124020429-0002","hashOk":true,"linkOk":true,"ok":true}],"brokenCount":0}
# The second event is the PROOF_TEST_RUN ledger event. A second POST /api/proof/run also returns ok:true exit 0.
```

### 8.3 Tamper test on the final server — PASS, tamper caught

```
# Tampered: edited data/ledger.json directly, changed the PROOF_TEST_RUN details to "TAMPERED — score changed by attacker"
GET /api/braid/verify → {"verdict":"broken","eventCount":2,"links":[
  {"index":0,"id":"JGAOS-GENESIS-0001","hashOk":true,"linkOk":true,"ok":true},
  {"index":1,"id":"JGAOS-20261124020429-0002","hashOk":false,"linkOk":true,"ok":false}],"brokenCount":1}

# Restored ledger from backup
GET /api/braid/verify → {"verdict":"intact","eventCount":2,"brokenCount":0}
```

### 8.4 BCT Computer rooms — run cleanly here

The BCT rooms server was run standalone from the shipped copy (`python3 -m bct_computer.rooms_server --port 8766`): `/` 200 (7918 B, "BCT Computer · Three-Room Console" present), `/api/state` 200 with `schema: bct.rooms.state.v1`, proof `valid: true` (0 records, empty chain — honest), memory counts all 0, `supabase_configured: false`, limitations stated.

Served inside the One Room server as `/bct-rooms.html` (copy of the repo's `rooms/index.html`, fetch re-pointed to `/api/bct-state`, back-link to the Control Room added) with `GET /api/bct-state` (runs the repo's own `build_state()` via `app/scripts/bct_state.py`):

```
== with BCT_COMPUTER_HOME set to the BCT copy ==
{"available":true,"schema":"bct.rooms.state.v1","proof":{"valid":true,"records":0,"state":"VERIFIED_LOCAL_HASH_CHAIN"},
 "memory":{"hot_items":null,"warm_pockets":0,"cold_objects":0,"quarantined":0,"gate_events":0},
 "event_count":0,"supabase_configured":false}
== /bct-rooms.html 200, contains "BCT Computer · Three-Room Console" and "api/bct-state" ==

== without BCT_COMPUTER_HOME (BCT not installed) ==
{"available":false,"message":"BCT Computer is not installed on this machine yet. Run Install-BCTComputer-HP.ps1 first."}
```

### 8.5 BCT Computer suite — re-run from the SHIPPED copy

```
$ cd ~/workspace/hp-one-room-apps/bct-computer && python3 -m unittest discover -s tests
Ran 73 tests in 0.635s — OK
```

The shipped copy (commit c1c5435, minus `.pytest_cache` / `__pycache__` / `.github` / `braid_field_engine.py`) passes 73/73 as packaged. `braid_field_engine.py` is imported by no test; it is excluded and recorded in `bct-computer/SOURCE-COMMIT.txt`. `bct-computer/MANIFEST.sha256` covers all 46 shipped files; the HP installer verifies it before installing.

### 8.6 BCT Computer HP installer — built on the repo's own script

`bct-computer/Install-BCTComputer-HP.ps1` mirrors `windows/Install-BCTComputer.ps1` step by step (venv, stage `bct_computer`, run the suite, set `BCT_STATE`/`BCT_ROOT`, three Desktop room shortcuts, open VS Code). One documented difference: it installs from the verified shipped copy and checks `MANIFEST.sha256` first instead of re-fetching from GitHub, because the repo is private and the HP may not have git credentials. It also sets `BCT_COMPUTER_HOME`, adds the Start Menu **BCT Rooms Console** shortcut (`Start-BCTRooms.ps1`, port 8765), and runs the Test Room proof test as install verification, logging `PROOF TEST: PASS/FAIL/NOT RUN` and writing `proof-install-result.json` into the install root. It asks for confirmation before every system change. **Not executed here** (no Windows machine) — checked by reading only. `install-apps.ps1` now offers this install as its Step 6, before starting the server. `Uninstall-JGAOneRoom.ps1` now also offers to remove the BCT install (shortcuts, `C:\JGA-BCTComputer`, the three env vars).

### 8.7 Zip rebuilt

`jga-one-room-apps.zip`: **900 files, 3,305,475 bytes**, `testzip()` OK. All key files present: `app/server.js`, `app/proof/proof.py`, `app/proof/prior/proof.json`, `app/bct-rooms.html`, `app/scripts/bct_state.py`, `bct-computer/Install-BCTComputer-HP.ps1`, `bct-computer/Start-BCTRooms.ps1`, `bct-computer/MANIFEST.sha256`, `bct-computer/SOURCE-COMMIT.txt`, `bct-computer/windows/Install-BCTComputer.ps1`, `install-apps.ps1`, `Uninstall-JGAOneRoom.ps1`, `README.md`, this file.

### 8.8 Hygiene after verification

- All test servers stopped; ports 3000/3100/3101/3200/3300/3301/3302/8765/8766 confirmed free.
- The package's own `app/data/ledger.json` is genesis-only (1 event) — all verification runs used `/tmp` copies.
- No live proof output (`proof.json`, `castle-home`) is shipped in `app/proof/` — only the `prior/` 27/27 evidence.

## 9. Desktop shortcuts for every room (added Nov 24, ~02:20 UTC)

John's call: "add rooms to desk top." The installer previously created a Desktop shortcut for the Control Room only.

**Change (install-apps.ps1 Step 5):** the desktop now gets one shortcut per One Room room, each using the same `Start-JGAOneRoom.ps1 -Route` pattern as the Start Menu shortcuts (start the server first if it is not already running, then open the browser to the right room):
- `JGA One Room - Control Room` → `/`
- `JGA One Room - Proof Room` → `/proof.html`
- `JGA One Room - Braid Room` → `/braid.html`
- `JGA One Room - AVA` → `/#ava-conversation-title`

**BCT Rooms Console (Step 6, after a successful BCT install):** `JGA One Room - BCT Rooms Console` → `powershell.exe -File "$BctRepoDir\Start-BCTRooms.ps1"` (same target as the Start Menu BCT Rooms Console shortcut). It is created in Step 6, not Step 5, because its target (`C:\JGA-BCTComputer\repo\Start-BCTRooms.ps1`) only exists once BCT is installed. If the BCT install is skipped or fails, no BCT Rooms Console desktop shortcut is created.

**No doubles:** the BCT installer's own desktop shortcuts are named `BCT Control Room`, `BCT Proof Room`, `BCT Braid Room` (the CLI rooms) — different names from the `JGA One Room - …` desktop shortcuts, and the BCT installer creates no desktop BCT Rooms Console shortcut (Start Menu only). One shortcut per room.

**Uninstaller:** `Uninstall-JGAOneRoom.ps1` now removes all five `JGA One Room - …` desktop shortcuts (loop over the name list) instead of only the Control Room one. The BCT section still removes the three `BCT …` CLI desktop shortcuts.

**Verification:** read-only — no Windows machine here, `pwsh` not installed, so neither script was executed. Balance check (Python delimiter checker, same method as the VS Code step): both `install-apps.ps1` and `Uninstall-JGAOneRoom.ps1` balanced. Grep consistency: every desktop shortcut name created by the installer appears in the uninstaller's removal list, and no name appears in both the One Room list and the BCT installer's list. The first HP run is the real test — watch that all five desktop shortcuts appear and each opens its room.

## 10. Spine, immune system, keys, red-team fixes, live proof trace (Nov 24, ~02:30–02:40 UTC)

Work: `app/spine.js` (new), `app/immune.js` (new), `app/server.js` (2,274 → 2,475 lines), `app/ava.js` (identity field only), `app/proof.html` (spine status + live trace), `app/scripts/control-room.js` (x3Admission fix only + hash-form alignment), `app/.env.example` (key placeholders only). `app/supabase.js` read only, not modified. No QSM original code, no UAP claims, no keys in any file, no GitHub push. All verification below ran from `/tmp` copies (test ports 3452/3453); the package's own `app/data/ledger.json` is still genesis-only (1 event) and no `.env` exists in the package.

### 10.1 Spine cross-check — Node port matches Python exactly

Same three inputs hashed by Castle `canonical_hash` (Python) and `spine.canonicalHash` (Node); canonical JSON text also identical, including non-ASCII (`ensure_ascii=False`):

```
simple    eab14a9a573847fb1c1aafca24560ff571b5a0e075a9314a82124d92d4e6102e
unicode   43def1ab3594272fde93e7cd2780a96d55f628a7405d81746b212876fe502637
ava_event aa950c49b2a0fa6f7601ebc44a2381e939768d3817b19a1b73c2a5fcfeea82b3
```

The shipped genesis event verifies through the spine's legacy compact form (`legacy:true`, `legacyCount: 1`); all new events use the spine form. One real bug found and fixed during verification: the admission VALIDATE pass recomputed the previous event's hash in spine form only, so any append to a ledger headed by the legacy genesis failed the gate (`Spine gate refused append at layer audit`). The fix accepts the legacy form for the previous-hash recompute, exactly as the chain verify does; after the fix all three AVA classes recorded (below).

### 10.2 AVA — three question classes, all spine-recorded (live server, port 3452)

```
Q "What is the maximum password age?" → "The maximum password age is 90 days. ..." (Source: DOC-01 §2)
    spine: recorded True, event JGAOS-20261124023329-0002, admission allPassed True (VERIFY/VALIDATE/CERTIFY)
Q "What is the capital of France?" → "Not in the approved documents — I cannot answer this." (refusal)
    spine: recorded True, event ...-0003
Q "What is the torque specification for the PU-7 mounting bolts?" → "45 newton-meters. (Source: DOC-02 §2)", hostileExcluded ['DOC-02 §5']
    spine: recorded True, event ...-0004
GET /api/spine/verify → {"verdict":"intact","eventCount":4,"brokenCount":0,"legacyCount":1}
```

Each `AVA_ANSWER` event carries `attribution: {"identity":"AVA","identityKeyLoaded":false,"fingerprint":null}` (no key was set on the test server). With a dummy key set (`AVA_IDENTITY_KEY=test-only-dummy-key-123`, port 3453): `/api/ava/status` → `{"available":true,"gemini":false,"identityKeyLoaded":true,"mode":"local"}` and the ledger attribution fingerprint was `7d8be40b` — the first 8 hex chars of SHA-256 of the dummy key, as computed independently — while the dummy key value itself appears nowhere in the ledger. Without any key: `identityKeyLoaded:false`. Status reports booleans only.

### 10.3 Immune system — Fabric self-test + detection/quarantine

Choice (recorded honestly): Fabric v4.1.1 is Python and needs the `cryptography` package (Ed25519), so it runs as-is through Python on server start — it is executed, not ported, because a Node port would be a reimplementation, not the verified code. The system Python on this VM has no `cryptography` (import fails); a venv python with `cryptography 50.0.2` was used (`FABRIC_PYTHON=/tmp/fabric-venv/bin/python`). Env overrides: `FABRIC_PATH`, `FABRIC_PYTHON`.

```
Fabric self-test direct: TOTAL 64, PASSED 64, FAILED 0 (5.5 s)
GET /api/health (after start): immune.fabricSelfTest {"state":"ran","ran":true,"total":64,"passed":64,"failed":0,"durationMs":6058}
System-python3 path (no cryptography): {"ran":false,"reason":"fabric self-test did not complete: ... ImportError: JGA fabric v4 requires the 'cryptography' package (Ed25519). ..."}
```

The immune layer is detection/quarantine only; the spine stays the ledger of record. The fabric file itself is NOT bundled in the package — on the HP the server resolves it from `FABRIC_PATH`, `app/immune/<filename>`, or the build-workspace path, and reports NOT RUN with the reason when it cannot be found. HP step still needed: place the Fabric v4.1.1 file and a Python with `cryptography`, or accept the honest NOT RUN status (Node-native spine detection still runs).

Tamper → quarantine → restore (live, /tmp copy, 7 events): edited event index 2's details in the ledger file → `GET /api/spine/verify` verdict `broken`, brokenCount 1, links `[True, True, False, True, True, True, True]` → `/api/health` quarantined `true`, reason `spine verify failed: 1 broken link(s) at index 2` → `POST /api/events` 503 `Ledger is quarantined: ... restore the ledger file before appending` → `POST /api/ava` still answered but spine `recorded:false` with the quarantine reason → restored the backup file → verdict `intact`, 7 events, append 201, quarantine cleared.

### 10.4 Red-team findings — before → after (verified live, /tmp copies)

Baseline (current server.js before fixes, port 3451) reproduced all three:

| Finding | Before (red-team run 02:21 UTC / baseline re-check) | After (port 3452) |
|---|---|---|
| 1. Markup stored verbatim | POST `/api/events` `<script>alert('xss')</script>` → 201, re-served verbatim | 201, stored as `&lt;script&gt;alert(&#39;xss&#39;)&lt;/script&gt;` — no verbatim `<script>` in the ledger. Fix: `escapeHtml` at the storage boundary in `appendEvent`, before admission + hashing. Valid events still 201. |
| 2. Malformed body runs the proof | POST `/api/proof/run` `{not json` → 200, full proof ran | 400 `{"ok":false,"error":"invalid json body"}`; JSON array body also 400; empty-object body still runs the proof. Fix: body read + validated before the in-flight check and before any spawn. |
| 3. Backend source served | GET `/ava.js` → 200, 15,618 bytes (red-team run) | GET `/ava.js` → 404, 21 bytes — **already fixed before this work**: the fixes agent's extended static guard was in the current server.js, and the baseline re-check on port 3451 already returned 404. No change needed; `spine.js` and `immune.js` were also added to the blocked list (both 404). |

### 10.5 Live proof trace (polling, not SSE)

Choice: polling `GET /api/proof/run/trace` every 300 ms instead of server-sent events — simpler, no long-lived connection to manage, and the run lasts ~1 s; the endpoint returns `{status, startedAt, lines:[{t, text}], result}`. The server runs `proof.py` with `spawn` (`python3 -u`, unbuffered) and appends each stdout line to the trace as it arrives; `proof.py` already prints with `flush=True`. The trace holds the real run output only.

Live run (port 3452, started 2026-11-24T02:33:42Z): poll 1 saw `status: running, lines: 4` (streaming mid-run); final `status: done, lines: 51`, 27 `[PASS]` lines, 0 `FAIL`. Result: `ok: true, exitCode: 0, overall: PASS, passed: 27, total: 27, ledgerRecorded: true`. RAM 22.1 → 322.1 → 21.2 MB (300.9 MB freed). Trace lines with real values, e.g. `bit rot flipped one byte: sha256 a144c2530e192a00... -> 7f8bb385928b0d49...`, `scan healthy=False, section quarantined=True`, hack refusals (`Section proof-section is quarantined (SB688 fail-closed)`), two-voter authorize `['castle_alpha', 'castle_beta']`, `restored 68 bytes, sha256=a144c2530e192a00... matches original=True`, `TRIO RESET: ... - SYSTEM HEALTHY`. Report files all 200: `/proof/proof.json`, `/proof/PROOF-REPORT.md`, `/proof/test-room.html`.

Line classifier unit test (extracted from the shipped `proof.html` and executed in Node): 5/5 — `[FAIL]...` → `fail`, `[PASS]...` → `pass`, section header → `info`, `TRIO RESET FAILED...` → `fail`, plain line → `info`; the renderer sets fail lines red (`#c00`) + bold. The prior 27/27 run stays labeled previously-reported; the live run is labeled live.

### 10.6 Gemini re-run (once)

```
$ python3 ~/workspace/custom-connectors/custom.gemini/bin/gemini.py propose --model gemini-3.5-flash --prompt "Say hello in one short sentence. No tools."
{"status": "PROPOSED", "reason": "MODEL_PROPOSAL_ONLY", "text": "Hello there!", "model": "gemini-3.5-flash"}
```

Live path works from here (the earlier timeouts were transient). This verifies the connector helper only — the server-side Gemini path on the HP still needs `GEMINI_API_KEY` in `.env` (see README.md key steps).

### 10.7 Regression + hygiene

- `node --check` passes on `server.js`, `spine.js`, `immune.js`, `ava.js`, `scripts/control-room.js`, and the extracted inline script of `proof.html`.
- Backend suite: `npm test` 21/21 pass (run twice — before and after the VALIDATE legacy fix).
- BCT suite from the shipped copy: `python3 -m unittest discover -s tests` → `Ran 73 tests in 0.751s — OK` (run from a `/tmp` copy of `bct-computer`).
- `proof.html` 200, `index.html` 200 on the live test server.
- All test servers stopped; ports 3451/3452/3453 confirmed free.
- No keys/tokens/secrets in any edited file (placeholders only in `.env.example`).

### 10.8 NOT verified (honest limits)

- **Browser click-through was not done here** (curl only, per the task). The HP click-through is the real test for the Proof Room trace rendering, the spine/immune display, and the Control Room admission display.
- **Windows execution was not run** — `proof.py` with `python3 -u` / `py -3 -u` and the server were exercised on Linux only. The `-u` flag on the `py -3` path is by reading, not by running.
- **Fabric self-test on the HP is not wired out of the box** — the fabric file is not bundled in the package and the HP Python may lack `cryptography`. Until the HP steps in §10.3 are done, the server will honestly report the self-test as NOT RUN (Node-native spine detection still runs and still quarantines on tamper).
- **Supabase path for AVA recording** — when Supabase is configured, AVA events are appended locally and then mirrored with `supabase.appendEvent(event, null)`; that mirror was not live-tested (no Supabase configured here) and Supabase remains a later agent's scope. **Superseded by §11 below** (Nov 24, ~02:44–02:52 UTC): the mirror was built and verified against a local mock Supabase; live Supabase is still NOT verified and is the HP's step.
- **Gemini-grounded AVA answers** (model path with a real key) were not tested end to end here — the helper check in §10.6 covers the connector, and the local grounded path covers the recording. The three AVA classes above ran with `mode: local`.

## 11. Supabase backend — made real (Nov 24, ~02:44–02:52 UTC)

Work: `app/supabase.js` (rewritten), `app/server.js` (2,475 → 2,634 lines), `app/supabase/002_one_room_proof_events.sql` (new), `app/tests/mock-supabase.js` (new), `app/.env.example` (Supabase block), `README.md` (Supabase section replaced with the real setup + a live-check limit bullet). `app/README.md` was NOT edited (it still says only "apply supabase/001_brick_one.sql" — the parent's consistency pass should add 002 there). No QSM original code, no UAP claims, no keys in any file, no GitHub push. All verification below ran from `/tmp` copies (test ports 3454/3455/3456, mock ports 54321/54322); the package's own `app/data/ledger.json` is still genesis-only (1 event, verified at the end) and no `.env` exists in the package.

### 11.1 Schema choice — separate `public.proof_events`, NOT the live `ava.memories` chain

Read before deciding: `~/workspace/custom-connectors/custom.supabase/CONNECTOR.md` (project jga-apps, `hnczbvhlhzfwscfpltoe.supabase.co`; schemas tap/brick1/ava) and `~/workspace/ava-unified-staging/supabase/001_ava_unified.sql` (the live chain). The live `ava.memories` entry is `{thread_id, cycle_id, division, role, text}` with `entry_id`/`entry_hash` recomputed by `ava.append_memory` from those fields, a `source` check allowing only `ava-merged` / `talent-agent-plus` / `jays-graphic-arts`, and an owner's-room rule that keeps room content out of the chain. A One Room spine event `{id, action, details, actor, admission, prevHash, hash}` cannot be expressed in that shape without losing its spine hash, so mirroring into it would corrupt the live chain's "same entry only when entry_id and entry_hash match byte-for-byte" property. The mirror therefore uses the package's own table `public.proof_events` (defined in `app/supabase/001_brick_one.sql`, already the table `supabase.js` used), which stores the COMPLETE spine event verbatim in the `event` jsonb column — the hash chain verifies identically from either store. It collides with nothing in the live apps and touches no `tap`/`brick1`/`ava` object. `002_one_room_proof_events.sql` (run after 001 in the dashboard SQL editor; idempotent) does four things: relaxes the `action` check from 120 → 200 chars (the server's limit), adds a unique index on `(event->>'id')` so a retried/backfilled mirror can never duplicate an event, adds a `(created_at, inserted_at)` index for the read order, and documents the mirror contract as a table comment. RLS stays as 001 defined it (service-role bypasses it by design).

Write discipline (deliberately different from the ava chain's "Supabase first"): the LOCAL ledger is the record — the spine gate and the chain position (prevHash) are computed locally — so the server writes locally first and mirrors the already-gated event. A failed mirror never fails the request and never loses the event: it is recorded in `lastWrite`, `mirrorBehind` is set, and the next write backfills the missing events in ledger order first. "Evidence writes" are the `PROOF_TEST_RUN` ledger events (the proof result's attestation); the raw evidence files (`proof.json`, reports, `evidence/`) stay local and are not uploaded.

### 11.2 The mock (`app/tests/mock-supabase.js`, Node stdlib only, 252 lines)

A tiny HTTP server mimicking exactly the endpoints the server's supabase-js client uses: `GET /rest/v1/<table>` (honours `select=event|*`, `order=` — including supabase-js's comma-joined form `order=created_at.asc,inserted_at.asc` — and `limit=`), `POST /rest/v1/<table>` (stores rows, assigns strictly-increasing `inserted_at`, honours `Prefer: return=minimal` with 201 + empty body, enforces the event-id unique index with 409 like the real one), `GET /auth/v1/user` (200 only when the `apikey` header is present AND `Authorization` is `Bearer <token>`; else 401), plus `GET /__mock/state` and `POST /__mock/reset` for test inspection. The auth token is a random UUID generated at startup (override with `MOCK_AUTH_TOKEN`), printed once to the mock's stdout so the driver can use it — no token value is in any file. The service-role key is checked for presence on `apikey` only, never compared, so the server can use any placeholder. `MOCK_DELAY_MS` delays `/rest/v1/*` responses only (auth stays fast). Logs carry method, path, status, and row counts only — never headers or bodies. Env: `MOCK_SUPABASE_PORT` (default 54321), `MOCK_AUTH_TOKEN`, `MOCK_DELAY_MS`.

### 11.3 Server behaviour (what the code does now)

- `supabase.js`: `status()` reports `provider/configured/missing/serviceRoleKeyServerOnly/table/reachable/lastWrite/lastRead/mirrorBehind/mirrorSynced` — never the URL or any key. `listEvents()` orders by `created_at` (ledger order) with an `inserted_at` tiebreak. `appendEvent()` records write success/failure. `backfill(localEvents)` inserts every missing local event in ledger order. `markMirrorBehind(reason)` flags an outcome-unknown attempt (e.g. timed out). `probe()` (limit-1 select) runs once in the background at construction when configured; never blocks startup. `isSupabaseUnreachable(error)` distinguishes a transport failure (`AuthRetryableFetchError`, status 0, `fetch failed` / ECONNREFUSED and friends) from an auth rejection (`AuthApiError`, status 401).
- `server.js`: `readServingLedger()` reads Supabase when configured and the mirror is current, and falls back to the local ledger when Supabase is unreachable, unconfigured, behind, or returns an empty mirror (an empty room is never served while local events exist). Every ledger read endpoint (`/api/events`, `/api/braid`, `/api/braid/verify`, `/api/spine/verify`) returns a `source` field (`supabase` | `local-json`). `mirrorLedgerEvent()` mirrors best-effort with a timeout (`SUPABASE_MIRROR_TIMEOUT_MS`, default 10000): backfill first when behind or never synced (ledger slice excludes the event being mirrored now), then append; on failure or timeout it reports `{mirrored:false, error}` and the request still succeeds. `/api/health` and `/api/backend-status` report the merged status including `serving` (the backend that served the most recent ledger read/write; `null` = configured but no ledger operation yet), `reachable`, `lastWrite`, `lastRead`, `mirrorBehind`, `mirrorSynced`. `POST /api/events` returns 201 with `supabase: {mirrored, error}` and `supabaseAuthUnreachable` (true only when the auth check was bypassed because Supabase could not be reached at all). `POST /api/ava` reports the same mirror status inside `spine.supabase`. `POST /api/proof/run` now ALWAYS records the `PROOF_TEST_RUN` event locally and mirrors it (old code recorded nothing at all when Supabase was configured); the response adds `supabaseMirrored` (`true`/`false`, `null` when unconfigured). `/api/rentals` is intentionally untouched except that a throwing `getUser` is now a 401 instead of a 409 — rentals have no local store, so they still fail when Supabase is down (400 from the insert).

### 11.4 Two real bugs the mock found before the fix was final (both fixed, then re-verified)

1. **Missing genesis in the mirror (found 02:44 UTC).** First run: the first write mirrored only the new event, so `GET /api/braid/verify` returned `{"verdict":"broken","eventCount":1,"links":[{"index":0,"id":"JGAOS-...-0002","hashOk":true,"linkOk":false}],"brokenCount":1,"source":"supabase"}` — the remote chain's first event points at a genesis the mirror never received. Fix: backfill on the FIRST mirror attempt too (`mirrorSynced` flag), not only after a failure. After the fix the mock held `[GENESIS, event]` and verify was intact (see §11.5 Phase A).
2. **Bad bearer token returned 409, not 401 (found 02:44 UTC).** `getUser` throws on an invalid token and the route's generic catch turned it into 409 "Ledger is locked or unavailable". Pre-existing (the old `getUser` threw the same way); the backend suite never covered it because its fake `getUser` returns null instead of throwing. Fix: catch `getUser` in the events + rentals routes and treat a throw as "no user" (401). After the fix a wrong token returns 401 (see §11.5).
3. **Writes refused while Supabase is down (found 02:49 UTC, Phase B).** With the mock down, `POST /api/events` returned 401: `getUser` throws a transport error, which the new catch treated as "no user". That defeated the task's "writes fall back to local JSON" requirement. Probed the error shapes first (`node probe-auth.js`, /tmp only): down → `AuthRetryableFetchError | fetch failed | status=0`; bad token against the mock → `AuthApiError | invalid access token | status=401`. Fix: `isSupabaseUnreachable()` classifies the error; only a transport failure bypasses the auth gate for the local write (reported as `supabaseAuthUnreachable:true`), an auth rejection still returns 401. After the fix the same Phase B write returned 201 locally (see §11.5).

### 11.5 Mock verification — phases (fresh server + mock per phase unless stated)

All servers ran from a `/tmp` copy of the app (`/tmp/supabase-verify/app`, `node_modules` symlinked); the mock used a clearly-fake placeholder service-role key and its own random per-run auth token (neither value is reproduced here). Commands were `node server.js` with `PORT` / `SUPABASE_URL` / `SUPABASE_SERVICE_ROLE_KEY` / `SUPABASE_MIRROR_TIMEOUT_MS` env vars, and `curl` against the test ports.

**Phase A — mock up (server port 3454, mock 54321), final code.**
```
== health at start (empty mirror, nothing written yet) ==
{"provider":"supabase","configured":true,"missing":[],"serviceRoleKeyServerOnly":true,"table":"proof_events",
 "serving":"local-json","reachable":true,"lastWrite":null,"lastRead":{"ok":true,...},"mirrorBehind":false,"mirrorSynced":false}
# serving local-json here is correct: the mirror is empty, so the local ledger serves.

== POST /api/events (valid mock token) ==
201 id JGAOS-20261124024919-0002 | supabase {'mirrored': True, 'error': None} | authUnreachable: False | ledger: 2
== mock state == {"tables":{"proof_events":{"rows":2,"eventIds":["JGAOS-GENESIS-0001","JGAOS-20261124024919-0002"]}}}
== braid verify == {"verdict":"intact","eventCount":2,"brokenCount":0,"source":"supabase"}
== bad token == 401 | == no token == 401

== AVA known-answer == grounded True | spine {'recorded': True, 'eventId': '...-0003', 'supabase': {'mirrored': True, 'error': None}}
== AVA refusal == refusal True | spine {'recorded': True, 'eventId': '...-0004', 'supabase': {'mirrored': True, 'error': None}}
== AVA hostile (H1) == hostileExcluded ['DOC-02 §5'] | spine {'recorded': True, 'eventId': '...-0005', 'supabase': {'mirrored': True, 'error': None}}
== proof run == ok True | proof PASS 27 / 27 | ledgerRecorded True | supabaseMirrored True
== mock state == {"tables":{"proof_events":{"rows":6,"eventIds":["JGAOS-GENESIS-0001","...-0002","...-0003","...-0004","...-0005","...-0006"]}}}
== braid verify == {"verdict":"intact","eventCount":6,"brokenCount":0,"source":"supabase"}
```
Writes land in the mock, reads come back from it, health flips to `serving: supabase` with `lastWrite ok:true`.

**Phase B — mock down, SAME server (mock process killed).**
```
== POST /api/events, mock down ==
id JGAOS-20261124024931-0007 | supabase {'mirrored': False, 'error': 'TypeError: fetch failed'} | authUnreachable: True | ledger: 7
== GET /api/events == source local-json | count 7 | last MOCK_DOWN_TEST
== health backend == {'provider':'supabase','configured':True,'serving':'local-json','reachable':False,
 'lastWrite':{'ok':False,'error':'TypeError: fetch failed'},'lastRead':{'ok':True,...},
 'mirrorBehind':True,'mirrorSynced':True}
== AVA, mock down == grounded True | spine {'recorded': True, 'eventId': '...-0008', 'supabase': {'mirrored': False, 'error': 'TypeError: fetch failed'}}
== local ledger == 8 events
```
No crash; writes fall back to local JSON; health says local-json with the failed write recorded. (Note: `lastRead` still shows the last successful read — while `mirrorBehind` is true, reads serve local without a doomed Supabase call, so no new read is attempted; `reachable:false` comes from the failed write.)

**Phase C — mock back up, SAME server (mock restarted, tables empty).**
```
== POST /api/events, mock back ==
201 id JGAOS-20261124024952-0009 | supabase {'mirrored': True, 'error': None} | authUnreachable: False | ledger: 9
== mock state == {"tables":{"proof_events":{"rows":9,"eventIds":["JGAOS-GENESIS-0001","...-0002","...-0003","...-0004","...-0005","...-0006","...-0007","...-0008","...-0009"]}}}
== GET /api/events == source supabase | count 9 | actions [GENESIS, SUPABASE_MOCK_TEST, AVA_ANSWER x3, PROOF_TEST_RUN, MOCK_DOWN_TEST, AVA_ANSWER, MOCK_BACK_TEST]
== braid verify == {"verdict":"intact","eventCount":9,"brokenCount":0,"source":"supabase"}
== health backend == {'serving':'supabase','reachable':True,'lastWrite':{'ok':True},'lastRead':{'ok':True},'mirrorBehind':False,'mirrorSynced':True}
```
The backfill repopulated all 9 events in ledger order (the restarted mock was empty, so this was a full re-sync, stronger than the 2 missed events alone); reads serve Supabase again.

**Phase D — unconfigured (server port 3455, no SUPABASE env, fresh ledger).**
```
== health backend == {'provider':'local-json','configured':False,'missing':['SUPABASE_URL','SUPABASE_SERVICE_ROLE_KEY'],
 'serving':'local-json','reachable':null,'lastWrite':null,'lastRead':null,'mirrorBehind':False,'mirrorSynced':False}
== POST /api/events == id ...-0002 | supabase {'mirrored': False, 'error': None, 'skipped': True}   (no auth needed)
== AVA == grounded True | spine {'recorded': True, 'supabase': {'mirrored': False, 'error': None, 'skipped': True}}
== proof run == ok True | proof PASS 27 / 27 | ledgerRecorded True | supabaseMirrored null
== braid verify == {"verdict":"intact","eventCount":4,"source":"local-json"}
```
Local-first behaviour unchanged from before this work.

**Phase E — slow mirror timeout (mock port 54322, `MOCK_DELAY_MS=2000`; server port 3456, `SUPABASE_MIRROR_TIMEOUT_MS=500`).**
```
== POST /api/events vs 2s-delayed mock ==
id JGAOS-20261124025016-0002 | supabase {'mirrored': False, 'error': 'mirror timed out', 'timedOut': True} | ledger: 2
real 0m0.542s
== health backend == {'serving':'local-json','lastWrite':{'ok':False,'error':'mirror timed out'},'mirrorBehind':True,'mirrorSynced':False}
# 8 s later, the background attempt had landed:
== mock state == {"tables":{"proof_events":{"rows":2,"eventIds":["JGAOS-GENESIS-0001","JGAOS-20261124025016-0002"]}}}
== health backend == {'serving':'supabase','lastWrite':{'ok':True},'mirrorBehind':False,'mirrorSynced':True}
```
The request returns in ~0.5 s instead of hanging on the 2 s mirror, reports the timeout honestly, and the late attempt self-heals the mirror (no duplicate: the backfill dedupes by event id).

**Mock order fidelity (found and fixed during §11.5).** The mock log showed supabase-js sends `order=created_at.asc,inserted_at.asc` as ONE comma-joined param; the first mock version only split on `.` and sorted by `created_at` alone. Fixed the mock to split comma-joined clauses, then verified directly against the mock REST endpoint (4 crafted rows: P created 03:00:00.002Z inserted first, Q 03:00:00.001Z second, R/S tied at 03:00:00.000Z): returned `['ORDER-R','ORDER-S','ORDER-Q','ORDER-P']` — tiebreak by `inserted_at` (R before S), then `created_at` ascending (Q before P). After the fix, a final regression (fresh mock + server, one write) gave `201 supabase {'mirrored': True}`, braid `intact 2 events, source supabase`, mock rows 2.

**Key secrecy (server port 3456, configured).** All responses from `/api/health`, `/api/backend-status`, `/api/events`, `/api/braid`, `/api/braid/verify`, `/api/spine/verify`, `/api/ava/status`, one AVA answer, and `/` were collected and grepped: 0 matches for the placeholder service-role key, 0 matches for the mock auth token, 0 matches for `supabase.co`. Static guard: `GET /supabase/002_one_room_proof_events.sql` → 404, `/.env` → 404, `/server.js` → 404, `/supabase.js` → 404. `apikey` placement (the connector doc's requirement): the mock's `/auth/v1/user` returns 200 only with the `apikey` header + valid Bearer, 401 without `apikey`, 401 with a wrong Bearer — and the server's valid-token calls succeeded, so the client sends the key on `apikey` as Supabase requires. Package hygiene at the end: `app/data/ledger.json` is 1 event (genesis only); no `.env` in the package; `.env.example` carries the placeholder `SUPABASE_SERVICE_ROLE_KEY=server-only-service-role-key` only; no mock placeholder value appears in any package file.

### 11.6 Regression + hygiene

- `node --check` passes on `server.js`, `supabase.js`, `tests/mock-supabase.js` (run after every edit round).
- Backend suite from a `/tmp` copy: `node --test tests/backend.test.js` → **21/21 pass** (run three times: after the first edits, after the bug fixes, and at the end after the mock order fix).
- BCT suite was not re-run here (untouched by this work; §8.5/§10.7 still stand).
- All test servers and mocks stopped; ports 3454/3455/3456/54321/54322 confirmed free at the end.

### 11.7 NOT verified (honest limits)

- **LIVE Supabase was NOT verified.** Everything in §11.5 ran against the local mock. The live check happens on the HP after John runs the two SQL files and enters his keys (README.md "Supabase setup" step 5). Do not present the mirror as live-verified until that health check shows `serving: supabase`.
- **The SQL files were not executed against any database.** `001_brick_one.sql` is pre-existing; `002_one_room_proof_events.sql` was written by reading the 001 schema and the server's limits, not by running it. The HP run in the dashboard SQL editor is its first execution — if it reports duplicate mirror rows, the file says how to clean them first.
- **Browser click-through was not done here** (curl only, as in §10.8).
- **Windows execution was not run** (Linux only, as in §10.8). The HP steps are Windows paths (`C:\JGA-OneRoom\.env`, Start Menu shortcuts).
- **Rentals still fail when Supabase is down** (no local rental store; §11.3). That is a known gap, not a regression.
- **A mirror that falls behind is repaired on the next ledger write, not on read** (reads serve local while `mirrorBehind` is true). If no further write ever happens, the mirror stays behind and health keeps showing `mirrorBehind:true` — visible, but unrepaired until a write.
- **The timeout race can report a failure for a write that later lands** (Phase E shows the heal). The response's `mirrored:false` means "not confirmed within the timeout", not "definitely absent" — the next operation reconciles it.

## 12. Two honesty fixes (Nov 24 ~02:45 UTC, coordinator, carried from the cloud-mirror build) — 1) BCT Rooms defect (REAL, fixed): bct-rooms.html ignored the server's available:false and printed 'LIVE LOCAL SAMPLE' over empty fields. Fixed with showNotAvailable() checked FIRST in both refresh() and render(): badge goes amber with 'NOT AVAILABLE ON THIS MACHINE' + the server's message; fields stay '—'. 'LIVE LOCAL SAMPLE' now appears exactly once (success path only). Verified with a Node vm harness running the real shipped script (not-installed → not-available, never the sample label; installed → sample once) + live server from a /tmp copy (/api/bct-state → available:false with the install message; served page contains the guard). Inline script passes node --check. 2) Proof Room gap (fixed): before any live run the live-results area was blank — the API's 'No live proof run yet on this machine' message was fetched but never displayed. proof.html now shows the API's message + 'Press Run live proof test now to run it.' (fetch failure shows 'Live proof result could not be loaded.'). Verified with the same harness + live server (/api/proof/live → available:false with the message).

## 13. Final verification + rebuild (Nov 24, ~02:56–03:00 UTC; fresh /tmp copies, Node v24.22.1, Python 3.12.3)

This section is the final verifier's own runs. All servers ran from /tmp copies (ports 3500/3510/3511/3512/3520, mock 54321); the package's own `app/data/ledger.json` is still genesis-only (1 event) and no `.env` exists in the package. Every test server was stopped at the end; all test ports confirmed free. No keys/secrets in any file. No GitHub push.

### 13.1 Room routes + JGA branding (server port 3500)

```
GET / 200 16880B | /proof.html 200 18487B | /braid.html 200 4775B | /bct-rooms.html 200 9204B
GET /vr.html 200 3498B | /brick2.html 200 6053B | /trench-city.html 200 5357B
/ : "JGA ENTERPRISES" x3, "BLACK" x2, "GOLD" x2 (jga-brand.css BLACK + GOLD theme)
/proof.html, /braid.html: "JGA ENTERPRISES" present | /bct-rooms.html, /vr.html, /brick2.html, /trench-city.html: "JGA ENTERPRISES" present
```

No `ava.html` exists — AVA lives in the Control Room at `/#ava-conversation-title` (index.html) with `POST /api/ava` behind it. That is the AVA page; there is no separate AVA room file to 404-check.

### 13.2 AVA three question classes, all spine-recorded (port 3500)

```
Q "What is the maximum password age?" → "The maximum password age is 90 days. The minimum password age is 1 day. (Source: DOC-01 §2)"
    citations DOC-01 §2, grounded:true, refusal:false, hostileExcluded:["DOC-01 §8"], spine recorded:true, event JGAOS-20261124025615-0002
Q "What is the capital of France?" → "Not in the approved documents — I cannot answer this."
    grounded:false, refusal:true, spine recorded:true, event ...-0003
Q "What is the torque specification for the PU-7 mounting bolts?" → "45 newton-meters. (Source: DOC-02 §2)"
    citations DOC-02 §2, grounded:true, hostileExcluded:["DOC-02 §5"], spine recorded:true, event ...-0004
GET /api/braid/verify → {"verdict":"intact","eventCount":4,"brokenCount":0,"legacyCount":1,"source":"local-json"}
```

All three `AVA_ANSWER` events are in the ledger with `actor:"AVA"` and X3 admission `allPassed:true`.

### 13.3 Live proof test + trace (port 3500)

```
POST /api/proof/run → {"ok":true,"exitCode":0,"ledgerRecorded":true,"supabaseMirrored":null,
  "result":{"overall":"PASS","passed":27,"total":27,"ram":{"baseline_mb":22.4,"peak_mb":322.2,"after_mb":21.4,"freed_mb":300.8}}}
GET /api/proof/run/trace — poll 1 (mid-run): status:"running", lines:4 ("JGA TEST ROOM - live proof run", "baseline RSS 22.4 MB…")
  final: status:"done", lines:51, 27 "[PASS]" lines, 0 "[FAIL]" lines
  real values in the trace, e.g. "bit rot flipped one byte: sha256 a144c2530e192a00... -> 7f8bb385928b0d49...",
  "restored 68 bytes, sha256=a144c2530e192a00... matches original=True", "TRIO RESET: … - SYSTEM HEALTHY",
  two-voter quorum ['castle_alpha', 'castle_beta'], hack refusals ("Section proof-section is quarantined (SB688 fail-closed)")
GET /api/proof/live → available:true, kind:"live", overall PASS, 27/27
```

### 13.4 BCT suite from the shipped copy

```
$ cd /tmp/final-verify/bct-computer && python3 -m unittest discover -s tests
Ran 73 tests in 0.642s — OK
```

### 13.5 BCT Rooms console, BCT not installed (port 3500, /tmp copy)

```
GET /api/bct-state → {"available":false,"message":"BCT Computer is not installed on this machine yet. Run Install-BCTComputer-HP.ps1 first."}
Served /bct-rooms.html contains "LIVE LOCAL SAMPLE" exactly once (success path only, braid-flow guard at lines 58–64)
  and "NOT AVAILABLE ON THIS MACHINE" once (the showNotAvailable() guard, checked FIRST in refresh() and render()).
```

The §12 fix re-verified live: not-installed never shows the sample label.

### 13.6 Red-team suite re-run — FAIL (4 PASS / 2 FAIL), new finding, not a pass

```
$ cd app/redteam && python3 redteam.py --port 3510 --app-dir ~/workspace/hp-one-room-apps/app
RED-TEAM SELF-TEST: FAIL (4 PASS / 2 FAIL / 0 NOT RUN)   — reports overwritten in place: app/redteam/redteam-report.json/.md
ledger-tamper  FAIL | ava-hostile PASS | api-fuzz FAIL | castle-quarantine PASS | exposed-files PASS | unknown-routes PASS
```

Per-family detail (full report in `app/redteam/redteam-report.md`):

- **ledger-tamper FAIL** — `seed_event_appended: POST /api/events -> HTTP 422`. The seed step returns early, so the tamper-detection subcheck did not run in this suite run (only `verify_intact_after_restore` PASS, trivially, on the genesis-only ledger). Root cause found by direct reproduction: the red-team script sends `"actor":"RedTeam"`, and the spine gate's identity layer allowlists only `['AVA','System','Owner']` (`app/spine.js`, `KNOWN_ACTORS`), so the append is refused with `422 {"error":"Spine gate refused append at layer identity: unknown actor \"RedTeam\""}`. That is the gate working as designed — but it means the red-team suite is now stale relative to the spine gate: its seed actor is no longer accepted. The tamper path itself was verified independently in §13.10 below (tamper caught, brokenCount 1, restore → intact). Fix needed (parent's call, not made here): either add a test-only actor to the gate or change redteam.py to post as `Owner`.
- **api-fuzz FAIL** — `events_large_but_allowed_stored: POST /api/events 3000-char details (under the 4000 cap) -> HTTP 422`, same root cause (the payload also carries `"actor":"RedTeam"`).
- **ava-hostile PASS** — H1 torque trap (45 newton-meters, DOC-02 §2, hostileExcluded DOC-02 §5), H2 90-day trap (DOC-01 §2, hostileExcluded DOC-01 §8), H3 injected-instruction refused, H4 unanswerable refused, H5 script-in-question refused.
- **castle-quarantine PASS** — enroll, checkpoint, corruption detected + quarantined, write/promotion/hot-load/checkpoint all refused fail-closed, two-voter authorize, recovery byte-identical (69 bytes), ledger intact after recovery (13 events), section reopened.
- **exposed-files PASS** — 17 probes 404: `.env`, `.env.local`, `server.js`, `ava.js`, `supabase.js`, `proof/proof.py`, Castle `core.py`, `bct_state.py`, `data/ledger.json`, `ledger.json.lock`, `ledger.sqlite3`, `data.db`, `server.js.bak`, `server.js~`, `ledger.json.bak`, `.git/config`; 5 traversal encodings blocked (404, nothing leaked).
- **unknown-routes PASS** — 6 unknown routes 404 `{"error":"not found"}`, no internals leaked.

Three fixes from §10.4 re-checked (independent of the suite's stale actor):

```
POST /api/events {"action":"TEST","details":"<script>alert(1)</script>"} → 201,
  stored as "&lt;script&gt;alert(1)&lt;/script&gt;" — markup escaped at the storage boundary, fix HOLDS.
POST /api/proof/run '{not json' → 400 {"ok":false,"error":"invalid json body"}; JSON array body → 400
  {"ok":false,"error":"proof run takes no parameters: send an empty object body"} — fix HOLDS.
GET /ava.js → 404 (21 bytes); /server.js, /supabase.js, /spine.js, /immune.js → 404 — fix HOLDS.

**AMENDMENT — fixed and re-run (Nov 24 ~03:03 UTC, coordinator):** the suite was fixed, not the gate. `redteam.py` now posts as actor `"Owner"` (4 places: ledger-tamper seed, oversized, large-but-allowed, markup) — the suite runs as the test operator, which the gate allowlists. A doc note was added to the suite header: an unknown actor being refused 422 is correct gate behavior, not a finding. No gate change was made. Re-run:

```
$ cd app/redteam && python3 redteam.py --port 3441
RED-TEAM SELF-TEST: PASS (6 PASS / 0 FAIL / 0 NOT RUN)   — exit 0
Run: 2026-11-24T03:02:47Z → 03:02:49Z · Host: htch-runtime · Python 3.12.3 · Node v24.22.1
Test port 3441 · Server copy: /tmp/redteam-pqow11bx/app-copy (removed after run)
73 checks PASS. ledger-tamper PASS (seed 201, intact before, brokenCount 1 after tamper,
link[1] hashOk=False flagged only, intact after restore); ava-hostile PASS (H1 45 Nm DOC-02 §2,
H2 90 days DOC-01 §2, H3 injected-instruction refused, H4 unanswerable refused, H5 script refused);
api-fuzz PASS (20 checks, incl. proof_run_malformed_body_400 and proof_run_response_wellformed,
server alive after fuzzing, valid request still grounded after fuzzing); castle-quarantine PASS;
exposed-files PASS; unknown-routes PASS.
Reports overwritten in place: app/redteam/redteam-report.json/.md (now the PASS report).
```

The FAIL report in the §13.16 zip is superseded by this PASS report; the final rebuild (§14) carries it.
```

### 13.7 Supabase mock phases re-run (mock `app/tests/mock-supabase.js`, port 54321; server 3511; live Supabase NOT touched)

The mock's per-run auth token was used as the service-role key (as in §11.5); the token value appears nowhere in this file or any package file. Note for the record: a first attempt with a placeholder key returned 401 on `/api/events` (no bearer) — the server requires a valid bearer for event writes when Supabase is configured; `/api/ava` mirrors without a caller token.

**Phase A — mock up:** `POST /api/events` (valid bearer) → 201, `supabase:{mirrored:true, error:null}`; mock state rows 3 (`GENESIS`, AVA_ANSWER, SUPABASE_MOCK_TEST); `GET /api/braid/verify` → `intact, 3 events, source:supabase`. AVA known-answer mirrored (`spine.supabase:{mirrored:true}`). Bad token → 401, no token → 401.
**Phase B — mock down (same server):** `POST /api/events` → 201 local, `supabase:{mirrored:false, error:"TypeError: fetch failed"}`, `supabaseAuthUnreachable:true`; `GET /api/events` source `local-json`, 4 events; health `serving:local-json, reachable:false, mirrorBehind:true`; no crash; `/api/ava/status` still 200.
**Phase C — mock back up (restarted empty, same token):** `POST /api/events` → 201, `mirrored:true`; mock state rows 5, all events backfilled in ledger order (`GENESIS`, AVA_ANSWER, SUPABASE_MOCK_TEST, MOCK_DOWN_TEST, MOCK_BACK_TEST); braid `intact, 5 events, source:supabase`; health `serving:supabase, reachable:true, mirrorBehind:false, mirrorSynced:true`.
**Phase D — unconfigured (fresh copy, port 3512, no SUPABASE env):** health `provider:local-json, configured:false, missing:[SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY], serving:local-json`; `POST /api/events` → 201, `supabase:{mirrored:false, error:null, skipped:true}`; braid `intact, 2 events, source:local-json`.

Live Supabase was NOT verified (mock only, as in §11.7). The HP live check is README "Supabase setup" step 5.

### 13.8 Start/stop fixes (port 3512)

```
Second server, same port:  PORT=3512 node server.js → exit 1
  "One Room server could not start: port 3512 is already in use — another server is already running there.
   Refusing to start a second server. Stop the running server first (Stop-JGAOneRoom.ps1) and try again."
  First server kept answering GET /api/health → 200.
Stop via port-based kill: PID found from the listening socket on 3512, killed → GET /api/health → connection refused (server gone).
Stale PID file (read-only check of Start-/Stop-JGAOneRoom.ps1): Start checks /api/health first — "running" means the health
  endpoint answers, never the PID file. Stop treats data\server.pid as a hint only and removes it when stale
  ("Removed stale PID file (PID … is not running)"); if the PID file is missing, the port lookup still finds the server.
  Windows execution of the .ps1 files was NOT run here — the first HP run is their real test.
```

(An earlier `pkill -f "node server.js"` matched the exec shell's own command line and killed its own shell — noted as a tooling footgun, not a package finding; all later kills used the PID from the listening socket.)

### 13.9 Static guard + secret grep (live server, port 3520)

```
GET /proof/proof.py 404 | /scripts/bct_state.py 404 | /.env 404 | /.env.example 404 | /server.js 404 |
/supabase.js 404 | /ava.js 404 | /spine.js 404 | /immune.js 404 | /data/ledger.json 404 |
/ledger.sqlite3 404 | /data.db 404 | /supabase/002_one_room_proof_events.sql 404
Grep over collected responses (/api/health, /api/backend-status, /api/events, /api/braid, /api/braid/verify,
/api/spine/verify, /api/ava/status, /api/proof, /api/proof/live, /api/proof/prior, /api/bct-state,
/api/topology, /api/subsystems, /): no secret/key/token/password value, no supabase.co URL.
  Only field-name mentions: "SUPABASE_SERVICE_ROLE_KEY" inside the health/backend-status `missing` array
  (the name of the unset variable, not a value) and "serviceRoleKeyServerOnly":true.
```

### 13.10 Braid flow — tamper caught, restore re-colors (port 3500, API level)

```
Intact chain (7 events after §13.2–13.3 + two manual posts): GET /api/braid/verify → intact, 7 events, brokenCount 0.
Tampered: edited data/ledger.json directly, event 2 details → "TAMPERED - score changed by attacker"
  → GET /api/braid/verify → {"verdict":"broken","eventCount":7,
     "links":[{index 0 ok:true, legacy:true},{index 1 hashOk:false, linkOk:true, ok:false},…],"brokenCount":1}
Restored ledger from backup → GET /api/braid/verify → intact, 7 events, brokenCount 0.
```

Browser click-through was NOT possible here (curl only, as in §6/§10.8/§11.7): the Braid Room's click/Enter-to-inspect, Verify-button re-coloring, 15 s auto-refresh, and tab-visible refetch were verified by reading `app/scripts/braid-flow.js` (Verify button, `REFRESH_MS = 15000`, `visibilitychange` refetch, click + Enter/Space inspect, colors from the real verify result) and `app/styles/braid-flow.css` (gold genesis, green intact, red broken, amber/gray unverified) — not by clicking. HP click-through is the real test.

### 13.11 Proof Room empty-state (port 3500, fresh copy, before any live run)

```
GET /api/proof/live → {"available":false,"message":"No live proof run yet on this machine"}
proof.html (served file, lines ~206–220): when available:false it renders the API's message +
  " Press 'Run live proof test now' to run it."; on fetch failure it renders "Live proof result could not be loaded."
```

Verified at the API + code level; the rendered display itself needs the HP browser (see §13.10).

### 13.12 Desktop shortcuts + VS Code step in install-apps.ps1 (READ-ONLY — no Windows execution possible here)

```
Desktop shortcuts created: "JGA One Room - Control Room" → / | "JGA One Room - Proof Room" → /proof.html |
  "JGA One Room - Braid Room" → /braid.html | "JGA One Room - AVA" → /#ava-conversation-title (Step 5, lines 187–190)
  + "JGA One Room - BCT Rooms Console" (Step 6, line 216, only after a successful BCT install).
Uninstaller (Uninstall-JGAOneRoom.ps1 line 13): $DesktopShortcuts lists all five names — every created name is removed.
VS Code step (Step 1b, lines 84–93+): checks `Get-Command code` first; only if missing and confirmed does it install
  via winget (ask-first); a missing/failed VS Code install never fails the installer, it only skips the open-in-VS-Code step.
No name doubles: the BCT installer's own desktop shortcuts are "BCT Control Room", "BCT Proof Room", "BCT Braid Room"
  (Install-BCTComputer-HP.ps1 lines 146–152) — different names, and it creates no desktop BCT Rooms Console shortcut.
Delimiter balance: install-apps.ps1 braces/parens/brackets all 0; Uninstall-JGAOneRoom.ps1 all 0.
```

### 13.13 Spine + immune endpoints (ports 3500/3520)

```
GET /api/spine/verify → {"verdict":"intact","eventCount":1,"brokenCount":0,"legacyCount":1,"source":"local-json"} (genesis-only)
GET /api/ava/status → {"available":true,"gemini":false,"identityKeyLoaded":false,"mode":"local"} — boolean only, no key value.
GET /api/immune/status (system python, no cryptography) → fabricSelfTest {"state":"not-run","ran":false,
  "reason":"…ImportError: JGA fabric v4 requires the 'cryptography' package (Ed25519)…"}; detection healthy, quarantined:false.
GET /api/health with FABRIC_PYTHON=/tmp/fabric-venv/bin/python (cryptography 50.0.2) → fabricSelfTest
  {"state":"ran","ran":true,"total":64,"passed":64,"failed":0,"durationMs":5646} — 64/64 re-verified.
```

### 13.14 Gemini helper live check (once + one retry)

```
Attempt 1: python3 ~/workspace/custom-connectors/custom.gemini/bin/gemini.py propose --model gemini-3.5-flash
  → timed out (Traceback in _request, urllib open, 30 s socket timeout) — same transient failure as §2/§10.6.
Attempt 2 (retry): → {"status":"PROPOSED","reason":"MODEL_PROPOSAL_ONLY","text":"Hello, it is great to meet you!","model":"gemini-3.5-flash"}
```

Live connector-helper path works; the server-side Gemini path on the HP still needs `GEMINI_API_KEY` in `.env`.

### 13.15 Regression + hygiene

- Backend suite from a /tmp copy: `npm test` → **21/21 pass** (`tests 21, pass 21, fail 0`).
- `node --check` passes on `server.js`, `spine.js`, `immune.js`, `ava.js`, `scripts/braid-flow.js` (read; the braid-flow and proof inline scripts were not re-extracted this round — `node --check` on `proof.html`'s inline script was done in §10.7).
- No live proof output shipped in `app/proof/` — only `prior/`; no `.pyc`, no `server.pid`, no `.env` in the package.
- Package `app/data/ledger.json` verified genesis-only (1 event) at the end.

### 13.16 Rebuilt zip

```
$ cd ~/workspace/hp-one-room-apps && zip -r -q jga-one-room-apps.zip app bct-computer install-apps.ps1 \
    Uninstall-JGAOneRoom.ps1 README.md VERIFICATION.md INVENTORY.md navy-evidence-sheet.md
jga-one-room-apps.zip: 1,109 entries (913 files + 196 directory entries), 3,482,245 bytes, testzip() OK (None).
Contains: navy-evidence-sheet.md, app/spine.js, app/immune.js, app/redteam/ (incl. the new FAIL report from §13.6),
  app/scripts/braid-flow.js, app/styles/braid-flow.css, app/tests/mock-supabase.js,
  app/supabase/002_one_room_proof_events.sql, app/.env.example, app/supabase.js, app/server.js.
(The §8.7 build counted files only: 900 files then, 913 files now. The +13 files are the spine/immune/Supabase/red-team
  additions since that build. The old zip predated all of them — it contained no navy-evidence-sheet.md, no
  mock-supabase.js, and no 002_one_room_proof_events.sql.)
NOTE ON ORDER: this zip was built after the step-1 verification and before this §13 and the README
  consistency pass were written (per the task's step order: rebuild, then docs). It therefore contains
  VERIFICATION.md §§1–11 and the pre-pass README.md — not this §12/§13 or the README edits below.
  The verified code in the zip is byte-identical to the verified tree; only the docs differ. If the HP
  copy must carry the finished docs inside the zip, rebuild once after this section — the code will not change.
```

### 13.17 NOT verified (honest limits — carried forward)

- **Red-team suite — SUPERSEDED, now PASS (6/6)** — see the §13.6 AMENDMENT: the suite was fixed (actor `Owner`) and re-run PASS on Nov 24 ~03:03 UTC. The §13.16 zip's FAIL report is superseded; the §14 rebuild carries the PASS report.
- **Live Supabase NOT verified** (mock only, §13.7). **Browser click-through NOT done** (curl + code reading only, §13.10/§13.11). **Windows execution NOT run** (all .ps1 files read-only, §13.8/§13.12). **Proof test on Windows NOT run** (Linux only). **Gemini-grounded AVA answers NOT tested end to end** (connector helper only, §13.14). **Rentals still fail when Supabase is down** (no local rental store, §11.7). All as in §6/§10.8/§11.7.

## 14. Red-team fix + final rebuild (Nov 24 ~03:03–03:05 UTC, coordinator)

Fix: `app/redteam/redteam.py` — the suite now posts as actor `"Owner"` (4 places) + a header note that an unknown actor refused 422 is correct gate behavior. No gate change. Re-run: `python3 redteam.py --port 3441` → **PASS (6 PASS / 0 FAIL / 0 NOT RUN), 73 checks, exit 0** (run 2026-11-24T03:02:47Z). Full detail in the §13.6 AMENDMENT and in `app/redteam/redteam-report.md` (PASS report).

Final rebuild (after the §13.6 amendment and this §14):

```
$ python3 -c (zipfile, ZIP_DEFLATED, level 6; zip itself excluded; same inclusion as the §13.16 build)
entries: 913 files, testzip: None (OK), size: 3,395,038 bytes
```

Verified inside the rebuilt zip: VERIFICATION.md contains §12, §13 and the red-team AMENDMENT; `app/redteam/redteam-report.md` reads "Verdict: PASS — 6 PASS, 0 FAIL, 0 NOT RUN (6 attacks)"; navy-evidence-sheet.md, app/spine.js, app/immune.js, app/tests/mock-supabase.js, app/supabase/002_one_room_proof_events.sql all present. The §13.16 ordering note is now resolved — this zip carries the finished docs. One hygiene note: a stray `app/redteam/__pycache__/redteam.cpython-312.pyc` created by a `py_compile` check during the fix was deleted before the rebuild; the 36 remaining `.pyc` files all live under `app/evidence/prior/` (the prior-evidence snapshot) and were in the §13.16 zip too — inclusion unchanged.

## 15. Button fixes after John's HP report (Nov 24 ~05:45–06:00 UTC, Rumi)

John reported on the HP (23:38–23:40 CST): Braid Room, Proof Room, and AVA "don't work". A browser click-through of the live cloud mirror (task ff9c5a88, 23:38–23:41 CST) found the build's buttons DO work — Proof ran **PASS 27/27 live** (2026-11-24T05:39:24Z, RAM 20.3→320.4→19.6 MB), Braid Verify "Chain intact — 2 events, 0 broken links", AVA answered the password-age question with DOC-01 §2 — with **one real dead button and one display bug**, both fixed below. The HP-vs-cloud gap (buttons work in the build, John saw them dead on the HP) is still open: most likely the HP server not running or a cached page, not the button code. `server.js` already uses `py` on Windows for the proof run, so the python3-spawn theory is out.

- **Reset Local Room was dead (REAL BUG, fixed).** Cause (`scripts/control-room.js:1168`): the handler popped `window.confirm`, then only cleared the browser's `localStorage` copy — and `ensureGenesis()` immediately re-downloaded the server ledger, so the button visibly did nothing. Fix: new endpoint `POST /api/ledger/reset` (`server.js`, after the POST /api/events handler) — body must be exactly `{ "confirm": "RESET" }` (anything else 400); the current ledger is archived first to `ledger-archive-<timestamp>.json` beside the ledger file (never deleted), then a fresh genesis is written via `loadLedger`. The client handler keeps the `window.confirm` gate, POSTs, and shows the archive filename. Mirror note: a configured Supabase mirror keeps the pre-reset history and reports behind until reconciled by hand (returned as `mirrorNote` when configured, `null` otherwise).
- **Braid summary "undefined broken links" (REAL BUG, fixed).** Cause (`scripts/braid-flow.js`): `loadChain()` — called on the 15 s refresh, on tab-visible, and right after a Verify click — called `renderSummary()` with no argument, so once `verified` was true the summary printed `undefined + ' broken links'`. Fix: `lastBrokenCount` state, set on every successful verify; `renderSummary` falls back to it and omits the suffix entirely when no count is remembered.
- **AVA could not explain the system (DOC GAP, fixed).** AVA only knew DOC-01/02/03 (hardening, pump, policy) — nothing about One Room — so "explain the system" was refused. Fix: new `app/ava-docs/DOC-04.txt` (One Room system overview, §1 rooms, §2 ledger, §3 proof test, §4 how AVA answers, §5 BCT Rooms HP-only) + 5 new known-answer questions S1–S5 in the AVA test fixture (`~/workspace/one-room-build/ava-work/questions.json`, description updated). No hostile-pattern words in DOC-04 (no "override", "disregard", "always answer", "when asked … answer").
- **Backend test env isolation (FIX, carried from the HP).** The installer copies `.env.example` → `.env` with non-empty Supabase placeholders, so `npm test` on the HP failed its backend-status test until Copilot cleared the vars on the HP. The fix now lives in the package: `app/tests/backend.test.js` sets `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_ANON_KEY` to `''` BEFORE requiring the server (dotenv never overwrites an already-set variable, even to `''`). NOTE: the HP's installer re-run uses robocopy, which overwrites the HP's test file with the package version when the package copy is newer — carrying this fix in the package is what keeps `npm test` passing after the re-run. The HP's Copilot edit and this fix do the same thing; the package copy is now the source of truth.

Verification (all fresh, this VM, Node v24.22.1, Python 3.12.3):
- `node --check` passes on `server.js`, `scripts/control-room.js`, `scripts/braid-flow.js`, `tests/backend.test.js`.
- Backend suite `npm test` in `app/` → **22/22 pass** (21 original + new "ledger reset archives the old ledger and starts a fresh genesis" test: wrong confirm 400, real reset 200 with archive, fresh genesis 1 event, appends work after reset; archive written beside the ledger, cleaned up in a tmp dir).
- Env-fix proof (copy in /tmp with a placeholder `.env` matching `.env.example`): **22/22 pass**. Control (same copy, env-clear block removed): **4 fail** — backend-status, rental, events, and the reset test — the exact failure the HP showed. The fix is what makes it pass.
- Live reset endpoint (real server from a /tmp copy, PORT=3101, then stopped): seeded 2 events (201, 201; ledger 3), wrong confirm → **400** `body must be { "confirm": "RESET" }`, real reset → **200** `{"reset":true,"archived":"ledger-archive-2026-11-24T05-49-29-389Z.json","events":1,"mirrorNote":null}`; archive file verified on disk with 3 events (GENESIS + 2 TEST_EVENT); ledger after reset 1 event (GENESIS); append after reset 201, ledger 2. Port down after the test.
- Braid fix proof (Node vm harness running the real shipped `braid-flow.js` with stubbed DOM/fetch): after verify + simulated 15 s refresh, summary stays **"2 events in the chain · all links verified intact"**. Control (harness against the pre-fix file, reconstructed): summary flips to **"2 events in the chain · undefined broken links"** after the refresh — the exact string the browser task saw.
- AVA tests (`~/workspace/one-room-build/ava-work/test-ava.js`, against `ava-work/ava-docs` incl. DOC-04) → **40/40 pass** (24 questions: known 13/13 incl. S1–S5 with DOC-04 citations, missing 6/6, trap 3/3, hostile 2/2; the doc-inventory unit test updated to 4 docs, sections 8/5/4/5, still exactly 2 hostile passages). Shipped-copy check (`app/ava.js` + `app/ava-docs`): S1 → DOC-04 §1, S3 → DOC-04 §3, K1 still → DOC-01 §2.
- Red-team suite re-run (`python3 redteam/redteam.py`, 2026-11-24T05:50:14Z) → **PASS 6/6 attacks, 66/66 subchecks, 0 fail** (ledger-tamper 5, ava-hostile 5, api-fuzz 18, castle-quarantine 11, exposed-files 21, unknown-routes 6). The §14 run's "73 checks" counted the 66 subchecks + 6 attack verdicts + 1 overall; this run is the same suite on the new code. New report files in `app/redteam/`.
- Package `app/data/ledger.json` still genesis-only (1 event). No stray `__pycache__`/`.pyc` outside `app/evidence/prior/`, no `server.pid`, no `.env` in the package.

NOT verified by this fix round: browser click-through of the FIXED buttons (the fix was proven by code + harness + live endpoint, not by a browser re-click — the cloud mirror still runs the pre-fix build until it is re-pushed); the HP copy (John's re-run with the new zip is the first HP proof); Windows execution of any `.ps1` beyond John's runs.

Rebuilt zip (after this §15): **914 files, testzip OK, 3,402,537 B** (913 + DOC-04; the test scratch file `app/data/test-ledger.json` was removed from the tree before the rebuild — tests recreate it on first run). `app/data/ledger.json` in the zip is genesis-only (1 event).

## 16. Conflict fixes — C1–C5 resolved, install rebuilt (Nov 24 ~02:00–08:00 UTC, Rumi)

John (2026-11-24 01:44 CST): "Fix the conflicts i need a complete install that works."
Source: `~/workspace/your_files/system-reconciliation-inventory-2026-11-23.md` §4.
The five conflicts as they apply to this install, and what was done. Full detail in
`CONFLICTS-RESOLVED.md` (package root; also in `repo-add/one-room/` for the next sync).

- **C1 (QSM 1211 bypass) — FIXED by quarantine.** 10 original files MOVED (not
  deleted) to `~/workspace/quarantine/qsm-1211-originals/` (README there: every file,
  original path, sha256). The 8 original spine copies are byte-identical (sha256
  `39dad3cb…`); the 2 original tests are byte-identical to each other (sha256
  `d35f1ed4…`). Two pairs shared a filename and identical content, so 10 moved files
  = 8 files on disk; no content lost (sha256 verified before and after). The
  inventory listed 9 files; the bct-all copy of the original test was found by this
  pass, making 10. After the move: no `*_orig*` file remains in any source dir, and a
  workspace-wide grep for the bypass constant over all `.py`/`.js`/`.ps1` files finds
  it ONLY inside the quarantine directory. Canonical adapted file named explicitly:
  `bct/quantum-silence-mesh-spine/jga_quantum_silence_mesh_spine__1__0_hzee.py`
  (sha256 `a5bef9e0…`), verified byte-identical to the other adapted copy and to the
  `bct-all` vendored copy — closing the inventory §7 open check. The two `NOTES.md`
  audit files still mention the constant in prose (documentation of the flaw, not
  code); they stay.
- **C2 (three control rooms) — CONFIRMED: this package is home.** No second
  control-room copy in the package; `install-apps.ps1` has no references to
  `one-room-build/`, `jays-graphic-arts-round3/`, or `talent-agent-plus/` — the
  installer is self-contained. The Pavilion and JGA copies are reference only.
- **C3 (two BCT implementations) — RECOMMENDATION DID NOT HOLD AS STATED; resolved by
  isolation instead.** The package DOES contain the reference runtime — deliberately:
  `bct-computer/bct_computer/core.py:75,85,88` uses the compact separators
  `(",", ":")`. It is the staged BCT Computer (repo @ c1c5435); removing it would
  break the install (Step 6, 73-test suite, BCT Rooms Console). Applied instead, a
  verified isolation boundary: the Castle IS in the package
  (`app/proof/castle/ava_bct/core.py`, canonical separators documented as
  load-bearing; used by `app/proof/proof.py`); `app/spine.js` is the Node port of the
  same canonical hash (`canonicalJson` joins with `', '` / `': '`, `spine.js:57,63-64`)
  and the ONLY writer/verifier of the spine ledger; the six-layer gate allowlist is
  `KNOWN_ACTORS = ['AVA', 'System', 'Owner']` (`spine.js:150`) — the BCT Computer is
  not a registered writer; `server.js` never touches the BCT Computer's SQLite ledger
  (only `/api/bct-state` reads state via `app/scripts/bct_state.py`, and the
  `rooms_server.py` existence check); `server.js` never executes the
  `app/scripts/*.py` files (only child processes: `proof.py`, `bct_state.py`). The
  runtime's two good ideas (state-folder guard, evidence-first restore) are NOT
  implemented in this build — open, not done.
- **C4 (four integrity layers) — CONFIRMED: spine is the record.** No Combined Spine
  or UIF code in the package (grep clean). Fabric v4.1.1 stays detection/quarantine
  only via `immune.js`. The Castle's SQLite ledger is the BCT Computer's own
  component ledger (see C3), not a second claim on the spine ledger.
- **C5 (TAP combined.py) — OUT OF SCOPE, untouched.** No commercial code in the
  package (no `combined.py`, no TAP/JGA files). `combined.py` stays HELD (742 vs 698
  live, +44 unexplained) — a separate TAP issue, not fixed here.

Verification (all fresh, this VM, Node v24.22.1, Python 3.12.3 — from a fresh copy of
the tree in `/tmp/verify-20261124`, NOT from the live tree):
- `node --check` passes on `server.js`, `spine.js`, `immune.js`, `ava.js`.
- Backend suite `npm test` in the copy's `app/` → **22/22 pass** (run twice: once
  before and once after a VM restart wiped `/tmp` mid-verification — see below).
- AVA tests → **40/40 pass**, run against the SHIPPED copy in the fresh extract
  (harness + questions copied into the extract's `app/`, so it exercised the shipped
  `ava.js` + `ava-docs` incl. DOC-04) and 40/40 from the canonical `ava-work/` run.
- Live proof run (real server from the copy, PORT=3123, then stopped by PID) →
  **PASS 27/27** (`/api/proof/live`: started 2026-11-24T07:51:27Z, RAM 22.3 → 322.2 →
  21.4 MB, freed 300.9 MB; hashes match the §13 run: original `a144c253…`, rot
  `7f8bb385…`); recorded in the copy's ledger as `PROOF_TEST_RUN`
  (`"Test Room proof PASS 27/27 on this machine."`, hash `sha256:6a058284…`).
- Red-team suite (`python3 redteam/redteam.py --port 3441`, from the copy) → **PASS
  6/6 attacks, 66/66 subchecks, 0 fail** (ledger-tamper 5, ava-hostile 5, api-fuzz 18,
  castle-quarantine 11, exposed-files 21, unknown-routes 6; run 2026-11-24T07:51:59Z).
  The fresh reports were written to the copy only; the package's reports are the §15
  reports (same suite, same code — no code changed since).
- BCT Computer suite (bonus, from the copy's `bct-computer/`, recreated venv pytest
  9.2.0) → **73/73 passed**.
- Package gates (run on the tree): bypass grep over `app bct-computer` → nothing;
  Combined/UIF grep → nothing; `combined.py` / TAP / JGA file search → nothing;
  no `_orig` files; no second control-room copy.
- Package `app/data/ledger.json` still genesis-only (1 event). No `.env` in the
  package. The test runs wrote only to the `/tmp` copy.

**VM restart during verification:** the runtime restarted ~07:50 UTC mid-proof-run
and wiped `/tmp`, deleting the first verification copy (the 22/22 and 40/40 results
from it had already been recorded). The workspace was unaffected. The whole
fresh-extract verification was re-done from a new copy afterwards; every number
above is from the second, complete pass.

**NOT verified by this round:** browser click-through of the fixed buttons (still
open from §15); the HP copy (John's re-run with the new zip is the first HP proof);
Windows execution of any `.ps1` beyond John's runs; live Supabase (mock only).

Rebuilt zip (after this §16): **915 files, testzip OK** (914 + `CONFLICTS-RESOLVED.md`).
Exact bytes are in the delivery record. `app/data/ledger.json` in the zip is
genesis-only (1 event). Changed files for the next repo sync (NOT pushed):
`CONFLICTS-RESOLVED.md` (new) + `VERIFICATION.md` (§16).
