# Thermal HUD

Small Android app for the Galaxy S25+ (SM-S936B) that draws a temperature badge over games, on the
phone panel and on a DeX monitor. It appears automatically while a DroiDeck session runs (it watches
DroiDeck's ongoing "session" notification) and disappears when the session stops.

`58 FPS  SKIN 44.8°  BAT 44.4°  HOT - STOP`

## FPS (1.4, 2026-12-17)

The game's frame rate comes from SurfaceFlinger's frame counter for DroiDeck's game surface
(layer `droiddeck_wayland_game#<id>`): every badge refresh (2 s) `FpsMeter` runs
`dumpsys SurfaceFlinger --frontend` off the main thread and divides frames gained by time
elapsed (`FrameRate.java`, tested against two real captures). It works for any game DroiDeck
shows, measures what reaches the screen, and matched DroiDeck's own `[pacing] N game frames`
log (58 vs 57.9). FPS appears from the second refresh of a session; a paused game reads 0.

- Needs `adb shell pm grant local.thermalhud android.permission.DUMP` (granted 2026-12-17).
  Without it the badge shows no FPS and is otherwise unchanged. Undo: `pm revoke` it.
- Cost: one dumpsys per 2 s (~25 ms, 150 KB). DroiDeck's frame-arrival spread was the same with
  and without a dump every 2 s (2026-12-17, Morrowind).
- Dead end: `dumpsys SurfaceFlinger --latency <layer>` (per-frame history) stopped updating
  for this layer mid-session while the game kept drawing, so it read 0 FPS. Do not go back to it.

| Color | Meaning | Rule |
| --- | --- | --- |
| Green `OK` | fine | skin under 42 °C, battery under 40 °C |
| Yellow `WARM` | throttling, fps drops, safe to keep playing | skin 42-45 °C (Samsung MODERATE) or battery 40-45 °C |
| Red `HOT - STOP` | take a break | skin 45 °C+ (Samsung SEVERE, thermal status 3) or battery 45 °C+ |

The worse of skin and battery wins.

Skin limits are the phone's own (thermal HAL). Battery limits are a judgment call for battery
wear: the phone itself only acts on battery temperature at 55 °C (EMERGENCY) and 85 °C (SHUTDOWN).
Red is a comfort and battery-wear signal; the phone protects itself above that (CRITICAL 47 °C,
EMERGENCY 60 °C, SHUTDOWN 90 °C skin).

## GTA overlay closer

`OverlayCloser` (accessibility service) closes GTA IV's Rockstar "Unexpected Error" overlay. It
appears after gta-trim closes the Rockstar Launcher; the page is animated Chromium and costs fps
until closed, and only clicking its Reload button closes it (the keyboard Home key does not).

While a DroiDeck session runs, every 5 s it screenshots each 16:9 display (the DeX monitor; the
phone panel is never 16:9) and taps Reload when the frame matches the overlay: white pill at the
calibrated spot, pure black around it (`OverlayMatch.java`, calibrated on a 1920x1080 DeX
screenshot with DroiDeck fullscreen; tested against that frame and a game frame in
`test/fixtures`). It reads no window content. Cost measured 2026-12-09: ~0.5% of one core,
60 MB PSS.

```bash
adb shell settings put secure enabled_accessibility_services local.thermalhud/local.thermalhud.OverlayCloser
adb shell settings put secure accessibility_enabled 1
adb shell am broadcast -a local.thermalhud.SELFTEST     # fake overlay on DeX; must be tapped
adb logcat -s ThermalHud.Closer                          # "overlay found ... tapping Reload", "overlay closed"
```

The app screen shows whether the closer is on, whether it is switched automatically, and how many
times it closed the overlay. Enabling the setting only sticks once the service is installed.

**On only during DroiDeck sessions** (1.3, `CloserSwitch`): the notification listener adds the
closer to `enabled_accessibility_services` when DroiDeck's session starts and removes it when the
session ends, keeping any other services in the list. Some apps (a banking app, 2026-12-17)
refuse to run while any accessibility service is on; this keeps them working outside games.
Needs `adb shell pm grant local.thermalhud android.permission.WRITE_SECURE_SETTINGS`; without it
the closer is never switched and stays as set by hand (`settings put` above, or Settings >
Accessibility > Installed apps). Undo: `pm revoke` that permission. If the listener cannot read
the notifications (seen once, right after a rebind), it keeps the last state instead of turning
the closer off.
It replaced a Mac-side adb watcher (needed the Mac awake and adb), which was dropped: phone fixes
run on the phone (see `AGENTS.md`).

Reload does not always work (2026-12-15). `CloserPolicy` taps every 15 s; after 4 taps that left
the overlay up it posts one "GTA overlay won't close / save and restart" notification (needs
`pm grant local.thermalhud android.permission.POST_NOTIFICATIONS`) and backs off to one tap per
2 min until the overlay goes; the notification is removed when it does. Its taps make DroiDeck
show the on-screen gamepad, so samples and the tap sit on the pill's right end (326,843 at
1920x1080), outside the left stick's hit box. See `docs/mobile/gta-iv.md`.

## Where the numbers come from

- Skin: apps can't read the sensor directly, so it is derived from
  `PowerManager.getThermalHeadroom(0)`. AOSP defines headroom as `(skin - (severe - 30)) / 30`;
  this phone's HAL puts SEVERE at 45 °C, so `skin = 15 + 30 * headroom`. Matches
  `dumpsys thermalservice` SKIN to 0.1 °C. Samsung throttles CPU/GPU on this sensor
  (HAL steps: 40 / 42 / 45 / 47 °C).
- Battery: the sticky `ACTION_BATTERY_CHANGED` broadcast.
- Thermal status: `PowerManager.getCurrentThermalStatus()`; status 3+ is red even if skin has
  dipped just below 45 (the HAL has hysteresis).

On another phone, check `dumpsys thermalservice` for the SKIN thresholds and update `Level.java`.

## Build and install

No Gradle: `./build.sh` runs the unit tests (`LevelTest`, `A11yListTest`, `CloserPolicyTest`, `OverlayMatchTest`; plain JDK) and builds
`build/thermal-hud.apk` with javac, d8, aapt2 and apksigner (openjdk@17, build-tools 36.1.0,
android-36). The signing key is `~/.android/thermal-hud.keystore`, created on first build;
reinstalling over an existing install needs the same key.

```bash
adb install build/thermal-hud.apk
adb shell appops set local.thermalhud SYSTEM_ALERT_WINDOW allow
adb shell cmd notification allow_listener local.thermalhud/local.thermalhud.HudListener 0
adb shell cmd deviceidle whitelist +local.thermalhud
adb shell pm grant local.thermalhud android.permission.POST_NOTIFICATIONS
adb shell pm grant local.thermalhud android.permission.WRITE_SECURE_SETTINGS
```

The app's screen shows the live reading, whether both permissions are granted, and a switch:
Auto (default, DroiDeck sessions only), Always, Off.

The badge window is not touchable and drawn at 80% opacity, so clicks and taps pass through to
the game (Android blocks pass-through touches under more opaque overlays).

Uninstall: `adb uninstall local.thermalhud`.
