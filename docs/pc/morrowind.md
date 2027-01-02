# Morrowind (OpenMW 0.51.0) on Windows PC + Google Drive Cross-Device Sync

Steam app 22320 (GOTY, English), installed 2026-12-25 at `C:\Program Files (x86)\Steam\steamapps\common\Morrowind`,
played natively through **OpenMW 0.51.0** (`C:\Program Files\OpenMW 0.51.0\openmw.exe`, matching the
phone's `0.51.0` build so `.omwsave` files stay 100% two-way compatible; do **not** upgrade PC to
0.52 without upgrading the phone too).

## Architecture (PC ↔ Google Drive ↔ Phone)

Google Drive (`G:\My Drive\Jogos\OpenMW\` on PC, `gdrive:Jogos/OpenMW` on the phone) is the shared
source of truth for mods and saves, while graphics and HUD configs stay per-device:

| Folder / File | Synced? | Notes |
| --- | --- | --- |
| `Jogos/OpenMW/mods/` (`modlist.txt` + 180 `.zip` archives) | **Yes** | One `.zip` per mod (~180 files instead of ~80,000 loose files) so remote listing takes <1 s. |
| `Jogos/OpenMW/saves/<Character>/*.omwsave` | **Yes (bidirectional)** | Runs before launch and after exit on both devices. MD5-aware, never auto-deletes; if both devices edit the same save offline, newer wins and older is saved as `*.conflict-<device>-<timestamp>.omwsave`. |
| `Jogos/OpenMW/configs/` (`global_storage.bin` + `player_storage_shared.bin`) | **Yes (bidirectional, filtered)** | Syncs all Lua mod configs (gameplay, combat, audio, map notes, read books, NCG, AURA, QuickWheel, Books Enhanced, etc.) before launch and after exit (`openmw-sync.py configs`, added 2026-12-27). Strictly excludes device-only sections (`OMWInputBindings`, per-mod `*Keybinds`/`Input`/`Controller`/`Window` sections, `BetterBars_Shared`, `SettingsBetterBarsSize`, `UIToolkit:WindowData`, `*Arguments`, and the ~13.5 MB `QuestGuider`/`AdvancedWorldMap` local caches) so PC and phone never break each other's controls or HUD scale. |
| `settings.cfg`, `shaders.yaml`, `input_v3.xml` | **Per-device** | PC runs full RTX 3050 graphics (`settings pc` profile + unmodified MOMW `shaders.yaml`) and keyboard/mouse `input_v3.xml`; phone keeps lean Adreno 830 / low-RAM settings and gamepad controls. |
| `pc/morrowind/pc-hud-override/` | **PC-only data overlay** | Appended as the last `data=` line on PC (`OPENMW_EXTRA_DATA_DIRS`) with zero extra plugins so `.omwsave` plugin lists stay identical while PC gets larger HUD (`81×96` weapon/spell boxes, `180×180` minimap = `225×225` at 1.25× GUI scale, `32×32` spell effect icons, `21 px` BetterBars using independent `pcWindowPos` / `pcScaleV3` keys). |

## Files in this repo

- `pc/morrowind/openmw-pc-setup.ps1` — one-time/idempotent PC setup: imports `Morrowind.ini`, applies
  the `pc` RTX 3050 settings profile, extracts all Drive mod zips to `C:\Games\OpenMW-Mods\`,
  installs unmodified MOMW `shaders.yaml`, syncs saves, creates a Desktop shortcut, and optionally
  wires Steam's Morrowind Play button (`-WireSteam`, requires Steam closed).
- `pc/morrowind/openmw-pc-launch.ps1` + `openmw-pc-launch.cmd` — PC launch wrapper: runs
  `openmw-mods.py sync` directly against `G:\My Drive\Jogos\OpenMW\mods` (`OPENMW_DELETE_ARCHIVES=0`),
  pulls saves (`openmw-sync.py saves`), launches `openmw.exe`, and pushes saves back on exit.
  Log: `%USERPROFILE%\Documents\My Games\OpenMW\openmw-pc-launch.log`.
- `pc/morrowind/pc-hud-override/` — PC-only `openmw_hud.layout`, `scripts/BetterBars/effects.lua`,
  and `scripts/BetterBars/bb_p.lua`.
- Shared engine in `mobile/droiddeck/morrowind/`:
  - `openmw-mods.py` — cross-platform mod extractor and `openmw.cfg` / `settings.cfg` writer (`settings pc` vs `settings mobile`).
  - `openmw-sync.py` — cross-platform Drive sync (`local` backend on PC, pure-Python `gdrive` REST API v3 backend on the phone).

## PC Graphics Profile (`settings pc`) & PC Keybindings

Applied to `%USERPROFILE%\Documents\My Games\OpenMW\settings.cfg` (per-device, never synced
to the phone; Dell G15 5530 RTX 3050 6 GB + 64 GB RAM, **high quality tuned for 60+ FPS**):

- `[Shadows]`: enabled, 3× `2048` shadow maps, `4096.0` max distance, `compute scene bounds = bounds`, actor/object/player/indoor shadows on (`terrain shadows = false` to avoid doubling exterior shadow passes).
- `[Camera]`: `viewing distance = 32768.0` (4 cells), `small feature culling pixel size = 2.0`.
- `[Terrain]` & `[Groundcover]`: `object paging active grid = true`, `object paging min size = 0.02`, grass `density = 0.7`, `rendering distance = 6144.0`.
- `[Cells]`: full desktop preloading (`preload enabled = true`, cache `12..24`).
- `[Water]`: shader on, `refraction = true`, `reflection detail = 2` (sky + terrain + statics), `rtt size = 512`, `rain ripple detail = 2`.
- `[Shaders]` & `[Post Processing]`: `max lights = 8`, `anisotropy = 16`, `transparent postpass = false`, full MOMW chain including `ssao_hq,clouds,godrays,bloom_soft,hdr,war_adjustments` + unmodified `00 RecommendedConfig/shaders.yaml`.
- `[GUI]`: `controller menus = true` (works with both keyboard/mouse and controller), `scaling factor = 1.25`, `font size = 18`, `color topic enable = true` (highlights NPC-specific/quest dialogue topics in blue and grays out already-read topics).
- **Quest-giver overhead, map & quest-menu color coding:** `pc-hud-override/scripts/quest_guider_lite/questCategory.lua`, `questGiverTracking.lua`, `map/advWMapIntegration.lua`, `proximityTool/hudmHandler.lua`, `Scripts/Questman/uiComponents.lua`, and `scripts/quest_guider_lite/ui/customJournal/{base,questBox}.lua` color-code quest-giver `!` markers (overhead + Advanced World Map) AND quest menu titles (Questman + Quest Markers Plus journal): **Red** = Main Story (Morrowind / Tribunal / Bloodmoon), **Yellow** = Side Story / Guilds / Great Houses / Daedric, **Blue** = Delivery / Escort / Minor Errands / Trainers.
- `[Video]`: borderless fullscreen (`window mode = 1`), `vsync mode = 1`, `framerate limit = 120`, `antialiasing = 0` (MSAA disabled to prevent NVIDIA multisampled-FBO `FBO status = 0x0` / `GL_INVALID_OPERATION` freezes with post-processing).

### PC-Only Keybindings (`input_v3.xml` + `pc-hud-override` `pcBindingsV1`)

Per-device (never synced to the phone; all controller bindings stay intact):

| Key / Button | Action | Notes |
| --- | --- | --- |
| `1` | Toggle Weapon | Unbound from `QuickKey1` in `input_v3.xml` |
| `2` | Toggle Spell | Unbound from `QuickKey2` in `input_v3.xml` |
| `E` | Use / Activate & Open Container | Swapped with `Space` in `input_v3.xml`; QuickLoot PC-only `pcQuickLootV1` binds `E` to open full container (`R_DEPOSIT2=No`, `ALT_KEY=E`), `F` to quick-take, `R` to take all |
| `Space` | Jump | Swapped with `E` in `input_v3.xml` |
| `Tab` | Weapon Wheel (`TPA_QuickWheel_Open_Equipment`) | Set via one-time `pcBindingsV1` in `pc-hud-override/scripts/BetterBars/bb_p.lua`; Toggle POV moved to `V` |
| `Mouse 4` / `D-pad Down` | Spell Wheel (`TPA_QuickWheel_Open_Magic`) | `Mouse 4` via `pcBindingsV1`; `Controller D-pad Down` alt binding via `pcBindingsV3` (2026-12-27, **UNTESTED**) |
| `Mouse 5` | Potion Wheel (`TPA_QuickWheel_Open_Potion`) | Set via one-time `pcBindingsV2` |
| `Right Click` | Shield Defense (`N'Garde` Parry) | Set via one-time `pcBindingsV1`; Inventory moved to `I` in `input_v3.xml` |

## Adding, Updating, or Disabling Mods (Both Directions: PC ↔ Phone)

- **From PC → Phone:** Drop the mod archive (`.zip`/`.7z`/`.rar`) into `G:\My Drive\Jogos\OpenMW\mods\`
  and add/edit its line in `G:\My Drive\Jogos\OpenMW\mods\modlist.txt`. Next launch on PC extracts
  it into `C:\Games\OpenMW-Mods\`; next launch on the phone pulls the updated `modlist.txt` and only
  that archive (verified by MD5), extracts it, and deletes the temporary zip.
- **From Phone → PC:** Drop the mod archive (`.zip`/`.7z`/`.rar`) into `/sdcard/Download/morrowind-mods/`
  and (optionally) edit `/sdcard/Download/morrowind-mods/modlist.txt`. Next launch on the phone runs
  `openmw-sync.py mods`, which **pushes** the new/updated archive and `modlist.txt` up to Google Drive
  *before* `openmw-mods.py sync` extracts and cleans up the local archive; next launch on PC extracts it
  from `G:\My Drive\Jogos\OpenMW\mods\` automatically (7-Zip installed on PC for `.7z`/`.rar`).
- **Disable on both devices:** Set the mod's folder column to `off` in `modlist.txt` on either device
  (both PC and phone automatically prune its extracted folder on next launch).

## Verification Status (2026-12-25)

- **PC install & mod extraction — VERIFIED 2026-12-25:** OpenMW `0.51.0` installed at
  `C:\Program Files\OpenMW 0.51.0`; `openmw-pc-setup.ps1` extracted all **180 mods** from
  `G:\My Drive\Jogos\OpenMW\mods\` into `C:\Games\OpenMW-Mods\` (`231 data=` dirs with
  `pc-hud-override` last, `149 content=`, `16 groundcover=`, `11 fallback-archive=`, zero missing
  masters/errors) and installed unmodified MOMW `shaders.yaml`.
- **PC OpenMW launch & RTX 3050 renderer — VERIFIED 2026-12-25:** Launched via `openmw-pc-launch.ps1`;
  `openmw.log` confirmed `OpenMW version 0.51.0`, `NVIDIA GeForce RTX 3050 6GB Laptop GPU/PCIe/SSE2`
  (OpenGL 4.6.0), `shaders.yaml` loaded, all 149 content + 16 groundcover plugins loaded cleanly, and
  post-exit save sync ran (`307 file(s) checked, 0 pulled, 0 pushed, 0 conflict(s)`). In-game save
  load & desktop HUD visual check: **UNTESTED** (ready for first live PC play session).
- **Steam Play button & Desktop shortcut — VERIFIED 2026-12-25:** Desktop shortcut
  `Morrowind (OpenMW).lnk` created and Steam app 22320 Launch Options wired to
  `openmw-pc-launch.cmd %command%` (backup `localconfig.vdf.bak-openmw-*`).
- **RadiantChatter interior guard teleport fix (2026-12-26, UNTESTED):** `RadiantChatter V0.0.6 Beta`
  (`scripts/RadiantChatter/global.lua`) ran `restoreStationaryMerchants(cell)` on every `not isEligibleBaseNPC(actor)`
  in interiors, which accidentally matched guards and ordinators and teleported them back to `startingPosition`
  whenever they patrolled >85 units away. Patched `restoreStationaryMerchants` with an `isGuardNPC(actor)` check
  (`guard`/`ordinator` classes skipped) and repacked `G:\My Drive\Jogos\OpenMW\mods\RadiantChatter V0.0.6 Beta 61391.zip`
  with POSIX `/` paths so both PC and phone pull the fix automatically on next launch. Undo: restore
  `C:\Games\OpenMW-Mods\RadiantChatter V0.0.6 Beta 61391.zip.bak-guardfix-20261226` over the Drive zip.
- **trav's OpenMW Books Enhanced (2026-12-26, UNTESTED in-game; sync VERIFIED):** Downloaded
  `openmw-books-enhanced.zip` from Modding-OpenMW GitLab (`https://www.nexusmods.com/morrowind/mods/55333`)
  to `G:\My Drive\Jogos\OpenMW\mods\` and added `openmw-books-enhanced* | . | openmw_books_enhanced.omwscripts`
  to `modlist.txt` (synced to both PC and phone). Adds an already-read eye indicator on the crosshair
  for books/scrolls (enabled by default; configurable in **Options → Scripts → trav's OpenMW Books Enhanced**)
  plus modern scalable book/scroll UI, colored covers, and TR/PC newspaper layouts. Note: only books opened
  after installing the mod are tracked as read. Undo: set `openmw-books-enhanced*` to `off` in `modlist.txt`
  (and optionally remove `openmw-books-enhanced.zip` from `G:\My Drive\Jogos\OpenMW\mods\`).

- **Migration off OneDrive to local Documents — VERIFIED 2027-01-01:** After stopping OneDrive
  (switching Windows `Documents` from `%USERPROFILE%\OneDrive\Documentos` back to
  `%USERPROFILE%\Documents`), copied the locally readable `openmw.cfg` (560 `Morrowind.ini`
  fallbacks), `player_storage.bin` (53 MB), and `navmesh.db` (61 MB) into
  `%USERPROFILE%\Documents\My Games\OpenMW\`, re-ran `openmw-pc-setup.ps1` and
  `openmw-pc-launch.ps1 -SyncOnly` (restoring `settings.cfg`, MOMW `shaders.yaml`,
  `global_storage.bin`, all 459 saves from Google Drive, and the Desktop shortcut), then verified a
  clean OpenMW 0.51.0 boot/exit (`rc=0`, title screen reached) and re-applied PC keybindings in
  `input_v3.xml`. Backup of the pre-restore broken config kept at
  `%USERPROFILE%\Documents\My Games\OpenMW\openmw.cfg.bak-broken-20270101`.
- **Flow Animated Moveset Framework (2027-01-01, sync VERIFIED; in-game UNTESTED):** Downloaded
  `Flow 61074 1.4` (`https://www.nexusmods.com/morrowind/mods/61074`) to
  `G:\My Drive\Jogos\OpenMW\mods\`, added `Flow 61074* | Flow | FLOW_AMF.omwscripts` to
  `modlist.txt`, and set `Simple Climbing*` to `off` (Flow includes its own climbing, vaulting,
  wall-jump, landing roll, and airborne/falling animations for both humanoid and beast skeletons).
  Synced to PC (`openmw-pc-launch.ps1 -SyncOnly` extracted Flow, pruned Simple Climbing, and enabled
  `FLOW_AMF.omwscripts` in `openmw.cfg`). Undo: set `Flow 61074*` to `off` and restore
  `Simple Climbing* | SimpleClimbing | SimpleClimbing.omwaddon; SimpleClimbing.omwscripts` in
  `modlist.txt`.
- **PC brighter post-processing preset & borderless gamma fix (2027-01-01, UNTESTED in-game):**
  OpenMW's `[Video] gamma` slider uses SDL hardware display gamma (`SDL_SetWindowBrightness`),
  which Windows DWM ignores/resets on startup in Borderless Fullscreen (`window mode = 1`) even
  though the slider bar retains its saved number. Reset `[Video] gamma = 1.0` in `settings.cfg`
  and applied persistent in-shader gamma/brightness directly in
  `%USERPROFILE%\Documents\My Games\OpenMW\shaders.yaml` (and `openmw-pc-setup.ps1`, applied with
  OpenMW closed so OpenMW's on-exit `shaders.yaml` flush does not overwrite it):
  `hdr` (`neutral_point: 0.4`, `sensitivity: 0.2`, `max_exposure: 2.6`),
  `war_adjustments` (`uBrightness: 0.53`, `uGamma: 0.68`), and `ssao_hq` (`multiplier: 1.2`).
  Backups kept at `%USERPROFILE%\Documents\My Games\OpenMW\shaders.yaml.bak-gammafix-20270101`
  and `settings.cfg.bak-gammafix-20270101`.
  Undo: restore both `.bak-gammafix-20270101` files (with OpenMW closed).
- **Difficulty reset to default (2027-01-01, sync VERIFIED):** Set `DifficultyTweak*` to `off` in
  `modlist.txt` (synced to Google Drive and PC via `openmw-pc-launch.ps1 -SyncOnly`) so combat
  damage returns to vanilla/default `1.0x` taken / `1.0x` dealt (`settings.cfg` has no custom
  `difficulty` override). Undo: restore `DifficultyTweak* | . | DifficultyTweak.omwscripts` in
  `modlist.txt`.
- **PC OpenGL FBO / freeze fix (2027-01-01, UNTESTED in-game):** OpenMW 0.51.0 on RTX 3050
  (NVIDIA `621.47`) hit `RenderStage::drawInner(,) FBO status = 0x0` followed by 100k+
  `detected OpenGL error 'invalid operation'` warnings (`openmw-freeze.dmp` hang dumps, no crash
  exception) during focus switches with 2× MSAA + Post Processing enabled. Disabled hardware MSAA
  (`antialiasing = 0`) and raised `preload cell cache max` from `20` to `24` (silencing the
  preloader cache warning) in `%USERPROFILE%\Documents\My Games\OpenMW\settings.cfg` and the `pc`
  profile in `openmw-mods.py`. Backup: `settings.cfg.bak-fbofix-20270101`. Undo: restore
  `settings.cfg.bak-fbofix-20270101` (or set `antialiasing = 2` and `preload cell cache max = 20`).

## Undo

- Remove OpenMW 0.51.0 from Windows Apps / `C:\Program Files\OpenMW 0.51.0`, delete
  `C:\Games\OpenMW-Mods\`, Desktop shortcut `Morrowind (OpenMW).lnk`, and clear Steam app 22320
  Launch Options (or restore `localconfig.vdf.bak-openmw-*` with Steam closed).
- Remove `G:\My Drive\Jogos\OpenMW\` if you no longer want cloud sync.
