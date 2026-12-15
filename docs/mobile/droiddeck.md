# DroiDeck

`com.droiddeck.launcher` (0.7.11 as of 2026-12): a proot Ubuntu (arm64) running the real Steam
client in Deck UI, with DroidDeck-Proton 11 and the DD-Turnip Vulkan driver.

## Getting files in and out

App storage is private (not debuggable, no root), so **adb cannot touch game files**. The route
that works:

1. DroiDeck main screen, Desktop tab, "Install & open desktop" (KDE Plasma, ~890 MB, installed).
2. Touch acts as trackpad clicks at the pointer, so use keys. `Ctrl+Alt+T` opens Konsole:
   `input -d <logical id> keycombination 113 57 48`.
3. Type with `input -d <id> text '...'`, quoted so `;` and `>` survive Android's shell. `%s` is a
   space.
4. The phone's `/sdcard` is visible inside the proot. Pattern: `adb push` a script to
   `/sdcard/Download`, run or install it from Konsole
   (`install -m 755 /sdcard/Download/x.sh /root/x.sh`), and have it log to `/sdcard/Download` so
   adb can read the result.

Scripts that read files in `/sdcard/Download` at each launch (like gta-trim's settle and override
files) let later tweaks happen over adb without Konsole.

## Paths inside the proot

- Steam root: `/root/.local/share/Steam` (not shown by DroiDeck's own file manager).
- Game: `steamapps/common/<game>`; Proton prefix: `steamapps/compatdata/<appid>/pfx`.
- Launch options: `userdata/<steam-user-id>/config/localconfig.vdf`. Edit only with Steam
  closed, back it up first.
- Outside view (for `ps`): `/data/data/com.droiddeck.launcher/files/linuxfs/root/...`.

## Session lifecycle

- A running session is the foreground service `.session.SessionService` with an ongoing
  notification on the "session" channel (importance 2, silent). DroiDeck's notifications had been
  blocked; `pm grant com.droiddeck.launcher android.permission.POST_NOTIFICATIONS` fixed it. A
  session that started while blocked never posts its notification.
- The notification follows the **session**, not the process: "Stop session" removes it while the
  process stays alive. Closing DroiDeck's window with its X stops the session. Minimize or home
  keeps it running. The notification clears ~16 s after teardown starts.
- Thermal HUD and the MacroDroid charging macros key off this notification.
- Clean stop over adb: DeX home, open the notification, "Stop session" (the STOP_SESSION intent is
  not exported, so the shell can't send it). Restart: "Play Steam" on the main screen.
- Back from KDE: "Return to Gaming Mode" left the "Starting Steam / Getting the Linux runtime
  ready" splash frozen over a running Steam. Fix: `am force-stop com.droiddeck.launcher`, reopen,
  Play Steam. (KDE logout over dbus did not work either.)

## Driving Steam over adb

- In Steam's gamepad UI, taps miss; keys work once Steam has focus: `keyevent 111` (Esc, home),
  `66` (Enter) on the tile, `66` on Play.
- **Esc inside a running game = Android Back = leaves the session** to DroiDeck's main screen.
- DroiDeck's "pop-up" mini window floats over other DeX windows and eats taps: drag it away.

## Performance and diagnostics

- `cmd game mode performance com.droiddeck.launcher` is set (2026-12-02; undo
  `cmd game mode standard com.droiddeck.launcher`).
- FPS from logcat: `DroidDeckWayland [pacing] ... N game frames` every 10 s (N/10 = fps).
  `logcat -d -t 300` often misses it; use a larger `-t`.
- DroiDeck already runs foreground (oom_adj 0). When it dies mid-game it is Samsung's memory
  killer, not a crash: see `phone.md` Diagnostics.
