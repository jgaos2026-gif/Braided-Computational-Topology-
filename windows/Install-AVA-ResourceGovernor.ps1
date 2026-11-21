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

$AppRoot = Join-Path $InstallRoot 'app'
if (Test-Path $AppRoot) {
    throw "Code directory already exists: $AppRoot. Installer will not overwrite it. Back up and move that directory first."
}
New-Item -ItemType Directory -Path $AppRoot | Out-Null
Copy-Item $PackageSource (Join-Path $AppRoot 'bct_computer') -Recurse

Push-Location $RepoRoot
try {
    & $Python -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw 'Tests failed. Installation stopped before launcher creation.' }
} finally {
    Pop-Location
}

$Launcher = Join-Path $InstallRoot 'bct-governor.cmd'
$LauncherText = "@echo off`r`npushd `"%~dp0app`"`r`n`"%~dp0.venv\Scripts\python.exe`" -m bct_computer.cli %*`r`nset RC=%ERRORLEVEL%`r
popd`r
exit /b %RC%`r`n"
Set-Content -LiteralPath $Launcher -Value $LauncherText -Encoding Ascii
[Environment]::SetEnvironmentVariable('BCT_ROOT', $InstallRoot, 'User')
[Environment]::SetEnvironmentVariable('BCT_STATE', (Join-Path $InstallRoot 'state'), 'User')

Write-Host ''
Write-Host 'BCT / AVA Resource Governor installed for this Windows user.' -ForegroundColor Green
Write-Host "Launcher: $Launcher"
Write-Host 'Try: & "$env:LOCALAPPDATA\JGA\BCTComputer\Governor\bct-governor.cmd" governor recommend'
Write-Host 'No administrator rights, service, driver, Defender changes, or machine-wide PATH changes were made.'
