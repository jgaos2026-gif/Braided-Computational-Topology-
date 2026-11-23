[CmdletBinding()]
param([string]$InstallRoot = (Join-Path $env:LOCALAPPDATA 'JGA\BCTComputer'), [switch]$SkipTests)
$ErrorActionPreference='Stop'; Set-StrictMode -Version Latest
function Need([string]$Name) { if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { throw "Required command missing: $Name" } }
if ($env:OS -ne 'Windows_NT') { throw 'Windows is required.' }
Need 'git'; Need 'py'; Need 'code'
$v=& py -3 -c "import sys; print('%d.%d' % sys.version_info[:2])"; if ($LASTEXITCODE -ne 0) { throw 'Python 3 unavailable.' }
if ([version]$v -lt [version]'3.10') { throw "Python 3.10+ required; found $v" }
$repo=Split-Path -Parent $PSScriptRoot
$remote=& git -C $repo remote get-url origin; if ($LASTEXITCODE -ne 0 -or $remote -notmatch 'github\.com[:/]jgaos2026-gif/Braided-Computational-Topology-?\.git$') { throw "Unexpected repository origin: $remote" }
$branch=& git -C $repo branch --show-current; if ($branch -ne 'main') { throw "Expected main, found $branch" }
& git -C $repo fetch origin main; if ($LASTEXITCODE -ne 0) { throw 'GitHub connection/fetch failed.' }
if ((& git -C $repo rev-parse HEAD) -ne (& git -C $repo rev-parse origin/main)) { throw 'Checkout differs from origin/main. Review changes and fast-forward before installing.' }
$packageTarget=Join-Path $InstallRoot 'bct_computer'
if (Test-Path -LiteralPath $packageTarget) {
    throw "Existing BCT package target detected: $packageTarget. No files were overwritten. Back up and inspect the existing installation; use a separately reviewed versioned-upgrade procedure instead of rerunning this bootstrap."
}
New-Item -ItemType Directory -Path $InstallRoot -Force | Out-Null
$venv=Join-Path $InstallRoot '.venv'
if (-not (Test-Path -LiteralPath $venv)) {
    & py -3 -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'venv creation failed.' }
}
$python=Join-Path $venv 'Scripts\\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw "The existing or newly created virtual environment is incomplete: $python. No package files were staged."
}

# Run the repository suite before copying anything into the install root.
if (-not $SkipTests) {
    Push-Location $repo
    try {
        & $python -m unittest discover -s tests -v
        if ($LASTEXITCODE -ne 0) { throw 'Tests failed; package staging was not started.' }
    } finally { Pop-Location }
}

# Stage beside the final target so promotion stays on the same volume.
$stageRoot=Join-Path $InstallRoot ('.bct-stage-' + [guid]::NewGuid().ToString('N'))
$stagedPackage=Join-Path $stageRoot 'bct_computer'
try {
    New-Item -ItemType Directory -Path $stageRoot -ErrorAction Stop | Out-Null
    Copy-Item -LiteralPath (Join-Path $repo 'bct_computer') -Destination $stagedPackage -Recurse -ErrorAction Stop

    # Prove Python can import the staged copy, not the checkout copy.
    $oldPythonPath=$env:PYTHONPATH
    try {
        $env:PYTHONPATH=$stageRoot
        Push-Location $env:TEMP
        try {
            & $python -c "import bct_computer, pathlib; p=pathlib.Path(bct_computer.__file__).resolve(); expected=(pathlib.Path(r'$stagedPackage')/'__init__.py').resolve(); assert p == expected, f'Imported {p}, expected {expected}'; print(p)"
            if ($LASTEXITCODE -ne 0) { throw 'Staged package import verification failed.' }
        } finally { Pop-Location }
    } finally {
        if ($null -eq $oldPythonPath) { Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue }
        else { $env:PYTHONPATH=$oldPythonPath }
    }

    # Recheck immediately before promotion; never replace an existing target.
    if (Test-Path -LiteralPath $packageTarget) {
        throw "Install target appeared during staging: $packageTarget. Nothing was overwritten."
    }
    Move-Item -LiteralPath $stagedPackage -Destination $packageTarget -ErrorAction Stop
} finally {
    if (Test-Path -LiteralPath $stageRoot) {
        Remove-Item -LiteralPath $stageRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
[Environment]::SetEnvironmentVariable('BCT_STATE',(Join-Path $InstallRoot 'state'),'User'); [Environment]::SetEnvironmentVariable('BCT_ROOT',$InstallRoot,'User')
$desktop=[Environment]::GetFolderPath('Desktop'); $shell=New-Object -ComObject WScript.Shell
$rooms=@(@{Name='BCT Control Room';Command='status'},@{Name='BCT Proof Room';Command='proof'},@{Name='BCT Braid Room';Command='braid'})
foreach ($room in $rooms) { $s=$shell.CreateShortcut((Join-Path $desktop ($room.Name+'.lnk'))); $s.TargetPath=$python; $s.Arguments='-m bct_computer.cli '+$room.Command; $s.WorkingDirectory=$InstallRoot; $s.Description='BCT Computer '+$room.Name; $s.Save() }
& code $repo
Write-Host "BCT Computer reference runtime staged at $InstallRoot" -ForegroundColor Green
Write-Warning 'Room launchers are command-line proof-of-concept views, not finished interactive dashboards. No privileged service, kernel driver, Defender change, or system-wide protection is installed.'
