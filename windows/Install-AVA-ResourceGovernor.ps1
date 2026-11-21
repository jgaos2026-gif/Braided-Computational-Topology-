[CmdletBinding()]
param(
    [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'JGA\BCTComputer\Governor')
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

if ($env:OS -ne 'Windows_NT') { throw 'This installer is for Windows.' }
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PackageSource = Join-Path $RepoRoot 'bct_computer'
if (-not (Test-Path (Join-Path $PackageSource 'governor.py'))) { throw 'Run this script from the checked-out BCT repository.' }

$AppRoot = Join-Path $InstallRoot 'app'
if (Test-Path $AppRoot) {
    throw "Code directory already exists: $AppRoot. Nothing was overwritten. Back up and move that directory first."
}

$Py = Get-Command py -ErrorAction SilentlyContinue
if (-not $Py) { throw 'Python launcher py.exe not found. Install Python 3.10+ first.' }
& py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)"
if ($LASTEXITCODE -ne 0) { throw 'Python 3.10 or newer is required.' }

New-Item -ItemType Directory -Force -Path $InstallRoot | Out-Null
$Venv = Join-Path $InstallRoot '.venv'
$Python = Join-Path $Venv 'Scripts\python.exe'
if (-not (Test-Path $Python)) {
    & py -3 -m venv $Venv
    if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed.' }
}

Push-Location $RepoRoot
try {
    & $Python -m compileall -q bct_computer tests
    if ($LASTEXITCODE -ne 0) { throw 'Python compile check failed.' }
    for ($pass = 1; $pass -le 3; $pass++) {
        Write-Host "=== BCT FULL TEST PASS $pass/3 ===" -ForegroundColor Cyan
        & $Python -m unittest discover -s tests -v
        if ($LASTEXITCODE -ne 0) { throw "Full test suite failed on pass $pass. Installation stopped." }
    }
} finally {
    Pop-Location
}

$AppStage = Join-Path $InstallRoot ('.app-staging-' + [guid]::NewGuid().ToString('N'))
try {
    New-Item -ItemType Directory -Path $AppStage | Out-Null
    Copy-Item $PackageSource (Join-Path $AppStage 'bct_computer') -Recurse

    # Smoke-test the copied install tree before promotion.
    $env:PYTHONPATH = $AppStage
    $env:BCT_ROOT = $InstallRoot
    $env:BCT_STATE = Join-Path $InstallRoot 'state'
    Push-Location $AppStage
    try {
        foreach ($command in @('status', 'proof', 'braid')) {
            Write-Host "=== INSTALLED CLI SMOKE: $command ===" -ForegroundColor Cyan
            & $Python -m bct_computer.cli $command
            if ($LASTEXITCODE -ne 0) { throw "Installed CLI smoke test failed: $command" }
        }
        & $Python -m bct_computer.cli governor sample
        if ($LASTEXITCODE -ne 0) { throw 'Installed governor sample failed.' }
        & $Python -m bct_computer.cli governor profile
        if ($LASTEXITCODE -ne 0) { throw 'Installed governor profile failed.' }
    } finally {
        Pop-Location
        Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
        Remove-Item Env:BCT_ROOT -ErrorAction SilentlyContinue
        Remove-Item Env:BCT_STATE -ErrorAction SilentlyContinue
    }

    Move-Item -LiteralPath $AppStage -Destination $AppRoot
} catch {
    if (Test-Path $AppStage) { Remove-Item -LiteralPath $AppStage -Recurse -Force }
    throw
}

$Launcher = Join-Path $InstallRoot 'bct-governor.cmd'
$LauncherText = @'
@echo off
set "BCT_ROOT=%~dp0"
set "BCT_STATE=%~dp0state"
pushd "%~dp0app"
"%~dp0.venv\Scripts\python.exe" -m bct_computer.cli %*
set RC=%ERRORLEVEL%
popd
exit /b %RC%
'@
Set-Content -LiteralPath $Launcher -Value $LauncherText -Encoding Ascii
[Environment]::SetEnvironmentVariable('BCT_ROOT', $InstallRoot, 'User')
[Environment]::SetEnvironmentVariable('BCT_STATE', (Join-Path $InstallRoot 'state'), 'User')

Write-Host ''
Write-Host 'BCT / AVA Resource Governor installed for this Windows user.' -ForegroundColor Green
Write-Host "Launcher: $Launcher"
Write-Host 'No administrator rights, service, driver, Defender changes, or machine-wide PATH changes were made.'
