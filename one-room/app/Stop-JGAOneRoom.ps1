# Stop-JGAOneRoom.ps1 - stop the One Room server.
#
# Kills the actual node process BY PORT: it finds the process listening on
# port 3000, confirms it is node.exe, and stops it. The PID file in
# data\server.pid is only a hint - it is never trusted on its own:
#   - If the PID file is stale (process gone) it is removed, never reported
#     as a running server.
#   - If the PID file is missing, the port lookup still finds the server.
#   - A stale PID file can never cause a missed kill or a false "running"
#     report, because "running" means "listening on the port".
# A process holding the port that is NOT node.exe is never killed.
$AppDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Port = 3000
$PidFile = Join-Path $AppDir "data\server.pid"

function Get-PortListeners {
  # Returns the listeners on $Port, or $null when the lookup cmdlet is
  # unavailable on this machine (falls back to the PID-file hint below).
  try {
    if (-not (Get-Command Get-NetTCPConnection -ErrorAction Stop)) { return $null }
    return @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction Stop)
  } catch { return @() }
}

$stopped = @()
$portLookupAvailable = $true
$listeners = Get-PortListeners
if ($null -eq $listeners) {
  $portLookupAvailable = $false
  Write-Host "WARNING: Get-NetTCPConnection is not available on this machine; falling back to the PID file only. Port-based stop could not be verified."
}

if ($portLookupAvailable) {
  foreach ($conn in $listeners) {
    $proc = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue
    if (-not $proc) { continue }
    if ($proc.ProcessName -ne "node") {
      Write-Host "Port $Port is held by $($proc.ProcessName) (PID $($proc.Id)), not node.exe. Refusing to stop it."
      exit 1
    }
    Stop-Process -Id $proc.Id -Force
    $stopped += $proc.Id
    Write-Host "Stopped node process $($proc.Id) listening on port $Port."
  }
}

# PID file: hint only. Clean it up when it is stale or names a process we
# just stopped; never let it claim a server is running when the port is free.
$hintPid = $null
if (Test-Path $PidFile) {
  $pidText = (Get-Content $PidFile -Raw).Trim()
  $parsed = 0
  if ([int]::TryParse($pidText, [ref]$parsed)) { $hintPid = $parsed }
  if ($null -ne $hintPid -and ($stopped -contains $hintPid)) {
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
  } elseif ($null -ne $hintPid) {
    $hintProc = Get-Process -Id $hintPid -ErrorAction SilentlyContinue
    if (-not $hintProc) {
      Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
      Write-Host "Removed stale PID file (PID $hintPid is not running)."
    } elseif (-not $portLookupAvailable) {
      # No port lookup on this machine: the PID file is all we have.
      if ($hintProc.ProcessName -ne "node") {
        Write-Host "PID $hintPid is not a node process ($($hintProc.ProcessName)). Refusing to stop it."
        exit 1
      }
      Stop-Process -Id $hintPid -Force
      Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
      $stopped += $hintPid
      Write-Host "Stopped One Room server (PID $hintPid) via PID file fallback."
    } else {
      Write-Host "PID file names live process $hintPid ($($hintProc.ProcessName)), which is not listening on port $Port. Left running; PID file kept."
    }
  } else {
    Write-Host "PID file is unreadable: $pidText"
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    Write-Host "Removed unreadable PID file."
  }
}

if ($stopped.Count -eq 0) {
  Write-Host "No One Room server is listening on port $Port. Nothing to stop."
}
