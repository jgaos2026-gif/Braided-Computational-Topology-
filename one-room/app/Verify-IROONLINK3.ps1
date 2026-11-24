[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BundledPython = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$BundledNode = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe"
$PythonExe = $null

if (Test-Path -LiteralPath $BundledPython -PathType Leaf) {
    $PythonExe = $BundledPython
}
else {
    $PythonExe = "python"
}

Set-Location -LiteralPath $ProjectRoot

$tests = @(
    ".\tests\verify_control_room.py",
    ".\tests\test_braid_topology.py",
    ".\tests\test_adversarial_stress.py",
    ".\tests\test_concurrent_ledger_writes.py",
    ".\tests\test_ironlink3_hardening_subsystem.py",
    ".\tests\test_ironlink3_sovereign_pairing.py",
    ".\tests\test_ironlink3_watch_room.py",
    ".\tests\test_protection_node.py",
    ".\tests\test_stitchbrick_sbt800_runtime.py",
    ".\tests\test_watchdog.py"
)

Write-Host ""
Write-Host "JGAOS2026-GIF / IROONLINK3 verification" -ForegroundColor Cyan
Write-Host "Python: $PythonExe" -ForegroundColor DarkGray
Write-Host ""

foreach ($test in $tests) {
    Write-Host "Running $test" -ForegroundColor Yellow
    & $PythonExe $test
    if ($LASTEXITCODE -ne 0) {
        throw "Verification failed: $test exited with code $LASTEXITCODE"
    }
}

if (Test-Path -LiteralPath (Join-Path $ProjectRoot "package.json")) {
    $NodeExe = $null
    if (Test-Path -LiteralPath $BundledNode -PathType Leaf) {
        $NodeExe = $BundledNode
    }
    else {
        $NodeCommand = Get-Command node -ErrorAction SilentlyContinue
        if ($NodeCommand) {
            $NodeExe = $NodeCommand.Source
        }
    }

    if (-not $NodeExe) {
        throw "Node.js is required for backend tests but was not found."
    }

    Write-Host "Running backend.test.js" -ForegroundColor Yellow
    & $NodeExe --test .\tests\backend.test.js
    if ($LASTEXITCODE -ne 0) {
        throw "Verification failed: backend.test.js exited with code $LASTEXITCODE"
    }
}

Write-Host ""
Write-Host "All IROONLINK3 verification checks passed." -ForegroundColor Green
