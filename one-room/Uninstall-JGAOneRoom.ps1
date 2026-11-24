# Uninstall-JGAOneRoom.ps1 - remove the JGA One Room apps from the HP.
# Run as Administrator. It asks for confirmation before each removal.
# It stops the server, removes the Start Menu folder and the Desktop
# shortcuts (one per room), and (only with a separate confirmation)
# deletes C:\JGA-OneRoom - which also deletes the local ledger
# (data\ledger.json) and any evidence stored there.
# Export anything you want to keep BEFORE running this.

$ErrorActionPreference = "Stop"
$TargetDir = "C:\JGA-OneRoom"
$StartMenuDir = Join-Path $env:ProgramData "Microsoft\Windows\Start Menu\Programs\JGA One Room"
$DesktopDir = [Environment]::GetFolderPath("Desktop")
$DesktopShortcuts = @("JGA One Room - Control Room", "JGA One Room - Proof Room", "JGA One Room - Braid Room", "JGA One Room - AVA", "JGA One Room - BCT Rooms Console")
$LogFile = Join-Path $PSScriptRoot "uninstall.log"

function Write-Log {
  param([string]$Message)
  $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $Message"
  Write-Host $line
  Add-Content -Path $LogFile -Value $line
}

function Confirm-Step {
  param([string]$Prompt)
  Write-Host ""
  Write-Host $Prompt
  $answer = Read-Host "Type YES to continue, anything else to stop"
  if ($answer -ne "YES") { Write-Log "Stopped by owner at: $Prompt"; exit 0 }
}

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
  Write-Host "Run this as Administrator."
  exit 1
}

Write-Log "JGA One Room uninstall started."

Confirm-Step "Stop the One Room server?"
if (Test-Path (Join-Path $TargetDir "Stop-JGAOneRoom.ps1")) {
  & (Join-Path $TargetDir "Stop-JGAOneRoom.ps1")
} else {
  Write-Log "Stop script not found - server may still be running. Check Task Manager for node.exe running server.js."
}

Confirm-Step "Remove the 'JGA One Room' Start Menu folder and the Desktop shortcuts (one per room)?"
if (Test-Path $StartMenuDir) { Remove-Item $StartMenuDir -Recurse -Force; Write-Log "Removed Start Menu folder." }
foreach ($name in $DesktopShortcuts) {
  $lnk = Join-Path $DesktopDir "$name.lnk"
  if (Test-Path $lnk) { Remove-Item $lnk -Force; Write-Log "Removed Desktop shortcut: $name" }
}

Confirm-Step "DELETE $TargetDir ? This removes the app, the local ledger (data\ledger.json), and any evidence stored there. Export anything you want to keep first."
if (Test-Path $TargetDir) { Remove-Item $TargetDir -Recurse -Force; Write-Log "Deleted $TargetDir." }

Confirm-Step "Also remove the BCT Computer (desktop room shortcuts, C:\JGA-BCTComputer, and the BCT_STATE / BCT_ROOT / BCT_COMPUTER_HOME user variables)?"
$bctRoot = 'C:\JGA-BCTComputer'
foreach ($name in @('BCT Control Room', 'BCT Proof Room', 'BCT Braid Room')) {
  $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) "$name.lnk"
  if (Test-Path $lnk) { Remove-Item $lnk -Force; Write-Log "Removed Desktop shortcut: $name" }
}
if (Test-Path $bctRoot) { Remove-Item $bctRoot -Recurse -Force; Write-Log "Deleted $bctRoot." }
foreach ($var in @('BCT_STATE', 'BCT_ROOT', 'BCT_COMPUTER_HOME')) {
  [Environment]::SetEnvironmentVariable($var, $null, 'User')
  Write-Log "Removed user env var: $var"
}

Write-Log "Uninstall finished."
