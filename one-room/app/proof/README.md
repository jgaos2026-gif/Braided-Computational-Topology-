# Test Room proof test

`proof.py` is the live interactive proof: RAM pressure reduction, node
quarantine + sectional setbacks (checkpoints) against rot, corruption, and
hacks, trio reset, recovery integrity, system health. Python stdlib only.
It runs the real Phoenix Castle code in `castle/ava_bct/` — it does not
simulate a result.

## Run it by hand

```
# Linux / this build VM
python3 proof.py

# HP (Windows, from PowerShell)
py -3 proof.py
```

It writes `proof.json`, `PROOF-REPORT.md`, and `test-room.html` into this
folder. Exit 0 only if every check passes.

## What is in this folder

| File | What it is |
|---|---|
| `proof.py` | The proof test (ported to run on Windows and Linux). |
| `castle/ava_bct/` | The Phoenix Castle package the proof runs against (copy of `~/workspace/bct-phoenix-castle/ava_bct/`, post-V0.2). |
| `prior/proof.json`, `prior/PROOF-REPORT.md`, `prior/test-room.html` | The shipped prior result: **27/27 PASS, Nov 23, 2026, on the build VM** — RAM 21→321→21 MB (300 MB freed); rot detected + quarantined; hack attempts refused; corruption recovered byte-identical; trio reset SYSTEM HEALTHY; ledger verified, 29 events. |
| `proof.json`, `PROOF-REPORT.md`, `test-room.html` | The most recent LIVE run on this machine (written by the run; absent until the first run). |
| `castle-home/` | The Castle home the last run used (created by the run). |

## Honest limits

- The prior run was on the build VM, not the HP. The HP run will have
  different RAM numbers and a different host — the pass rule is the
  reduction and the byte-identical recovery, not a number.
- Rot was a real byte flip on disk through the filesystem, bypassing the
  Castle API — the same way disk rot would.
- Hack attempts were real calls against the Castle's own quarantine gate,
  which refused them (write / promotion / checkpoint on a quarantined
  section).
- Restored files come back read-only (0o444) by design; the lab makes its
  own test file writable before injecting corruption.

## In the rooms

The Proof Room (`/proof.html`) shows the prior result, has a **Run live
proof test now** button (POST `/api/proof/run`), and shows the live result
when it exists. A finished run is recorded in the braid ledger as
`PROOF_TEST_RUN` (local ledger only — not when Supabase is configured).
