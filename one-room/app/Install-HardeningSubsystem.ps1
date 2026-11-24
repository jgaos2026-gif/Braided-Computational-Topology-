[CmdletBinding()]
param(
    [string]$InstallRoot = "C:\IRONLINK3\HARDENING_SUBSYSTEM",
    [string]$IronlinkRoot = "C:\IRONLINK3",
    [string]$EnterpriseRoot = "C:\JGA_ENTERPRISE"
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BundledPython = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$PythonExe = "python"

if (Test-Path -LiteralPath $BundledPython -PathType Leaf) {
    $PythonExe = $BundledPython
}

Write-Host ""
Write-Host "IRONLINK3 HARDENING SUBSYSTEM" -ForegroundColor Cyan
Write-Host "Boundary: report-only; no delete, no move, no firewall change, no public listener." -ForegroundColor Yellow
Write-Host ""

Set-Location -LiteralPath $ProjectRoot

& $PythonExe .\scripts\ironlink3_hardening_subsystem.py `
    --root $InstallRoot `
    --ironlink-root $IronlinkRoot `
    --enterprise-root $EnterpriseRoot `
    --checkout-root $ProjectRoot `
    install

if ($LASTEXITCODE -ne 0) {
    throw "IRONLINK3 hardening install failed with exit code $LASTEXITCODE"
}

Write-Host ""
Write-Host "Hardening subsystem installed." -ForegroundColor Green
Write-Host "Status: $InstallRoot\reports\status.json" -ForegroundColor Green
Write-Host "Enterprise proof: $EnterpriseRoot\Proof\IRONLINK3\hardening_status.json" -ForegroundColor Green
