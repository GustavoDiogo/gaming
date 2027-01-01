# Morrowind on DroiDeck (OpenMW)

Steam app 22320 (GOTY, English), installed 2026-12-17 at `steamapps/common/Morrowind`. We play it
through **OpenMW 0.51**, a native arm64 engine inside DroiDeck's proot, not `Morrowind.exe` under
Proton. Code, install steps and how to add mods: `mobile/droiddeck/morrowind/README.md`.

## Status (2026-12-17)

- OpenMW 0.51.0 installed in the proot (`openmw`, `openmw-data`, `openmw-launcher`
  `0.51.0-1build1~dd2604.1`, plus 45 library packages from Ubuntu 26.04). VERIFIED
  2026-12-17 20:13 in desktop mode on DeX: intro videos, title music, main menu at ~58 fps
  (DroiDeck `[pacing]` 582 frames / 10 s). Renderer: `zink Vulkan 1.4 (Turnip Adreno 830)`, OpenGL
  4.6 compatibility. OpenMW logged `Detected game controller: Xbox 360 Controller` (DroiDeck's
  virtual pad; no physical controller was connected). Exit from the main menu was clean.
- **Steam's own Morrowind entry starts OpenMW** (set 2026-12-17 20:20 at the user's request): app
  22320 launch options `/root/openmw/openmw-launch.sh %command%` in `localconfig.vdf` (backup
  `localconfig.vdf.bak-openmw-<time>`, old options were empty). Steam passes the Proton command as
  arguments; the wrapper ignores them, so Proton never runs. VERIFIED 2026-12-17 20:33: user
  pressed Play in Gaming Mode on DeX, OpenMW started (Zink/Turnip), new-game intro at ~60 fps
  (600 frames / 10 s), controller seen as `Steam Virtual Gamepad` (Steam Input). Six harmless
  `ld.so ... gameoverlayrenderer.so ... cannot be preloaded` lines at the top of the launch log
  (Steam's x86 overlay libraries; OpenMW is arm64).
- A non-Steam shortcut "OpenMW (Morrowind)" also exists (`shortcuts.vdf`, backup
  `shortcuts.vdf.bak-openmw-*` when one existed). Same wrapper.
- **Mod set 2026-12-17 (user's Nexus picks + dependencies): 53 archives**, load order and options
  in `mobile/droiddeck/morrowind/modlist.txt` (the comments name every mod and why). Downloaded on
  the Mac (Nexus free tier, ~2.3 MB/s) and pushed to `/sdcard/Download/morrowind-mods` (4.9 GB;
  extracted 13 GB in `/root/games/morrowind-mods`). Dry run of the full list in an `ubuntu:26.04`
  container with 7zip + unrar: all folders and plugins found, no plugin with a missing master.
  INSTALLED on the phone 2026-12-17 21:50 via `openmw-setup.sh` in desktop-mode Konsole: 53 mods
  active. VERIFIED 21:51 in desktop mode: OpenMW loaded all 42 content files + 16 groundcover
  plugins with no errors, HD concept-art main menu shown; quit cleanly.
  - The proot's `unrar` is unrar-free: it fails on solid and newer RARs (Better Heads, Better
    Sounds patch). Setup now installs `7zip-rar` (multiverse) so 7-Zip extracts them. Undo:
    `apt-get remove 7zip-rar`.
  - Added dependencies: Better Bodies (Better Clothes/Armor/Heads), the 4 THE facepacks
    (the compilation's BSAs), OAAB_Data (Beautiful Cities), Tamriel_Data (Tamriel Rebuilt).
  - Not installed: MWSE (Windows engine extender; OpenMW has Lua), Better Dialogue Font and the
    main TrueType-fonts file (OpenMW 0.51 ships TrueType fonts), Morrowind Graphics Guide Shaders
    (MGE XE only), Accurate Attack (replaced by Better Balanced Combat, same change), Comes Alive's
    TR add-on (needs the 2015 `TR_Data.esm`).
  - Choices: Better Balanced Combat without its Extras module (magicka regen would double Fair
    Magicka Regen); Beautiful Cities default (no Waterworks), light options, Atlas/GitD/Remiros
    patches, PfP/Animated Morrowind (OpenMW)/GitD dormers/TR patches; Remiros grass from its
    OpenMW folder + TR plugins, BCOM's edited versions win by load order.
- **Second batch 2026-12-17 (user's Chrome tabs, 43 mods, mostly OpenMW Lua):** 38 installed +
  dependencies Max Yari's Script Services, Inventory Extender Redone + Controller UI Lite (+ its
  MWE tweaks), Advanced World Map (+ low-res textures), its Tracking add-on, ProximityTool,
  HUDMarkers. Dry run of the full set (97 archives, 94 active, 93 content + 16 grass, 16 GB
  extracted): no errors, no missing masters. INSTALLED on the phone 2026-12-17 22:38 (setup in
  desktop-mode Konsole); VERIFIED 22:39 in desktop mode: 94 content files loaded, no error or
  warning lines in the log, main menu shown, clean quit. In-game behaviour of the Lua mods:
  **UNTESTED** (they start with a game).
  - User choices: Inventory Extender Redone + Controller UI Lite (the original Inventory
    Extender does not work with controller menus; Make A Profit needs the original: not
    installed); Advanced World Map + Quest Markers Plus (not Dynamic Map / Horizontal Compass);
    Morrowind Animation Overhaul (Animation Compilation and Alternative Animation off).
  - Not installed: Best Friends Forever (needs OpenMW 0.52), Make A Profit, Dynamic Map,
    Horizontal Compass, Alternative Animation, original Inventory Extender.
  - Swaps: State-Based Magicka Regen replaces Fair Magicka Regen (its author: no two regen
    mods); Magic Rebalance and Fixes replaces Better Balanced Combat's Effects module (BBC keeps
    Base + Weapon Stats + TR modules); Better Clothes Definitive Edition replaces Better Clothes,
    More Better Clothes and the hands fix. Replaced archives stay, marked `off` in modlist.txt.
  - Known record conflict (OpenMW does not merge records): Unique Uniques loads last, so its new
    looks win, and 71 unique weapons keep pre-BBC stats, 34 items pre-MRF values.
  - Settings added: use additional anim sources, smooth animation transitions (animation mods),
    max composite geometry size 16 (Distant Landscapes), auto use object specular maps (GitD maps).
  - AURA is 1.26 GB (Nexus lists it as 0 MB). Two Nexus CDN links stalled at ~1 KB/s; fresh
    links from the same session downloaded at once.
- **Fixes after the first game, 2026-12-17 23:00**, INSTALLED 23:18 (desktop Konsole) and
  VERIFIED 23:20: launch log loads Morrowind, Tribunal, distant_seafloor_2.00.esm, Bloodmoon;
  95 mods, no error lines at startup, menu at the new GUI scale, badge 60 FPS. The DeX logical
  display id changes between sessions (6 -> 7): read it from `dumpsys window displays` before
  sending keys.
  - Distant Seafloor must load BEFORE Bloodmoon.esm (its page; otherwise Solstheim becomes
    seafloor). The user caught it. modlist syntax `before Bloodmoon.esm: X.esm`.
  - Load-order rules from every mod page applied: NPC Personality below the animation mods,
    Bullseye's GMSTs and Animated Lanterns' .omwaddon last.
  - Completionist logged `module not found: scripts.ZModUtils.UI`: Zerkish ModUtils (56795)
    added (its requirement hid in colour markup). A scan of all 1,168 Lua files' `require`s
    against the installed modules found no other gap.
  - GUI scaling factor 1.5, font size 18, subtitles on (user: HUD and text too small on DeX).
  - In-game, first session (Seyda Neen, census office): 40-60 fps, skin 37-38 °C. Lua errors
    seen once: Quest Markers Plus compass `cell` nil during load, NPC Personality "Object has no
    animation".
- **"Smooth and more modern" set, 2026-12-17 23:30** (user: Skyrim/Oblivion feel; all approved):
  Dynamic Camera (+ Immersive FPV's patch), N'Garde active block/parry (replaces Can't Touch This,
  per its author), Dynamic Reticle + Oblivion-style enemy bars, QuickLoot, Impact Effects,
  Natural Character Growth (no level-up menu), settings smooth movement + turn to movement
  direction. Voiced NPCs: Kezyma's Voices of Vvardenfell 0.4.1 (ships its own OpenMW 0.51
  script) + Voices of Vvardenfell Extended BSA + its script patch; the separate "OpenMW Voices of
  Vvardenfell patch" (54137) stays off (second voice player). Skipped: Animation Blending (its
  archive is MWSE-only; OpenMW blends natively with smooth animation transitions on).
  - Voice packs: 2.98 GB + 2.74 GB. Archive + extracted copy would need ~11.5 GB of the 13 GB
    free, so they go in as folders in the inbox (extracted on the Mac, used in place by the sync:
    one copy). Nexus free tier gave ~0.5-1 MB/s per file, about an hour.
  - Lua require scan over 1,249 files: the only unresolved requires are optional (pcall or
    vfs.fileExists guarded) or in NCG's developer tools folder.
  - INSTALLED 2026-12-17 23:28 (desktop Konsole): 103 mods, settings incl. smooth movement;
    test launch 23:29 clean (101 content files, no error lines, 59 FPS at the menu). The master
    check skipped N'Garde's ngardencgdescription.omwaddon (needs StatsWindow.ESP from Stats
    Window Extender, not installed then; see below).
  - Voices pushed 2026-12-18 ~00:30: main pack as a tar unpacked on the phone with the shell's
    tar (44,884 files, 3.3 GB, folders 00 Core, 01 Patch for Purists, 11 Skyrim Neloth,
    12 Almalexia), Extended as its 4 BSAs (3.3 GB). Phone free space after: 6.1 GB (98% used),
    the practical limit for more mods. Container dry run of the voice entries against the real
    files: 4 folders in place, 4 BSAs registered, one voice script. In-game voice playback:
    **UNTESTED** (DeX unplugged, phone asleep; applies at the next launch, no Konsole needed).
    2026-12-18 10:06 launch: the sync registered the 4 voice folders and the 4 Extended BSAs,
    no voice Lua errors.
  - **Missed dependency, fixed 2026-12-18:** NCG 3.1.3 *requires* Stats Window Extender
    (57727): its player script checks for `StatsWindow.omwscripts` + `StatsWindow.ESP` and,
    when either is missing, shows "install and enable the following plugins" and turns itself
    off. So NCG did nothing in the 10:06 session. Added before State-Based Magicka Regen (both
    NCG and SBMR use `I.StatsWindow`; its page: load it before the mods that use it), and
    N'Garde's ngardencgdescription.omwaddon is back on. Container dry run with the real
    archives: order StatsWindow.ESP, StatsWindow.omwscripts, SBMR, NCG, N'Garde + description,
    master check passed. Pushed to the inbox 10:10; applies at the next launch. With controller
    menus on, its window replacer stays off (one-time notice); the vanilla stats menu is used
    unless a toggle button is bound in its script settings. NCG working in game: **UNTESTED**.
- **Graphics (user asked for better graphics 2026-12-17; Layer 3 applied 2026-12-21):** layer 1
  settings (distant land, sky blending, radial/exponential fog, water shader with reflections,
  per-pixel shader lighting, normal/parallax/specular maps, soft particles, 16x anisotropy) and
  layer 2 mods (Distant Seafloor, Glow in the Dahrk + normal/specular maps, Landscape Retexture
  normal/parallax patch, Tamriel_Data normal maps). **Layer 3 applied 2026-12-21** (user asked for
  heavy modern/Skyrim-like overhaul):
  - **MOMW Post Processing Pack** (55 MB, from GitLab) pushed to `/sdcard/Download/morrowind-mods/`
    with all 5 shader folders (`01 XE-Shaders`, `02 OMWFX-Shaders`, `03 ZesterersVolumetricClouds`,
    `04 WareyaOpenMWShaders`, `07 ZesterersSSAO`) in `modlist.txt`, plus its tuned
    `00 RecommendedConfig/shaders.yaml` copied to `~/.config/openmw/shaders.yaml` (backup
    `shaders.yaml.bak-postproc-*`).
  - `SETTINGS` in `openmw-mods.py` updated (`settings.cfg.bak-*` backup created by setup):
    initially applied with 3× 2048 shadows, water refraction, and `ssao_hq` (**21–26 FPS**, `SKIN`
    **42.0 °C / Thermal Status 2**, 2026-12-22 00:04). Step-1 downgrade (2× 1024 shadows, no
    `ssao_hq`, kept terrain shadows + water refraction) dropped `SKIN` to **39.6–41.0 °C (Status 1)**
    but stayed at **22–24 FPS** (2026-12-22 00:11) due to multi-pass draw-call overhead. Step-2
    preset (1× `1024` shadow map, `2048` dist, `terrain shadows = false`, water `refraction = false`
    / `reflection detail = 1`, dropped `FollowerAA`) jumped FPS to **33.6 FPS** (`SKIN` 41.3 °C,
    2026-12-22 00:17) but bounced 1/2/3/4+ refreshes apart (stutter). Step-3 pacing fix
    **INSTALLED** 2026-12-22 00:19 via `openmw-setup.sh`: `framerate limit = 30` (exact 60 Hz
    half-rate), `object paging active grid = false`, and tuned `shaders.yaml` (`clouds`
    `sampling_quality: 2.0`, `cloud_detail: 2`, `mist_swirling: false`), which cut AP temp by ~10 °C
    to **52.4 °C** (`SKIN` 39.5 °C) and reached **26.5–30.3 FPS** (2026-12-22 00:22). Step-4
    (3-cell view, 1× `512` shadow map, sky-only water reflection, grass `0.35`, `godrays` `N: 25`)
    cooled AP further to **50.8 °C** (`SKIN` 39.2 °C) but still dipped **23–29 FPS** (00:28) due to
    the extra shadow scene-graph pass. Step-5 **INSTALLED** 2026-12-22 00:30 via `openmw-setup.sh`:
    `enable shadows = false` and `framerate limit = 60` while keeping all post-processing
    (volumetric clouds, godrays, bloom, HDR, color grading), per-pixel normal/parallax maps, water
    shader, distant land, and grass. In-game FPS/thermals: **UNTESTED**.
  - **HUD & UI sizing (2026-12-22):** `BigHUD.zip` in `/sdcard/Download/morrowind-mods/` (not in
    `modlist.txt`, auto-loads last with `mygui/openmw_hud.layout`, `MCA_AddWorldArt_Fix.esp`, and
    Lua patches) had `270×34` bars and a `240×240` minimap. Resized in place (halved, then bumped
    ~30% per user) to **`176×22`** health/magicka/fatigue/enemy bars and **`156×156`** minimap
    (pushed 00:03; auto-applied on relaunch). Also lowered `GUI` `scaling factor` (`1.5` → `1.25`)
    and `font size` (`18` → `15`) in `openmw-mods.py` (INSTALLED 2026-12-22 20:55 via
    `openmw-setup.sh`). Undo: restore `openmw-mods.py` / `settings.cfg.bak-*` or re-edit
    `mygui/openmw_hud.layout` in `BigHUD.zip`.
  - INSTALLED Layer 3 base 2026-12-21 23:56 via `openmw-setup.sh` in desktop Konsole (108 mods
    active). VERIFIED 23:57: OpenMW started cleanly at 59 FPS (SKIN 34.7 °C), loaded `shaders.yaml`
    and all 5 shader dirs with zero error lines in `openmw-launch.log`.
  - Undo Layer 3: restore `~/.config/openmw/settings.cfg.bak-*` and `shaders.yaml.bak-postproc-*`
    (or revert `openmw-mods.py` + rerun `openmw-setup.sh`, and remove `momw-post-processing-pack.zip`).
- Open-world gameplay with the full 108-mod set and physical gamepad in Gaming Mode: VERIFIED
  2026-12-22 (no crashes or Lua errors; Step-5 FPS/thermals with shadows off still **UNTESTED**).
- **2026-12-22 20:24 crash & Quick Stack Lua spam fix**:
  - OpenMW hit a native `SIGSEGV` (`signal 11`, address `0x4a`, `rc=137`) ~0.1 s after reloading a
    save in place inside `Balmora, Lucky Lockup` (not `lmkd`, not thermal: `SKIN` 37.8 °C / status
    0; saves copied normally). OpenMW wrote `/tmp/openmw-crash.log` inside the proot.
  - Updated `openmw-launch.sh` to copy `/tmp/openmw-crash.log` to `/sdcard/Download/openmw-crash.log`
    when present (INSTALLED 2026-12-22 20:55 via `openmw-setup.sh` in Desktop Mode).
  - `Quick Stack` (`Quick Stack-57077-1-2-1751920228.zip`, added 2026-12-22) threw 15,404 Lua
    errors in `scripts/QuickStack/actor.lua:65` (`I.AI.getActivePackage().type` without a nil
    check in an empty `onUpdate` loop, plus line 18). Patched `actor.lua` in place (backup
    `Quick Stack-57077-1-2-1751920228.zip.bak-nilguard-20261222` in `/sdcard/Download/morrowind-mods/`);
    `openmw-mods.py sync` auto-re-extracts on next launch. VERIFIED 2026-12-22 20:49: 0 Quick Stack
    `actor.lua` errors (`openmw.log` dropped from 5.4 MB to 643 KB). Undo: restore the
    `.bak-nilguard-20261222` file over the `.zip`.
  - **Repeat reload crashes (2026-12-22 20:49 & 21:00)**: Same pattern — died in `Balmora, Council Club` and
    reloaded a save in place into `Balmora, Council Club`. At 20:49, 0.35 s after `Loading cell`,
    OpenMW logged corrupted RefId errors (`Error in frame: Exterior ESM4 world is not found: Index:<garbage>`)
    every frame, then hit `SIGSEGV` (`signal 11`, address `0x4286d0b63fc4ae5c`, `rc=137`) 13 s
    later (not `lmkd`: 13.4 GB swap free; not thermal: `SKIN` 40.2 °C / status 1). At 21:00, after
    an earlier `__advWMap__temp__save__` reload and a second in-place reload into `Balmora, Council Club`,
    OpenMW hit `SIGSEGV` (`signal 11`, address `0x288`, `rc=137`) 0.17 s after `Loading cell`.
    `openmw-crash.log` confirmed `gdb` in proot has no symbols on the stripped binary, so `openmw.log`
    remains the main signal. Points to an OpenMW 0.51 use-after-free / null-deref on in-place
    interior save reload (confirmed again 2026-12-24 12:02 `SIGSEGV` addr `0x305f73736f6da7` =
    ASCII `moss_0` and 12:36 after 5 consecutive in-place reloads into `Akulakhan's Chamber`;
    zero mod Lua crashes, `SKIN` 37.6 °C, 13 GB swap free). Workaround: quit to Main Menu before
    reloading a save in the same interior.
- **Icon upgrades (2026-12-22)**: Pushed 3 conflict-free icon replacers to `/sdcard/Download/morrowind-mods/`
  and added them to `modlist.txt` after `Skyrim UI Overhaul*`: **Icon Modernization Project** (55003,
  merged `base` + `TamrielData` + `OAABData` 64×64 icons), **Vanilla Style HD Icons for Attributes and Skills**
  (54708, 256×256), and **ShulShagana's Magic Icon Replacer** (56183). Initial repack of 55003 with
  PowerShell `Compress-Archive` used `\` separators and was skipped by `openmw-mods.py` (`no data folder found`);
  rebuilt with `tar -a -cf` (POSIX `/` paths) and re-pushed. `Vanilla Style HD Icons` and `Magic Icon Replacer`
  VERIFIED loaded in `openmw-launch.log` (20:57); rebuilt `Icon Modernization Project` **UNTESTED** (applies
  next launch). Undo: remove the 3 archives from `/sdcard/Download/morrowind-mods/` and restore
  `modlist.txt.bak-icons-20261222`.
- **Animation overhaul expansion (2026-12-23)**: Pushed 8 archives (~50 MB total) to
  `/sdcard/Download/morrowind-mods/` and updated `modlist.txt` (backup `modlist.txt.bak-anim-20261223`)
  to layer on top of `Morrowind Animation Overhaul` (60253):
  - **Dirnae's Beast Animations** (42080, `Standard_Version`): Khajiit/Argonian movement (MAO skips beasts); loaded right after MAO.
  - **ReAnimation v3 - Complete** (52596, `00 Core` + `02 Thrown Weapon Projectiles Fix`; `ReAnimation_API.omwscripts`, `ReAnimation_v3.omwscripts`): 1st-person combat overhaul (needs MSS, already installed).
  - **ReAnimation Scraps 3rd Person** (60584, `ReAnimation_ThirdPerson.omwscripts`) + **ReAnimation 3rd Person Patch for MAO** (57633 optional): complementary 3rd-person weapon attacks after ReAnimation v3, patched so MAO keeps priority on conflicting locomotion/combat animations.
  - **Hit Reactions Animated v2 -- OpenMW** (56594, `HitReactionsAnimated.omwscripts`): hit flinches, staggers, and fake-ragdoll deaths (needs MSS).
  - **OpenMW Dynamic Animations** (57633, `Dynamic Animations.omwscripts`): NPC walk/idle variance and beast fixes.
  - **Flight Animated for OpenMW** (54500, `Flight.omwscripts`): custom levitation animations.
  - **OpenMW Animated Pickup and Shop Around** (54585, `Animated Pickup and Shop Around.omwscripts`): loaded after `QuickLoot` per its page.
  - All animation mods load before `NpcPersonality` per its load-order rule. VERIFIED 2026-12-23 in
    `openmw-launch.log` (all 8 extracted and loaded cleanly, 128 mods active, zero sync errors) and
    in-game by the user. Undo: remove the 8 archives from `/sdcard/Download/morrowind-mods/` and
    restore `modlist.txt.bak-anim-20261223`.
- **Combat AI, movement, dialogue, loot & music batch (2026-12-23)**: Pushed 6 new archives (~72 MB
  total; none previously installed) to `/sdcard/Download/morrowind-mods/` and updated `modlist.txt`
  (backup `modlist.txt.bak-extra-20261223`):
  - **Fresh Loot (OpenMW)** (56005, `00 Core`: `fresh-loot-restoration.omwaddon`, `fresh-loot.omwscripts`): loaded after `Unofficial Tamriel Rebuilt Spells` per its page; compatible with `QuickLoot`.
  - **Mercy: Combat AI Overhaul** (55064, `MercyCAO.omwscripts`): tactical enemy combat AI (needs MSS).
  - **Smooth first-person Sneak** (55241, `smooth_sneak.omwaddon`): smooth 1st-person crouch transition.
  - **S3maphore** (56836): set `off` in `modlist.txt` (2026-12-23) — `S3maphore.esp` requires
    `H3lp Yours3lf.esp` (`scripts.s3.clear`), so its `00 Core/scripts/omw/music/actor.lua` override
    spammed Lua errors on every actor in `openmw.log`.
  - **OpenMW Dynamic Actors** (54782, `Dynamic Actors.omwscripts`): unpaused dialogue camera & gestures; loaded BEFORE `OpenMW Dynamic Animations` per its page.
  - **Simple Climbing (OpenMW)** (61066, `SimpleClimbing`: `SimpleClimbing.omwaddon`, `SimpleClimbing.omwscripts`): ledge mantling/climbing (uses `use additional anim sources`, already on).
  - Skipped: **Watch the Skies** (48636) — MWSE-Lua only, not OpenMW.
  - **Toggle Sneak** (left-stick click stays sneaking): in OpenMW 0.49+, `[Input] toggle sneak`
    in `settings.cfg` is deprecated and moved to `storage.playerSection('SettingsOMWControls')`
    (`toggleSneak`). Pushed a tiny local Lua helper (`ToggleSneak.zip` -> `ToggleSneak.omwscripts`
    + `scripts/ToggleSneak/player.lua`) that sets `SettingsOMWControls.toggleSneak = true` once
    on launch (respects manual changes in **Options → Scripts → OpenMW Controls** afterward).
    Undo: toggle it off in-game under **Options → Scripts → OpenMW Controls** and remove
    `ToggleSneak.zip` from `/sdcard/Download/morrowind-mods/`.
  - Archive paths and plugins verified locally; in-game behaviour **UNTESTED** (auto-extracts on next
    launch). Undo: remove the 6 archives from `/sdcard/Download/morrowind-mods/` and restore
    `modlist.txt.bak-extra-20261223`.
- **Main menu, HUD & atmosphere/VFX polish (2026-12-23)**: Pushed 7 archives (~701 MB total) to
  `/sdcard/Download/morrowind-mods/` and updated `modlist.txt` (backup `modlist.txt.bak-polish-20261223`):
  - **inom - Main menu replacers - HD** (`47895`, `1 - Morndas sunrise at the residential district of Balmora - HD`) + **Intro remover** (`47895`): animated HD Balmora sunrise main menu loop (`Video/menu_background.bik`) and instant startup logo skip.
  - **Modernized HUD for OpenMW** (`54468`, `Modernized UI`: `modernizedui.omwscripts`): sleek animated scaling Health/Magicka/Fatigue bars with yellow drain trails and reworked enemy bar; explicitly listed `BigHUD*` before it in `modlist.txt` so `Modernized HUD`'s `openmw_hud.layout` wins and hides the old vanilla bars while keeping `BigHUD`'s `MCA_AddWorldArt_Fix.esp`.
  - **OpenMW Dynamic Ambient Visual Effects** (`55572`, `Dynamic Ambient Visual Effects.omwscripts`): candle smoke, lantern moths, tomb dust, and distant Red Mountain/Dwemer lightning (uses `OAAB_Data`).
  - **Magic VFX Retexture by Articus** (`47702`, `Magic VFX Retexture by Articus/Data Files`): HD animated spell VFX.
  - **Newer Starfields** (`55643`, `NewerStarfields/1`): HD night sky starfield (variant 1 of 26).
  - **Subtle Magic Glow** (`4468`, `faint`): tones down harsh vanilla enchantment sheen.
  - Archive paths and plugins verified locally; in-game behaviour **UNTESTED** (auto-extracts on next
    launch). Undo: remove the 7 archives from `/sdcard/Download/morrowind-mods/` and restore
    `modlist.txt.bak-polish-20261223`.
- **Provinces, creatures, Quick Wheel & S3maphore fix (2026-12-23)**: Pushed 6 archives (~209 MB total)
  to `/sdcard/Download/morrowind-mods/` and updated `modlist.txt` (backup `modlist.txt.bak-modern-20261223`):
  - **Project Cyrodiil** (`44922`, `00 Core`: `Cyr_Main.ESM`) & **Skyrim: Home of the Nords** (`44921`, `00 Data Files`: `Sky_Main.ESM`) — loaded after `Tamriel Rebuilt` (both use `Tamriel_Data.esm`).
  - **4thUnknown's Creatures** (`50137`, `CreaturesMeshes` + `CreaturesTexturesOpenMW`) — modern creature models with OpenMW normal maps.
  - **(OpenMW) Quick Wheel** (`59370`, `TPA_QuickWheel`: `TPA_QuickWheel.omwscripts`) — modern controller radial wheels for spells/potions/gear (by TPABOBAP, integrates with `UIToolkit` + `Magic Window Extender`).
  - **H3lp Yours3lf** (`56417`, `H3lp Yours3lf.esp`) — loaded in the Lua libraries section, allowing **S3maphore** (`56836`, `00 Core` + `02 Songbook of the North`) to be re-enabled cleanly.
  - Archive paths and plugins verified locally; in-game behaviour **UNTESTED** (auto-extracts on next
    launch; `Advanced World Map` will rebuild its map data once for Cyrodiil/Skyrim). Undo: remove
    the 6 archives from `/sdcard/Download/morrowind-mods/` and restore `modlist.txt.bak-modern-20261223`.
- **Mobile 3× HUD, RB+Select map trigger & Quest popup fix (2026-12-23)**:
  - Patched `Modernized HUD for OpenMW 0.49-54468-0-6-1734794142.zip` in place (backup
    `Modernized HUD for OpenMW 0.49-54468-0-6-1734794142.zip.bak-mobile3x-20261223` on phone) for
    mobile readability: tripled Lua Health/Magicka/Fatigue/Enemy bars (`barWidth` 12→34, length ×3,
    `textSize` 14→32 / 12→28; changed `tileV = true` → `false` in `bar.lua`/`ui.lua` on 2026-12-24
    after screenshot showed the 12 px bar texture tiling 3× vertically inside the 34 px bars),
    moved/hid vanilla `HealthFrame`/`MagickaFrame`/`FatigueFrame` offscreen (`-9999`) with
    `Visible=false`, scaled `openmw_hud.layout` (`MiniMapBox` 65→230×230, `WeapBox`/`SpellBox`
    36×42→90×105, `CellName`/`WeaponSpellName` `FontHeight` 36), and hid the hardcoded `16×16`
    vanilla `EffectBox` in favor of a new `Modernized UI/scripts/effects.lua` HUD widget rendering
    active effect icons at `60×60` in `66×66` framed cells (with 6 px gaps) to the left of the minimap.
  - **HD Spell/Status & Ring/Inventory icons + loading screens (2026-12-24)**:
    - Replaced `JRPG_status_effects_icons` (`47119`, `16×16`, set `off`) with **OpenMW Upscaled
      Inventory Icons** (`56159`, `Data Files`, 289 4× HD `Icons/s/` spell/status effect icons) and
      **Holy Divination (HD) Icons -OpenMW-** (`55273`, `FOMOD Packing/00 Core` + `05 Handmade
      Icons` + `02 Patches` for `01 BCOM`, `02 OAAB_Data`, `03 Tamriel_Data`, `09 Better Clothes
      Complete`; `128×128` hand-redrawn + upscaled rings, weapons, armor, clothing, and misc items).
    - Built and pushed `UniqueUniques_HD_Jewelry.zip` (loaded right after `Unique Uniques*`): maps
      all 163 `Unique Uniques` `icons/anu/uni/c/` ring/amulet icons to real hand-drawn `128×128`
      DXT1/DXT5 HD icons from Holy Divination (`00 Core`, `05 Handmade Icons`, `02 Patches/02
      OAAB_Data`, and `07 Unique Jewelry Redone` — updated 2026-12-24 to replace the 77 blurry 4×
      bicubic upscales, including `ring_engravedheal.dds` / `Engraved Ring of Healing`, backup
      `UniqueUniques_HD_Jewelry.zip.bak-upscaled-20261224`).
    - Shrunk `Modernized UI/scripts/effects.lua` status/magic icons by 25% (`ICON_SIZE` 60→45,
      `CELL_SIZE` 66→51, `GAP` 6→5).
    - Patched `Questman 1.6 59493...zip` (`Scripts/Questman/ui.lua`, backup
      `Questman 1.6 59493 1.6 2026-10-18T19-17Z 2G6yGb6v.zip.bak-dpad-20261224` on phone) with a
      `0.08 s` real-time debounce on `moveSelection(delta)` so OpenMW's `gamepadToGuiControl`
      (`UpArrow`/`DownArrow` → `onKeyPress`) and `onControllerButtonPress` (`DPadUp`/`DPadDown`)
      don't double-skip 2 quests per D-pad press. **UNTESTED** (applies next launch). Undo: restore
      the `.bak-dpad-20261224` archive, remove `UniqueUniques_HD_Jewelry.zip`, and revert `modlist.txt`.
    - Pushed **Skyrim Style Splash Screens with quotes** (`43429`, `Skyrim_Splash_Screens-43429-2-2.7z`,
      `2048×1024` 2:1 widescreen; replaces `LovelyLoadingScreens` + `HD Concept-art splash`, both set
      `off` in `modlist.txt`). OpenMW forces splash screens into 4:3 unless `[GUI] stretch menu
      background = true`, so added `("GUI", "stretch menu background", "true")` to `SETTINGS` in
      `openmw-mods.py` and pushed it to `/sdcard/Download/openmw-setup/` (**INSTALLED 2026-12-24
      12:41** via `openmw-setup.sh` in Desktop Konsole: `152 mod(s) active; openmw.cfg updated`,
      `DONE`; in-game check **UNTESTED**). Undo: set `stretch menu background = false`
      (or restore `settings.cfg.bak-*`), remove the new archives, and restore `modlist.txt`.
  - **Weapons & armors HD textures (2026-12-24)**: Pushed **Vurt's Armors and Weapons Retexture**
    (`54153`, `Vurt_Armor_and_Weapons_Retexture-54153-0-95.zip`, 728 textures) + **Normal Maps for
    OpenMW** (`Vurt_Armor_and_Weapons_Normal_Maps-54153-0-9c.zip`, 500 `_n.dds` normal maps, ~534 MB
    total) to `/sdcard/Download/morrowind-mods/` and added after `Ordo Arkitektora HQ*` in
    `modlist.txt` (pure texture replacers, compatible with `WeaponSheathing` and `ReAnimation v3`).
    **UNTESTED** (applies next launch). Undo: remove both `Vurt_Armor_and_Weapons_*` archives and
    revert `modlist.txt`.
  - **Difficulty Tweak Lua helper (2026-12-24; disabled 2027-01-01)**: Built and pushed `DifficultyTweak.zip`
    (`DifficultyTweak.omwscripts`, loaded right after `NGarde*`) using OpenMW 0.51's
    `I.Combat.addOnHitHandler` + `SettingsDifficultyTweak` global storage (`Options → Scripts →
    Difficulty Tweak`). Defaults to `0.80` damage taken (−20% health/fatigue) and `1.15` damage
    dealt (+15% health) so difficulty scales cleanly on top of `Better Balanced Combat`, `MercyCAO`,
    and `N'Garde`. Disabled (`off`) in `modlist.txt` on 2027-01-01 to restore default combat
    difficulty (`1.0x` taken / `1.0x` dealt). Undo: restore
    `DifficultyTweak* | . | DifficultyTweak.omwscripts` in `modlist.txt`.
  - **Mannequins for Sale v1.31 (2026-12-24)**: Downloaded ManaUser's `MannequinsForSale.zip`
    (from `hostx.me/morrowind/`, linked on Modding-OpenMW), pushed to
    `/sdcard/Download/morrowind-mods/`, and enabled `Mannequins for Sale.esp` (only; skips
    `Mannequins Resource.esp`) in `modlist.txt` (backup `modlist.txt.bak-mannequins-20261224` on
    phone). Adds a mannequin shop in Caldera near the Mages Guild for portable equippable
    armor/weapon mannequins. Masters verified (`Morrowind.esm`, `Bloodmoon.esm`); in-game
    behaviour **UNTESTED** (auto-extracts on next launch). Undo: remove `MannequinsForSale.zip`
    from `/sdcard/Download/morrowind-mods/` and restore `modlist.txt.bak-mannequins-20261224`.
  - Moved `BigHUD*` after `NpcPersonality*` (restoring its `InventoryCamera`, `ImmersiveRiding`,
    and `NpcPersonality` Lua patches that had been overridden when `BigHUD*` loaded earlier, fixing
    the `setCameraControlSuspended` error) with `Modernized HUD for OpenMW*` right after `BigHUD*`
    so the 3× `openmw_hud.layout` wins.
  - Extended `ToggleSneak.zip` (`scripts/ToggleSneak/player.lua`) to: (1) act as a non-double-toggling
    **RB/RT + Select** fallback calling `I.AdvancedWorldMap.toggleMapMenu()` (instead of external
    `openMapMenu(true)`), ensuring AWM's first-init dialog is skipped, enabling
    `input.gamepadControls = true`, `gamepadControlsBumperMode = true`, `leftStickMode = false`
    (Left Stick = cursor, Right Stick = pan, LB/RB = zoom), and calling
    `I.GamepadControls.setGamepadCursorActive(true)` whenever the map opens in `Journal` mode so
    the mouse cursor appears and buttons/pan/zoom respond, and
    (2) set `Settings:QGL:Journal`'s `journal.firstInitMenu = false` once so the mouse-only Quest
    Markers Plus first-init popup no longer blocks quest tracking. **UNTESTED** (applies next
    launch). Undo: restore the `.bak` archive and revert `modlist.txt`.

  - **Cell-transition crashes — root-cause diagnosis & 4-layer stability fix (2026-12-24)**:
    - **Primary cause (`lmkd` OOM kill on cell transitions, verified in `logcat` 2026-12-24 12:58:02):**
      1 s after `Loading cell Dagoth Ur, Inner Tower`, Samsung's `lmkd` reaped ~40 background apps
      and then killed foreground `com.droiddeck.launcher` (`oom_score_adj 0`, `SwapFree 5.01 GiB <
      5.12 GiB` kill line), taking OpenMW down without an exit log or `global_storage.bin` flush
      (which also forced `Advanced World Map` to repeat its 7 s full-world cell scan +
      `__advWMap__temp__save__` reload on the next launch, starting OpenMW at `3.72 GB` RSS +
      `1.12 GB` GPU and adding `+1.5 GB` swap across just 4 cell transitions). Driven by OpenMW
      0.51's desktop `[Cells]` defaults (`preload enabled = true`, `preload cell cache min = 12`,
      `max = 20`, `preload instances = true`, `cache expiry delay = 5`) plus 3-cell `viewing
      distance = 24576.0` (49 exterior cells) on top of 152 mods.
    - **Secondary script/engine bugs caught in the same audit:**
      1. `Modernized HUD for OpenMW` had a severe high-HP boss crash: `settings.lua` defaulted
         `LengthCap = 5000` (×3 mobile multiplier = **15,000 px** wide bar!) with `tileH = true`
         on a 1×1 `"white"` background and tiny bar strips, plus `drawSegments()` setting `size =
         0` on `tileH = true` when `base / barLength > 1.2`. Any high-HP boss (Heart of Lorkhan,
         Dagoth Ur/Irvyn/Gilvoth/Muthes) caused MyGUI to tile tens of thousands of quads per frame
         (`std::bad_alloc` / `lmkd` OOM / `SIGSEGV`). It also attached `scripts/combat.lua`
         (`onUpdate` every frame) to every NPC/creature, passed hex RefNums to
         `table.insert(listOfEnemies, id, enemy)` (`ui.lua:697`), and read `target.object.cell`
         without `:isValid()` (`ui.lua:666`). (`Dynamic Reticle` already draws clamped 180° shader
         enemy arcs safely.)
      2. `OpenMW Dynamic Ambient Visual Effects` (`scripts/DynamicVisuals/player.lua:98`) called
         `anim.removeVfx(self, "AttachDust")` without `anim.hasAnimation(self)`, logging
         `Error in DelayedAction removeVfxAction: Object has no animation` after cell transitions.
      3. `openmw-launch.sh` never cleared `/tmp/openmw-crash.log` before launch, so an old crash
         log got re-copied with a fresh timestamp on later runs.
    - **Applied fixes (2026-12-24):**
      1. Updated `SETTINGS` in `openmw-mods.py` and pushed to `/sdcard/Download/openmw-setup/`:
         `[Cells]` `preload enabled = false`, `preload instances/doors/exterior grid/fast travel =
         false`, `preload cell cache min = 1`, `max = 2`, `preload cell expiry delay = 1.0`,
         `cache expiry delay = 1.0`; `[Camera]` `viewing distance = 16384.0` (2 cells, 25 vs 49
         exterior cells), `small feature culling = true`, `pixel size = 4.0`; `[Water]` `rtt size
         = 256`; `[Lua]` `gc steps per frame = 250`; `[Physics]` `async num threads = 1`.
      2. Updated `openmw-launch.sh` (and pushed to `/sdcard/Download/openmw-setup/`) to `rm -f
         /tmp/openmw-crash.log` before launch and log `SwapFree`/`MemAvailable` before & after.
         Needs `bash /sdcard/Download/openmw-setup/openmw-setup.sh` in Desktop Mode Konsole (Steam
         closed) to apply to `/root/openmw/` and `~/.config/openmw/settings.cfg`.
      3. Patched `Modernized HUD for OpenMW` in `/sdcard/Download/morrowind-mods/` (backup
         `*.bak-combatfix-20261224`): kept the enemy health bar enabled per user request, but
         eliminated all crash & lag vectors — set `tileH = false` on bar layers in
         `bar.lua`/`ui.lua` (1 quad instead of thousands), hard-capped bar length to `600 px` in
         `ui.lua` (`LengthCap` default `5000` → `200` in `settings.lua`), guarded `drawSegments()`
         against `size < 4` / `0`-width tiling, added early return on `stat.base < 1`, fixed
         `listOfEnemies[id] = enemy` + `:isValid()` cleanup in `ui.lua`, and throttled
         `scripts/combat.lua` to `10 Hz` with `onInactive` cleanup. Auto-extracts on next launch.
      4. Patched `OpenMW Dynamic Ambient Visual Effects` in `/sdcard/Download/morrowind-mods/`
         (backup `*.bak-vfxguard-20261224`): added `if not anim.hasAnimation(self) then dust.active
         = false; return end` in `scripts/DynamicVisuals/player.lua`. Auto-extracts on next launch.
    - Status: **INSTALLED 2026-12-24 13:22** via `openmw-setup.sh` in Desktop Konsole (`settings.cfg`
      updated, `openmw-launch.sh` installed, `UniqueUniques_HD_Jewelry.zip`, `Modernized HUD`, and
      `Dynamic Ambient Visual Effects` re-extracted cleanly; 153 mods active, `DONE`); in-game
      stability **UNTESTED**. Undo: restore `settings.cfg.bak-*`, revert
      `openmw-mods.py`/`openmw-launch.sh` and rerun `openmw-setup.sh`, and restore
      `*.bak-combatfix-20261224` and `*.bak-vfxguard-20261224` over the two `.zip`s.
- **Gameplay Lua + textures/meshes expansion (2026-12-25)**: Pushed 22 archives (~500 MB total;
  19 GB still free on `/sdcard`) to `/sdcard/Download/morrowind-mods/` and updated `modlist.txt`
  (backup `modlist.txt.bak-visuals-20261225` on phone):
  - **Gameplay / Lua (3):** **RadiantChatter V0.0.6 Beta** (`61391`, `RadiantChatter.omwscripts`;
    skipped bundled voice pack since Voices of Vvardenfell is already installed), **Pickpocket
    Overhaul for QuickLoot** (`56596`, `QL_Pickpocket`, loaded right after `QuickLoot`), and
    **SpellHud** (`60595`, `SpellHud.omwscripts`).
  - **Normal maps & architecture (7):** **Morrowind AIO normalmaps for OpenMW** (`48672`, 73 MB,
    loaded right after `MET` so specialized normal maps win), **Hlaalu Arkitektora Vol. 2 HQ** +
    **ATLAS HQ** (`46246`), **Redoran Arkitektora Vol. 2 HQ** + **Ald Skar HD** + **ATLAS HQ**
    (`46235`), **Telvanni Arkitektora HQ** + **Missed texture** (`43530`), and **Daedric Ruins
    Arkitektora HQ** (`43486`, renamed `Daedric Ruins Arkitektora HQ-43486-1-0.zip` on phone so it
    does not collide with `HQ Textures*` for Shacks/Docks/Ships). Both `ATLAS HQ` packs load after
    `Project*Atlas*`.
  - **Trees (3, mesh/texture replacers only — no ESPs so BCOM/Remiros grass-safe):** **Remiros'
    Ascadian Isles Trees 2 - Vanilla** (`45779`), **Vurt's Bitter Coast Trees** (`35080`, renamed
    `Vurt Bitter Coast Trees-35080-0-9.rar`), and **Vurt's Grazelands Trees** (`35368`, `Data Files`
    only).
  - **Meshes, clutter, sky & VFX (9):** **Dwemer Mesh Improvement** (`43101`), **Properly Smoothed
    Meshes** (`46747`, `00 Core; 01 Optional Textures`), **Better Kegstands** (`37708`), **Better
    Tapestries and Rugs** (`54275`), **Book Jackets Complete Collection HD** (`55402`, `00 Core`,
    `book-jackets.esp`, loaded before `Unique Uniques`), **The Lunar Lorkhan** (`53256`, `00 Core;
    01 Masser 2k`), and **They Bleed** (`60272`, `TheyBleed.omwscripts`, after `The Combat Juice`,
    uses MSS).
  - Skipped: **Enlightened Flames** (`48816`) — requires MWSE (`00 Core - Vertical System`) to swap
    meshes; its `r0` assets are unused in OpenMW without a separate patch.
  - Archive layouts and plugin paths verified locally; auto-extracts on next launch, in-game
    behaviour **UNTESTED**. Undo: remove the 22 archives from `/sdcard/Download/morrowind-mods/`
    and restore `modlist.txt.bak-visuals-20261225`.
- **Inbox cleanup & delete-after-extract (2026-12-25):** Removed 9 disabled (`off`) mod archives
  and 11 older `.bak-*` files from `/sdcard/Download/morrowind-mods/` (~170 MB freed; kept
  `modlist.txt.bak-visuals-20261225`). Updated `openmw-mods.py` (`DELETE_ARCHIVES = True`,
  override with `OPENMW_DELETE_ARCHIVES=0`) so `sync` reuses already-extracted dirs in
  `/root/games/morrowind-mods/` (matching against the original archive name in `.openmw-mods-source`)
  and deletes each inbox archive (`.zip`/`.7z`/`.rar`) once cleanly extracted and resolved (never
  deleting broken/unresolved archives or in-place folders like Voices of Vvardenfell). To disable
  and prune a mod later, set it to `off` in `modlist.txt`. Pushed to `/sdcard/Download/openmw-setup/openmw-mods.py`
  and **INSTALLED & VERIFIED 2026-12-25** via `openmw-setup.sh` in Desktop Mode Konsole (`176 mod(s)
  active`, `DONE`, all inbox archives auto-deleted after extraction, Voices folders untouched,
  `/sdcard` free space `19 GB -> 24 GB`). Narrowed `QuickLoot*` to `QuickLoot 54950*` in `modlist.txt`
  after the log caught it matching `QuickLoot - Pickpocket` first. Undo: revert `openmw-mods.py`
  (or run with `OPENMW_DELETE_ARCHIVES=0`) and rerun `openmw-setup.sh`.
- **Modernized HUD huge enemy bar fix (2026-12-25):** Root cause found in `Modernized UI/scripts/helpers.lua`
  — `smoothstep(a, b, t)` did not clamp `t` to `[0, 1]`. Because `ui.lua` called
  `smoothstep(d.borderLerp, length, dt * 48)`, any frame below 48 FPS (`dt * 48 > 1`) or brief lag
  spike made `ft = t*t*(3 - 2*t)` go negative and diverged `d.borderLerp` exponentially across the
  screen (even on a Level 2 Rat). Patched `helpers.lua` to clamp `t` to `[0, 1]` and patched `ui.lua`
  to clamp `length`, `borderLerp`, foreground, and yellow remainder fractions (capping enemy bar width
  at `420 px` and player bars at `600 px`). Repacked and pushed `Modernized HUD for OpenMW
  0.49-54468-0-6-1734794142.zip` (backup `*.bak-smoothstep-20261225` on phone); auto-re-extracts on
  next launch (**UNTESTED**). Undo: restore the `.bak-smoothstep-20261225` archive over the `.zip`.
- **Better Bars + Floating Healthbars, Eating Habits & Dynamic Footsteps (2026-12-25):** User
  found `Modernized HUD`'s status bars ugly, so set `Modernized HUD for OpenMW*` to `off` (pruned
  automatically on next launch) and pushed 4 lightweight OpenMW Lua archives (~2.6 MB total) to
  `/sdcard/Download/morrowind-mods/` + updated `modlist.txt`:
  - **Better Bars** (`54951`, `BetterBars`: `BetterBars.omwscripts`) + **Floating Healthbars**
    (`54954`, `FloatingHealthbars`: `FloatingHealthbars.omwscripts`) — loaded right after `BigHUD*`
    so `BetterBars`'s `openmw_hud.layout` hides the vanilla bars cleanly. Patched `BetterBars` for
    mobile sizing (2026-12-25): ported our mobile `openmw_hud.layout` (`90×105` Weapon/Spell boxes,
    `230×230` minimap, `36 pt` CellName/WeaponSpellName) and `effects.lua` (`45×45` HD active spell
    status icons) into `BetterBars`, shifted bar X offset (`94 → 214`) to sit cleanly next to the
    larger Weapon/Spell boxes, and added a one-time `mobileScaleV1` migration setting `THICKNESS=28`,
    `SPACING=6`, `LENGTH_MULT=2.2`, `MAX_LENGTH=500`, `LENGTH_EQUALIZER=0.65` (still editable in
    **Options → Scripts → BetterBars**), added a one-time `mobileBindingsV1` migration binding
    `TPA QuickWheel` to **D-pad Up** (Weapon Wheel), **D-pad Down** (Spell Wheel), and **D-pad
    Left** (Potion Wheel), added `mobileBindingsV2` (2026-12-27, **UNTESTED**, applies next launch
    via Google Drive sync) to clear any conflicting D-pad Down wheel bindings (e.g. Favorites/Omni)
    and enforce **D-pad Down → `TPA_QuickWheel_Open_Magic`** (all spells by category, matching PC's
    `Mouse 4`), and added an empty `modernizedui.omwscripts` stub inside
    `BetterBars` so loading older saves never prompts about missing `modernizedui.omwscripts`.
    Auto-re-extracts on next launch.
  - **Eating Habits** (`59350`, `Eating Habits.omwscripts`) — loaded after `Daily Chores` and before
    `NpcPersonality`.
  - **Maxar's Dynamic Footsteps Sounds** (`55364`, `MaxarFootsteps.omwaddon; MaxarFootsteps.omwscripts`)
    — loaded after `S3maphore`.
  - Auto-extracts and cleans up its inbox zips on next launch; in-game behaviour **UNTESTED**.
    Undo: set the 4 mods to `off` in `modlist.txt` (and re-enable `Modernized HUD` if desired).
- **Controller Quick Select Wheel (2026-12-25):** Pushed **Controller Quick Select Wheel** (`61327`,
  33 KB, `ControllerQuickSelectWheel.omwscripts`) to `/sdcard/Download/morrowind-mods/` and added
  after `TPA QuickWheel*` in `modlist.txt` so the user can pin any favorite weapons, armor, potions,
  or spells directly from inventory onto gamepad radial wheel slots (up to 48 slots across pages,
  slow-mo/paused/unpaused modes). Auto-extracts and cleans up its inbox zip on next launch;
  in-game behaviour **UNTESTED**. Undo: set `Controller Quick Select Wheel*` to `off` in `modlist.txt`.
- **Google Drive cross-device sync with PC (2026-12-25):** Added `mobile/droiddeck/morrowind/openmw-sync.py`
  and wired it into `openmw-launch.sh` + `openmw-setup.sh` so the phone syncs `modlist.txt`, active
  mod archives, and `.omwsave` files directly with Google Drive (`gdrive:Jogos/OpenMW`) from anywhere
  (see `docs/pc/morrowind.md` for the PC counterpart):
  - **Why pure-Python Google Drive REST API v3 (`OPENMW_SYNC_BACKEND=gdrive`) instead of `rclone`:**
    DroiDeck's proot intercepts glibc `getaddrinfo` (so Python/curl/Steam resolve DNS via Android's
    resolver), while `/etc/resolv.conf` is a stub pointing to `127.0.0.1`. Static Go `rclone`
    binaries (`CGO_ENABLED=0`) ignore glibc DNS and fail with `dial tcp: lookup www.googleapis.com
    on 127.0.0.1:53: connection refused` (FAILED/DEAD 2026-12-25). Writing a stdlib Python 3
    `GoogleDriveBackend` inside `openmw-sync.py` (reading the private OAuth token from
    `/root/.config/rclone/rclone.conf`, `chmod 600`, personal Google Cloud Desktop OAuth client
    set to In Production so refresh tokens do not expire) uses native Android DNS, requires zero
    extra binaries, preserves exact `modifiedTime`, and uses Drive `md5Checksum` to avoid false
    conflicts or re-downloads when timestamps shift.
  - **Launch flow (`openmw-launch.sh`):** before launch, runs `openmw-sync.py mods` (bidirectional
    `modlist.txt` sync; pushes any new/updated active mod archives dropped in
    `/sdcard/Download/morrowind-mods/` up to Google Drive before extraction; pulls missing/MD5-changed
    active mod archives from Drive; skips `off` mods) → `openmw-mods.py sync` (extracts and deletes
    downloaded/pushed zips) → `openmw-sync.py saves` (bidirectional newest-wins with
    `.conflict-phone-*` preservation if both devices edited the same save offline) →
    `openmw-sync.py configs` (2026-12-27: bidirectional section-level Lua mod config sync for
    `global_storage.bin` + filtered `player_storage.bin`, excluding video/graphics `settings.cfg`,
    `shaders.yaml`, `input_v3.xml`, `OMWInputBindings`, per-device keybind/HUD/window sections,
    `*Arguments`, and the 13.5 MB local map/quest caches; skips safely on unknown binary tags).
    After exit, copies saves to `/sdcard/Download/openmw-saves/` and runs `openmw-sync.py saves`
    and `openmw-sync.py configs` to push changes to Drive. Offline launches time out cleanly and
    proceed with local mods/saves/configs. Updated scripts installed in `/root/openmw/` and
    **VERIFIED 2026-12-27** live on phone (`openmw-sync.py configs` pulled `global_storage.bin`
    10.9 KB + `player_storage_shared.bin` 51.1 KB from Google Drive and merged cleanly with
    `rc=0`, preserving local keybind/HUD/cache sections and writing `.bak-sync` backups).
  - **Initial migration & verification (2026-12-25, VERIFIED):** Packed all 180 active mods (including
    Voices of Vvardenfell packs and local custom patches/mods) + `modlist.txt` into
    `G:\My Drive\Jogos\OpenMW\mods\` (20.8 GB across 181 files) and seeded
    `/root/.config/openmw/.openmw-mods-sync.json` with all 180 MD5 hashes. Live phone test of
    `openmw-sync.py mods` against Google Drive API v3 returned
    `mods sync done: 0 downloaded, 180 already up to date/off` in <2 s; live `openmw-sync.py saves`
    pushed remaining saves to Drive cleanly and PC pulled all 307 saves with 0 conflicts. In-game
    launch through Steam Gaming Mode with Drive sync enabled: **UNTESTED** (applies next launch).
  - **Undo:** `touch /sdcard/Download/morrowind-mods/drive.off` to skip Drive sync for one launch,
    or delete `/root/.config/rclone/rclone.conf` inside the proot to disable Drive sync permanently.

## Why OpenMW and not Vortex + Morrowind.exe

- Vortex is Windows-only (Electron + .NET). In DroiDeck it would run under Proton plus x86
  emulation, in the same RAM that Android's memory killer already polices (see `gta-iv.md`).
  Nexus announced SteamOS support for Vortex in 2026-01; not shipped as of 2026-12.
- `Morrowind.exe` has no real controller support (only Steam Input key mapping).
  OpenMW 0.50+ has gamepad controls and controller menus (`[GUI] controller menus = true`).
- OpenMW loads most Morrowind mods. Not mods that need MWSE or MGE XE (Windows engine
  extensions); OpenMW has its own Lua mods instead.

## Getting OpenMW 0.51 onto Ubuntu 26.04

- Ubuntu 26.04 (DroiDeck's proot) ships OpenMW **0.49**: no gamepad menus.
- Ubuntu 26.10's 0.51 binaries need glibc 2.44 and ~80 newer core packages: installing them would
  upgrade DroiDeck's userland (its Mesa is a `+droiddeck` build). DEAD, do not mix releases.
- Working route: rebuild 26.10's source package against 26.04 on the Mac (Docker, arm64 native),
  `mobile/droiddeck/morrowind/build-openmw.sh`. Needs `JOBS<=4` with an 8 GB Docker VM: 10 jobs
  OOM-killed the compiler on the Lua binding files (2026-12-17). ~20 min. The packages need only
  26.04 libraries (`libc6 >= 2.43`); a clean `ubuntu:26.04` container installed them without
  upgrading glibc before they went to the phone.
- Binaries are in `/usr/games` (not on root's PATH in the proot): `openmw`,
  `openmw-iniimporter`, `openmw-launcher`, `openmw-wizard`.

## How it is wired

- `openmw-setup.sh` (once, Konsole, Steam closed): installs the `.deb`s, copies the scripts to
  `/root/openmw/`, imports `Morrowind.ini` into `~/.config/openmw/openmw.cfg` (fallback values),
  sets settings, syncs mods, adds the Steam shortcut. Log `/sdcard/Download/openmw-setup.log`.
- `openmw-launch.sh` (Morrowind's launch options and the shortcut): mod sync, then `/usr/games/openmw`, then copies saves to
  `/sdcard/Download/openmw-saves/` and the engine log to `/sdcard/Download/openmw.log`. Its own
  log: `/sdcard/Download/openmw-launch.log`. Sets `MESA_LOADER_DRIVER_OVERRIDE`/`GALLIUM_DRIVER=zink`
  only if the session didn't (desktop mode already does).
- Settings written to `~/.config/openmw/settings.cfg` (backup `settings.cfg.bak-*` when changed):
  `[GUI] controller menus = true`, `[Input] enable controller = true`, `[Video] window mode = 1`
  (windowed fullscreen), `minimize on focus loss = false`, `framerate limit = 60`. Defaults already
  suit the phone: shadows off, distant terrain off, graphic herbalism on, water shader off.
- `openmw.cfg`'s `data=`, `content=`, `fallback-archive=` lines are rewritten from `modlist.txt` at
  each launch (backup `openmw.cfg.bak-mods`). Mods extract to `/root/games/morrowind-mods/`.
- Saves: `/root/.local/share/openmw/saves` (OpenMW's own, not Steam Cloud). The launch wrapper
  copies them to `/sdcard/Download/openmw-saves/` after each session.

## Undo

- Remove OpenMW: in Konsole `apt-get remove openmw openmw-data openmw-launcher && apt-get autoremove`,
  `rm -rf /root/openmw /root/games/morrowind-mods ~/.config/openmw` (saves:
  `~/.local/share/openmw`).
- Morrowind back to Morrowind.exe: clear its launch options in Steam (Properties > General), or
  restore `localconfig.vdf.bak-openmw-*` with Steam closed.
- Steam shortcut: delete it in Steam, or restore `userdata/<steam-user-id>/config/shortcuts.vdf.bak-openmw-*`
  with Steam closed (no backup exists if the file was created new: then delete the file).

## Gotchas

- Mouse clicks on OpenMW's menu over adb (`input mouse -d <id> tap`) worked once (20:13) and
  were ignored later (21:52) after Konsole had focus. At the main menu with no game running,
  `pkill -TERM -f /usr/games/openmw` from a new Konsole quits it cleanly ("Quitting peacefully").

- `timeout N openmw-launch.sh` does not stop OpenMW: it kills the wrapper only. Close OpenMW from
  its menu (on DeX: `input mouse -d <logical id> tap <x> <y>` on Exit).
- Ubuntu's dpkg build in Docker with `-j10` on 8 GB: `cc1plus` killed (OOM). Use `JOBS=4`.
