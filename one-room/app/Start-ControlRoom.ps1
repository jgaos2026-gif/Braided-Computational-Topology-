$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Port = 8787

if ($args.Count -gt 0) {
    $Port = [int]$args[0]
}

Set-Location -LiteralPath $ProjectRoot

$BundledPython = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$PythonExe = $null

if (Test-Path -LiteralPath $BundledPython) {
    $PythonExe = $BundledPython
}
else {
    $PythonExe = "python"
}

Write-Host ""
Write-Host "JGAOS2026-GIF ONE ROOM CONTROL ROOM" -ForegroundColor Cyan
Write-Host "Local proof deck starting on http://127.0.0.1:$Port" -ForegroundColor Green
Write-Host "Boundary: local-only; no external connectors, payments, SMS, email, or deployment." -ForegroundColor Yellow
Write-Host "Press Ctrl+C to stop." -ForegroundColor DarkGray
Write-Host ""

& $PythonExe -m http.server $Port --bind 127.0.0.1
