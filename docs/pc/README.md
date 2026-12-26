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

## Alienware Command Center (AWCC) (2026-12-24, VERIFIED)

- **Version**: AWCC 6.14.4.0 (UI in pt-BR/en-US mix; auto-run enabled in `%LOCALAPPDATA%\Alienware\Alienware Command Center\Core\OrchestratorSettings.json`).
- **Always-Performance configuration**:
  - **Settings → Global Preset → Performance Preset Switch**: changed from `PER GAME` to `SYSTEM` (`Performance_GlobalPresetSettings_PerGame: false` in `%LOCALAPPDATA%\Alienware\Alienware Command Center\Core\UserSettings.json`) so AWCC keeps the same performance preset across all games and non-gaming tasks instead of reverting to Balanced outside games.
  - **Performance preset**: switched from `Equilibrado` (Balanced) to `Desempenho` (Performance) and confirmed the one-time **Aviso de Overclocking** dialog (`Performance_UI_IsHideWarningDialog: true`). Verified persisting as `Desempenho` after a full AWCC close and reopen, and reflected in Windows AC Power Mode overlay (`ded574b5-45a0-4f42-8737-46345c09c238`, Best Performance).
  - **Dashboard view**: switched the `Desempenho/Térmico` toggle to `Desempenho` (`Performance_UI_ShowThermalDashboard: false`).
  - **Overclocking control**: left at default (`Ativado` / Enabled) and TCC offset at `0°` (100 °C max).
  - **Note**: Windows Energy Saver overrides AWCC performance presets if turned on while unplugged.
- **Undo**: In AWCC, select `Equilibrado` (Balanced) on the **Performance** tab, toggle `Desempenho/Térmico` back to `Térmico` if desired, and under **Settings → Global Preset**, toggle **Performance Preset Switch** back to `PER GAME`.

## MSI Afterburner & RivaTuner Statistics Server (RTSS) (2026-12-26)

- **OSD metrics enabled** (`C:\Program Files (x86)\MSI Afterburner\Profiles\MSIAfterburner.cfg`): GPU1 temperature, CPU temperature, Framerate, Frametime (`OSDLayout=1`).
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
