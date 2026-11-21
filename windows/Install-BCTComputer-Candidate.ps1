[CmdletBinding()]
param(
    [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'JGA\BCTComputer\Candidate')
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function Require-Command([string]$Name) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Required command missing: $Name"
    }
}
function Invoke-Checked([string]$Exe, [string[]]$Arguments, [string]$Failure) {
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw $Failure }
}

if ($env:OS -ne 'Windows_NT') { throw 'This candidate installer is for Windows 10/11.' }
Require-Command 'git'
Require-Command 'py'

$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$expectedBranch = 'feature/ava-os-workload-containment-v1'
$remote = & git -C $repo remote get-url origin
if ($LASTEXITCODE -ne 0 -or $remote -notmatch 'github\.com[:/]jgaos2026-gif/Braided-Computational-Topology-?\.git$') {
    throw "Unexpected repository origin: $remote"
}
$branch = & git -C $repo branch --show-current
if ($branch -ne $expectedBranch) { throw "Expected branch $expectedBranch; found $branch" }
$dirty = & git -C $repo status --porcelain
if ($dirty) { throw 'Working tree is not clean. Commit or safely stash changes before candidate install.' }
Invoke-Checked 'git' @('-C', $repo, 'fetch', 'origin', $expectedBranch) 'Git fetch failed.'
$localHead = (& git -C $repo rev-parse HEAD).Trim()
$remoteHead = (& git -C $repo rev-parse "origin/$expectedBranch").Trim()
if ($localHead -ne $remoteHead) { throw 'Local checkout is not identical to the remote candidate branch.' }

$pythonArgs = @('-3.12')
& py @pythonArgs -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3,12) else 1)" 2>$null
if ($LASTEXITCODE -ne 0) {
    $pythonArgs = @('-3.11')
    & py @pythonArgs -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3,11) else 1)" 2>$null
    if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.11 or 3.12. These are the candidate CI matrix versions.' }
}
$version = & py @pythonArgs --version
Write-Host "Using $version"

if (Test-Path -LiteralPath $InstallRoot) {
    throw "Install destination already exists. Nothing was overwritten: $InstallRoot"
}
$stage = "$InstallRoot.staging"
if (Test-Path -LiteralPath $stage) {
    throw "Staging directory already exists. Inspect it manually before retrying: $stage"
}
New-Item -ItemType Directory -Path $stage -Force | Out-Null
try {
    $venv = Join-Path $stage '.venv'
    Invoke-Checked 'py' ($pythonArgs + @('-m','venv',$venv)) 'Virtual environment creation failed.'
    $python = Join-Path $venv 'Scripts\python.exe'

    Push-Location $repo
    try {
        Invoke-Checked $python @('-m','compileall','-q','bct_computer','tests') 'Python compile check failed.'
        for ($pass = 1; $pass -le 3; $pass++) {
            Write-Host "=== BCT FULL TEST PASS $pass/3 ===" -ForegroundColor Cyan
            Invoke-Checked $python @('-m','unittest','discover','-s','tests','-v') "Full test suite failed on pass $pass. Installation stopped."
        }
        Invoke-Checked $python @('-m','bct_computer.cli','governor','sample') 'Governor smoke test failed.'
        Invoke-Checked $python @('-m','bct_computer.cli','governor','profile') 'Governor profile smoke test failed.'
    }
    finally { Pop-Location }

    $app = Join-Path $stage 'app'
    New-Item -ItemType Directory -Path $app | Out-Null
    Copy-Item (Join-Path $repo 'bct_computer') (Join-Path $app 'bct_computer') -Recurse
    Copy-Item (Join-Path $repo 'docs') (Join-Path $stage 'docs') -Recurse
    Set-Content -LiteralPath (Join-Path $stage 'candidate-commit.txt') -Value $localHead -Encoding ascii

    # Exercise the copied install tree, not just the source checkout.
    $env:BCT_ROOT = $stage
    $env:BCT_STATE = Join-Path $stage 'state'
    Push-Location $app
    try {
        foreach ($command in @('status', 'proof', 'braid')) {
            Write-Host "=== INSTALLED CLI SMOKE: $command ===" -ForegroundColor Cyan
            Invoke-Checked $python (@('-m','bct_computer.cli', $command)) "Installed CLI smoke test failed: $command"
        }
        Invoke-Checked $python @('-m','bct_computer.cli','governor','sample') 'Installed governor sample failed.'
        Invoke-Checked $python @('-m','bct_computer.cli','governor','profile') 'Installed governor profile failed.'
    }
    finally {
        Pop-Location
        Remove-Item Env:BCT_ROOT -ErrorAction SilentlyContinue
        Remove-Item Env:BCT_STATE -ErrorAction SilentlyContinue
    }

    $launcher = Join-Path $stage 'bct-candidate.cmd'
    $launcherText = @'
@echo off
pushd "%~dp0app"
"%~dp0.venv\Scripts\python.exe" -m bct_computer.cli %*
set RC=%ERRORLEVEL%
popd
exit /b %RC%
'@
    Set-Content -LiteralPath $launcher -Value $launcherText -Encoding ascii

    Move-Item -LiteralPath $stage -Destination $InstallRoot
}
catch {
    Write-Error $_
    throw
}

[Environment]::SetEnvironmentVariable('BCT_ROOT', $InstallRoot, 'User')
[Environment]::SetEnvironmentVariable('BCT_STATE', (Join-Path $InstallRoot 'state'), 'User')
$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
$rooms = @(
    @{ Name = 'BCT Control Room'; Command = 'status' },
    @{ Name = 'BCT Proof Room'; Command = 'proof' },
    @{ Name = 'BCT Braid Room'; Command = 'braid' }
)
foreach ($room in $rooms) {
    $shortcut = $shell.CreateShortcut((Join-Path $desktop ($room.Name + ' (Candidate).lnk')))
    $shortcut.TargetPath = (Join-Path $InstallRoot 'bct-candidate.cmd')
    $shortcut.Arguments = $room.Command
    $shortcut.WorkingDirectory = (Join-Path $InstallRoot 'app')
    $shortcut.Description = 'BCT candidate command-line view; not the final interactive AVA console'
    $shortcut.Save()
}

Write-Host ''
Write-Host 'BCT candidate reference runtime installed.' -ForegroundColor Green
Write-Host "Install: $InstallRoot"
Write-Host "Commit:  $localHead"
Write-Warning 'This is a candidate CLI install. OS process limits remain opt-in and are not activated. The three shortcuts are command-line views, not the finished interactive Control/Proof/Braid rooms. No Docker, Supabase service, driver, Windows service, Defender policy, or machine-wide setting was changed.'
