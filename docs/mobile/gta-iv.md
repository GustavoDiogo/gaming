# GTA IV (Complete Edition) on DroiDeck

Steam app 12210. Game dir `steamapps/common/Grand Theft Auto IV/GTAIV`, prefix
`steamapps/compatdata/12210/pfx`. Saves: `pfx/drive_c/users/steamuser/Documents/Rockstar Games/GTA IV/Profiles/<id>/`.

## Status (2026-12-17)

- Runs at ~45-60 fps on DeX, GPU-bound under the thermal cap (see `thermals-and-power.md`).
- gta-trim **v9** (freeze Social Club renderers, close nothing) INSTALLED 2026-12-17 22:01 via
  Konsole (`/root` sha256 `41eb7189...` = repo). `gta-trim.off` and `gta-trim.kill-launcher` deleted
  22:01, so the trim is ON in freeze mode. First game session UNTESTED. Undo: `touch` those two
  files again (off = no trim; kill-launcher = v7). v8 kept as
  `/sdcard/Download/gta-trim-v8.sh`. Why: with trim off the Social Club renderers used ~0.75 of a
  core all session (2026-12-17 21:37, game paused) and the phone sat at skin 45 °C (status 3).
- gta-trim **v8** (keep the Launcher) installed 2026-12-17 19:00 via Konsole; `/root` sha256
  matches the repo. **FAILED** in its first session (see the history table), so
  `/sdcard/Download/gta-trim.kill-launcher` was created 2026-12-17 19:06: the installed v8 now
  behaves like v7 (closes stub + Launcher). Undo: delete that file.
- **Trim OFF since 2026-12-17 19:18** (`/sdcard/Download/gta-trim.off`, user decision): every way
  of closing Rockstar mid-game ended in an unclosable popup that day. With the file present the
  wrapper only launches the game: no trim, no save backups. Risk: Android's memory killer (swap
  free fell to 4.6-5.1 GB in-game without the trim on 2026-12-03). Undo: delete the file. v7 kept on the phone as
  `/sdcard/Download/gta-trim-v7.sh` (to go back: install that file to `/root/gta-trim.sh`, or
  `touch /sdcard/Download/gta-trim.kill-launcher` for the same kills without Konsole).
- Thermal HUD **1.3** installed 2026-12-17: switches the overlay closer on only during DroiDeck
  sessions (see "Unexpected Error overlay"). Closer found and tapped a real overlay 2026-12-17
  (Reload did not help); switching on during a running session VERIFIED, switching off when
  a session ends UNTESTED.
- **Being watched:** Rockstar's "Unexpected Error" overlay appears ~4-5 min after gta-trim closes
  the Launcher. On 2026-12-09 one Reload click closed it. On 2026-12-15 Reload no longer did:
  ~30 closer taps plus 3 clean manual clicks, overlay stayed, game kept rendering at 60 fps behind
  it (and again 2026-12-17 under v7, see below). The first v6 session (2026-12-15
  19:13-19:39) had no overlay. See "Unexpected Error overlay" below.

## Setup: FusionFix

- FusionFix v5.1.2 in the game dir, with `dinput8=native,builtin` in the prefix's `user.reg`
  (backups `user.reg.bak-fusionfix-*`).
- Under Proton it **also needs native `d3dx9_43.dll` and `d3dcompiler_43.dll`** in
  `pfx/drive_c/windows/syswow64`, each with a `native,builtin` override. Without them: black
  screen, then `E5033: Unknown target profile '__fx_2_0__'` (a vkd3d-shader error). d3dx9_43
  alone is not enough: it hands effect compiles to d3dcompiler_43. Source: the DirectX June 2010
  redist (winetricks' sha256 pin); on macOS `bsdtar` extracts the exe and the
  `Jun2010_d3dx9_43_x86.cab` / `Jun2010_D3DCompiler_43_x86.cab` files. VERIFIED 2026-12-01.
- Settings: `plugins/GTAIV.EFLC.FusionFix.cfg` (CRLF ini; key names in
  `settings/GTAIV.EFLC.FusionFix.json`). The game rewrites it, adding new keys. `SETTINGS.CFG` is
  binary: change it through the menu.
- `MAIN.SkipMenu = 0` stops at the episode menu, so Options > Graphics is reachable before the
  city loads (less memory).
- "Graphics API reverts to Vulkan" is by design: FusionFix forces Vulkan whenever
  `winevulkan.dll` is loaded, which is always true under Proton. Choosing DX9 only means
  "Proton's DXVK instead of FusionFix's". Both are Vulkan. Real DX9 would be
  `PROTON_USE_WINED3D=1` (not recommended).
- In-game menus on DeX: keys do not reach the game; mouse clicks do (sliders: click the
  position; "SPACE APPLY" in the hint bar is clickable).

## Why the game got killed: memory

DroiDeck was killed by Samsung's memory killer (lmkd), not crashing. Measured 2026-12-01/02:

- The Rockstar stack, not the game, is the problem: Social Club (`SocialClubHelper.exe`, an
  embedded Chromium, ~4.6 GB PSS across 7 processes) + `Launcher.exe` (~0.7 GB) +
  RockstarService/ErrorHandler/PlayGTAIV (~0.4 GB), peaking during startup. `GTAIV.exe` itself
  uses ~1.3 GB.
- Swap free fell from ~15 GB to ~5-6 GB within the first 30 s of a launch. The kill line is
  ~5.1 GiB free.
- DeX, plus apps that restart themselves (Outlook, Instagram, the wearable app), make it worse.
  Force-stopping background apps frees only ~0.35-0.7 GB. Rebooting the phone before a session
  clears zram and helps.

## gta-trim (Steam launch wrapper)

Source: `mobile/droiddeck/gta-iv/gta-trim.sh`; installed at `/root/gta-trim.sh` in the proot;
Steam launch options for 12210 = `/root/gta-trim.sh %command%`.

What v9 does: backs up the saves (see "Saves"), waits for gameplay as below, then **stops**
(SIGSTOP) every `SocialClubHelper.exe --type=renderer` process and closes nothing. The Social
Club browser and GPU processes, the Launcher, the stub and RockstarService keep running, so no
CEF crash dialog and no lost connection are expected (UNTESTED on the phone). Renderers that
appear later are stopped within 5 s; all are resumed when the game exits. 10 s after the freeze
the log says `freeze holding: N/N renderers stopped` or `WARNING freeze not holding` (proot
traces every process, so a stop might not hold there). To resume them mid-game:
`touch /sdcard/Download/gta-trim.thaw` (nothing is frozen while the file exists; delete it to
freeze again). `gta-trim.kill-launcher` still selects the v7 path below instead.

What v8 did (its default is gone in v9; the kill path is kept): backs up the saves (see "Saves"), then waits until `GTAIV.exe` has the city map archives open (`pc/data/maps/*.img` in
`/proc/<pid>/fd` and `maps`, readable only inside the proot), waits the settle time (5 s), then
closed only the Social Club helpers and `RockstarErrorHandler.exe` (FAILED, see the table). It left `PlayGTAIV.exe` (the
Steam stub), `Launcher.exe` and `RockstarService.exe` running, because the overlay below appears
once the Launcher is gone (v7 and earlier closed stub + Launcher:
`touch /sdcard/Download/gta-trim.kill-launcher` brings that back; v5 also closed RockstarService:
`touch /sdcard/Download/gta-trim.kill-service`). Free swap and available memory are logged when
gameplay is detected, right after the trim and 60 s later, plus whether the Launcher and
RockstarService are still running. Under v7 the game respawned a smaller Social Club
(~3.35 GB → swap free stayed ~9-12 GB); with the Launcher kept, expect ~0.7 GB less, and
UNKNOWN whether the Launcher respawns its own Social Club.
Steam's `LD_PRELOAD` is dropped for the wrapper's own commands and restored for the game; the log
is cut to its last 2000 lines once it passes 512 KB. Before launch it
can also apply FusionFix overrides from `/sdcard/Download/ff-overrides.txt` and a
`commandline.txt` from `/sdcard/Download/gta-commandline.txt` (neither file exists now).

Phone-side files (`/sdcard/Download`):

- `gta-trim.log`: log of every run (v6 caps it; under v5 it reached ~660 KB, mostly ld.so noise).
- `gta-saves/<date-time>/`: save backups, newest 30.
- `gta-trim.kill-launcher`: when present, the stub and the Launcher are closed too (v7 behavior).
- `gta-trim.kill-service`: when present, RockstarService is closed too (v5 behavior, with
  `gta-trim.kill-launcher`).
- `gta-trim.off`: when present, the wrapper does nothing but launch the game.
- `gta-trim.settle`: settle seconds (digits only), overrides the default 5.

Install or update (Konsole in DroiDeck desktop, Steam may stay closed):
`install -m 755 /sdcard/Download/gta-trim.sh /root/gta-trim.sh`. First-time setup (sets the
launch option, backs up `localconfig.vdf` as `*.bak-gtatrim-<time>`): push
`gta-trim.sh`, `gta-trim-setup.sh` and `mobile/droiddeck/steam-launch-options.py` to `/sdcard/Download` and run
`bash /sdcard/Download/gta-trim-setup.sh` with Steam closed. Undo: restore that backup with Steam
closed, or clear the launch options in Steam.

History (what failed, so nobody retries it):

| Version | Change | Result |
| --- | --- | --- |
| v1 (12-02) | kill Rockstar 90 s after `GTAIV.exe` starts | Game kept running, but PlayGTAIV showed "Unable to launch game" |
| v2 (12-02) | kill the PlayGTAIV stub first | Dialog gone. VERIFIED. But at the episode/title menu, killing gave "Social Club failed to initialize. Error code: 17" |
| v3 (12-03) | wait for gameplay (map archives open), settle 60 s | lmkd killed DroiDeck 30-35 s into the settle, twice |
| v4 (12-04) | settle 5 s, poll 5 s, settle file | Works |
| v5 (12-08) | + FusionFix override file, commandline file | Works. Overrides tested and reverted (see below) |
| v6 (12-15) | keep RockstarService, quiet log, log cap | Installed. Tested in an Ubuntu container with fake processes (`test/gta-trim.test.sh`) and a proot dry run; One 26 min game session without the overlay, but RockstarService quits by itself ~31 s after the trim (seen twice), so v6 does not really keep it alive |
| v7 (12-15) | + save backups; RockstarService state logged 60 s after the trim (v6 logged it too early) | Installed, first backup VERIFIED; in-game backups UNTESTED. Overlay came back 2026-12-17 (Reload useless) |
| v9 (12-17) | freeze (SIGSTOP) the Social Club renderers instead of closing anything; resume on game exit or `gta-trim.thaw`; check the freeze holds under proot | Installed 2026-12-17 22:01. First session 22:18: freeze VERIFIED under proot (2/2 renderers state T, 0 CPU); game kept running at ~48 fps with no dialog or overlay in the first ~2 min. Rockstar CPU over 30 s after the freeze: Social Club browser 5%, GPU process 3%, Launcher 10% of a core (before: renderers ~37% each, GPU process ~23-33%, Launcher ~27-32%). Overlay over a full session: UNTESTED |
| v8 (12-17) | keep stub + Launcher, close only Social Club + error handler; log free swap/memory and Launcher state | FAILED 2026-12-17 19:04: the Launcher's built-in browser IS Social Club (CEF), so with the Launcher alive, closing Social Club gave a modal "The CEF browser for the Rockstar Games Launcher crashed and could not restart" dialog over the game. Game kept running behind it, no Social Club respawned, swap free 7.6 -> 9.8 GB. Closing Social Club without closing the Launcher is DEAD. `gta-trim.kill-launcher` now set (= v7) |

Other dead ends:

- Renaming `SocialClubHelper.exe`: the Launcher silently reinstalls Social Club and hangs. DEAD.
- Rockstar Launcher (Steam) has no settings screen and no overlay toggle.
- Turning off post-processing (Bloom, Definition, TreeAlpha, ShadowFilter) gave no fps gain
  (2026-12-08) and looked worse. Reverted. Only resolution and thermals move fps.
- GTAIVDowngrader to 1.0.8.0 (no Launcher or Social Club at all): ruled out by the user
  2026-12-15, to keep Rockstar's cloud saves.

## Saves

- v7 copies the whole profile folder to `/sdcard/Download/gta-saves/<date-time>/` before the game
  starts (before the Launcher can sync), within a minute of every save, and after exit. Only when a
  save slot (`SGTA4xx`) changed; newest 30 kept (~6 MB each). With `gta-trim.off` there are none.
- Restore: game closed, copy the wanted `SGTA4xx` files from a backup into the profile folder
  (path at the top) from Konsole.
- Cloud (2026-12-15): `Documents/Rockstar Games/Social Club/socialclub.log` (UTF-16) shows the
  game's own Social Club signed in online and logging `Cloud file registered: SGTA4xx` for the
  saves, minutes after the Launcher was closed, and `cloudsavedata.dat` updates with them. So the
  trim does not stop that step. No log records a finished upload: NOT VERIFIED.

## Unexpected Error overlay

Rockstar's Social Club overlay page ("Unexpected Error / An unexpected issue has occurred. Please
try reloading", Reload button, cannot be dismissed) covers the game. Preceded by a "Connection
lost" toast: the Social Club that the game respawned lost its link to the Launcher and
RockstarService that gta-trim killed. Animated Chromium, so it also costs fps.

- Keyboard Home does not close it. Clicking Reload did on 2026-12-09 (mouse click at the button on
  1920x1080 fullscreen DeX: 273,843).
- Thermal HUD's `OverlayCloser` detects it by pixel signature every 5 s on 16:9 displays and taps
  Reload, then logs `overlay still visible ... after tapping Reload` if it stays
  (`logcat -s ThermalHud.Closer`).
- **2026-12-15:** appeared ~5 min after the trim (trim 01:13:50, closer first fired 01:18:35).
  Reload did nothing: the closer tapped every 15 s for 10+ min, and manual mouse/touch clicks
  outside the on-screen gamepad did nothing either. The game behind it stayed at 59-60 fps.
  Also seen: the closer's touch taps make DroiDeck show its on-screen gamepad, whose left stick
  covers the Reload button, so taps after the first one may land on the stick.
- Later the same night Reload did close it (01:29:17), and it came back 30 s later and again at
  01:33:58: Reload works only some of the time, and a reload can take longer than the closer's 4 s
  recheck.
- With the on-screen gamepad shown, the old pixel signature did not match at all (the stick grays
  the pill), and the old tap point (273,843) was inside the stick's hit box (x 162-323).
- Built 2026-12-15:
  1. gta-trim v6 spares `RockstarService.exe`. First session (19:13-19:39): no overlay seen, no
     closer taps, swap free ~8 GB. But the service quit by itself 31 s after the trim, so the
     hypothesis (a live service keeps the connection) is NOT confirmed; needs more long sessions.
  2. Thermal HUD 1.2: samples and taps the pill's right end (326,843), which the stick leaves
     uncovered (fixture `overlay-gamepad-dex-1920x1080.png`); after 4 taps that leave it up, posts
     one "GTA overlay won't close" notification and backs off to one tap per 2 min until it goes.
- **2026-12-17:** overlay back during a v7 session (trim 18:41:57, RockstarService gone again 60 s
  later), while the closer was **off**: a banking app that refuses to run while any accessibility
  service is enabled opened its "accessibility blocked" screen at 16:34 and the closer was turned
  off in Accessibility settings at 16:35 (settings history: `enabled_accessibility_services` ->
  null). The 12-12 off/on toggle was probably the same thing. Re-enabled 18:47 over adb
  (`settings put secure enabled_accessibility_services local.thermalhud/local.thermalhud.OverlayCloser`
  + `accessibility_enabled 1`; undo: `settings delete secure enabled_accessibility_services`).
  The closer then found the overlay at once and tapped Reload 4 times with no effect, then
  gave up as designed (HUD 1.2 give-up path VERIFIED). So with the Launcher gone, Reload
  stays broken: the closer cannot fix this case, and v6/v7 sparing RockstarService does not
  prevent the overlay. Check `settings get secure enabled_accessibility_services` before
  debugging the closer.
- Built 2026-12-17:
  1. Thermal HUD 1.3 switches the closer on when a DroiDeck session starts and off when it ends
     (`CloserSwitch`), so the banking app works outside games. Needs
     `pm grant local.thermalhud android.permission.WRITE_SECURE_SETTINGS` (granted 2026-12-17;
     undo: `pm revoke` it, then the closer stays as set by hand). Switching on mid-session
     VERIFIED 2026-12-17 (`overlay closer turned on` in logcat tag ThermalHud); off at session end
     UNTESTED.
  2. gta-trim v8 keeps the Launcher (see "gta-trim"), installed 2026-12-17. FAILED: the Launcher
     shows a "CEF browser crashed" dialog once its Social Club is closed. Switched back to v7
     behavior with `gta-trim.kill-launcher`.
  - 2026-12-17 19:06 session with `gta-trim.kill-launcher` (= v7): trim 19:08:51, overlay
    already at 19:09:40 (under 1 min, not ~5), Reload useless again (4 taps + backoff). Both v7
    sessions today got the overlay; v8 got the Launcher's CEF crash dialog, and clicking OK there
    closed the game. So far every way of closing Rockstar processes mid-game ends in a popup.
    Untested idea: send Home (Social Club overlay key) from inside the proot; the 12-09 Home test
    used adb keys, which never reach the game on DeX, so it proved nothing.
  - Closer side note: when the overlay window goes away because the session ends, the closer
    counts it as "overlay closed" (seen 18:59), so the app's closed counter can overcount.

## Performance notes

- Video mode: 1920x1080 on DeX is the user's choice (2026-12-15), another one on the phone screen
  (probably 1280x720). DroiDeck's surface on DeX is 1920x1080. At 1080p with AmbientOcclusion on:
  24-44 fps (10 s averages).
- FPS cap: FusionFix `FRAMELIMIT.FpsLimitPreset` (2 = 30, 5 = 60). 30 fps is the main heat lever.
- AmbientOcclusion and DepthOfField off (2026-12-03, backup `*.cfg.bak-heat-20261203`);
  AmbientOcclusion was on again on 2026-12-15.
- Baselines on DeX: menu 60 fps; city 42-59 fps with the GPU capped at 443-525 MHz (of ~1.2 GHz) by
  skin temperature; GTAIV.exe ~200% CPU.
