# Start-JGAOneRoom.ps1 - start the One Room server if it is not already running, then open a room in the browser.
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File .\Start-JGAOneRoom.ps1 -Route "/proof.html"
# Routes: "/" (Control Room), "/proof.html" (Proof Room), "/braid.html" (Braid Room), "/#ava-conversation-title" (AVA).
#
# Never starts a second server on the same port:
#   1. If /api/health already answers, the server is running - stop here.
#   2. If the port is held by anything else, stop here (a second node would
#      fail to bind anyway; server.js now also refuses with EADDRINUSE).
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

function Get-PortListeners {
  # Returns the processes listening on $Port (empty array when none, or when
  # the lookup cmdlet is unavailable on this machine).
  try {
    if (-not (Get-Command Get-NetTCPConnection -ErrorAction Stop)) { return @() }
    return @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction Stop)
  } catch { return @() }
}

if (Test-Server) {
  Write-Host "One Room server is already running on $Base. Not starting a second server."
  Write-Host "To stop it, run Stop-JGAOneRoom.ps1."
} else {
  $listeners = Get-PortListeners
  if ($listeners.Count -gt 0) {
    $owner = Get-Process -Id $listeners[0].OwningProcess -ErrorAction SilentlyContinue
    $ownerName = if ($owner) { "$($owner.ProcessName) (PID $($owner.Id))" } else { "PID $($listeners[0].OwningProcess)" }
    Write-Host "Port $Port is already held by $ownerName, but it is not answering as a One Room server."
    Write-Host "Not starting a second server. Stop that process (or free port $Port) and try again."
    exit 1
  }

  $node = Get-Command node -ErrorAction SilentlyContinue
  if (-not $node) {
    Write-Host "Node.js is not installed. Run install-apps.ps1 first, or install Node.js LTS from https://nodejs.org/"
    exit 1
  }
  Write-Host "Starting One Room server on port $Port ..."
  $proc = Start-Process -FilePath "node" -ArgumentList "server.js" -WorkingDirectory $AppDir -WindowStyle Minimized -PassThru
  # Start-Process launches node.exe directly, so $proc.Id IS the node PID -
  # but verify it before trusting it in the PID file.
  $started = Get-Process -Id $proc.Id -ErrorAction SilentlyContinue
  if (-not $started -or $started.ProcessName -ne "node") {
    Write-Host "Started process $($proc.Id) is not node.exe. Refusing to record it in the PID file."
    exit 1
  }
  $proc.Id | Out-File -FilePath $PidFile -Encoding ascii
  $tries = 0
  while (-not (Test-Server) -and $tries -lt 10) { Start-Sleep -Seconds 2; $tries++ }
  if (-not (Test-Server)) {
    $listeners = Get-PortListeners
    if ($listeners.Count -gt 0) {
      Write-Host "Port $Port is held by PID $($listeners[0].OwningProcess), but the One Room server did not answer on $Base after 20 seconds. Check the server window for errors - it may have refused to start because the port was already in use."
    } else {
      Write-Host "Server did not answer on $Base after 20 seconds. Check the server window for errors."
    }
    exit 1
  }
  Write-Host "Server is running (PID $($proc.Id))."
}

Start-Process "$Base$Route"
