#!/bin/bash
# Starts OpenMW inside DroiDeck. Installed at /root/openmw/openmw-launch.sh. Two ways in:
# - Steam's own Morrowind (app 22320): launch options "/root/openmw/openmw-launch.sh %command%".
#   Steam passes the Proton command line as arguments; they are ignored, Proton never runs.
# - the non-Steam shortcut "OpenMW (Morrowind)" (no arguments).
#
# 1. pulls any new/changed mods + saves from Google Drive (via rclone, if configured & online)
# 2. syncs mods from /sdcard/Download/morrowind-mods into openmw.cfg (openmw-mods.py sync)
# 3. runs OpenMW (OpenGL through Zink on DroiDeck's Turnip Vulkan driver)
# 4. after exit, copies the saves to /sdcard/Download and pushes updated saves to Google Drive
#
# Log: /sdcard/Download/openmw-launch.log (rewritten each launch).
# Skip the mod sync for one launch: touch /sdcard/Download/morrowind-mods/sync.off
# Skip Google Drive sync for one launch: touch /sdcard/Download/morrowind-mods/drive.off
here=$(cd "$(dirname "$0")" && pwd)
out=/sdcard/Download
exec >"$out/openmw-launch.log" 2>&1
echo "openmw-launch $(date '+%F %T') (ignored args: $*)"

# DroiDeck's desktop session exports these; Steam's gaming-mode session may not.
export MESA_LOADER_DRIVER_OVERRIDE="${MESA_LOADER_DRIVER_OVERRIDE:-zink}"
export GALLIUM_DRIVER="${GALLIUM_DRIVER:-zink}"
export LIBGL_KOPPER_DRI2="${LIBGL_KOPPER_DRI2:-true}"
env | grep -E '^(DISPLAY|WAYLAND_DISPLAY|SDL_|MESA_|GALLIUM_|VK_ICD|ZINK_|TU_)' | sort

drive_ready=0
if [ ! -e "$out/morrowind-mods/drive.off" ] && [ -f "$HOME/.config/rclone/rclone.conf" ]; then
  drive_ready=1
  export OPENMW_SYNC_BACKEND="${OPENMW_SYNC_BACKEND:-gdrive}"
  export OPENMW_SYNC_REMOTE="${OPENMW_SYNC_REMOTE:-gdrive:Jogos/OpenMW}"
  export OPENMW_SYNC_DEVICE=phone
fi

if [ -e "$out/morrowind-mods/sync.off" ]; then
  echo "mod sync skipped (sync.off)"
else
  if [ "$drive_ready" = "1" ]; then
    python3 "$here/openmw-sync.py" mods || echo "drive mod sync FAILED (rc=$?); continuing with local mods"
  fi
  python3 "$here/openmw-mods.py" sync || echo "mod sync FAILED (rc=$?); starting with the last openmw.cfg"
fi

if [ "$drive_ready" = "1" ]; then
  python3 "$here/openmw-sync.py" saves || echo "drive pre-launch save sync FAILED (rc=$?); continuing with local saves"
  python3 "$here/openmw-sync.py" configs || echo "drive pre-launch config sync FAILED (rc=$?); continuing with local configs"
fi

mem_free() {
  awk '/^SwapFree:/ {s=$2} /^MemAvailable:/ {m=$2} END {printf "swap free %.1f GB, mem available %.1f GB", s/1048576, m/1048576}' /proc/meminfo 2>/dev/null
}

bin=/usr/games/openmw
# Clear any stale crash log from an earlier run so it is never re-copied after a clean exit.
rm -f /tmp/openmw-crash.log
echo "before launch: $(mem_free)"
"$bin"
rc=$?
echo "openmw exited rc=$rc $(date '+%F %T'); $(mem_free)"

saves="${XDG_DATA_HOME:-$HOME/.local/share}/openmw/saves"
if [ -d "$saves" ]; then
  mkdir -p "$out/openmw-saves"
  cp -r --preserve=timestamps "$saves/." "$out/openmw-saves/" && echo "saves copied to $out/openmw-saves"
  if [ "$drive_ready" = "1" ]; then
    python3 "$here/openmw-sync.py" saves || echo "drive post-exit save sync FAILED (rc=$?)"
  fi
fi
if [ "$drive_ready" = "1" ]; then
  python3 "$here/openmw-sync.py" configs || echo "drive post-exit config sync FAILED (rc=$?)"
fi
cp "${XDG_CONFIG_HOME:-$HOME/.config}/openmw/openmw.log" "$out/openmw.log" 2>/dev/null
if [ -f /tmp/openmw-crash.log ]; then
  cp /tmp/openmw-crash.log "$out/openmw-crash.log" 2>/dev/null && echo "crash log copied to $out/openmw-crash.log"
fi
exit $rc
