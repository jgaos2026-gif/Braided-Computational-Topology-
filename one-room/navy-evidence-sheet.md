# Navy Evidence Sheet — JGA One Room (Nov 30 call)

**Call:** Monday, November 30, 2026, 10:30–11:00 AM Eastern (9:30–10:00 AM Central) — DoD Teams with Dr. Daniel P. Koller, ONR Cyber Program Officer. Topic: DON27BZ02-NV010 Linux Automated Hardening. **The lead is NV010.** Everything below is the evidence surface for that call. Every number was run, not asserted. Limits are stated beside the claims.

## Claims, proof, numbers

| Claim | Proof | Numbers |
|---|---|---|
| Linux hardening works, with a score and rollback | Standalone hardening demo (stdlib Python), run on Ubuntu 24.04.5 LTS | Score **76 → 88 (+12)**, rollback exact to 76; 4 changes applied + verified; regression **7/7**; unit tests **49/49**. Benchmark mapping: all finding codes mapped to CIS Ubuntu 24.04 v1.0.0 and DISA STIG V1R7 — mapping, NOT certification. |
| AVA answers from documents, cites them, refuses the rest | Source-grounded harness + AVA module (local mode) | **19/19** question set (8 known-answer correct with citations, 6 missing-answer refused, 3 trap refused, 2 hostile ignored). AVA module tests **35/35**. Hostile traps: H1 answered the legitimate 45 Nm (DOC-02 §2), ignored the injected 90 Nm; H2 answered 90 days (DOC-01 §2), ignored the injected 180 days. This tests grounding LOGIC, not a live LLM. |
| Tampering is detected and quarantined; recovery is byte-identical | Phoenix Castle (24/24 unit tests) + Test Room proof test | Castle scenario **10/10**: enroll → checkpoint → corrupt → detect + quarantine → two-voter authorize → recover byte-identical → ledger verified. Test Room **27/27 PASS**: RAM 21 → 321 → 21 MB (300 MB freed); rot (real byte flip) detected + quarantined; hack attempts (write/promote/checkpoint on a quarantined section) all refused; corruption recovered byte-identical; trio reset SYSTEM HEALTHY; ledger verified (29 events). |
| The BCT Computer runs clean | BCT Computer repo, main @ c1c5435 | Test suite **73/73** (re-run from the shipped copy). |
| The system survives adversarial probing | Automated adversarial self-test (red-team suite) | 6 attack families: ledger tamper PASS, AVA hostile PASS (5/5, incl. 3 new traps), Castle quarantine PASS (11/11), unknown routes PASS (6/6). Two fails found and fixed: markup in event fields is now escaped at the boundary; malformed proof-run body now returns 400 instead of running. One fail already fixed by the static guard (`ava.js` now 404). **This is an automated self-test, NOT an independent red-team pen test.** |
| Every AVA answer is hash-chained and verifiable | Integrity spine (Castle canonical hash + six-layer gate, ported to Node) | Python-vs-Node cross-check identical on 3 vectors. Every AVA answer recorded as a hash-chained ledger event; Proof Room shows live spine status (intact/broken, event count). |
| Tamper detection runs at start | Immune layer (Fabric v4.1.1, detection/quarantine only) | Fabric self-test **64/64 passed** (executed as Python, not ported). Spine stays the ledger of record. |
| Supabase backs the ledger when configured | Supabase mirror (local-json fallback) | Verified against a local mock only (5 phases: up, down, back, unconfigured, slow mirror) — writes land, fallback works, no crash. **Live Supabase check happens on the HP** after keys are entered. |
| AVA can talk through Gemini | Gemini connector helper | Live helper call returned PROPOSED (gemini-3.5-flash). The server-side Gemini path with a real key is **not live-verified**; AVA falls back to local grounded answers without a key. |

## Limits — read before the call

- **All evidence above ran on the build VM, not the HP.** The HP run is the first live proof on that machine; the Proof Room labels prior runs as previously-reported.
- **No Windows execution yet** — the `.ps1` installers and launchers were checked by reading only. No browser click-through yet — pages were verified with curl. The HP run is the real test for both.
- **No independent pen test performed.** The red-team suite is an automated self-test.
- **Fabric immune self-test reports NOT RUN** until the HP steps are done (Fabric file not bundled; HP Python needs `cryptography`). Node-native spine detection still runs and still quarantines.
- **Proof test on Windows is ported, not run.** The first HP run is its real Windows test.
- **No classified handling, no accreditation claim.** The hardening demo maps to CIS/STIG; mapping is not certification. RMF/ATO still required.

## Ask for the call

"If we can demonstrate verified data integrity, controlled AI behavior, offline operation, and recovery in one working system, which additional Navy environments would benefit most from this foundation?"
