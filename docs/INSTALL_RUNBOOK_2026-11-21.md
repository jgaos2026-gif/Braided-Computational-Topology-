# AVA / BCT Computer Install Runbook (2026-11-21)

This installs the current user-mode prototype on Windows 10/11 or Linux. It does not install a kernel driver, system service, or OS-level memory enforcement. Do not use classified or mission-critical data.

## Windows 10/11

This path assumes Git, Python 3.14, VS Code, and Supabase have already been installed and checked. Do not reinstall them just to install BCT.

If the BCT repository is not already on the computer:

```powershell
New-Item -ItemType Directory -Force "$HOME\JGA" | Out-Null
Set-Location "$HOME\JGA"
git clone https://github.com/jgaos2026-gif/Braided-Computational-Topology-.git BCT
```

Open PowerShell in the existing BCT repository folder, then check out the reviewed stabilization branch and run the guarded installer. This branch remains separate from main until its code and CI results are reviewed:

```powershell
git fetch origin bct-install-stabilization-20261121
git switch bct-install-stabilization-20261121
git status --short
git pull --ff-only origin bct-install-stabilization-20261121
pwsh -NoProfile -ExecutionPolicy Bypass -File .\windows\Install-BCTComputer.ps1
```

The installer checks the repository origin, branch, clean working tree, Python version, and complete unit-test suite before staging the runtime. It creates a user-level virtual environment under `%LOCALAPPDATA%\JGA\BCTComputer`, copies both the Python package and the dashboard files, and creates a desktop shortcut named **BCT Three-Room Console**. It does not require administrator rights or change Defender, install a driver, or register a Windows service.

Double-click **BCT Three-Room Console**. It starts the local server on `127.0.0.1:8765` and opens the browser. Keep the server window open while using the dashboard. If port 8765 is already occupied, stop the other local process or use a different port after updating the launcher.

The three panels are a read-only live-refresh dashboard. Control shows host observations, Proof shows local ledger verification and recorded events, and Braid shows actual local tier-directory counts. The BCT-66 drawing is static, and the dashboard is not yet connected to AVA's live HOT dictionary or strand-level event flow. The Offline Trio, full Phoenix recovery, privileged controls, and Navy Linux hardening workflow are not installed capabilities.

Do not run the OASIS installer as part of this BCT installation. The AVA bridge and the OASIS runtime are not yet integrated end-to-end; that requires a separate verified integration and must not be presented as complete.

## Linux

Install Python 3.10+ and Git using the distribution's package manager, then:

```bash
mkdir -p "$HOME/JGA"
cd "$HOME/JGA"
git clone https://github.com/jgaos2026-gif/Braided-Computational-Topology-.git BCT
cd BCT
bash linux/install-ava-resource-governor.sh
```

Run the installed commands:

```bash
BCT="$HOME/.local/share/jga/bct-computer/governor/bct-governor"
"$BCT" governor sample
"$BCT" governor recommend
"$BCT" governor profile
"$BCT" watchdog --interval 5 --scans 12
```

The Linux installer uses the XDG data directory when configured, otherwise `~/.local/share`.

## 8 GB Pavilion starting profile

The current policy selects a conservative starting profile for an 8 GB host: 512 MiB AVA workload reservation budget, 2 GiB host reserve, 128 MiB general reconstructible cache budget, 32 MiB HOT Braid cache, and 256 MiB WARM cache. These are admission/cache ceilings, not measured performance results or hard OS limits. AVA must call `request_capacity` before starting managed work and `complete` when it finishes.

## Safety and performance boundaries

- Host telemetry is read-only. The governor does not trim or kill unrelated processes.
- Watchdog can defer optional AVA work and release only reconstructible caches owned by this bridge. On supported Braid integrity faults it enters safe mode and preserves COLD data for authorized recovery.
- IronLink 3 is currently an in-process authenticated API with an action allowlist and bounded replay cache. It is not authenticated IPC or a network protocol.
- BraidStore COLD objects are content-addressed and WARM data is compressed, but the current prototype does not encrypt stored values.
- Windows Job Objects and Linux cgroups v2 enforcement are not implemented.
- No measured RAM reduction, freeze reduction, Navy authorization, ATO, or independent SB712 quorum is claimed.
- Do not start local Supabase/Docker on an 8 GB machine as part of this first install. Hosted Supabase linking and secrets require a separate explicit configuration step.
- Record baseline RAM, commit, page-fault/swap, CPU, disk activity, and AVA task latency before and after controlled workloads on the actual Pavilion. GitHub-hosted CI is not a substitute for that hardware test.
