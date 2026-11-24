# Start-BCTRooms.ps1 - start the BCT Computer three-room console and open it.
# Read-only local dashboard on loopback only (http://127.0.0.1:8765).
# Run from the repo root (C:\JGA-BCTComputer\repo) - it uses the Python
# interpreter that installed the BCT Computer if present, else `py -3`.
# Stop it with Ctrl+C in this window.

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $env:LOCALAPPDATA 'JGA\BCTComputer\.venv\Scripts\python.exe'
if (Test-Path $venvPython) { $python = $venvPython } else { $python = 'py' }

Write-Host "BCT three-room console starting from $RepoRoot ..."
Write-Host 'Open http://127.0.0.1:8765 in the browser. Stop with Ctrl+C.'
Start-Process 'http://127.0.0.1:8765'
if ($python -eq 'py') {
  & py -3 -m bct_computer.rooms_server --host 127.0.0.1 --port 8765
} else {
  & $python -m bct_computer.rooms_server --host 127.0.0.1 --port 8765
}
