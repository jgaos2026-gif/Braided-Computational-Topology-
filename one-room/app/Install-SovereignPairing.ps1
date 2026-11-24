[CmdletBinding()]
param(
    [string]$InstallRoot = "C:\IRONLINK3\SOVEREIGN_PAIRING",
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
Write-Host "IRONLINK3 + STITCH BRICK SOVEREIGN PAIRING" -ForegroundColor Cyan
Write-Host "Boundary: no-trust, X3 admission, one proof room, one control room, owner-gated." -ForegroundColor Yellow
Write-Host ""

Set-Location -LiteralPath $ProjectRoot

& $PythonExe .\scripts\ironlink3_sovereign_pairing.py `
    --root $InstallRoot `
    --ironlink-root $IronlinkRoot `
    --enterprise-root $EnterpriseRoot `
    --checkout-root $ProjectRoot `
    install

if ($LASTEXITCODE -ne 0) {
    throw "Sovereign pairing install failed with exit code $LASTEXITCODE"
}

Write-Host ""
Write-Host "Sovereign pairing installed." -ForegroundColor Green
Write-Host "Status: $InstallRoot\reports\status.json" -ForegroundColor Green
Write-Host "Enterprise proof: $EnterpriseRoot\Proof\IRONLINK3\sovereign_pairing_status.json" -ForegroundColor Green
