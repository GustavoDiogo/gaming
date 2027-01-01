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

# 4. Install full-quality MOMW shaders.yaml (with brighter PC tuning)
$shSrc = Join-Path $modsDir "momw-post-processing-pack\00 RecommendedConfig\shaders.yaml"
$shDst = Join-Path $cfgDir "shaders.yaml"
if (Test-Path $shSrc) {
    $shContent = Get-Content $shSrc -Raw
    $shContent = $shContent -replace 'multiplier: 1\.79999995', 'multiplier: 1.2'
    $shContent = $shContent -replace 'neutral_point: 0\.25\r?\n    sensitivity: 0\.100000001\r?\n    max_exposure: 1\.60000002', "neutral_point: 0.38`n    sensitivity: 0.2`n    max_exposure: 2.4"
    $shContent = $shContent -replace 'uBrightness: 0\.5\r?\n    uContrast: 0\.5\r?\n    uGamma: 1', "uBrightness: 0.53`n    uContrast: 0.5`n    uGamma: 0.82"
    $existing = if (Test-Path $shDst) { Get-Content $shDst -Raw } else { "" }
    if ($existing -ne $shContent) {
        if (Test-Path $shDst) {
            Copy-Item $shDst "$shDst.bak-$(Get-Date -Format 'yyyyMMddHHmmss')"
        }
        Set-Content -Path $shDst -Value $shContent -NoNewline
        Write-Host "Installed brighter MOMW shaders.yaml"
    }
}

# 4b. Apply PC keyboard/mouse bindings in input_v3.xml (keeps all controller bindings intact):
#   1 (30) = ToggleWeapon, 2 (31) = ToggleSpell, E (8) = Activate, Space (44) = Jump,
#   I (12) = Inventory (frees Right Click for N'Garde Shield Defense),
#   V (25) = TogglePOV (frees Tab for Weapon Wheel); clears QuickKey1/QuickKey2 (1/2).
$inputXmlPath = Join-Path $cfgDir "input_v3.xml"
if (Test-Path $inputXmlPath) {
    [xml]$doc = Get-Content $inputXmlPath -Raw
    $keyMap = @{
        "3"  = "12"  # Inventory: Right Click -> I
        "9"  = "8"   # Activate: Space -> E
        "11" = "44"  # Jump: E -> Space
        "28" = "30"  # ToggleWeapon: F -> 1
        "29" = "31"  # ToggleSpell: R -> 2
        "30" = "25"  # TogglePOV: Tab -> V
        "31" = $null # QuickKey1: unbind 1
        "32" = $null # QuickKey2: unbind 2
    }
    $changedXml = $false
    foreach ($ctrl in $doc.Controller.Control) {
        $cname = $ctrl.GetAttribute("name")
        if (-not $keyMap.ContainsKey($cname)) { continue }
        $desired = $keyMap[$cname]
        $existingKeys = @($ctrl.SelectNodes("KeyBinder"))
        $existingMouse = @($ctrl.SelectNodes("MouseButtonBinder"))
        if ($cname -eq "3" -and $existingMouse.Count -gt 0) {
            foreach ($m in $existingMouse) { [void]$ctrl.RemoveChild($m); $changedXml = $true }
        }
        if ($null -eq $desired) {
            foreach ($k in $existingKeys) { [void]$ctrl.RemoveChild($k); $changedXml = $true }
        } elseif ($existingKeys.Count -eq 1 -and $existingKeys[0].GetAttribute("key") -eq $desired) {
            # already set
        } else {
            foreach ($k in $existingKeys) { [void]$ctrl.RemoveChild($k) }
            $kb = $doc.CreateElement("KeyBinder")
            $kb.SetAttribute("key", $desired)
            $kb.SetAttribute("direction", "INCREASE")
            [void]$ctrl.InsertBefore($kb, $ctrl.FirstChild)
            $changedXml = $true
        }
    }
    if ($changedXml) {
        Copy-Item $inputXmlPath "$inputXmlPath.bak-pcbindings-$(Get-Date -Format 'yyyyMMddHHmmss')"
        $doc.Save($inputXmlPath)
        Write-Host "Updated PC keybindings in $inputXmlPath"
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
