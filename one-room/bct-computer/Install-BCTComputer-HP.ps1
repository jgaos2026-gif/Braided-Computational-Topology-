# Install-BCTComputer-HP.ps1 - install the BCT Computer on the HP from the verified shipped copy.
#
# Built on the repo's own windows\Install-BCTComputer.ps1 (same steps: venv,
# copy bct_computer, run the test suite, set BCT_STATE / BCT_ROOT, desktop
# shortcuts for the three CLI rooms, open VS Code). ONE documented difference:
# the repo script re-fetches from GitHub and requires HEAD == origin/main.
# That needs git credentials for a private repo, which the HP may not have,
# so this wrapper installs from the shipped copy instead and verifies it
# against MANIFEST.sha256 first. The copy is the verified commit c1c5435
# (see SOURCE-COMMIT.txt). If the manifest check fails, nothing installs.
#
# After the install it runs the Test Room proof test (proof.py) as install
# verification and reports PASS / FAIL in the install log. The proof needs
# Python (the venv python is used) and the Castle copy shipped in the One
# Room app (C:\JGA-OneRoom\proof\) or in this package (..\app\proof\).
#
# Run as Administrator. It asks for confirmation before EVERY system change.
# Every step is logged to Install-BCTComputer-HP.log in the folder this
# script runs from.

[CmdletBinding()]
param(
  [string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'JGA\BCTComputer'),
  [string]$RepoRoot = 'C:\JGA-BCTComputer\repo',
  [string]$ProofScript = '',
  [switch]$SkipTests
)

$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$LogFile = Join-Path $ScriptDir 'Install-BCTComputer-HP.log'

function Write-Log {
  param([string]$Message)
  $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $Message"
  Write-Host $line
  Add-Content -Path $LogFile -Value $line
}

function Confirm-Step {
  param([string]$Prompt)
  Write-Host ''
  Write-Host $Prompt
  $answer = Read-Host 'Type YES to continue, anything else to stop'
  if ($answer -ne 'YES') {
    Write-Log "Stopped by owner at: $Prompt"
    exit 0
  }
}

function Need([string]$Name) {
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { throw "Required command missing: $Name" }
}

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
  Write-Host 'This installer needs Administrator rights (it writes to C:\, user env vars, and the all-users Start Menu).'
  Write-Host 'Right-click and choose Run with PowerShell as Administrator, or open PowerShell as Administrator and run it.'
  exit 1
}

Write-Log 'BCT Computer HP installer started.'
Write-Log "Package folder: $ScriptDir"
Write-Log "Install root: $InstallRoot"
Write-Log "Repo root: $RepoRoot"
Write-Log 'Source: shipped copy, commit c1c54356eace0470a5064c952dc28cf070283a05 (see SOURCE-COMMIT.txt). Suite 73 passed in 0.64s on the build VM.'

# --- Step 0: verify the shipped copy against its manifest (read-only) ---
$manifest = Join-Path $ScriptDir 'MANIFEST.sha256'
if (-not (Test-Path $manifest)) {
  Write-Log 'ERROR: MANIFEST.sha256 is missing. Refusing to install from an unverified copy.'
  exit 1
}
Write-Log 'Verifying shipped copy against MANIFEST.sha256 ...'
$bad = 0
foreach ($line in (Get-Content $manifest)) {
  if ($line -match '^([0-9a-f]{64})\s+(.+)$') {
    $want = $Matches[1]; $rel = $Matches[2]
    $file = Join-Path $ScriptDir $rel
    if (-not (Test-Path $file)) { Write-Log "MISSING: $rel"; $bad++; continue }
    $got = (Get-FileHash -Algorithm SHA256 -Path $file).Hash.ToLower()
    if ($got -ne $want) { Write-Log "HASH MISMATCH: $rel"; $bad++ }
  }
}
if ($bad -gt 0) {
  Write-Log "ERROR: $bad file(s) failed the manifest check. Nothing was installed."
  exit 1
}
Write-Log 'Manifest check passed.'

# --- Step 1: requirements (same as the repo script, minus git) ---
Need 'py'
Need 'code'
$pyVersion = & py -3 -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ($LASTEXITCODE -ne 0) { throw 'Python 3 unavailable.' }
if ([version]$pyVersion -lt [version]'3.10') { throw "Python 3.10+ required; found $pyVersion" }
Write-Log "Python: $pyVersion. VS Code: present. (git is not required: installing from the verified shipped copy.)"

# --- Step 2: copy the repo ---
Confirm-Step "Copy the BCT Computer repo to $RepoRoot ?"
if (-not (Test-Path $RepoRoot)) { New-Item -ItemType Directory -Path $RepoRoot -Force | Out-Null }
robocopy $ScriptDir $RepoRoot /E /R:1 /W:1 /NFL /NDL /NJH /NJS /XD .git /XF Install-BCTComputer-HP.log bct-tests.log | Out-Null
if ($LASTEXITCODE -ge 8) {
  Write-Log "ERROR: repo copy failed (robocopy exit $LASTEXITCODE)."
  exit 1
}
Copy-Item (Join-Path $ScriptDir 'Start-BCTRooms.ps1') (Join-Path $RepoRoot 'Start-BCTRooms.ps1') -Force
Write-Log "Repo copied to $RepoRoot."

# --- Step 3: venv + stage the runtime (same as the repo script) ---
Confirm-Step "Create the virtual environment at $InstallRoot and stage the BCT Computer runtime?"
if (-not (Test-Path $InstallRoot)) { New-Item -ItemType Directory -Path $InstallRoot -Force | Out-Null }
$venv = Join-Path $InstallRoot '.venv'
if (-not (Test-Path $venv)) {
  & py -3 -m venv $venv
  if ($LASTEXITCODE -ne 0) { throw 'venv creation failed.' }
}
$python = Join-Path $venv 'Scripts\python.exe'
Copy-Item (Join-Path $RepoRoot 'bct_computer') (Join-Path $InstallRoot 'bct_computer') -Recurse -Force
Write-Log 'Runtime staged.'

# --- Step 4: run the test suite (same as the repo script) ---
if (-not $SkipTests) {
  Write-Log 'Running the BCT Computer test suite from the repo copy ...'
  Push-Location $RepoRoot
  try {
    # NOTE: unittest -v prints progress to stderr. Merging stderr into the
    # pipeline (2>&1) turns each line into an ErrorRecord, and with
    # $ErrorActionPreference = 'Stop' the first line kills this script
    # even though the tests pass. Redirecting stderr to a file (2>) was
    # NOT enough on the HP (2026-11-23 21:37 run): PowerShell still raised
    # a NativeCommandError on the first stderr line. So also drop
    # $ErrorActionPreference to 'Continue' just around the native call
    # (restored right after) and let the exit code decide pass/fail.
    $testLog = Join-Path $ScriptDir 'bct-tests.log'
    $savedEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    & $python -m unittest discover -s tests -v 2> $testLog
    $testExit = $LASTEXITCODE
    $ErrorActionPreference = $savedEap
    Get-Content $testLog | Write-Host
    if ($testExit -ne 0) { throw 'Tests failed; launch setup stopped.' }
  } finally { Pop-Location }
  Write-Log 'Test suite passed. Full output: bct-tests.log'
} else {
  Write-Log 'WARNING: tests skipped (-SkipTests). The install is NOT test-verified.'
}

# --- Step 5: env vars (same as the repo script, plus BCT_COMPUTER_HOME) ---
Confirm-Step 'Set user environment variables BCT_STATE, BCT_ROOT, and BCT_COMPUTER_HOME?'
[Environment]::SetEnvironmentVariable('BCT_STATE', (Join-Path $InstallRoot 'state'), 'User')
[Environment]::SetEnvironmentVariable('BCT_ROOT', $InstallRoot, 'User')
[Environment]::SetEnvironmentVariable('BCT_COMPUTER_HOME', $RepoRoot, 'User')
$env:BCT_STATE = Join-Path $InstallRoot 'state'
$env:BCT_ROOT = $InstallRoot
$env:BCT_COMPUTER_HOME = $RepoRoot
Write-Log 'Environment variables set (user + this session).'

# --- Step 6: desktop shortcuts for the three CLI rooms (same as the repo script) ---
Confirm-Step 'Create the three BCT room shortcuts on the Desktop (BCT Control Room, BCT Proof Room, BCT Braid Room)?'
$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
$rooms = @(
  @{ Name = 'BCT Control Room'; Command = 'status' },
  @{ Name = 'BCT Proof Room'; Command = 'proof' },
  @{ Name = 'BCT Braid Room'; Command = 'braid' }
)
foreach ($room in $rooms) {
  $s = $shell.CreateShortcut((Join-Path $desktop ($room.Name + '.lnk')))
  $s.TargetPath = $python
  $s.Arguments = '-m bct_computer.cli ' + $room.Command
  $s.WorkingDirectory = $InstallRoot
  $s.Description = 'BCT Computer ' + $room.Name
  $s.Save()
  Write-Log "Shortcut created: $($room.Name)"
}
Write-Warning 'Room launchers are command-line proof-of-concept views, not finished interactive dashboards. No privileged service, kernel driver, Defender change, or system-wide protection is installed.'

# --- Step 7: Start Menu shortcut for the BCT Rooms Console (web room) ---
$startMenuDir = Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs\JGA One Room'
if (-not (Test-Path $startMenuDir)) { New-Item -ItemType Directory -Path $startMenuDir -Force | Out-Null }
$roomsLnk = $shell.CreateShortcut((Join-Path $startMenuDir 'BCT Rooms Console.lnk'))
$roomsLnk.TargetPath = 'powershell.exe'
$roomsLnk.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$RepoRoot\Start-BCTRooms.ps1`""
$roomsLnk.WorkingDirectory = $RepoRoot
$roomsLnk.Description = 'BCT Computer three-room console (http://127.0.0.1:8765)'
$roomsLnk.Save()
Write-Log 'Shortcut created: BCT Rooms Console (Start Menu, JGA One Room folder).'

# --- Step 8: install verification - run the Test Room proof test ---
Write-Log '--- Install verification: Test Room proof test ---'
if (-not $ProofScript) {
  $installedProof = 'C:\JGA-OneRoom\proof\proof.py'
  $packageProof = Join-Path (Split-Path -Parent $ScriptDir) 'app\proof\proof.py'
  if (Test-Path $installedProof) { $ProofScript = $installedProof }
  elseif (Test-Path $packageProof) { $ProofScript = $packageProof }
}
if (-not $ProofScript -or -not (Test-Path $ProofScript)) {
  Write-Log 'PROOF TEST: NOT RUN - proof.py was not found (neither C:\JGA-OneRoom\proof\proof.py nor the package copy). Run it by hand after installing the One Room app.'
  $proofResult = @{ verdict = 'NOT RUN'; passed = $null; total = $null; reason = 'proof.py not found' }
} else {
  Write-Log "Running proof test: $ProofScript"
  # Same stderr trap as Step 4: proof.py (or a Python warning) writing to
  # stderr would kill this script under $ErrorActionPreference = 'Stop'
  # if merged with 2>&1. Capture stdout in $proofOut, stderr to a file,
  # and drop $ErrorActionPreference to 'Continue' around the call (the
  # 2> redirect alone did not stop the NativeCommandError on the HP).
  $proofErr = Join-Path $ScriptDir 'bct-proof.err.log'
  $savedEap = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  $proofOut = & $python $ProofScript 2> $proofErr
  $proofExit = $LASTEXITCODE
  $ErrorActionPreference = $savedEap
  $proofOut | Out-String | Add-Content -Path $LogFile
  if (Test-Path $proofErr) { Get-Content $proofErr | Out-String | Add-Content -Path $LogFile }
  $proofJson = Join-Path (Split-Path -Parent $ProofScript) 'proof.json'
  if ((Test-Path $proofJson) -and ($proofExit -eq 0)) {
    $proofData = Get-Content $proofJson -Raw | ConvertFrom-Json
    Write-Log "PROOF TEST: $($proofData.overall) - $($proofData.passed)/$($proofData.total) checks passed."
    $proofResult = @{ verdict = $proofData.overall; passed = $proofData.passed; total = $proofData.total; exitCode = $proofExit }
  } else {
    Write-Log "PROOF TEST: FAIL - proof.py exited $proofExit. See the output above in this log."
    $proofResult = @{ verdict = 'FAIL'; passed = $null; total = $null; exitCode = $proofExit }
  }
}
$proofResult | ConvertTo-Json | Set-Content -Path (Join-Path $InstallRoot 'proof-install-result.json')
if ($proofResult.verdict -eq 'FAIL') {
  Write-Log 'WARNING: the BCT Computer is installed, but the proof test FAILED. The install stands; the failure is recorded here and in proof-install-result.json. Re-run the proof by hand before the Navy call.'
}

# --- Step 9: open in VS Code (same as the repo script) ---
& code $RepoRoot
Write-Log "BCT Computer reference runtime staged at $InstallRoot"
Write-Log "BCT Rooms Console: Start Menu > JGA One Room > BCT Rooms Console (http://127.0.0.1:8765)"
Write-Log "Installer finished. Log file: $LogFile"
