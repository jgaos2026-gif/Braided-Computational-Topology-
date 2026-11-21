# JGA Repair Handoff — 2026-11-20/21

**Status:** Active remediation; no PR merged; no live machine or deployment changed.  
**Working branch:** repair/verified-baseline-2026-11-20  
**Rule:** Audit → repair → verify → independent review → install. Do not install OASIS or alter the Pavilion until release gates pass.

## Completed in isolated branches

### BCT Computer — PR #5
URL: https://github.com/jgaos2026-gif/Braided-Computational-Topology-/pull/5

- Snapshot generation now stages to a temporary directory, verifies copied bytes, writes completion marker, then promotes.
- Manifest authentication uses a per-generation HMAC attestation stored outside the snapshot payload directory.
- Restore fails closed for missing key/attestation, mismatched marker, tampered manifest/payload, unsafe relative paths, and symlink/reparse-point metadata.
- Re-enrollment of an existing baseline requires explicit approval and a non-empty reason; previous manifest is retained and replacement is ledgered.
- Ledger append/verify uses thread locks plus OS file locks; threaded and multi-process append tests added.
- ResourceWarning from unclosed ledger file fixed.
- Canonical SB identifier registry added; README now states BCT is research, not a formally proven theory. Formal Proof V3 was rejected at five checkpoints; V6 monoid correction remains research direction.
- **Windows CI run #34 passed: 24 tests, 0 failures** at commit `830ffafbd4c05c1ffc4a10bc211f8104cdbd9003`.
- Security limitation: HMAC key is still in the same local state directory. This protects against snapshot-folder-only tampering, not a privileged attacker who can rewrite the state/trust directory. External witness/signing, power-loss testing, and independent review remain required. PR remains draft.

### Resilience Console SB688 — PR #5
URL: https://github.com/jgaos2026-gif/resilience-console-sb688/pull/5

- Removed implicit development-mode synthetic-admin bypass.
- Backend refuses startup unless JWT_SECRET is at least 32 UTF-8 bytes; HS256-only verification; validates ID/role/JTI/expiry.
- Added append-only token revocation registry; logout now revokes the current token; frontend calls logout before clearing local session; `/api/auth/me` now requires auth.
- Disabled implicit one-hop proxy trust; TRUST_PROXY is opt-in.
- Added root/backend env templates, required Docker Compose secrets, corrected setup instructions and .gitignore exceptions.
- Recovery scan now flags malformed JSON, empty/non-array chains, and malformed block structures. Phoenix refuses these without overwriting original bytes. Candidate state + recovery event publish in one SQLite transaction. Recovery route validates node IDs and hides internal exception messages.
- Seed node labels aligned with SB registry; startup migration preserves old chains, records aliases/migrations, and retires duplicate legacy labels rather than deleting them.
- Added auth/recovery/identifier migration tests, npm test command, and CI for server tests + frontend production build.
- **GitHub Actions run #24 passed: 45 server tests, 0 failures; frontend production build passed** at commit `a2e2ae8be88252ecfba1ac69ac395b8a3af7edfa`.
- Remaining: verify actual deployment secrets and login/logout; revocation table retention policy; Phoenix still lacks independent witness certification and a full power-loss-safe restore transaction. PR remains draft.

### OASIS — PR #17
URL: https://github.com/jgaos2026-gif/oasis/pull/17

- Disabled automatic cache deletion during Danger/Critical memory states. Sentinel now reports candidate count only.
- README corrected: current memory metric is only a free-physical-memory threshold; automatic HOT/WARM/COLD migration and validated RAM governor are not implemented; checkpoint hashes are not independent certification; evidence copies do not isolate originals.
- SB688/SB689 labels aligned to canonical registry; Stitchbridge and Memory Braid are unnumbered.
- **No Windows PowerShell tests run.** PR remains draft.
- P0: Phoenix restore still trusts a certificate/manifest stored beside checkpoint; no independent signature/witness; no proven crash-safe transaction/path hardening. Do not use for recovery demo yet.
- Installer not executed. It elevates, installs packages, modifies PATH/environment, creates SYSTEM scheduled tasks, changes Defender preferences, and enables System Restore. Full line-by-line audit required before use.

### Public SB688 — PR #3
URL: https://github.com/jgaos2026-gif/sb688/pull/3

- README now assigns SB689 to Admission and Verification Gate and SB712 to Triad X3 witness quorum. Memory Braid and Hive Mind expansion remain unnumbered concepts. Historical names are acknowledged.
- Documentation-only draft.

### Historical SB689 repo — PR #5
URL: https://github.com/jgaos2026-gif/sb689/pull/5

- Added compatibility notice: repo is a historical Sovereign Stitch Core V4 project; repository name alone does not make it the canonical SB689 implementation.
- Documentation-only draft.

## Canonical component identifiers (provisional registry v1.0-draft)

- SB670: Evidence Ledger.
- SB688: Integrity and Containment Spine.
- SB689: Admission and Verification Gate.
- SB690: Transaction Broker.
- SB712: Triad X3 / Independent Witness Quorum.
- SBT800: Resource Governor; implementation remains primarily observation/classification, not validated system-wide control.
- Memory Braid is unnumbered; HOT/RAM, WARM/SSD, COLD/persistent storage is not yet proven as automatic workload migration.

## Hard remaining gates

1. Implement a genuinely independent SB712 witness quorum: separate identities, keys, storage/failure domains, freshness/rollback protection, and adversarial disagreement/unavailability tests.
2. Replace OASIS Phoenix local self-certifying checkpoint behavior with independently authenticated manifests and transactional, path-safe restore. Add Windows/Pester tests and crash/fault injection.
3. Audit OASIS installer line by line; no installation until every privileged action and Defender/SYSTEM task change is approved.
4. Implement and measure actual HOT/WARM/COLD workload staging. Benchmark physical RAM, working set, commit, page faults, paging I/O, CPU overhead, latency, recovery time, and data fidelity on isolated 2/4/8 GB profiles. Do not claim total system RAM reduction without measurements.
5. Restore Proof, Control, and Braid rooms from the user's original UI source/assets. Preserve dark/gold/cyan/violet style; do not substitute illustrative mockups for the original source.
6. Complete cross-repository identifier migration without deleting history; run contract tests across OASIS, BCT Computer, SB688, SB689, and Universal Braid.
7. Confirm SFC result on the user's Windows machine before any machine-level setup. DISM completed successfully with no component-store corruption; SFC result was not yet supplied.

## Safety boundaries

- All work above is on repair branches. No main branch merged.
- No live apps, deployments, or all-in-one computer touched.
- No OASIS installer executed.
- No military/security certification or external validation claimed.
- Do not call BCT mathematically proven; current formal proof remains research work.
