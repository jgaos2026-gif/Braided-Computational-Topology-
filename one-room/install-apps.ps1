# install-apps.ps1 - install the JGA One Room apps on the HP.
# Run as Administrator: right-click -> Run with PowerShell, or from an Administrator PowerShell prompt.
# It asks for confirmation before EVERY system change. Every step is logged to install-apps.log
# in the folder this script runs from.
# It checks for VS Code (the BCT Computer installer requires `code`) and, with
# confirmation, installs it via winget if missing; at the end it opens the
# project folder in VS Code. VS Code is never a hard requirement for the
# One Room app itself - if it cannot be installed, the install continues
# and only the open-in-VS-Code step is skipped.

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$LogFile = Join-Path $ScriptDir "install-apps.log"
$TargetDir = "C:\JGA-OneRoom"
$StartMenuDir = Join-Path $env:ProgramData "Microsoft\Windows\Start Menu\Programs\JGA One Room"
$DesktopDir = [Environment]::GetFolderPath("Desktop")
$BctRepoDir = "C:\JGA-BCTComputer\repo"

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
  if ($answer -ne "YES") {
    Write-Log "Stopped by owner at: $Prompt"
    exit 0
  }
}

# --- Admin check (no system change yet) ---
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
  Write-Host "This installer needs Administrator rights (it writes to C:\ and the all-users Start Menu)."
  Write-Host "Right-click install-apps.ps1 and choose 'Run with PowerShell' as Administrator, or open PowerShell as Administrator and run it."
  exit 1
}

Write-Log "JGA One Room installer started."
Write-Log "Package folder: $ScriptDir"
Write-Log "Target folder: $TargetDir"

# --- Step 0: report the machine's real specs (read-only) ---
Write-Log "--- Machine specs (read-only) ---"
$os = Get-CimInstance Win32_OperatingSystem
$cs = Get-CimInstance Win32_ComputerSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$disk = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'"
Write-Log "Windows: $($os.Caption) build $($os.BuildNumber)"
Write-Log "RAM total: $([math]::Round($cs.TotalPhysicalMemory / 1GB, 2)) GB"
Write-Log "CPU: $($cpu.Name) ($($cpu.NumberOfCores) cores)"
Write-Log "C: total $([math]::Round($disk.Size / 1GB, 2)) GB, free $([math]::Round($disk.FreeSpace / 1GB, 2)) GB"
if ($cs.TotalPhysicalMemory -lt 8GB) { Write-Log "WARNING: less than 8 GB RAM. The rooms will still run, but WSL2 demos need headroom." }
if ($disk.FreeSpace -lt 10GB) { Write-Log "WARNING: less than 10 GB free on C:. Free space before installing." }

# --- Step 1: Node.js ---
$node = Get-Command node -ErrorAction SilentlyContinue
if ($node) {
  $nodeVersion = & node --version
  Write-Log "Node.js found: $nodeVersion ($($node.Source))"
} else {
  Write-Log "Node.js was NOT found."
  Confirm-Step "Install Node.js LTS with winget (OpenJS.NodeJS.LTS)? This downloads and installs Node.js."
  $winget = Get-Command winget -ErrorAction SilentlyContinue
  if (-not $winget) {
    Write-Log "ERROR: winget is not available. Install Node.js LTS from https://nodejs.org/ by hand, then run this installer again."
    exit 1
  }
  winget install OpenJS.NodeJS.LTS --accept-source-agreements --accept-package-agreements
  if ($LASTEXITCODE -ne 0) {
    Write-Log "ERROR: winget install failed (exit $LASTEXITCODE). Install Node.js LTS by hand, then run this installer again."
    exit 1
  }
  Write-Log "Node.js installed via winget. If 'node' is still not found in this window, close and reopen PowerShell and run the installer again."
  exit 0
}

# --- Step 1b: VS Code ---
# Checked here, before the BCT Computer step, because the BCT installer
# requires `code` (its Step 1 throws if VS Code is missing). The One Room
# app itself does not need VS Code, so a missing or failed VS Code install
# never fails this installer - it only skips the open-in-VS-Code step
# (Step 8) at the end.
$vscodeAvailable = $false
$codeCmd = Get-Command code -ErrorAction SilentlyContinue
if ($codeCmd) {
  $codeVersion = (& code --version)[0]
  Write-Log "VS Code found: $codeVersion ($($codeCmd.Source))"
  $vscodeAvailable = $true
} else {
  Write-Log "VS Code was NOT found."
  Confirm-Step "Install VS Code with winget (Microsoft.VisualStudioCode)? This downloads and installs VS Code."
  $winget = Get-Command winget -ErrorAction SilentlyContinue
  if (-not $winget) {
    Write-Log "VS Code is not installed and winget is not available, so it cannot be installed automatically."
    Write-Log "To install by hand: download VS Code from https://code.visualstudio.com/, install it, then re-run this installer (or open $TargetDir in VS Code by hand)."
    Write-Log "Continuing without VS Code - the One Room app install is not affected."
  } else {
    winget install Microsoft.VisualStudioCode --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -ne 0) {
      Write-Log "ERROR: winget install of VS Code failed (exit $LASTEXITCODE). Continuing without VS Code."
      Write-Log "To install by hand: download VS Code from https://code.visualstudio.com/, install it, then open $TargetDir in VS Code by hand."
    } else {
      # The winget install updates the machine PATH; pick that up in this session.
      $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path", "User")
      $codeCmd = Get-Command code -ErrorAction SilentlyContinue
      if ($codeCmd) {
        $codeVersion = (& code --version)[0]
        Write-Log "VS Code installed via winget: $codeVersion ($($codeCmd.Source))"
        $vscodeAvailable = $true
      } else {
        Write-Log "VS Code installed via winget, but 'code' is still not found in this window. Close and reopen PowerShell (or re-run this installer) and the open-in-VS-Code step will work."
      }
    }
  }
}

# --- Step 2: copy the app ---
Confirm-Step "Copy the One Room app to $TargetDir ? (Overwrites files already there, except an existing .env file.)"
if (-not (Test-Path $TargetDir)) { New-Item -ItemType Directory -Path $TargetDir | Out-Null }
robocopy "$ScriptDir\app" $TargetDir /E /R:1 /W:1 /NFL /NDL /NJH /NJS | Out-Null
if ($LASTEXITCODE -ge 8) {
  Write-Log "ERROR: copy failed (robocopy exit $LASTEXITCODE)."
  exit 1
}
Write-Log "App copied to $TargetDir."

# --- Step 3: .env (keys are entered by John, never written by this script) ---
$envExample = Join-Path $TargetDir ".env.example"
$envFile = Join-Path $TargetDir ".env"
if ((Test-Path $envExample) -and -not (Test-Path $envFile)) {
  Copy-Item $envExample $envFile
  Write-Log "Created $envFile from .env.example. It has placeholder values only - see README.md for the keys John enters."
} elseif (Test-Path $envFile) {
  Write-Log ".env already exists - left untouched."
} else {
  Write-Log "WARNING: no .env.example found in the app. The server will run local-only until a .env is added."
}

# --- Step 4: dependencies ---
if (-not (Test-Path (Join-Path $TargetDir "node_modules"))) {
  Confirm-Step "node_modules is missing in $TargetDir. Run 'npm install' there now? (Needs internet.)"
  Push-Location $TargetDir
  npm install
  $npmExit = $LASTEXITCODE
  Pop-Location
  if ($npmExit -ne 0) {
    Write-Log "ERROR: npm install failed (exit $npmExit). The server needs dotenv + @supabase/supabase-js to start."
    exit 1
  }
  Write-Log "npm install completed."
} else {
  Write-Log "node_modules already present - npm install skipped."
}

# --- Step 5: Start Menu + Desktop shortcuts ---
Confirm-Step "Create the 'JGA One Room' Start Menu folder with shortcuts (Control Room, Proof Room, Braid Room, AVA, Stop Server) and Desktop shortcuts for every room (Control Room, Proof Room, Braid Room, AVA)? (The BCT Rooms Console desktop shortcut is created with the BCT Computer install in Step 6.)"
if (-not (Test-Path $StartMenuDir)) { New-Item -ItemType Directory -Path $StartMenuDir | Out-Null }
$shell = New-Object -ComObject WScript.Shell
function New-RoomShortcut {
  param([string]$Path, [string]$Name, [string]$Route, [string]$Description)
  $lnk = $shell.CreateShortcut((Join-Path $Path "$Name.lnk"))
  $lnk.TargetPath = "powershell.exe"
  $lnk.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$TargetDir\Start-JGAOneRoom.ps1`" -Route `"$Route`""
  $lnk.WorkingDirectory = $TargetDir
  $lnk.Description = $Description
  $lnk.Save()
  Write-Log "Shortcut created: $Name"
}
New-RoomShortcut $StartMenuDir "Control Room" "/" "JGA One Room - Control Room (127.0.0.1:3000)"
New-RoomShortcut $StartMenuDir "Proof Room" "/proof.html" "JGA One Room - Proof Room (Navy demo evidence)"
New-RoomShortcut $StartMenuDir "Braid Room" "/braid.html" "JGA One Room - Braid Room (hash-chained ledger)"
New-RoomShortcut $StartMenuDir "AVA" "/#ava-conversation-title" "JGA One Room - AVA conversation"
$stopLnk = $shell.CreateShortcut((Join-Path $StartMenuDir "Stop One Room Server.lnk"))
$stopLnk.TargetPath = "powershell.exe"
$stopLnk.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$TargetDir\Stop-JGAOneRoom.ps1`""
$stopLnk.WorkingDirectory = $TargetDir
$stopLnk.Description = "Stop the JGA One Room server"
$stopLnk.Save()
Write-Log "Shortcut created: Stop One Room Server"
New-RoomShortcut $DesktopDir "JGA One Room - Control Room" "/" "JGA One Room - Control Room (127.0.0.1:3000)"
New-RoomShortcut $DesktopDir "JGA One Room - Proof Room" "/proof.html" "JGA One Room - Proof Room (Navy demo evidence)"
New-RoomShortcut $DesktopDir "JGA One Room - Braid Room" "/braid.html" "JGA One Room - Braid Room (hash-chained ledger)"
New-RoomShortcut $DesktopDir "JGA One Room - AVA" "/#ava-conversation-title" "JGA One Room - AVA conversation"

# --- Step 6: BCT Computer (optional but recommended) ---
# Installs from the verified shipped copy (bct-computer\, commit c1c5435),
# runs its 73-test suite, then runs the Test Room proof test as install
# verification and logs the result. The BCT wrapper asks its own
# confirmations. Note: BCT_COMPUTER_HOME is set as a user env var by the
# wrapper; the One Room server also falls back to C:\JGA-BCTComputer\repo
# when the var is not in its own environment, so /api/bct-state works
# either way after a server restart.
$bctOpened = $false
$bctInstaller = Join-Path $ScriptDir 'bct-computer\Install-BCTComputer-HP.ps1'
if (Test-Path $bctInstaller) {
  Confirm-Step "Install the BCT Computer now (venv, 73-test suite, desktop room shortcuts, BCT Rooms Console, proof test as verification)?"
  # Run the BCT installer in its own powershell.exe process (not & in this
  # session): with $ErrorActionPreference = 'Stop', a failure inside the
  # child would otherwise kill this installer too, and the WARNING branch
  # below would never run. As a separate process, a child failure is just
  # a non-zero $LASTEXITCODE, which the branch below handles.
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$bctInstaller"
  if ($LASTEXITCODE -ne 0) {
    Write-Log "WARNING: BCT Computer install exited $LASTEXITCODE. The One Room app is still installed; see Install-BCTComputer-HP.log for what happened."
  } else {
    Write-Log "BCT Computer install finished."
    # Its Step 9 already opened the BCT repo folder in VS Code.
    $bctOpened = $true
    # Desktop shortcut for the BCT Rooms Console (web room). The BCT
    # installer creates only the Start Menu one; the three desktop
    # shortcuts it creates are the CLI rooms (BCT Control/Proof/Braid
    # Room), so this name doubles nothing. Created here, after the BCT
    # install succeeds, because its target only exists once BCT is in.
    $bctConsoleLnk = $shell.CreateShortcut((Join-Path $DesktopDir "JGA One Room - BCT Rooms Console.lnk"))
    $bctConsoleLnk.TargetPath = "powershell.exe"
    $bctConsoleLnk.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$BctRepoDir\Start-BCTRooms.ps1`""
    $bctConsoleLnk.WorkingDirectory = $BctRepoDir
    $bctConsoleLnk.Description = "BCT Computer three-room console (http://127.0.0.1:8765)"
    $bctConsoleLnk.Save()
    Write-Log "Shortcut created: JGA One Room - BCT Rooms Console (Desktop)"
  }
} else {
  Write-Log "WARNING: bct-computer\Install-BCTComputer-HP.ps1 not found in this package - BCT Computer skipped."
}

# --- Step 7: start now? ---
Confirm-Step "Start the One Room server now and open the Control Room in the browser?"
& (Join-Path $TargetDir "Start-JGAOneRoom.ps1") -Route "/"

# --- Step 8: open the project in VS Code ---
# VS Code was checked in Step 1b (the BCT Computer installer requires `code`).
# No confirmation is asked here: opening an editor window is not a system
# change, and the BCT installer opens its folder the same way (its Step 9,
# no confirmation). The BCT folder is opened here only if the BCT installer
# did not already open it, so it is never opened twice.
if ($vscodeAvailable) {
  & code $TargetDir
  Write-Log "Opened $TargetDir in VS Code."
  if ((-not $bctOpened) -and (Test-Path $BctRepoDir)) {
    & code $BctRepoDir
    Write-Log "Opened $BctRepoDir in VS Code."
  } elseif (-not $bctOpened) {
    Write-Log "BCT Computer folder $BctRepoDir not found - nothing else to open in VS Code."
  } else {
    Write-Log "BCT Computer folder was already opened by its own installer - not opened again."
  }
} else {
  Write-Log "VS Code is not available, so the project was not opened in it. Install VS Code from https://code.visualstudio.com/ and open $TargetDir by hand."
}

Write-Log "Installer finished. Server should be at http://127.0.0.1:3000"
Write-Log "Log file: $LogFile"
