# AVA / BCT Computer Install Runbook (2026-11-21)

This installs the current user-mode prototype on Windows 10/11 or Linux. It does not install a kernel driver, system service, or OS-level memory enforcement. Do not use classified or mission-critical data.

## Windows 10/11

Open Windows PowerShell (the built-in one) and install Git, PowerShell 7, and Python if they are not already present:

```powershell
winget install --id Git.Git --exact --source winget --accept-package-agreements --accept-source-agreements
winget install --id Microsoft.PowerShell --exact --source winget --accept-package-agreements --accept-source-agreements
winget install --id Python.Python.3.14 --exact --source winget --accept-package-agreements --accept-source-agreements
```

Close that terminal. Open **PowerShell 7** (Start menu: PowerShell 7), then clone the repositories:

```powershell
New-Item -ItemType Directory -Force "$HOME\JGA" | Out-Null
Set-Location "$HOME\JGA"
git clone https://github.com/jgaos2026-gif/oasis.git
git clone https://github.com/jgaos2026-gif/Braided-Computational-Topology-.git BCT
```

Install the developer tools and project-scoped Supabase CLI:

```powershell
Set-Location "$HOME\JGA\oasis"
pwsh -NoProfile -ExecutionPolicy Bypass -File .\tools\Install-JGADevStack.ps1
```

This installs/checks PowerShell 7, VS Code, Git, Python, Node.js LTS, VS Code extensions, and a project-scoped Supabase CLI. It does not start Docker or link a hosted Supabase project.

Install the AVA / BCT Resource Governor. This creates a user-level virtual environment, runs the full test suite, and stages the launcher without administrator rights:

```powershell
Set-Location "$HOME\JGA\BCT"
pwsh -NoProfile -ExecutionPolicy Bypass -File .\windows\Install-AVA-ResourceGovernor.ps1
```

Run a sample, recommendations, and a short Watchdog session:

```powershell
$BCT = Join-Path $env:LOCALAPPDATA 'JGA\BCTComputer\Governor\bct-governor.cmd'
& $BCT governor sample
& $BCT governor recommend
& $BCT governor profile
& $BCT watchdog --interval 5 --scans 12
```

Install the OASIS user-level foundation separately:

```powershell
Set-Location "$HOME\JGA\oasis"
pwsh -NoProfile -ExecutionPolicy Bypass -File .\Install-OASIS-User.ps1
```

The BCT governor and OASIS installer are separate components. The Python AVA bridge is not yet wired into the OASIS runtime end-to-end. Do not describe the two as one integrated live runtime until that adapter, IPC, and end-to-end tests are complete.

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
