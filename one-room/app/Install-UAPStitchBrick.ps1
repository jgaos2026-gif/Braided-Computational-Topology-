[CmdletBinding()]
param(
    [string]$SourceZip = "$env:USERPROFILE\Downloads\IronLink3_SBT800_TwoNode.zip",
    [string]$InstallRoot = "C:\IRONLINK3\STITCH_BRICK_UAP_RE",
    [string]$EnterpriseRoot = "C:\JGA_ENTERPRISE"
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BundledPython = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$PythonExe = "python"

if (Test-Path -LiteralPath $BundledPython -PathType Leaf) {
    $PythonExe = $BundledPython
}

if (-not (Test-Path -LiteralPath $SourceZip -PathType Leaf)) {
    throw "Source zip not found: $SourceZip"
}

Write-Host ""
Write-Host "IRONLINK3 UAP REVERSE-ENGINEERING STITCH BRICK INSTALL" -ForegroundColor Cyan
Write-Host "Source: $SourceZip" -ForegroundColor DarkGray
Write-Host "Install root: $InstallRoot" -ForegroundColor DarkGray
Write-Host "Boundary: local-only; no firewall change, no public listener, no connector action." -ForegroundColor Yellow
Write-Host ""

Set-Location -LiteralPath $ProjectRoot

& $PythonExe .\scripts\stitchbrick_sbt800_runtime.py `
    --root $InstallRoot `
    --enterprise-root $EnterpriseRoot `
    install `
    --zip $SourceZip

if ($LASTEXITCODE -ne 0) {
    throw "UAP Stitch Brick install failed with exit code $LASTEXITCODE"
}

Write-Host ""
Write-Host "Installed local-only UAP Stitch Brick adapter." -ForegroundColor Green
Write-Host "Status: $InstallRoot\reports\status.json" -ForegroundColor Green
Write-Host "Enterprise proof mirror: $EnterpriseRoot\Proof\IRONLINK3\uap_reverse_engineering_status.json" -ForegroundColor Green
