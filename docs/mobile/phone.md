# The phone: adb, DeX and input

## Device

- Samsung Galaxy S25+ (SM-S936B), Snapdragon 8 Elite (Adreno 830), Android 17, retail user
  build, **no root** (Knox green). Anything that needs root or a Knox trip is out.
- RAM: ~11.4 GB usable, idles at ~7 GB used with the usual apps. RAM Plus is at its maximum
  (12 GB setting, 16 GB zram swap). Samsung's memory killer thresholds (`ro.slmk.*`) are
  read-only.
- Usually docked to a 1920x1080 60 Hz monitor through DeX (USB-C hub). The phone panel is off then.

## adb over Wi-Fi

- adb binary: on macOS, `~/Library/Android/sdk/platform-tools/adb` (not on PATH; use
  `tools/adb-phone`). On the Windows gaming PC, `adb` is installed on `PATH` via winget
  (`Google.PlatformTools`, 2026-12-22).
- Use a **separate adb server on port 5038**: the default 5037 server is launchd-owned, shared
  with Maestro/emulator sessions, and gets "No route to host" to LAN devices (macOS Local Network
  privacy). Don't restart it. Stop 5038 when done (`tools/adb-phone kill-server`).
- Once paired, adb finds the phone by itself over mDNS. To see the connect port:
  `adb mdns services`, or `dns-sd -B _adb-tls-connect._tcp` then
  `dns-sd -L <instance> _adb-tls-connect._tcp local.`.
- **A phone reboot drops the pairing** and re-randomizes the phone's mDNS host name. Re-pair: the
  user opens Wireless debugging > Pair with code; find the pairing port with
  `dns-sd -B _adb-tls-pairing._tcp` / `-L`, then ask the user only for the 6-digit code.
  The pairing port is not the connect port. **Never port-scan the phone**: probes seemed to break
  the pairing dialog.
- zsh does not word-split `"$ADB -s $SERIAL"` held in a variable: use a wrapper script.

### Network blockers (Mac side)

- The work VPN's prod profile routes the home LAN subnet into the tunnel: the phone is
  unreachable while it is up. Disconnect, do the phone work, reconnect (tell the user; the VPN is
  shared).
- A Tailscale exit node on the Mac also captures the home LAN (even with "allow LAN access").
  `tailscale down` / `up` with the user's OK
  (CLI: `/Applications/Tailscale.app/Contents/MacOS/Tailscale`).
- **Never** "fix" routing with `route add -host <phone> -interface en0`: it created a permanent
  ARP entry pointing the phone's IP at the Mac's own MAC (TTL-exceeded loops). Undo:
  `sudo arp -d <phone ip>`.

## DeX displays

- Two different IDs, and both change:
  - `screencap -d <physical id>` takes the physical display ID (`dumpsys display`, the number in
    `uniqueId="local:<id>"` for the monitor).
  - `input -d <logical id>` and `uiautomator dump --display-id <logical id>` take the logical
    display ID (`mDisplayId=` in `dumpsys display`). It changes on every replug (seen 8, 10, 11,
    12, 14, 16).
- Phone panel while docked: wake with `input -d 0 keyevent KEYCODE_WAKEUP`, read with
  `uiautomator dump --display-id 0`, then `KEYCODE_SLEEP`.
- DeX home: `input -d <logical id> keyevent 3`.

## USB hub: video works, controllers and other USB devices don't

- Cause (2026-12-18, VERIFIED): Samsung's "block USB while locked" (`settings get secure
  block_usb_lock` = 1, the factory default). If the hub is plugged in while the phone is locked
  (it locks itself the moment you dock), the kernel blocks every device behind the hub. Logcat
  shows `usbrestrict` with `WORDS=timesecurerestrict` and `UsbHostManagerJNI: usb_device_open
  failed`. DeX video still works because DisplayPort alt mode is not USB data. Unlocking later
  does **not** bring the blocked devices back.
- Fix without replugging: with the phone unlocked, `tools/adb-phone shell svc usb resetUsbPort`.
  The DeX screen blinks once and everything behind the hub comes back (`usbDeviceAdded` lines in
  logcat, a `securerelease` event first). Unplug and replug while unlocked does the same.
- Check what the hub exposes: `logcat -b all -d | grep usbDeviceAdded`, and
  `dumpsys input | grep -E "^ +[0-9]+: "` for input devices (a controller shows up there).
  The new hub (2026-12-18) has two hub chips, two Ethernet adapters (wch.cn and ASIX AX88772A)
  and a USB audio dongle behind it.
- Permanent fix APPLIED 2026-12-18: Settings > Security and privacy > More security settings >
  "Block USB connections while locked" OFF (`block_usb_lock` now 0). Per its own description it
  only blocks once the phone has been locked for more than an hour. adb cannot write this key
  (`settings put` and `content update` answer "Invalid command; no put performed"), so it was
  switched in the Settings UI (`am start --display 0 -n
  'com.android.settings/.Settings$SecurityAdvancedSettings'`, tap the switch). Trade-off: USB
  devices can now connect while the phone is locked. Undo: turn the same switch back on.

## DeX audio routing (HDMI vs USB audio dongle)

- When `settings get global external_display_audio_output` is `1`, DeX routes `STREAM_MUSIC` and
  DroiDeck (`AudioOut_1D`) to `AUDIO_DEVICE_OUT_HDMI` (`0x400`) instead of the hub's USB audio
  dongle (`AUDIO_DEVICE_OUT_USB_HEADSET`, `0x4000000`), so no audio reaches the PC's 3.5mm Line In.
- Fix APPLIED 2026-12-23 (VERIFIED in `dumpsys audio` / `dumpsys media.audio_flinger` that
  `STREAM_MUSIC` and `AudioOut_1D` immediately switched to `usb_headset`):
  `adb shell settings put global external_display_audio_output 0`.
  Undo: `adb shell settings put global external_display_audio_output 1`.

## Input injection

- The `input` source goes before `-d`: `input mouse -d 14 tap X Y` (not `input -d 14 mouse ...`).
- In fullscreen DroiDeck on DeX, plain taps act as mouse clicks at that point. Keys reach Steam's
  UI but not GTA IV's menus (mouse clicks do).
- **DroiDeck shows its on-screen gamepad after touch input**, and then the gamepad eats touches
  in its areas (left stick bottom-left, buttons bottom-right). A mouse event (`input mouse ...`)
  hides it again. (2026-12-15)
- **The user often uses DeX at the same time.** Screenshot and check focus first: a blind Enter
  once opened the DeX app drawer, and taps landed on the desktop when DroiDeck reopened windowed.

## Diagnostics

- Processes: `ps -A -o PID,RSS,ETIME,ARGS` shows the Wine/Steam processes inside DroiDeck. The
  shell user can see them but cannot signal them (different app uid). Killing them has to happen
  inside the proot.
- Memory kills: `logcat -b all | grep "lmkd.*com.droiddeck"`. The kill line reads "min watermark
  is breached and swap is low"; it fired when swap free fell to ~5.1 GiB.
- Thermals: `dumpsys thermalservice` (SKIN sensor, status), `dumpsys battery`.
- logcat only holds ~20 minutes; use a large `-t` (`logcat -d -t 20000`).
- A history of writes to a setting, with timestamps and the writing package:
  `dumpsys settings | grep -A8 "History (<key>)"`.
