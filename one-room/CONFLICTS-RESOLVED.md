# Conflicts Resolved — One Room Install

**Date:** 2026-11-24 ~02:00 CST
**Source:** `~/workspace/your_files/system-reconciliation-inventory-2026-11-23.md` — Phase 0,
§4 (C1–C5 as they apply to this install). Each conflict below states the choice
made, why, what was left out, and how to verify it.
**Scope:** this install package only (`hp-one-room-apps/`, zip `jga-one-room-apps.zip`).
Nothing outside the package was rebuilt. No repo was pushed. The Navy demos were
not touched.

## C1. Quantum Silence Mesh original vs adapted — RESOLVED: adapted only, originals quarantined

**Choice:** only the ADAPTED QSM spine may ever be in the install. The pre-adaptation
originals were MOVED (not deleted) out of every working directory into
`~/workspace/quarantine/qsm-1211-originals/` (README there lists every file, its
original path, and its sha256).

**What was moved (10 files, 8 on disk):** the two `_orig.py` spine files
(`bct/quantum-silence-mesh-spine/`, `bct-all/spine/quantum-silence-mesh/`), the two
original test files of the same name (one in each dir), and the six file-drop copies
in `user/files/`. Two pairs shared a filename AND identical content (same sha256),
so the second move overwrote the first with a byte-identical copy — no content lost.
All eight original spine copies are byte-identical (sha256
`39dad3cba416d079b8fda466e1c54eae2475cf0120f02a1bf6110f69215857fc`); the two original
tests are byte-identical to each other (sha256
`d35f1ed4f5da4c6215b68205fe957c944f0f277aa71c12e87733f6e8eb392050`). The Phase 0
inventory listed 9 files; the bct-all copy of the original test was found by this
pass, making 10. After the move, no `*_orig*` file remains in any source dir, and a
workspace-wide grep for the bypass constant over all `.py` / `.js` / `.ps1` files
finds it ONLY inside the quarantine directory.

**Canonical adapted file (named explicitly — never glob):**
`bct/quantum-silence-mesh-spine/jga_quantum_silence_mesh_spine__1__0_hzee.py`,
sha256 `a5bef9e00b22d05011a5e1e8e68e1d561b437b6c235d386efdaabc4003817801` — verified
byte-identical to `bct/quantum-silence-mesh-spine/jga_quantum_silence_mesh_spine.py`
and to the vendored copy `bct-all/spine/jga_quantum_silence_mesh_spine.py`. This
closes the inventory §7 open check (the two adapted files are byte-identical).

**What was left out:** every original copy, everywhere. The two `NOTES.md` audit
files (`bct/quantum-silence-mesh-spine/NOTES.md`, `bct-all/spine/quantum-silence-mesh/NOTES.md`)
still mention the bypass constant in prose — they are audit notes documenting the
flaw and its removal, not code, and they stay where they are. A build gate must
scope to code, not to those notes.

**How to verify (pre-build gate — any hit fails the build):**
```
cd ~/workspace/hp-one-room-apps && grep -rn 'EMERGENCY_CUTOFF_CODE = "1211"' app bct-computer
# must print nothing
find ~/workspace/bct ~/workspace/bct-all ~/workspace/user/files -name '*_orig*' -o -name '*orig_test*'
# must print nothing
```
**Verified 2026-11-24:** both commands print nothing in the package. The only
`1211` mentions in the package are a comment in `app/spine.js` and documentation in
`README.md` / `INVENTORY.md` stating the bypass is not used. No `_orig` file is in
the package or the zip.

## C2. Three diverging One Room / IROONLINK3 control rooms — RESOLVED: this package is home

**Choice:** `hp-one-room-apps/app/` is the single control-room home. The Pavilion copy
(`one-room-build/oasis-main/apps/iroonlink3-control-room/`) and the JGA commercial
copy (`jays-graphic-arts-round3/IROONLINK3/`) are reference only — nothing was copied
from either into this package, and no system change flows into or out of them.

**How to verify:**
```
cd ~/workspace/hp-one-room-apps && find . -path ./repo-add -prune -o -type d -name '*iroonlink*' -print -o -type d -name '*control-room*' -print
# must print nothing (the room lives in app/*.html + app/scripts/control-room*.js)
grep -n "one-room-build\|jays-graphic\|talent-agent" install-apps.ps1 Uninstall-JGAOneRoom.ps1
# must print nothing — the installer is self-contained
```
**Verified 2026-11-24:** both print nothing. The package holds exactly one control
room (Control, Proof, Braid, AVA, BCT Rooms pages in `app/`).

## C3. Two BCT implementations, incompatible hash formats — DOES NOT HOLD AS STATED; resolved by isolation instead

**What the inventory recommended:** Castle is home; verify the package contains no
GitHub reference-runtime code (compact hash format, no signing, no braid bridge).

**What I found:** the package DOES contain the reference runtime — deliberately.
`bct-computer/` is the staged BCT Computer (repo @ c1c5435, `SOURCE-COMMIT.txt`,
`MANIFEST.sha256` covers its 46 files), and `bct-computer/bct_computer/core.py`
lines 75/85/88 use the compact separators `(",", ":")`. Removing it would break the
install: `install-apps.ps1` Step 6 installs it, it carries the 73-test suite, and it
is the BCT Rooms Console the desktop shortcut opens. Deleting a working component
to satisfy a literal reading would make the install LESS complete, so the
recommendation was not applied as written. **Applied instead: a verified isolation
boundary between the two chains.**

**The boundary (verified in code, 2026-11-24):**
- The Castle IS in the package as the integrity core: `app/proof/castle/ava_bct/core.py`
  (canonical separators, documented in the file as load-bearing: a different form
  would fork the chain), used by `app/proof/proof.py` (`from ava_bct.core import BCTSystem`).
  `app/spine.js` is the Node port of the same canonical hash — `canonicalJson`
  joins with `', '` and `': '` (`spine.js:57,63-64`), i.e. the Python default
  separators `(", ", ": ")`. The spine ledger is written and verified ONLY by
  `spine.js`.
- The BCT Computer's chain is its OWN SQLite ledger under the BCT install dir
  (`C:\JGA-BCTComputer` on the HP). `server.js` never touches it: the only BCT
  touchpoints are `/api/bct-state`, which runs `app/scripts/bct_state.py` (calls the
  repo's own `build_state()` and prints JSON — read-only state), and the
  `rooms_server.py` existence check. There is no sqlite access in `server.js`
  (the only `sqlite3` mention is the static-guard extension list). Nothing merges
  BCT Computer events into the spine ledger, and nothing can: the six-layer gate's
  allowlist is `KNOWN_ACTORS = ['AVA', 'System', 'Owner']` (`spine.js:150`) — the
  BCT Computer is not a registered writer.
- The Python scripts in `app/scripts/` (`braid_topology.py`, `ironlink3_*.py`,
  `jgaos_protection_node.py`, `stitchbrick_sbt800_runtime.py`) use compact separators
  for their OWN payload hashing, but they are program-registry entries only:
  `server.js` never executes them. The only child processes it spawns are `proof.py`
  (proof run) and `bct_state.py` (read-only BCT state). Their hashes never enter the
  spine ledger.

**What was left out:** the runtime's two good ideas from the inventory (refuse to run
when the state folder sits inside the watched folder; restore a single file with the
old file saved as evidence first) are NOT implemented in this build — they would mean
editing the Castle/runtime code, which is out of scope for a conflict fix. They stay
open. The runtime's compact-hash chain must never be merged into a Castle/spine
chain — the boundary above is what enforces that.

**How to verify:**
```
cd ~/workspace/hp-one-room-apps
grep -n "separators" app/proof/castle/ava_bct/core.py   # canonical, load-bearing
grep -n "join(', ')" app/spine.js                       # canonical form in the ledger writer
grep -n "KNOWN_ACTORS" app/spine.js                     # ['AVA', 'System', 'Owner']
grep -n "sqlite\|bct_computer" app/server.js             # no sqlite access; bct-state is read-only
grep -n "spawn(\|execFile(" app/server.js               # only proof.py and bct_state.py
```

## C4. Four integrity layers claiming ledger-of-record — RESOLVED: spine is the record

**Choice:** `spine.js` (Castle canonical hash + six-layer gate) is THE ledger of
record for this install. Fabric v4.1.1 stays detection/quarantine only — `immune.js`
executes it, never ports it, and the spine stays the record (already true in the
package; unchanged). Combined Integrity Spine and multi-industry UIF stay reference
only — neither is in the package.

**How to verify:**
```
cd ~/workspace/hp-one-room-apps
grep -rni "combined_integrity\|combined-spine\|universal integrity fabric\|multi-industry-uif" --include='*.js' --include='*.py' --include='*.html' app/ bct-computer/
# must print nothing
grep -n "ledger of record" app/spine.js README.md | head -5
```
**Verified 2026-11-24:** the Combined/UIF grep prints nothing. The Castle's own
SQLite ledger is the BCT Computer's ledger (see C3) — a separate component ledger,
not a second claim on the spine ledger. The Supabase mirror is best-effort only;
the local ledger stays the record.

## C5. TAP `combined.py` — OUT OF SCOPE, untouched

**Choice:** this install contains no commercial app code — no Talent Agent Plus, no
Jay's Graphic Arts storefront. `combined.py` was NOT touched: it stays HELD (742
workspace lines vs 698 live, +44 unexplained). The TAP discrepancy is a separate TAP
issue, not part of this install, and it is not fixed here.

**How to verify:**
```
cd ~/workspace/hp-one-room-apps
find . -path ./repo-add -prune -o -name 'combined.py' -print -o -name '*talent-agent*' -print -o -name '*jays-graphic*' -print
# must print nothing
```
**Verified 2026-11-24:** prints nothing.

## What this install now is

One package, one control room, one ledger of record, one canonical hash form in the
ledger, no bypass code anywhere in it, no commercial code in it. The BCT Computer
ships as an isolated component with its own ledger — it is part of the complete
install, and its chain never merges into the spine chain.

**Whole-package verification gates (run from the package root):**
```
grep -rn 'EMERGENCY_CUTOFF_CODE = "1211"' app bct-computer                       # nothing
grep -rni "combined_integrity\|universal integrity fabric" --include='*.js' --include='*.py' --include='*.html' app/ bct-computer/  # nothing
find . -path ./repo-add -prune -o -name 'combined.py' -print                     # nothing
node --check app/server.js app/spine.js app/immune.js app/ava.js
cd app && npm test                                                              # 22/22
python3 redteam/redteam.py                                                      # 6/6, 66/66 subchecks
```

## Still open (not fixed by this round)

- HP re-run with fix #3 (BCT Steps 4–8) — John's report is the first HP proof.
- Cloud mirror re-push from the repo (it still runs the pre-fix build).
- The inventory's remaining rulings for John: one bridge (StitchBridge v3 vs
  spinal-bridge vs RAM braid), SB670's status, the 66-strand draft, the witness-gap
  push, the AVA staging-vs-repo diff, the TAP `combined.py` +44 reconciliation.
- No independent pen test; no live-LLM grounding run (see `navy-proof-gaps/`).
- The two runtime hardening ideas in C3 (state-folder guard, evidence-first restore)
  are not implemented.
