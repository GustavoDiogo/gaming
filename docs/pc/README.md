# PC gaming

Windows gaming laptop baseline and PC-side notes, following the same layout as mobile
(`pc/` for code when added, `docs/pc/` for context).

## Machine baseline (2026-12-22, VERIFIED)

- **Hardware**: Dell G15 5530, Intel Core i5-13450HX, NVIDIA GeForce RTX 3050 6GB Laptop GPU
  (+ Intel UHD integrated graphics), 64 GB RAM.
- **OS**: Windows 11 Home (Build 26300).
- **Gaming platforms & mod tools**:
  - Steam (`C:\Program Files (x86)\Steam`).
  - Vortex mod manager (`C:\Program Files\Black Tree Gaming Ltd\Vortex`).
- **Companion / dev tools on Windows**:
  - `git` 2.55 (Git Credential Manager).
  - `adb` 37.0.4 on `PATH` (via winget `Google.PlatformTools`) for phone diagnostics/installs.
  - Node.js / npm.
  - Python 3.13 (`winget install Python.Python.3.13`, 2026-12-25) and `rclone` 1.76.1 (`winget install Rclone.Rclone`, 2026-12-25).
  - OpenMW 0.51.0 (`C:\Program Files\OpenMW 0.51.0`, matching the phone's 0.51.0 build for two-way save compatibility; see `docs/pc/morrowind.md`).
  - Google Drive for Desktop mounted at `G:\My Drive`.

## Alienware Command Center (AWCC) (2026-12-29, VERIFIED)

- **All-users requirement**: This thermal and monitoring setup (AWCC custom fan curve + MSI Afterburner/RTSS temperature monitoring and auto-start) **must be active for every Windows user on the Dell G15** to avoid overheating/frying the CPU and GPU under load.
- **Version**: AWCC 6.14.4.0 (UI in pt-BR/en-US mix; auto-run enabled in `%LOCALAPPDATA%\Alienware\Alienware Command Center\Core\OrchestratorSettings.json`).
- **Always-Performance / Custom fan configuration**:
  - **Settings → Global Preset → Performance Preset Switch**: set to `SYSTEM` (`Performance_GlobalPresetSettings_PerGame: false` in `%LOCALAPPDATA%\Alienware\Alienware Command Center\Core\UserSettings.json`) so AWCC keeps the same preset across all games and non-gaming tasks instead of reverting to Balanced outside games.
  - **Active preset (2026-12-29, VERIFIED)**: `Personalizar` (Custom) mode active machine-wide in `C:\Program Files\Alienware\Alienware Command Center\Subsystems\Performance\SubAgent\SCSubAgent\OCControlService\OCControl.Service.Thermal.Data\Profile.json` (`active_profile: 00000000-0000-0000-0000-000000000001`, shared across all Windows users) with `acPreset: fast` and `isSameAsSystem: true`. Both CPU fan (`id: 50`) and GPU fan (`id: 51`) are in `curve` mode (~31–32% at 50 °C, ~53–54% at 70 °C, ~74–75% at 85 °C, ~98% at 100 °C).
  - **Dashboard view**: `Desempenho/Térmico` toggle set to `Desempenho` (`Performance_UI_ShowThermalDashboard: false`).
  - **Overclocking control**: `Ativado` (Enabled) and TCC offset at `0°` (100 °C max).
  - **Note**: Windows Energy Saver overrides AWCC performance presets if turned on while unplugged.
- **Undo**: In AWCC, select `Desempenho` (Performance) or `Equilibrado` (Balanced) on the **Performance** tab, toggle `Desempenho/Térmico` back to `Térmico` if desired, and under **Settings → Global Preset**, toggle **Performance Preset Switch** back to `PER GAME`.

## MSI Afterburner & RivaTuner Statistics Server (RTSS) (2026-12-29)

- **OSD & tray metrics enabled** (`C:\Program Files (x86)\MSI Afterburner\Profiles\MSIAfterburner.cfg`, shared machine-wide across all Windows users): GPU1 temperature (OSD + tray), CPU temperature (OSD + tray, max alarm 90 °C), Framerate (OSD) (`OSDLayout=1`).
- **Multi-user auto-start (`\MSIAfterburner` scheduled task, 2026-12-29)**:
  - Recreated `\MSIAfterburner` to match `\RTSS`: `GroupId=S-1-5-32-545` (`BUILTIN\Users`), `RunLevel=HighestAvailable`, unfiltered `LogonTrigger` (any Windows user logon), running `C:\Program Files (x86)\MSI Afterburner\MSIAfterburner.exe /s` with battery restrictions disabled.
  - **Why**: Saving settings in MSI Afterburner under another Windows user rebinds the `\MSIAfterburner` task to that single user, breaking auto-start (and therefore RTSS temperature OSD + tray temp icons) for other users. Keeping both `\RTSS` and `\MSIAfterburner` scoped to `BUILTIN\Users` ensures temperature monitoring runs on every user account on the Dell G15. Note: toggling **Start with Windows** inside MSI Afterburner again will overwrite the task back to a single user.
  - **Status**: `\MSIAfterburner` task (`Run As User: Users`) and live `MAHMSharedMemory` (`GPU1 temperature` + `CPU temperature` with OSD+tray flags `0x5`) **VERIFIED** (2026-12-29); logon auto-start across user switch **UNTESTED** until next logon.
  - **Undo**: Uncheck **Start with Windows** in MSI Afterburner or run `schtasks /delete /tn "MSIAfterburner" /f` elevated.
- **Upper-left OSD anchoring (`C:\Program Files (x86)\RivaTuner Statistics Server\Profiles\Global`)**:
  - Set `CoordinateSpace=1` (**Framebuffer**) with `PositionX=1`, `PositionY=1` (via `RTSSHooks64.dll` `SaveProfile`/`UpdateProfiles`).
  - **Why**: Default `CoordinateSpace=0` (**Viewport**) anchors `(1, 1)` to the last sub-viewport rendered in a frame, which in multi-viewport / OpenGL games (such as OpenMW) places the OSD in the left-middle of the screen instead of the upper-left corner.
  - **Status**: Config saved and live-reloaded in RTSS (**VERIFIED** in `Profiles\Global`, 2026-12-26); in-game visual placement **UNTESTED** (confirm on next game launch).
  - **Undo**: In RTSS **Global** profile, switch **On-Screen Display coordinate space** back from **Framebuffer** to **Viewport** (or delete `C:\Program Files (x86)\RivaTuner Statistics Server\Profiles\Global` to revert to `ProfileTemplates\Global`).

## Related things that live elsewhere

- Dedicated game servers (Pterodactyl on the home game-server node, e.g. Satisfactory) are
  documented and deployed from the homelab repo, not here.
- The Windows gaming PC sits behind the home OpenWrt VPN router. LAN game servers need an explicit
  firewall exception there (homelab repo).
- Remote desktop: a black screen in Jump Desktop was the client's Privacy Mode, not the PC.
