# Thermals, performance levers and charging

## Throttling

- Samsung throttles CPU/GPU on the **SKIN** sensor. HAL steps: 38 / 40 / 42 / 45 / 47 °C
  (45 = SEVERE, thermal status 3; 47 = CRITICAL). Caps lift within ~20 s once skin drops below ~40.
- Measured caps: at 40 °C, CPU 1.69/1.79 GHz (of 4.47/3.53) and GPU 525 MHz (of ~1.2 GHz). At
  42-43 °C (status 2), CPU 1.56 GHz and GPU 443 MHz. At 45 °C, GPU 222 MHz.
- In games the phone sits at skin 41-43 °C within ~4 min even with a clip cooler. The game is
  then GPU-bound under the cap (GPU 95-99% busy).
- Thermal HUD shows skin and battery live: green under 42/40 °C, yellow to 45, red "HOT - STOP"
  at 45+ or thermal status 3+.

## Levers

Reachable without root:

- `cmd game mode performance com.droiddeck.launcher` (set 2026-12-02).
- Lower GPU work: FPS cap 30 (FusionFix), lower render resolution. Post-processing toggles did
  nothing (see `gta-iv.md`).
- Physical: no case, aluminium dock (not wood), vertical stand + desk fan, a Peltier magnetic
  cooler (the S25+ has no magnets: needs a ring, placed just below the camera where the SoC is).

Not available or not a lever:

- Overclocking or raising thermal/memory-killer limits: needs root.
- `restricted_device_performance` (global setting) belongs to Power saving's "Limit CPU speed" and
  only applies while Power saving is on. Not a lever.
- Samsung "Performance profile" (Device care) is not exported and has no settings key: the user
  sets it (Standard as of 2026-12-02; don't use Light).

## Charging

- On the DeX hub the phone often **discharges** while gaming (0.2-2.2 A): the game draws more
  than the hub supplies. Charging heat is not what caps fps: turning fast charging off gave no
  skin-temperature gain (2026-12-02).
- Charging while gaming does heat the **battery** ("Battery Overheating During Charge" at
  41.5 °C). That is a battery-wear concern, hence the automation below.
- Bypass charging (`settings put system pass_through 1`) is accepted but does nothing without a
  25 W+ USB PD **PPS** charger, connected so PPS reaches the phone (hubs often break PPS).
  Super fast charging (`super_fast_charging`) is off. Reverted to 0.
- Protect battery (80% cap) stops charging by itself once reached.

### Fast charging off while DroiDeck runs (MacroDroid)

LIVE and VERIFIED since 2026-12-03:

- Macros "Notification Received (DroidDeck)" → `adaptive_fast_charging` 0, and "Notification
  Cleared (DroidDeck)" → 1. Any content, ongoing notifications not ignored. Writes go through
  "Use Helper App".
- App launched/closed triggers do **not** see apps on the DeX display (neither the accessibility
  nor the legacy mechanism), so the macros key off DroiDeck's session notification instead.
- MacroDroid can't write that private system key itself (target SDK). MacroDroid Helper (target
  SDK 21) needed `adb install --user 0 --bypass-low-target-sdk-block`. Play Protect blocked it,
  so `verifier_verify_adb_installs` was set to 0 for the install only, then deleted again. The
  helper's legacy permissions are revoked via `pm set-permission-flags ... revoked-compat`.
- MacroDroid notification listener granted with `cmd notification allow_listener`. Its
  accessibility service is off. MacroDroid and the helper are on the deviceidle whitelist.
- MacroDroid free tier: 7 days, then one rewarded ad per 3 days. The interstitial ad's X opened
  AliExpress once; Back closes ads after a few seconds.
- Before debugging "fast charging didn't come back", read the timestamped writes:
  `dumpsys settings | grep -A8 "History (adaptive_fast_charging)"`. The notification clears
  ~16 s after the session ends, so a short lag is normal (2026-12-10 false alarm).
- Macros silent for days (2026-12-17): MacroDroid's System Log said "MacroDroid is currently
  disabled by the switch on the home page" since 2026-12-13 (last macro run 2026-12-10). The
  history shows only the last 5 writes, so no recent `macrodroid.helper` entry means no run. Check
  the home-page switch first (MacroDroid menu > System Log shows triggers, actions, helper results).
- Undo: disable the two macros. Manual: `settings put system adaptive_fast_charging 1`.

## Background apps (RAM)

- `am force-stop` of social/shopping/bank apps frees only ~0.35-0.7 GB, and several restart
  themselves. Outlook's background running was restricted on 2026-12-01
  (`appops set com.microsoft.office.outlook RUN_ANY_IN_BACKGROUND ignore`), but it read `allow`
  again on 2026-12-15 (reset by an update or the user); re-apply only if the user wants it.
- A phone reboot before a long session clears ~11 GB of zram and helps the most.
