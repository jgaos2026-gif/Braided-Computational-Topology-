[CmdletBinding()]
param([string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'JGA\BCTComputer'), [string]$ExpectedBranch = 'bct-install-stabilization-20261121', [switch]$SkipTests)
$ErrorActionPreference='Stop'; Set-StrictMode -Version Latest
function Need([string]$Name) { if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { throw "Required command missing: $Name" } }
if ($env:OS -ne 'Windows_NT') { throw 'Windows is required.' }
Need 'git'; Need 'py'; Need 'code'
$v=& py -3 -c "import sys; print('%d.%d' % sys.version_info[:2])"; if ($LASTEXITCODE -ne 0) { throw 'Python 3 unavailable.' }
if ([version]$v -lt [version]'3.10') { throw "Python 3.10+ required; found $v" }
$repo=Split-Path -Parent $PSScriptRoot
$remote=& git -C $repo remote get-url origin; if ($LASTEXITCODE -ne 0 -or $remote -notmatch 'github\.com[:/]jgaos2026-gif/Braided-Computational-Topology-?\.git$') { throw "Unexpected repository origin: $remote" }
$branch=& git -C $repo branch --show-current; if ($branch -ne $ExpectedBranch) { throw "Expected $ExpectedBranch, found $branch" }
$dirty=& git -C $repo status --porcelain; if ($LASTEXITCODE -ne 0) { throw 'Could not inspect working-tree status.' }; if ($dirty) { throw 'Working tree has local changes. Commit or safely stash them before installing.' }
& git -C $repo fetch origin $ExpectedBranch; if ($LASTEXITCODE -ne 0) { throw 'GitHub connection/fetch failed.' }
if ((& git -C $repo rev-parse HEAD) -ne (& git -C $repo rev-parse ('origin/'+$ExpectedBranch))) { throw "Checkout differs from origin/$ExpectedBranch. Review changes and fast-forward before installing." }
New-Item -ItemType Directory -Path $InstallRoot -Force | Out-Null
$venv=Join-Path $InstallRoot '.venv'; if (-not (Test-Path $venv)) { & py -3 -m venv $venv; if ($LASTEXITCODE -ne 0) { throw 'venv creation failed.' } }
$python=Join-Path $venv 'Scripts\python.exe'; & $python -m pip install --disable-pip-version-check -e $repo; if ($LASTEXITCODE -ne 0) { throw 'BCT package or required cryptographic dependency installation failed.' }; Copy-Item (Join-Path $repo 'bct_computer') (Join-Path $InstallRoot 'bct_computer') -Recurse -Force
$roomsSource=Join-Path $repo 'rooms'; if (-not (Test-Path (Join-Path $roomsSource 'index.html'))) { throw 'Three-room dashboard source is missing.' }; Copy-Item $roomsSource $InstallRoot -Recurse -Force
if (-not $SkipTests) { Push-Location $repo; try { & $python -m unittest discover -s tests -v; if ($LASTEXITCODE -ne 0) { throw 'Tests failed; launch setup stopped.' } } finally { Pop-Location } }
[Environment]::SetEnvironmentVariable('BCT_STATE',(Join-Path $InstallRoot 'state'),'User'); [Environment]::SetEnvironmentVariable('BCT_ROOT',$InstallRoot,'User'); [Environment]::SetEnvironmentVariable('BCT_MEMORY_ROOT',(Join-Path $InstallRoot 'memory-braid'),'User')
$roomsLauncher=Join-Path $InstallRoot 'Start-BCTRooms.ps1'
$roomsLauncherText=@'
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $MyInvocation.MyCommand.Path
$env:BCT_STATE=Join-Path $root 'state'
$env:BCT_MEMORY_ROOT=Join-Path $root 'memory-braid'
$python=Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'BCT Python environment is missing. Rerun Install-BCTComputer.ps1.' }
$server=Start-Process -FilePath $python -ArgumentList @('-m','bct_computer.rooms_server','--host','127.0.0.1','--port','8765') -WorkingDirectory $root -PassThru
$ready=$false
for ($attempt=0; $attempt -lt 20; $attempt++) {
    if ($server.HasExited) { break }
    try {
        $response=Invoke-WebRequest -Uri 'http://127.0.0.1:8765/api/state' -UseBasicParsing -TimeoutSec 1
        if ($response.StatusCode -eq 200) { $ready=$true; break }
    } catch { }
    Start-Sleep -Milliseconds 500
}
if (-not $ready) {
    if (-not $server.HasExited) { Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue }
    throw 'BCT room server did not return a healthy /api/state response on 127.0.0.1:8765.'
}
Start-Process 'http://127.0.0.1:8765'
'@
Set-Content -LiteralPath $roomsLauncher -Value $roomsLauncherText -Encoding UTF8
$desktop=[Environment]::GetFolderPath('Desktop'); $shell=New-Object -ComObject WScript.Shell
$shortcut=$shell.CreateShortcut((Join-Path $desktop 'BCT Three-Room Console.lnk'))
$shortcut.TargetPath=(Get-Command powershell.exe).Source
$shortcut.Arguments='-NoProfile -ExecutionPolicy Bypass -File "'+$roomsLauncher+'"'
$shortcut.WorkingDirectory=$InstallRoot; $shortcut.Description='Launch the local BCT Control, Proof, and Braid rooms'; $shortcut.Save()
& code $repo
Write-Host "BCT Computer reference runtime staged at $InstallRoot" -ForegroundColor Green
Write-Host 'Desktop shortcut created: BCT Three-Room Console'
Write-Warning 'The dashboard is read-only. Its BCT-66 drawing is static; live strand-level flow and AVA HOT-memory connection are not implemented. No privileged service, kernel driver, Defender change, or system-wide protection is installed.'
