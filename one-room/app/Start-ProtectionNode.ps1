[CmdletBinding()]
param(
    [ValidateSet("status", "patrol", "emergency-reset")]
    [string]$Command = "patrol",
    [string]$Actor = "Owner"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BundledPython = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$PythonExe = "python"

if (Test-Path -LiteralPath $BundledPython) {
    $PythonExe = $BundledPython
}

Set-Location -LiteralPath $ProjectRoot

Write-Host ""
Write-Host "JGAOS2026-GIF PROTECTION NODE" -ForegroundColor Cyan
Write-Host "T800-led command: $Command" -ForegroundColor Green
Write-Host "Boundary: LOCAL_DEFENSIVE_CONTROL_ONLY; no hack-back, no connector action, no Windows modification." -ForegroundColor Yellow
Write-Host ""

& $PythonExe .\scripts\jgaos_protection_node.py $Command --actor $Actor
