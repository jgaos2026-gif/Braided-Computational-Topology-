# PowerShell Rebuild and Defect Register

**Status:** Consolidated handoff from the replacement-computer PowerShell work; verify live state before execution  
**Date:** 2026-11-23  
**Known OASIS workspace:** `C:\Users\JaysG\JGA\oasis`  
**Known OASIS repository:** `jgaos2026-gif/oasis`

## 1. Work already performed

The following results are carried forward from the recent PowerShell sessions and must not be mistaken for a fresh execution in this commit:

- OASIS repository recovered at `C:\Users\JaysG\JGA\oasis`.
- GitHub repository: `jgaos2026-gif/oasis`, branch `main`.
- PowerShell version reported: 7.6.6.
- The checkout was reported 15 commits behind and fast-forwarded to commit `cba83d3`.
- Repository areas observed included `apps`, `contracts`, `control-room`, `desktop-app`, `packages`, `runtime`, `tests`, and `installers`.
- The expected `Install-JGA-OneSystem.ps1` was not initially present; existing `Install-OASIS-Pavilion.ps1` and `Install-OASIS-User.ps1` were found.
- The installer destination was changed during the repair work from `OASIS` to `OASIS-Runtime`; this must be reconciled with the current GitHub installer before another run.
- A source/destination identity guard was added or reviewed; the earlier installer was preserved as `Install-JGA-OneSystem.ps1.before-path-fix`.
- The installer emitted a warning that the installed foundation is not a production-readiness or security-certification claim.
- The Control Room routes inspected included `/api/status`, `/api/supabase/status`, `/api/supabase/push`, `/api/patrol`, `/api/quickscan`, and `/api/checkpoint`.
- Phoenix returned HTTP 403 during the inspected session.
- Four source/runtime file comparisons matched by SHA-256: `Start-OASISDesktopApp.ps1`, `Start-OASISControlRoom.ps1`, `OASIS.Core.psm1`, and `index.html`. This proves only those four copies matched at that time.
- A six-file backup was created before the inspection/fix work.
- Historical screenshots from the lost computer remain historical evidence only. They do not prove the current replacement computer is running the old runtime.

## 2. Defect register

| ID | Finding | Risk | Required correction / acceptance evidence |
|---|---|---|---|
| PS-001 | OASIS install-root discrepancy: replacement-computer work selected `OASIS-Runtime`, while the current OASIS installer source uses `OASIS` | Wrong target, duplicate runtimes, or accidental overwrite | Choose one canonical path; add source/destination identity guard; inspect existing target; backup before migration; test rerun and refusal behavior |
| PS-002 | POST token exposed through status response in inspected Control Room code | Credential disclosure | Remove secrets from status payload; test that status contains no token or secret-shaped values |
| PS-003 | No Origin validation in inspected browser-facing route | Cross-origin request risk | Add explicit Origin/host policy and CSRF protections appropriate to local service; test allowed and rejected origins |
| PS-004 | Raw HTTP 500 errors | Internal information disclosure | Return stable error IDs and safe messages; retain detailed diagnostics only in protected local logs |
| PS-005 | `innerHTML` injection risk | Script/markup injection | Use safe text rendering or strict sanitization; add adversarial rendering tests |
| PS-006 | Readiness claims exceeded available proof | False operational confidence | Use explicit states such as NOT_IMPLEMENTED, NOT_RUN, DEGRADED, READY_LOCAL_ONLY; require evidence references for CERTIFIED |
| PS-007 | Weak port 7888 detection | Incorrect service/port status | Verify listener ownership, process identity, and expected protocol response; test false-positive listener |
| PS-008 | Phoenix route returned HTTP 403 | Recovery action unavailable or authorization/configuration mismatch | Identify exact authorization failure; preserve fail-closed behavior; add positive authorized and negative unauthorized tests |
| PS-009 | Storage roots may be created automatically | Unauthorized or unintended data location | Require explicit owner-approved configuration and path validation; reject reparse points/symlinks and unexpected roots |
| PS-010 | Node state may be reported connected before required authentication | False trust state | Separate discovered, authenticated, validated, certified, and connected states; require fresh signed handshake and heartbeat evidence |
| PS-011 | Missing contracts may be tolerated | Unverified component admission | Fail closed when mandatory contract or manifest is absent, malformed, stale, or mismatched |
| PS-012 | Combined installer and BCT installer target paths are not yet reconciled | Duplicate or inconsistent installs | One documented root policy, one backup/restore plan, and end-to-end installer tests |

These are findings carried forward from prior inspection. Their current status must be rechecked against the exact replacement-computer checkout and current GitHub commit before claiming they remain present or are fixed.

## 3. BCT installer overwrite guard

The current BCT Windows bootstrap previously used `Copy-Item -Force` to stage `bct_computer` into the install root. That can overwrite files in an existing installed package directory.

The integration branch adds a preflight refusal when the target package directory already exists. The installer must stop before creating or changing the virtual environment or copying files. This is a safety guard, not an update mechanism.

A future upgrade mechanism must use a versioned staging directory, verified backup/checkpoint, atomic promotion where supported, and tested rollback. Do not turn the current installer into an implicit updater.

## 4. Required next PowerShell session

Before executing any installer:

1. Confirm the active OASIS checkout path, branch, and exact HEAD.
2. Confirm whether the checkout is clean; preserve uncommitted work.
3. Fetch remotes and compare local HEAD with the intended remote commit. Do not reset or force checkout.
4. Inspect the existing `OASIS`, `OASIS-Runtime`, and BCT install roots. Record contents and hashes.
5. Create and verify backups before any migration.
6. Resolve the canonical installation root in both OASIS and BCT installers.
7. Inspect installer safety behavior before invoking it.
8. Run component tests before staging.
9. Run installation on a clean disposable test root first.
10. Run a second invocation and verify it refuses to overwrite or reports a verified no-op.
11. Verify source/runtime digests, service ownership, local-only listeners, status truthfulness, and recovery route behavior.
12. Export the machine-readable report and preserve all failures.

The user prefers one complete PowerShell command for the approved deployment workflow. Do not replace that workflow with a sequence of unrelated manual install commands. The single command must still perform preflight, backup, tests, safe install, and post-install verification.

## 5. Evidence classification

- **Historical:** old-computer screenshots, old local telemetry, and old test runs.
- **Repository evidence:** source files and committed tests at a named commit.
- **Fresh host evidence:** commands run on the replacement computer with captured output and environment.
- **Integration evidence:** real calls across actual module boundaries.
- **Independent assurance:** verification by a separate identity/process/failure domain.

Never combine these categories into one undifferentiated test count.
