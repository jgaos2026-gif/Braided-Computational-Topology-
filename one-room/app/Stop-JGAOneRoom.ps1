# Stop-JGAOneRoom.ps1 — stop the One Room server started by Start-JGAOneRoom.ps1.
# It stops only the PID recorded in data\server.pid, and only if that process is still node.exe.
$AppDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $AppDir "data\server.pid"

if (-not (Test-Path $PidFile)) {
  Write-Host "No server PID file found. The server may not have been started by Start-JGAOneRoom.ps1."
  exit 0
}

$pidText = (Get-Content $PidFile -Raw).Trim()
$pidValue = 0
if (-not [int]::TryParse($pidText, [ref]$pidValue)) {
  Write-Host "PID file is unreadable: $pidText"
  exit 1
}

$proc = Get-Process -Id $pidValue -ErrorAction SilentlyContinue
if (-not $proc) {
  Write-Host "Server process $pidValue is not running."
  Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
  exit 0
}

if ($proc.ProcessName -ne "node") {
  Write-Host "PID $pidValue is not a node process ($($proc.ProcessName)). Refusing to stop it."
  exit 1
}

Stop-Process -Id $pidValue -Force
Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "Stopped One Room server (PID $pidValue)."
