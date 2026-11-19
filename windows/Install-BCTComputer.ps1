[CmdletBinding()]
param([string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'JGA\BCTComputer'), [switch]$SkipTests)
$ErrorActionPreference='Stop'; Set-StrictMode -Version Latest
function Need([string]$Name) { if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { throw "Required command missing: $Name" } }
if ($env:OS -ne 'Windows_NT') { throw 'Windows is required.' }
Need 'git'; Need 'py'; Need 'code'
$v=& py -3 -c "import sys; print('%d.%d' % sys.version_info[:2])"; if ($LASTEXITCODE -ne 0) { throw 'Python 3 unavailable.' }
if ([version]$v -lt [version]'3.10') { throw "Python 3.10+ required; found $v" }
$repo=Split-Path -Parent $PSScriptRoot
$remote=& git -C $repo remote get-url origin; if ($LASTEXITCODE -ne 0 -or $remote -notmatch 'github\.com[:/]jgaos2026-gif/Braided-Computational-Topology-?\.git$') { throw "Unexpected repository origin: $remote" }
$branch=& git -C $repo branch --show-current; if ($branch -ne 'main') { throw "Expected main, found $branch" }
& git -C $repo fetch origin main; if ($LASTEXITCODE -ne 0) { throw 'Git fetch failed.' }
if ((& git -C $repo rev-parse HEAD) -ne (& git -C $repo rev-parse origin/main)) { throw 'Checkout differs from origin/main; refusing deployment.' }
New-Item -ItemType Directory -Path $InstallRoot -Force | Out-Null
$venv=Join-Path $InstallRoot '.venv'; if (-not (Test-Path $venv)) { & py -3 -m venv $venv; if ($LASTEXITCODE -ne 0) { throw 'venv creation failed.' } }
$python=Join-Path $venv 'Scripts\python.exe'; Copy-Item (Join-Path $repo 'bct_computer') (Join-Path $InstallRoot 'bct_computer') -Recurse -Force
if (-not $SkipTests) { & $python -m unittest discover -s (Join-Path $repo 'tests') -v; if ($LASTEXITCODE -ne 0) { throw 'Tests failed; launch setup stopped.' } }
$desktop=[Environment]::GetFolderPath('Desktop'); $shell=New-Object -ComObject WScript.Shell
foreach ($name in @('BCT Control Room','BCT Proof Room','BCT Braid Room')) { $s=$shell.CreateShortcut((Join-Path $desktop ($name+'.lnk'))); $s.TargetPath=$python; $s.Arguments='-m bct_computer.cli status'; $s.WorkingDirectory=$InstallRoot; $s.Description='BCT Computer reference runtime'; $s.Save() }
& code $repo
Write-Host "BCT Computer reference runtime staged at $InstallRoot" -ForegroundColor Green
Write-Warning 'The three shortcuts are starter entry points, not finished interactive rooms. No privileged service, kernel driver, Defender change, or system-wide protection is installed.'
