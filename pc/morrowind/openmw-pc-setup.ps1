# One-time (idempotent) OpenMW 0.51.0 setup on the Windows gaming PC.
# Imports Morrowind.ini, applies RTX 3050 desktop settings + full MOMW shaders.yaml,
# syncs mods & saves with Google Drive, and optionally wires Steam's Morrowind Play button.
param(
    [switch]$WireSteam
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Split-Path -Parent (Split-Path -Parent $here)
$sharedDir = Join-Path $repoRoot "mobile\droiddeck\morrowind"

$cfgDir = Join-Path ([Environment]::GetFolderPath("MyDocuments")) "My Games\OpenMW"
$savesDir = Join-Path $cfgDir "saves"
$mwRoot = "C:\Program Files (x86)\Steam\steamapps\common\Morrowind"
$mwData = Join-Path $mwRoot "Data Files"
$mwIni = Join-Path $mwRoot "Morrowind.ini"
$modsDir = "C:\Games\OpenMW-Mods"
$driveRoot = if ($env:OPENMW_DRIVE_ROOT) { $env:OPENMW_DRIVE_ROOT } else { "G:\My Drive\Jogos\OpenMW" }

New-Item -ItemType Directory -Force $cfgDir, $savesDir, $modsDir | Out-Null

$py = @(
    "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
    "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $py) { throw "Python 3 not found." }

$openmwDir = Get-ChildItem "C:\Program Files" -Filter "OpenMW*" -Directory -ErrorAction SilentlyContinue |
    Where-Object { Test-Path (Join-Path $_.FullName "openmw.exe") } |
    Select-Object -First 1 -ExpandProperty FullName
if (-not $openmwDir) { throw "OpenMW 0.51.0 not installed in C:\Program Files." }
Write-Host "OpenMW: $openmwDir"

if (-not (Test-Path (Join-Path $mwData "Morrowind.esm"))) {
    throw "Morrowind not installed at $mwData. Install Steam app 22320 first."
}

# 1. Import Morrowind.ini into openmw.cfg once
$cfgPath = Join-Path $cfgDir "openmw.cfg"
if (-not (Test-Path $cfgPath) -or (Get-Item $cfgPath).Length -eq 0) {
    $importer = Join-Path $openmwDir "openmw-iniimporter.exe"
    Write-Host "Importing Morrowind.ini..."
    & $importer -i $mwIni -c $cfgPath
} else {
    Write-Host "openmw.cfg already exists; keeping fallback lines."
}

# 2. Apply PC RTX 3050 settings.cfg
$env:MW_DATA = $mwData
$env:OPENMW_CFG_DIR = $cfgDir
$env:MODS_IN = Join-Path $driveRoot "mods"
$env:MODS_DIR = $modsDir
$env:OPENMW_DELETE_ARCHIVES = "0"
$env:OPENMW_EXTRA_DATA_DIRS = Join-Path $here "pc-hud-override"
$env:OPENMW_PROFILE = "pc"
$env:OPENMW_SYNC_BACKEND = "local"
$env:OPENMW_SYNC_REMOTE = $driveRoot
$env:OPENMW_SYNC_DEVICE = "pc"
$env:OPENMW_SAVES_DIR = $savesDir

& $py (Join-Path $sharedDir "openmw-mods.py") settings pc

# 3. Sync mods & saves with Google Drive
& $py (Join-Path $sharedDir "openmw-mods.py") sync
& $py (Join-Path $sharedDir "openmw-sync.py") saves

# 4. Install full-quality MOMW shaders.yaml (unmodified desktop preset)
$shSrc = Join-Path $modsDir "momw-post-processing-pack\00 RecommendedConfig\shaders.yaml"
$shDst = Join-Path $cfgDir "shaders.yaml"
if (Test-Path $shSrc) {
    if (-not (Test-Path $shDst) -or (Get-FileHash $shSrc).Hash -ne (Get-FileHash $shDst).Hash) {
        if (Test-Path $shDst) {
            Copy-Item $shDst "$shDst.bak-$(Get-Date -Format 'yyyyMMddHHmmss')"
        }
        Copy-Item $shSrc $shDst -Force
        Write-Host "Installed full-quality MOMW shaders.yaml"
    }
}

# 5. Create Desktop shortcut "Morrowind (OpenMW Synced)"
$desktop = [Environment]::GetFolderPath("Desktop")
$lnkPath = Join-Path $desktop "Morrowind (OpenMW).lnk"
$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut($lnkPath)
$sc.TargetPath = Join-Path $here "openmw-pc-launch.cmd"
$sc.WorkingDirectory = $here
$sc.IconLocation = (Join-Path $openmwDir "openmw.exe") + ",0"
$sc.Description = "Launch OpenMW 0.51.0 synced with Google Drive"
$sc.Save()
Write-Host "Desktop shortcut updated: $lnkPath"

# 6. Optionally wire Steam Morrowind (22320) launch options (requires Steam closed)
if ($WireSteam) {
    if (Get-Process steam -ErrorAction SilentlyContinue) {
        Write-Warning "Steam is running; close Steam and rerun with -WireSteam to set app 22320 launch options."
    } else {
        $vdfScript = Join-Path $repoRoot "mobile\droiddeck\steam-launch-options.py"
        $launchCmd = "`"$(Join-Path $here 'openmw-pc-launch.cmd')`""
        Get-ChildItem "C:\Program Files (x86)\Steam\userdata\*\config\localconfig.vdf" -ErrorAction SilentlyContinue | ForEach-Object {
            Copy-Item $_.FullName "$($_.FullName).bak-openmw-$(Get-Date -Format 'yyyyMMddHHmmss')"
            & $py $vdfScript $_.FullName 22320 $launchCmd
        }
    }
}

Write-Host "PC OpenMW 0.51.0 setup DONE."
