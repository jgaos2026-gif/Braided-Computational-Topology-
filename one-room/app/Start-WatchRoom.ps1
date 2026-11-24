[CmdletBinding()]
param(
    [ValidateSet("install", "snapshot", "loop")]
    [string]$Command = "install",
    [string]$InstallRoot = "C:\IRONLINK3\WATCH_ROOM",
    [string]$IronlinkRoot = "C:\IRONLINK3",
    [string]$EnterpriseRoot = "C:\JGA_ENTERPRISE",
    [int]$IntervalSeconds = 60,
    [int]$MaxFiles = 160
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BundledPython = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$PythonExe = "python"

if (Test-Path -LiteralPath $BundledPython -PathType Leaf) {
    $PythonExe = $BundledPython
}

Write-Host ""
Write-Host "IRONLINK3 WATCH ROOM" -ForegroundColor Cyan
Write-Host "Command: $Command" -ForegroundColor DarkGray
Write-Host "Boundary: observation only; no input monitoring, credential capture, deletion, or public listener." -ForegroundColor Yellow
Write-Host ""

Set-Location -LiteralPath $ProjectRoot

$commonArgs = @(
    ".\scripts\ironlink3_watch_room.py",
    "--root", $InstallRoot,
    "--ironlink-root", $IronlinkRoot,
    "--enterprise-root", $EnterpriseRoot,
    "--checkout-root", $ProjectRoot,
    "--max-files", "$MaxFiles"
)

if ($Command -eq "loop") {
    & $PythonExe @commonArgs loop --interval-seconds $IntervalSeconds
}
else {
    & $PythonExe @commonArgs $Command
}

if ($LASTEXITCODE -ne 0) {
    throw "Watch Room command failed with exit code $LASTEXITCODE"
}

if ($Command -ne "loop") {
    Write-Host ""
    Write-Host "Watch Room updated." -ForegroundColor Green
    Write-Host "Room: $InstallRoot\room\index.html" -ForegroundColor Green
    Write-Host "Status: $InstallRoot\reports\status.json" -ForegroundColor Green
    Write-Host "Enterprise proof: $EnterpriseRoot\Proof\IRONLINK3\watch_room_status.json" -ForegroundColor Green
}
