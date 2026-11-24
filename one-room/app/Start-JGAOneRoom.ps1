# Start-JGAOneRoom.ps1 — start the One Room server if it is not already running, then open a room in the browser.
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File .\Start-JGAOneRoom.ps1 -Route "/proof.html"
# Routes: "/" (Control Room), "/proof.html" (Proof Room), "/braid.html" (Braid Room), "/#ava-conversation-title" (AVA).
param([string]$Route = "/")

$ErrorActionPreference = "Stop"
$AppDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Port = 3000
$Base = "http://127.0.0.1:$Port"
$PidFile = Join-Path $AppDir "data\server.pid"

function Test-Server {
  try {
    $r = Invoke-WebRequest -Uri "$Base/api/health" -UseBasicParsing -TimeoutSec 3
    return $r.StatusCode -eq 200
  } catch { return $false }
}

if (-not (Test-Server)) {
  $node = Get-Command node -ErrorAction SilentlyContinue
  if (-not $node) {
    Write-Host "Node.js is not installed. Run install-apps.ps1 first, or install Node.js LTS from https://nodejs.org/"
    exit 1
  }
  Write-Host "Starting One Room server on port $Port ..."
  $proc = Start-Process -FilePath "node" -ArgumentList "server.js" -WorkingDirectory $AppDir -WindowStyle Minimized -PassThru
  $proc.Id | Out-File -FilePath $PidFile -Encoding ascii
  $tries = 0
  while (-not (Test-Server) -and $tries -lt 10) { Start-Sleep -Seconds 2; $tries++ }
  if (-not (Test-Server)) {
    Write-Host "Server did not answer on $Base after 20 seconds. Check the server window for errors."
    exit 1
  }
  Write-Host "Server is running (PID $($proc.Id))."
} else {
  Write-Host "Server is already running on $Base."
}

Start-Process "$Base$Route"
