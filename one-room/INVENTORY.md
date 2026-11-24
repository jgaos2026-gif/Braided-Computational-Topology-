# Workspace Inventory — One Hardened System (HP build)
**Date:** 2026-11-24 (catalogued from files as found; read-only, nothing run, copied, or modified)
**Scope:** every project-looking dir under `~/workspace/`, excluding the runtime-scratch dirs named in the task (agents, browser_downloads, .hatch-browser, venv-pytest, .pytest_cache, node_modules, __pycache__, .git internals, email, feed, space-versions, space_data, spaces, ts-spaces, system, cron.d, scheduler, voices, avatars, imagine_media, proactivity, onboarding_tour, self_improvement, objectives, goals, intake, file-versions, user/media_library).
**Status key:** VERIFIED = I read evidence/test output with numbers · PROTOTYPE = code exists, not run here · DOC-ONLY = design/paper/paste, no running code · DUPLICATE = copy of another dir/file listed.
**Fold-in destinations:** control room · proof room · braid room · AVA backend · Navy demos · installer.
**Secrets:** where a secret/key file was spotted, only its name is recorded as `[secret present — not reproduced]`. No key/token/secret value is reproduced anywhere in this file.

---

## 1. `your_files/` — main document/file store (~250 top-level entries; 4,382 files incl. subdirs)

| Item | What it is (one line) | Status | Fold-in |
|---|---|---|---|
| `whole-system-build-plan.md` | **Canon plan** for this HP build: Phase 0 inventory, Phase 1 Navy Nov 30 readiness, Phase 2 unified Linux-first platform; 15-step HP checklist, defect register D1–D10 (NOT VERIFIED) / V1–V7 (verified) | DOC-ONLY (plan) | FOLD IN — installer (governs the build) |
| `jga-navy-seed-design-2026-11-23.md` | **Canon Navy design doc** for the Nov 30 call (NV010, Koller guidance) | DOC-ONLY | FOLD IN — Navy demos |
| `navy-nov30-briefing-package.md` | Briefing package for the Nov 30 call | DOC-ONLY | FOLD IN — Navy demos |
| `navy-capability-map-paste-2026-11-23.md`, `navy-complete-brief-paste-2026-11-23.md`, `navy-prep-priorities-paste-2026-11-23.md`, `recovery-inventory-paste-2026-11-23.md` | **Filed-only pastes** (Nov 23 Navy/recovery material, incl. the NV012 correction + calendar — NOT independently verified) | DOC-ONLY (paste) | LEAVE OUT as canon; keep as filed reference only |
| `nov15-plan.md` | **Canon** Nov 15 housing plan (Peoria move, eviction in Melody's name) | DOC-ONLY | LEAVE OUT (personal/housing, not the system) |
| `hilco-asset-list-and-overview.md`, `hilco-intake-draft-reply.md` | Sale/buyer package — **moot** (Hilco passed Nov 19, no live buyers) | DOC-ONLY | LEAVE OUT (sale track closed) |
| `bct-computer-nextgen-proposal.md` | Pasted next-gen proposal — **filed only**; only V0.2 was selected by John | DOC-ONLY (paste) | LEAVE OUT except V0.2 (done, in Castle) |
| `bct-phoenix-castle-vetting.md`, `bct-github-runtime-comparison.md` | Vetting notes: Castle vs GitHub reference runtime (16/16, compact hash, no signing/braid bridge) | DOC-ONLY | FOLD IN — proof room (decision record: Castle is home) |
| `witness-gap-fix-report.md`, `universal-braid-audit.md` | Witness-gap fix (client-side verify, TAP 257 / JGA 244 tests reported — proven vs fake in-memory chain, NOT live Supabase) + braid audit | DOC-ONLY (report of workspace-only work) | FOLD IN — braid room (fix code lives in staging, see §9) |
| `bct-braid-probe.py` + `bct-braid-probe-output.txt` / `-paste.md` | Braid probe, exit 0, output matched predictions (counter/idempotent_set hold; claim fails on holder/acquirers) | VERIFIED (output file read in prior work; probe itself not re-run here) | FOLD IN — braid room (evidence only) |
| `the-one-system-unified-v2.md`, `the-stitched-system-design-v1.md`, `ava-vision-complete-design-v1.md`, `ava-complete.md`, `bct-hive-mind-complete.md`, `self-model-spec-v1.md`, `pulse-spec-v1.md` | Design docs / visions (One System, Stitch, AVA) | DOC-ONLY | FOLD IN — braid room / AVA backend as design reference only |
| `clip-brick-oasis-design.md` | Design for the OASIS clip-brick hub (source of `~/workspace/oasis/`) | DOC-ONLY | FOLD IN — control room (design ref) |
| `webhook-setup-steps.md` | TAP webhook secret + 12 JGA live Stripe links — **John's steps, contains live secrets** | DOC-ONLY | LEAVE OUT of the system build (owner steps; [secret present — not reproduced]) |
| `peoria-job-leads.md`, `landlord-letter.md`, `tomorrow-call-list.md`, `jga-services-onepager.md` | Personal/job/housing docs | DOC-ONLY | LEAVE OUT |
| Voice notes (~92 `.mp3`) | Rumi voice notes incl. `voice-note-navy-pitch-2026-11-23.mp3`, `voice-note-name-everything-2026-11-23.mp3`, `voice-note-military-wide-2026-11-23.mp3` (Nov 30 pitch, delivered) — listed, not transcribed | PROTOTYPE (audio deliverables) | FOLD IN — Navy demos (pitch notes are the Nov 30 briefing audio) |
| App zips/copies (`ava-merged.zip`, `talent-agent-plus*.zip`, `combined-integrity-spine.zip`, `field-engine-v5-complete.zip`, `phoenix-triad-integrity-spine.zip`, `bct-phoenix-kernel-hardened.zip`, etc.) | Uploaded copies of app/spine code — duplicates of dirs catalogued below | DUPLICATE | LEAVE OUT (use the dirs, not the zips) |
| `bct-phoenix-castle-starter/` | Original Phoenix Castle starter — **pre-fix, superseded by hardened Castle** | DUPLICATE / superseded | LEAVE OUT |
| `ava-*` subdirs (`ava-merged/`, `ava-hybrid/`, `ava-sovereign/`, `ava-advanced/`, `ava-reflex-sim/`, `ava-sector-brain/`) | Staging copies of AVA variants | DUPLICATE of `ava-unified-staging/` | LEAVE OUT (use staging dir) |
| `talent-agent-plus/`, `talent-agent-plus-app/`, `talent-agent-plus-complete/` | Commercial app copies | DUPLICATE (commercial) | LEAVE OUT (hard rule: no commercial apps) |
| `jga-full-auto/`, `overnight-sell/`, `jga-autopilot.ps1`, `jga-hybrid-system/` | Automation/sales scripts | PROTOTYPE | LEAVE OUT (sales automation, out of scope) |
| `field-engine-v5-complete/` | Field Engine batch campaign runner (6,042-case script by case math; hardcoded `/mnt/data` paths; simulation consistency, not physical proof) | PROTOTYPE | LEAVE OUT (out of Navy scope) |
| `brick2-music-studio/`, `entertainment-brick/`, `music-brick-full/` | Commercial/entertainment bricks | PROTOTYPE | LEAVE OUT (commercial) |

## 2. `navy-linux-hardening-demo/` — NV010 Linux hardening demo (42 files)

| Item | What it is | Status | Fold-in |
|---|---|---|---|
| `jga_harden.py` (stdlib only) + `mission_profile.json` + `run_demo.sh` | Baseline → analyze → plan → approve → apply → verify → rollback → report; explainable 0–100 score, CIS/STIG mapping (explicitly not certification) | VERIFIED — latest evidence `run-20261123-233533/evidence.json` read: **score 76 → 88, rollback back to 76, regression passed (7/7 per manifest)**; unit-test file has 49 `def test` (count read, not re-run here) | FOLD IN — Navy demos (the Nov 30 lead demo) |
| `evidence/` (3 runs: 231550, 233430, 233533) | Full EVIDENCE.md + JSON per run | VERIFIED (as above) | FOLD IN — Navy demos (evidence pack) |
| Honest limits (README) | Not a pen test; no STIG/CIS certification; sysctl writes blocked in container (config written instead, score uses runtime values); no SSH server on demo host (N/A, not pass) | DOC-ONLY (stated limits) | Keep limits in the briefing |

## 3. `navy-ava-grounding-test/` — grounding harness (21 files)

| Item | What it is | Status | Fold-in |
|---|---|---|---|
| `grounding_harness.py` + `questions.json` (19 Qs: 8 known / 6 missing / 3 trap / 2 hostile) + `docs/DOC-01..03.txt` (synthetic, fictional) | Deterministic keyword retrieval, citation, refusal; hostile embedded-instruction passages flagged + excluded | VERIFIED — latest evidence `run-20261124-014822/evidence.json` read: **19/19 PASS (8/8 known, 6/6 missing, 3/3 trap, 2/2 hostile)**; harness unit-test file has 25 `def test` (count read, not re-run) | FOLD IN — Navy demos + AVA backend (grounding gate pattern) |
| `evidence/` (5 runs, latest 20261124-014822) | EVIDENCE.md + evidence.json per run | VERIFIED (as above) | FOLD IN — Navy demos |
| Boundary (README) | Tests grounding/refusal **logic only**, not a live LLM; docs are synthetic | DOC-ONLY | Keep boundary in the briefing |

## 4. `navy-offline-test/` — offline runner + sync + Castle scenario (152 files incl. run snapshots)

| Item | What it is | Status | Fold-in |
|---|---|---|---|
| `offline_runner.py`, `sync.py`, `castle_scenario.py` | Runs 3 demos in a fresh network namespace (`unshare -n`, pre-flight connect must fail); audit-integrity re-hash; ship/shore sync simulation (clean / divergent / tampered) | VERIFIED — latest run `run-20261123-234039/evidence.json` read: **overall PASS**; audit 11/11 checks ok incl. Castle ledger 15 events verified, hardening 76→88, regression passed, grounding 19/19, Castle scenario all steps passed | FOLD IN — Navy demos (offline proof) |
| `runs/` (3 runs: 233933, 234008, 234039) | EVIDENCE.md + evidence.json + snapshots per run | VERIFIED (latest as above) | FOLD IN — Navy demos |
| Limits (README) | Namespace isolation, not a pulled cable; sync is a local simulation, not real two-machine sync; no pen test | DOC-ONLY | Keep limits in the briefing |

## 5. `navy-combined-runner/` — combined runner + runs/ (786 files incl. snapshots)

| Run ID | Overall verdict (from `evidence.json` read) | Per-demo |
|---|---|---|
| `run-20261123-234302` | **PASS** | hardening PASS, grounding PASS, castle PASS, offline PASS |
| `run-20261123-234353` | **PASS** | all 4 PASS |
| `run-20261123-234416` | **PASS** | all 4 PASS |
| `run-20261123-234440` | **PASS** | all 4 PASS |
| `run-20261123-234506` | **PASS** | all 4 PASS |
| Unfinished in every run (stated in evidence) | Pen test NOT IMPLEMENTED; Windows installer / clean-machine test NOT BUILT, NOT TESTED; real two-machine sync SIMULATED LOCALLY ONLY; physical disconnection = namespace isolation; live LLM = LOGIC ONLY | — |

| Item | What it is | Status | Fold-in |
|---|---|---|---|
| `combined_runner.py` + `run_all.sh` + `tests/test_runner.py` (30 `def test`, count read) | One command, 4 demos fresh from sha256 snapshots, single evidence package, fail-closed overall verdict | VERIFIED (5/5 runs PASS as above) | FOLD IN — Navy demos + installer (the one-button evidence run) |

## 6. `bct-phoenix-castle/` — Castle core + tests (15 files)

| Item | What it is | Status | Fold-in |
|---|---|---|---|
| `ava_bct/core.py`, `desktop.py` (Control/Proof/Braid rooms), `supabase/schema.sql` (mirror schema only) | Windows-resident integrity layer: SHA-256 checks, SQLite hash-chain ledger, checkpoints, Phoenix sectional scans, SB688 quarantine, SB712 two-voter quorum, braid bridge (`to_braid_entry` / `verify_braid_entry`, same canonical hash as `ava_braid.py`) | VERIFIED (via combined-runner evidence: castle_integrity PASS in all 5 runs; manifest claims unit tests 24/24 — test file has 24 `def test`, count read, not re-run here) | FOLD IN — proof room (integrity core) + braid room (bridge) |
| V0.2 hardening (README/ARCHITECTURE.md) | Atomic manifests, optional HMAC signing, `BEGIN IMMEDIATE` ledger appends, symlink/reparse refusal, recovery as logged state machine, checkpoint history never deleted | PROTOTYPE (described + tested per manifest; not re-run here) | FOLD IN — proof room |
| Known limits | SB712 quorum was a rubber stamp before the fix (now asks for two voter names); Supabase mirror is schema only; standalone — no OASIS/IronLink/Watchdog/braid math in the Castle itself | DOC-ONLY | NEEDS DECISION — which implementation is home: Castle vs GitHub reference runtime (compact hash, no signing/braid bridge, concurrent appends can fork) |

## 7. `hp-all-in-one/` — all-in-one bundle (75 files)

| Item | What it is | Status | Fold-in |
|---|---|---|---|
| `README.md`, `install.ps1`, `run-all.ps1`, `manifest.json` (v1.0.0, built 2026-11-23) | Windows host + WSL2 Ubuntu 24.04 bundle; install asks per change (WSL, Python 3.12, Developer Mode, `.wslconfig` 3 GB/2 CPU); `run-all.ps1` runs Windows demos + full WSL combined pass into one evidence package | VERIFIED — `verification/REPORT-run-20261124-003218.md` read: **overall PASS, all 4 demos PASS** (hardening 2.52 s, grounding 0.14 s, castle 0.25 s, offline 3.22 s); manifest claims hardening 76→88 / regression 7/7 / unit 49/49, Castle 24/24, grounding 25/25 + 19/19, offline 16/16, combined 30/30 (counts match the `def test` counts read here except Castle/offline/combined, which I counted as 24/16/30 — consistent) | FOLD IN — installer (this IS the installer baseline) |
| `linux/` (copies of the 5 Navy dirs) + `windows/` (castle/grounding/offline) | Bundled copies of the demos | DUPLICATE of §§2–6 | FOLD IN as the bundle copies (keep single source in §§2–6) |
| `verification/` (run-20261124-003218) + `prior-evidence/` (run-20261123-234506) | Evidence packages for the bundle | VERIFIED (verification run as above) | FOLD IN — installer |
| `manifest.json` exclusions | SB689 Control Panel, OASIS rooms (:8770), SB688 Road Mesh (:8712), JGA OS/ORION, SB712 Control Room, Hunter Ops — **excluded because sources lived on the wiped HP; photos are not source code** | DOC-ONLY | LEAVE OUT (unrecoverable from photos) |
| `jga-all-in-one.zip` | Zipped bundle | DUPLICATE of the dir | LEAVE OUT (use the dir) |

## 8. `bct/` — core work area (1,884 files)

| Subdir / file | What it is | Status | Fold-in |
|---|---|---|---|
| `quantum-silence-mesh-spine/` | QSM spine — see warning box below | See below | See below |
| `integrity-fabric-v4/` — `jga_universal_integrity_fabric_v4_1_1__11_zj45.py` (+ v3.14, LAYERING/NOTES) | Universal Integrity Fabric v4.1.1 (hardened prototype: Ed25519, 64/64 self-test claimed, no hardcoded secrets), detection/quarantine only | PROTOTYPE (self-test claim in prior notes; not re-run here) | NEEDS DECISION — pick ONE integrity layer: Fabric v4.1.1 vs QSM adapted spine vs Combined Spine (see §9). Do not fold in two. |
| `sb688/` — `self_healing_engine_v2.py` | SB688 self-healing engine v2 | PROTOTYPE | FOLD IN — proof room (candidate; only if it is the chosen layer) |
| `sb688_sovereign_stitch.py`, `sb688_stitchbridge.py`, `sb688_stitchbridge_server.py`, `sb688_self_healing.py` (top level) | SB688 sovereign stitch / StitchBridge server | PROTOTYPE | FOLD IN — braid room (StitchBridge) |
| `sovereign-stitch/` (src + tests + README) | Sovereign Stitch package | PROTOTYPE | FOLD IN — braid room |
| `stitchbridge/` (+ `stitchbridge-v3/`, zips v1.1–v2.2, `stitchbridge-package.zip`) | StitchBridge bridge/client/server, multiple versions | PROTOTYPE / DUPLICATE (version sprawl) | FOLD IN — braid room (v3 only); LEAVE OUT older zips |
| `spinal-bridge/` | Spinal bridge + safety-case draft v0.1 | PROTOTYPE / DOC-ONLY | NEEDS DECISION (bridge vs StitchBridge — one crossing interface) |
| `knowledge/` (~50 md files) | Knowledge base: BCT explainer, V6 monoid fix, SB689 analysis, AVA constitution, UAP verification sim, etc. | DOC-ONLY | FOLD IN — braid room (V6 monoid fix + BCT explainer as reference); LEAVE OUT UAP/cosmic/soul-suckers docs (no UAP/alien claims) |
| `oasis/` — `braid_room_server_20260830.py`, `entrance/`, `snapshots/` | OASIS braid-room server (Aug 30) + entrance | PROTOTYPE | FOLD IN — braid room (server) |
| `ram-braid/` — `ram_mem_braid.py` (+ RUN log 2026-10-24) | RAM braid prototype | PROTOTYPE | NEEDS DECISION (RAM braid vs reference braid — one only) |
| `omni-mobius/` — `omni_mobius_all_in_one.py`, `omni_mobius_universal_master.py` | Omni-Mobius all-in-one | PROTOTYPE | LEAVE OUT (superseded lineage; no evidence read) |
| `usim/` — `jga_usim_pass_through.py`, `stitch_integrity_gate.py` | USIM pass-through + integrity gate | PROTOTYPE | NEEDS DECISION (USIM scope unclear) |
| `business-in-box/`, `pulse-prototype/`, `emotion-memory/`, `drift-hunter-sketch/`, `heartbeat-year-run-2026-10-25/` | Business-in-box, pulse, emotion memory, drift hunter, heartbeat year run | PROTOTYPE | LEAVE OUT (out of scope / sketch) |
| `stitch_data/` — `audit_ledger.jsonl`, `checkpoints/`, `signing_key.pem` | Live stitch ledger data + signing key | PROTOTYPE / **[secret present — not reproduced]** (`signing_key.pem`) | FOLD IN — proof room (ledger data only; key stays owner-held, never copied into the build) |

### ⚠️ QSM — TWO versions (verified by grep, 2026-11-24)
- **ADAPTED (usable):** `bct/quantum-silence-mesh-spine/jga_quantum_silence_mesh_spine__1__0_hzee.py` and `bct/quantum-silence-mesh-spine/jga_quantum_silence_mesh_spine.py` (+ `scratch/` copies) — the 1211 bypass is REMOVED. Only mentions of the old code are the comment at **line 716** ("replaces the old hardcoded 1211 code") and audited cutoff statuses `EMERGENCY_CUTOFF_ENGAGED` (line 793) / `EMERGENCY_CUTOFF_RELEASED` (line 816). `NOTES.md:156` confirms removal. Test file `test_jga_quantum_silence_mesh_spine_1_skns.py` (25/25 claimed in prior notes; not re-run here).
- **ORIGINAL (MUST NOT USE):** `bct/quantum-silence-mesh-spine/jga_quantum_silence_mesh_spine__1__0_hzee_orig.py` — hardcoded bypass confirmed at **lines 634, 679, 701, 714, 737, 802, 847** (constant definition, key derivation use, bypass switch, engaged status, two halt raises, status dict). Its test `jga_quantum_silence_mesh_spine_1_skns_orig_test.py` is also original/broken (lines 222, 236, 242, 244 — calls the bypass; prior notes: 6/6 errors, calls `MobiusGate` with `replay_db_path`, a parameter current mobius prod no longer accepts). **No bypass code is quoted here — filenames + line numbers only, as a warning. Do not copy this file anywhere.**
- **More original copies found (same warning applies):** `bct-all/spine/quantum-silence-mesh/jga_quantum_silence_mesh_spine__1__0_hzee_orig.py`; `user/files/jga_quantum_silence_mesh_spine__1__0_hzee.py`, `user/files/jga_quantum_silence_mesh_spine_72_1hd6.py`, `user/files/jga_quantum_silence_mesh_spine__1__70_gxac.py`, `user/files/jga_quantum_silence_mesh_spine_2_9tdo.py`, `user/files/jga_quantum_silence_mesh_spine_4_5ove.py`, `user/files/jga_quantum_silence_mesh_spine__1__2_ml0g.py` (all contain the bypass constant — found by grep for the constant name; not opened for detail). **Fold-in: ADAPTED file only, into the proof room as the local ledger of record. Leave out every `_orig` / original copy.**

## 9. Other project dirs

| Dir | What it is (one line) | Status | Fold-in |
|---|---|---|---|
| `bct-all/` (384 files) | Consolidated BCT collection: `braid/` (TriBraid, TS routers, BctVerifier), `chain/` (gatekeeper, app chains incl. TAP/JGA/AVA), `spine/` (adapted QSM vendored + adapter + MD5s, mobius prod), `fabric/`, `field-engine/`, `mind/`, `oasis/`, `pulse/`, `reference/`, `tiers/`, `stitchbridge/`, `migrations/` | PROTOTYPE (spine README documents the adapted QSM copy + MD5 `0c6d3736723a032792ccecdb0bb6e725`; mobius prod MD5 `07fd68d426cb38c6d5be1365d0406c17`) | FOLD IN — braid room (TriBraid/gatekeeper) + proof room (adapted spine vendored copy); LEAVE OUT its `quantum-silence-mesh/` `_orig` file (see §8 warning) |
| `bct-reference/` (27 files) | Clean stdlib-only BCT reference: braid/monoid (V6 fix)/hashing/gate/chain (witness verify)/spine/tiers/mind; README states plainly **BCT is NOT proven**, Formal Proof V3 rejected 5/5, open obligations OBL-001/002/018/030 | PROTOTYPE (test files total 56 `def test`, counted, not re-run) | FOLD IN — braid room (canonical hash + six-layer gate + witness chain — the reference implementation) |
| `bct-fix-work/` (1,584 files) | Fix-work area: `bct-computer/` (BCT Computer main @ bae7c10), `ava-unified-pr2/` (PR #2 branch @ 6b9108e), `three-repos/`, `FIX-LOG.md` | VERIFIED (FIX-LOG read): **BCT Computer 73/73 PASS** (1 stale test fixed, test-only, 2 lines); **ava-unified PR#2: BCT console tests 24×3 passes (2 Windows skips), workflow tests 145 passed**; Windows matrix not run | FOLD IN — proof room (BCT Computer 73/73 work) + AVA backend (PR#2 console); NEEDS DECISION — Castle vs BCT Computer repo as home (they are drifting apart) |
| `ava-unified-staging/` (299 files) | AVA staging: `ava-merged/` (live design, services, Supabase migrations 001–004), `ava-hybrid/`, `ava-advanced/`, `ava-sovereign/`, `ava-reflex-sim/`, `ava-sector-brain/`, `ava-public/` | PROTOTYPE (live Supabase migrations 002+003 applied live per prior notes; live write→recall proof still blocked on owner password) | FOLD IN — AVA backend (ava-merged + migrations 001–004 + witness-gap fix); LEAVE OUT commercial storefront wiring |
| `combined-integrity-spine/` (51 files) | Combined spine: Phoenix Triad base (3/3 cert) + Fabric + Node Brigade + 11VT payroll (gated, receipt-only, no real funds) + setback + SB688/SB689; stdlib only | PROTOTYPE (test files total 54 `def test`, counted, not re-run; `simulation_combined_report.json` read: 9,131 days modeled, ledger valid, 177 payouts attempted / 155 executed / 22 quarantined — simulation, not field proof) | NEEDS DECISION — candidate for THE one integrity layer (vs Fabric v4.1.1 vs adapted QSM); do not fold in alongside them |
| `multi-industry-uif/` (188 files) | JGA Universal Integrity Fabric (UIF): verification-first, fail-closed, multi-industry; docs for architecture/threat/trust/recovery; campaigns + tests (9 test files) | PROTOTYPE (no evidence file read showing a run) | NEEDS DECISION — UIF vs Fabric v4.1.1 (same lineage, different packaging); one only |
| `oasis/` (19 files) | Clip Brick OASIS, fresh stdlib build: `ironlink3.py` (governed link registry + bus) + `watchdog.py` (patrol, Decision Records, quarantine, never auto-fixes money/prices/releases) | PROTOTYPE (README: "PROTOTYPE (suite-green, not proven, not deployed)"; tests present, not re-run here) | FOLD IN — control room (IronLink3 + Watchdog) |
| `resilience-console-sb688/` (1,766 files incl. node_modules) | SB688 Resilience Console demo (React + Node): Operations Center, Node Mesh, System Spine, Memory Braid, Proof Vault; README honest proof levels (hash-chains PROVEN, Burau/triple-mark PROTOTYPE, braid=topology HYPOTHESIS) | PROTOTYPE (demo console; re-publish pending per prior notes) | FOLD IN — proof room (console UI only, as demo); LEAVE OUT its sales-front claims as proof |
| `sb688-public/` (145 files) | SB688 public repo copy: docs, constitution, src (TS), evidence | PROTOTYPE (evidence `TEST_RESULTS.md` read: **135/135 tests passed, Node v22.23.1, 2026-08-12**, 19 benchmark cases, 5,000+ scenarios — an Aug file claim, not re-run here) | FOLD IN — proof room (docs + evidence as reference) |
| `sb688-public-round3/` (908 files — mostly `node_modules/` 34 MB + `dist/`) | Round-3 copy of sb688-public | DUPLICATE of `sb688-public/` + build bloat | LEAVE OUT (use `sb688-public/`) |
| `jays-graphic-arts-round3/` (922 files) | Graphic Arts round-3 repo incl. `IROONLINK3/` control room (server.js, index.html, vr.html, brick2.html, scripts) | PROTOTYPE (commercial storefront + control room) | LEAVE OUT storefront (commercial); FOLD IN — control room (its `IROONLINK3/` is one of 3 diverging copies — see Conflicts) |
| `talent-agent-plus-round3/` (125 files) | Talent Agent Plus round-3 app (frontend, server, Stripe, AVA braid/chat/SMS, immune, spine) | PROTOTYPE (commercial app) | LEAVE OUT (hard rule: no commercial apps; braid/immune/spine pieces already covered by their canonical dirs) |
| `one-room-build/` (118 files) | This build's home: `oasis-main/` (OASIS Pavilion defensive foundation — IronLink3, SB688 spine, SB689 gate, SB670 ledger, Phoenix recovery prototype, One Control Room at 127.0.0.1:7888; installers `Install-JGA-OneSystem.ps1`, `Install-OASIS-Pavilion.ps1`) + `ava-work/ava-docs/` (DOC-01..03 copies for grounding) | PROTOTYPE (README states open gates: AVA↔OASIS bridge, independent SB712 quorum, full Phoenix recovery, OS resource enforcement, target-hardware perf tests) | FOLD IN — control room + installer (this is the One Room foundation; `apps/iroonlink3-control-room/` is the GitHub-tracked control-room source) |
| `hp-one-room-apps/` (807 files) | Live Nov 23 One Room build on the HP (per prior notes): `app/` = local-only browser control room (index.html, server.js, vr.html, brick2.html, Start/Verify scripts, tests incl. hardening/sovereign-pairing/watch-room/protection-node) + evidence | PROTOTYPE (file-present; scripts' actual behaviour, hash-chain correctness, and whether server.js is really serving were NOT verified from photos; ledger shows Proof 0, Live Connectors 0) | FOLD IN — control room (the live One Room system — inspect first per whole-system plan Phase 0, then decide; do not merge/replace without John's call) |
| `custom-connectors/` (19 files) | Connector docs + CLIs: openai, gemini, vapi, vapi-brick1, twilio, supabase | PROTOTYPE (infra, not product code) | FOLD IN — AVA backend (Gemini/OpenAI/Supabase connectors as configured) |
| `user/files/` (654 files; 161 images) | Upload/photo batches + the 20-file drop (see below); also `Chrome_Passwords_21_ekma.csv` and `stripe_backup_code_35_qgmi.txt` — **[secret present — not reproduced]** | Mixed: mostly DUPLICATE of workspace files (8 of 10 in batch 2 byte-identical per prior cataloguing) | LEAVE OUT as source (use canonical dirs); keep as filed archive only |

### The 20-file drop in `user/files/` (2026-11-23 18:28–18:29; filenames only, per the Nov 23 cataloguing)
Batch 1 (59–68): SB689 architecture overview docx; JGA AVA Governance System docx v1.0 (claims DEPLOYED & OPERATIONAL Mar 8 2026 — UNVERIFIED; introduces VERA, TAX AI 53 jurisdictions, Owner Pager SMS, ORION; hardcoded confirmation code 1234 — weak control); `vera_chatbot.py` (small OpenAI gpt-4.1-mini chatbot, needs API key); SB688/SB689/SD90V3 white paper May 26 2026 (SD90V3 = new name; lease/buyout prices SB688 $250k+, SB689 $500k+, SD90V3 $1M+ — aspirational, predate the $500k portfolio ask and the Hilco pass); Bluevine business checking Oct 2026 statement ×3 (account ending 2987, $0.00, no activity); BCT Computer Windows PrivateRepo Starter zip (original starter, source-identical to on-file starter — HP bundle must use the hardened Castle, not this); `bct-everything` PDFs 67 (exact duplicate of on-file 21-page PDF) and 68 (earlier 15-page render, Nov 16 18:13, superseded).
Batch 2 (69–78): Castle starter 69 (same pre-fix starter as 66); QSM files 70 + 72 — **both the old pre-adaptation original, 1211 bypass CONFIRMED present — MUST NOT USE**; QSM test file 73 — old original, BROKEN (6/6 errors); `mobius prod` 71; SB688 core 5.0.0 tarball 74; `sb688_bct_full` 75; phoenix-triad zip 77 (verified earlier prototype, different lineage from the Castle — NOT selected for HP build); Fabric v4.0 76 — SUPERSEDED by on-file v4.1.1; Field Engine batch campaign runner 78 (6,042-case script, hardcoded `/mnt/data` paths, out of Navy scope). **Nothing from batch 2 goes into the HP bundle.**
Photo batches in `user/files/`: 161 image files (jpg/png/heif/webp) — upload batches of HP/OASIS photos, not opened; photos are not source code and cannot rebuild the wiped HP sources.

## 10. Other top-level dirs spotted

| Dir | What it is | Status | Fold-in |
|---|---|---|---|
| `bct-jaw-drop-demo.py` | Single-file BCT jaw-drop demo script | PROTOTYPE | LEAVE OUT (demo script, no evidence read) |
| `arenzjohn2-mailbox-review-2026-11-10.md` | Mailbox review note (identity flag: Beagle account not his) | DOC-ONLY | LEAVE OUT (identity admin, not the system) |
| `playstore/` (README + `jga-twa/`, `tap-twa/`) | Play Store TWA listings (JGA + TAP) | PROTOTYPE | LEAVE OUT (commercial distribution) |
| `space-inspections/` (11 UUID dirs) | Space inspection records | UNKNOWN (runtime records) | LEAVE OUT |
| `triple-check-2026-11-09/` (`ava-sovereign/`, `jga/`, `render-repos/`, `tap/`) | Nov 9 triple-check work area | UNKNOWN (not read in detail) | NEEDS DECISION (verify whether anything in it is newer than the canonical dirs) |
| `tap-harden-2026-11-05/`, `tap-harden-2026-11-09/` | TAP hardening harnesses + findings (Nov 5 / Nov 9) | PROTOTYPE | LEAVE OUT (commercial app hardening) |
| `push-staging/` (12 staged repos) | Push staging copies (ava-unified, TAP, JGA store, sb688-public, resilience-console, multi-industry-uif, etc.) | DUPLICATE | LEAVE OUT (staging copies) |
| `jays-graphic-arts-redteam/`, `jays-graphic-arts-store-round3/`, `jays-graphic-arts-store-redteam/`, `talent-agent-plus-redteam/`, `sb688-public-redteam/` | Redteam / round-3 copies of the commercial apps + sb688-public | DUPLICATE (commercial / redteam variants) | LEAVE OUT (commercial; sb688 redteam variant — use `sb688-public/`) |
| `push-*.zip` files (ava-unified, TAP, JGA ×3 rounds each, sb688-public, resilience-console, multi-industry-uif) + `ava-unified-repo.zip` | Push zips | DUPLICATE | LEAVE OUT |
| `jga-store-live-diff.patch`, `tap-live-diff.patch` | Live diff patches for the stores | DUPLICATE / commercial | LEAVE OUT |
| `custom-skills/` (`app_creation_verification/`, `pasted_claim_vetting/`) | Custom skills | PROTOTYPE | FOLD IN — installer (pasted-claim vetting is the discipline for this build) |
| `memory/` (top-level workspace copy) | Workspace memory copy | DOC-ONLY | LEAVE OUT (memory lives in `~/memory/`) |
| `voice/` | Voice assets dir (not inventoried in detail) | UNKNOWN | NEEDS DECISION (check whether it holds anything beyond `your_files/` voice notes) |

---

## Fold-in list (with destination)
- **Navy demos:** `navy-linux-hardening-demo/` (76→88, rollback 76), `navy-ava-grounding-test/` (19/19), `navy-offline-test/` (PASS), `navy-combined-runner/` (5/5 runs PASS), `hp-all-in-one/` (installer baseline; verification run-20261124-003218 PASS).
- **Control room:** `oasis/` (IronLink3 + Watchdog), `hp-one-room-apps/app/` (live One Room system — inspect first), `one-room-build/oasis-main/` (Pavilion foundation + One Control Room 127.0.0.1:7888), `jays-graphic-arts-round3/IROONLINK3/` (control-room copy — reconcile with the other two first).
- **Proof room:** `bct-phoenix-castle/` (Castle V0.2, 24 tests), `bct-fix-work/bct-computer/` (BCT Computer 73/73), `resilience-console-sb688/` (console UI only), `sb688-public/` (docs + 135/135 Aug evidence), adapted QSM spine only (`bct/quantum-silence-mesh-spine/jga_quantum_silence_mesh_spine__1__0_hzee.py`), `bct/sb688/` self-healing v2 (if chosen layer).
- **Braid room:** `bct-reference/` (canonical hash, six-layer gate, witness chain, V6 monoid), `bct-all/braid/` + `chain/` (TriBraid, gatekeeper), `bct/sovereign-stitch/` + `stitchbridge/` v3, `bct/oasis/braid_room_server_20260830.py`, `ava-unified-staging/` witness-gap fix, `bct/knowledge/` V6 monoid fix + BCT explainer.
- **AVA backend:** `ava-unified-staging/ava-merged/` + Supabase migrations 001–004, `bct-fix-work/ava-unified-pr2/` (console, 24×3 + 145 passed), `custom-connectors/` (Gemini/OpenAI/Supabase), grounding harness as the AVA grounding gate.
- **Installer:** `hp-all-in-one/` (baseline), `one-room-build/` (this build's home), `whole-system-build-plan.md` + `jga-navy-seed-design-2026-11-23.md` (canon plans), `custom-skills/pasted_claim_vetting/`.

## Leave-out list (with reason)
- **Commercial apps (hard rule):** Talent Agent Plus (round3/redteam/push-staging/zips), Jay's Graphic Arts storefronts (round3/redteam/store-round3/push zips), entertainment/music bricks, Play Store TWAs, TAP/JGA hardening harnesses, store diff patches.
- **QSM original (MUST NOT USE):** `bct/quantum-silence-mesh-spine/*_orig.py` + its orig test, `bct-all/spine/quantum-silence-mesh/*_orig.py`, and the 6 original copies in `user/files/` — hardcoded 1211 bypass (lines listed in §8).
- **Superseded versions:** Fabric v4.0 (→ v4.1.1), BCT starter zips / pre-fix Castle starter, `bct-everything` 68 (earlier render), QSM test 73 (broken, 6/6 errors), `sb688-public-round3/` (node_modules/dist bloat of `sb688-public/`), Omni-Mobius, old StitchBridge zips v1.1–v2.2.
- **Out of Navy scope:** Field Engine (78), USIM (undecided), pulse/emotion-memory/drift-hunter/business-in-box, `bct-jaw-drop-demo.py`, JGA autopilot/overnight-sell sales automation.
- **Unverified claims:** Governance docx "DEPLOYED & OPERATIONAL Mar 8 2026" + VERA/TAX AI/ORION, white-paper $250k/$500k/$1M+ prices, BCT Formal Proof V3 (rejected 5/5 — honest sketch only), UAP/alien/cosmic docs, buyer-page sub-ms healing / 99.9% capsule / radiation claims, sb688-public 135/135 Aug evidence (file claim, not re-run).
- **Unrecoverable from photos:** SB689 Control Panel, OASIS rooms :8770, SB688 Road Mesh :8712, JGA OS/ORION, SB712 Control Room, Hunter Ops (sources on wiped HP; `user/files/` photos are not source).
- **Personal/admin, not the system:** Nov 15 housing plan, Hilco sale package (moot), job leads, landlord letter, mailbox review, `webhook-setup-steps.md` (owner's live-secret steps), `user/files/` archive (duplicates + photos).

## Needs decision (open)
1. **One integrity layer only:** Fabric v4.1.1 vs adapted QSM spine vs Combined Integrity Spine vs multi-industry UIF — all claim ledger-of-record; pick one, leave the rest as reference.
2. **One Castle home:** Phoenix Castle (V0.2, braid bridge, 24 tests) vs BCT Computer repo (73/73, governor) vs GitHub reference runtime (16/16, compact hash, no signing/bridge) — they are drifting apart.
3. **One control-room home:** `hp-one-room-apps/app/` (live Nov 23 build) vs `one-room-build/oasis-main/apps/iroonlink3-control-room/` (GitHub-tracked) vs `jays-graphic-arts-round3/IROONLINK3/` — scripts already differ.
4. **One braid/bridge:** StitchBridge v3 vs spinal-bridge vs RAM braid vs `bct-reference` chain — one crossing interface, one braid.
5. **Verify `triple-check-2026-11-09/` and `voice/`** for anything newer than the canonical dirs before discarding them.

## 3 most important conflicts / duplicates
1. **QSM original vs adapted — bypass copies everywhere.** The adapted spine (1211 removed) is usable, but the original with the hardcoded bypass survives in at least 9 files across `bct/`, `bct-all/spine/quantum-silence-mesh/`, and `user/files/` (incl. drop files 70 + 72), plus its broken orig test. Any build step that globs `*quantum_silence_mesh*` can silently pull the bypass back in. The adapted file must be named explicitly; the originals must never be copied.
2. **Three diverging One Room / IROONLINK3 control rooms.** `hp-one-room-apps/app/` (live Nov 23 build, incl. Brick 2 leasing + VR), `one-room-build/oasis-main/apps/iroonlink3-control-room/` (+ `control-room/`), and `jays-graphic-arts-round3/IROONLINK3/` — a direct diff shows differing Start/Verify/WATCHDOG scripts and different file sets (hp copy adds Brick 2 USB kit, hardening/sovereign-pairing installers, VR, braid/proof pages). The GitHub `oasis` copy is older still (imported Aug 25, last changed Sep 1; repo last updated Nov 21; Nov 23 build not pushed). One home must be chosen before any merge, or the build will ship a franken-copy.
3. **Integrity-layer sprawl: four ledgers of record, one system.** Fabric v4.1.1, adapted QSM spine, Combined Integrity Spine (Triad 3/3 + 11VT payroll), and multi-industry UIF each present themselves as the integrity layer, with overlapping SB688/SB689 modules, vendored copies with MD5s in `bct-all/spine/README.md`, and the Castle's own SQLite ledger on top. Memory already says "pick ONE integrity layer" — until that decision is made, folding in more than one will duplicate the ledger of record and break the witness story. (Runner-up: `sb688-public-round3/` is 908 files vs 145 in `sb688-public/` — the extra ~760 are `node_modules/` + `dist/` build bloat, not content.)
