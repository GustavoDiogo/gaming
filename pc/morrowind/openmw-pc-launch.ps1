# Syncs mods + saves with Google Drive and launches OpenMW 0.51.0 on Windows PC.
# Wired into Steam's Morrowind launch options (via openmw-pc-launch.cmd) and Start Menu shortcut.
param(
    [switch]$SyncOnly
)

$ErrorActionPreference = "Continue"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Split-Path -Parent (Split-Path -Parent $here)
$sharedDir = Join-Path $repoRoot "mobile\droiddeck\morrowind"

$cfgDir = Join-Path ([Environment]::GetFolderPath("MyDocuments")) "My Games\OpenMW"
$savesDir = Join-Path $cfgDir "saves"
$logFile = Join-Path $cfgDir "openmw-pc-launch.log"
New-Item -ItemType Directory -Force $cfgDir, $savesDir | Out-Null

function Resolve-Python {
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe"
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { return $c }
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike "*WindowsApps*") { return $cmd.Source }
    throw "Python 3 not found. Install Python 3 (winget install Python.Python.3.13)."
}

function Resolve-OpenMW {
    $candidates = @(
        "C:\Program Files\OpenMW 0.51.0\openmw.exe",
        "C:\Program Files\OpenMW\openmw.exe",
        "C:\Games\OpenMW 0.51.0\openmw.exe"
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { return $c }
    }
    $found = Get-ChildItem "C:\Program Files" -Filter "OpenMW*" -Directory -ErrorAction SilentlyContinue |
        ForEach-Object { Join-Path $_.FullName "openmw.exe" } |
        Where-Object { Test-Path $_ } |
        Select-Object -First 1
    if ($found) { return $found }
    throw "OpenMW 0.51.0 not found. Install OpenMW-0.51.0-Windows-x64.exe."
}

$py = Resolve-Python
$driveRoot = if ($env:OPENMW_DRIVE_ROOT) { $env:OPENMW_DRIVE_ROOT } else { "G:\My Drive\Jogos\OpenMW" }
$mwData = if ($env:MW_DATA) { $env:MW_DATA } else { "C:\Program Files (x86)\Steam\steamapps\common\Morrowind\Data Files" }
$modsDir = if ($env:MODS_DIR) { $env:MODS_DIR } else { "C:\Games\OpenMW-Mods" }
$hudOverride = Join-Path $here "pc-hud-override"

$env:MW_DATA = $mwData
$env:OPENMW_CFG_DIR = $cfgDir
$env:MODS_IN = Join-Path $driveRoot "mods"
$env:MODS_DIR = $modsDir
$env:OPENMW_DELETE_ARCHIVES = "0"
$env:OPENMW_EXTRA_DATA_DIRS = $hudOverride
$env:OPENMW_PROFILE = "pc"
$env:OPENMW_SYNC_BACKEND = "local"
$env:OPENMW_SYNC_REMOTE = $driveRoot
$env:OPENMW_SYNC_DEVICE = "pc"
$env:OPENMW_SAVES_DIR = $savesDir

$ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
"=== openmw-pc-launch $ts ===" | Out-File -FilePath $logFile -Encoding utf8

function Run-Step($label, [string[]]$pyArgs) {
    "[$label]" | Out-File -FilePath $logFile -Append -Encoding utf8
    & $py @pyArgs 2>&1 | Out-File -FilePath $logFile -Append -Encoding utf8
    if ($LASTEXITCODE -ne 0) {
        "WARN: $label exited rc=$LASTEXITCODE" | Out-File -FilePath $logFile -Append -Encoding utf8
    }
}

if (Test-Path (Join-Path $driveRoot "mods")) {
    Run-Step "mods-sync" @((Join-Path $sharedDir "openmw-mods.py"), "sync")
} else {
    "WARN: Google Drive mods folder not mounted at $driveRoot\mods; using existing openmw.cfg" | Out-File -FilePath $logFile -Append -Encoding utf8
}

Run-Step "saves-pre-launch" @((Join-Path $sharedDir "openmw-sync.py"), "saves")
Run-Step "configs-pre-launch" @((Join-Path $sharedDir "openmw-sync.py"), "configs")

if ($SyncOnly) {
    exit 0
}

$openmwExe = Resolve-OpenMW
"Launching $openmwExe" | Out-File -FilePath $logFile -Append -Encoding utf8
$proc = Start-Process -FilePath $openmwExe -Wait -PassThru
"OpenMW exited rc=$($proc.ExitCode) $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" | Out-File -FilePath $logFile -Append -Encoding utf8

Run-Step "saves-post-exit" @((Join-Path $sharedDir "openmw-sync.py"), "saves")
Run-Step "configs-post-exit" @((Join-Path $sharedDir "openmw-sync.py"), "configs")
exit $proc.ExitCode
