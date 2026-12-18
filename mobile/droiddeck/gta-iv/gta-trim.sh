#!/bin/bash
# Steam launch wrapper for GTA IV on DroiDeck (v9).
# Once the game is IN GAMEPLAY (city map archives open), close the Rockstar Launcher +
# Social Club (~0.5 GB resident plus swap) so Android's memory killer stops closing DroiDeck.
# v2 closed them a fixed 90 s after GTAIV.exe started; if the player was still on the
# episode-select or title menu, the game then failed with "Social Club failed to
# initialize. Error code: 17" (2026-12-03). v3 waits for the world to load instead.
# v4 (2026-12-04): v3's 60 s settle was too long; Android killed DroiDeck 30-35 s after
# the city loaded (13:37 and 14:22), before the trim ran. Settle is now 5 s, polling 5 s,
# and the settle can be changed without Konsole: echo N > /sdcard/Download/gta-trim.settle
# PlayGTAIV.exe (Steam stub, parent of Launcher.exe) is killed FIRST: otherwise it
# sees the Launcher die and shows "Unable to launch game".
# v5 (2026-12-08): before the game starts, apply FusionFix setting overrides from
# /sdcard/Download/ff-overrides.txt (lines "SECTION.Key = number", e.g. "MAIN.Bloom = 0")
# to plugins/GTAIV.EFLC.FusionFix.cfg, and, if /sdcard/Download/gta-commandline.txt exists,
# install it as the game's commandline.txt (e.g. "-width 960 -height 540"). Each file is
# backed up (*.bak-v5-<time>) before its first change. Overrides win over the in-game menu
# on every launch: delete a line (or the file) to hand that setting back to the menu.
# Lets settings be tuned over adb without Konsole. Removing gta-commandline.txt does NOT
# remove commandline.txt; to undo it, put an empty gta-commandline.txt there for one launch.
# v6 (2026-12-15): keep RockstarService.exe alive. With it closed, the Social Club the game
# respawns loses its connection ~4-5 min later ("Connection lost", then an "Unexpected Error"
# overlay whose Reload often fails). Hypothesis under test; to close it again like v5:
# touch /sdcard/Download/gta-trim.kill-service. Also: LD_PRELOAD is dropped for the wrapper's
# own commands (every pgrep logged an ld.so error), and the log is cut to its last 2000 lines
# once it passes 512 KB.
# v7 (2026-12-15): copy the saves to /sdcard/Download/gta-saves/<date-time>/ before the game starts
# (so before the Launcher can sync), within a minute of every save, and after the game exits; only
# when a save changed, newest 30 kept. Closing the Launcher may stop Rockstar's cloud upload.
# RockstarService quits by itself ~31 s after the trim, so its state is now logged 60 s after it.
# v8 (2026-12-17): keep the Launcher (and the PlayGTAIV stub, its parent) running; close only the
# Social Club helpers and the error handler. Under v7 the "Unexpected Error" overlay came back
# (2026-12-17, ~5 min after the trim, Reload useless): the game's Social Club needs the Launcher.
# Costs ~0.7 GB more than v7; free swap and memory are logged at the trim and 60 s later to see
# whether that is affordable. Back to v7 (also close stub + Launcher):
# touch /sdcard/Download/gta-trim.kill-launcher
# v9 (2026-12-17): v8 FAILED (closing Social Club with the Launcher alive -> "CEF browser crashed"
# dialog, whose OK closes the game), and v7 brings the "Unexpected Error" overlay back. Default is
# now FREEZE: once in gameplay, stop (SIGSTOP) the Social Club renderer processes instead of
# closing anything. They used ~0.75 of a core with the game paused (2026-12-17) and are only
# Chromium page renderers; their browser, the Launcher and RockstarService stay running, so
# nothing should see a crash or lose its connection (hypothesis under test). New renderers are
# frozen as they appear; all are resumed when the game exits. Whether SIGSTOP holds under
# DroiDeck's proot is checked 10 s after the freeze and logged ("freeze holding" or WARNING).
# Resume them mid-game (and freeze nothing while the file exists):
# touch /sdcard/Download/gta-trim.thaw. gta-trim.kill-launcher still selects v7 (close, no freeze).
# Disable (until the file is deleted): touch /sdcard/Download/gta-trim.off
# Remove: clear GTA IV's launch options in Steam (backup of localconfig.vdf kept).
# Steam's overlay preload is meant for the game, not for this script's own tools (every pgrep
# logged an ld.so error under v5): drop it here, give it back to the game at the final exec.
if [ -n "${LD_PRELOAD+x}" ]; then GAME_LD_PRELOAD=$LD_PRELOAD; unset LD_PRELOAD; fi
LOG=${GTA_TRIM_LOG:-/sdcard/Download/gta-trim.log}
SETTLE_FILE=${GTA_TRIM_SETTLE_FILE:-/sdcard/Download/gta-trim.settle}
SETTLE=${GTA_TRIM_SETTLE:-5}         # seconds after the world loads before closing Rockstar
if [ -z "$GTA_TRIM_SETTLE" ] && [ -r "$SETTLE_FILE" ]; then
  v=$(tr -dc '0-9' <"$SETTLE_FILE" | head -c 4); [ -n "$v" ] && SETTLE=$v
fi
MAXWAIT=${GTA_TRIM_MAXWAIT:-2700}    # give up if never in gameplay within 45 min
GAME='\\GTAIV\.exe'      # backslash before the name: excludes PlayGTAIV.exe and this script
STUB='\\PlayGTAIV\.exe'  # Windows path only; steam.exe's args use forward slashes
ROCKSTAR='SocialClubHelper\.exe|RockstarErrorHandler\.exe'
KILL_LAUNCHER_FILE=${GTA_TRIM_KILL_LAUNCHER:-/sdcard/Download/gta-trim.kill-launcher}
KILL_LAUNCHER=
[ -e "$KILL_LAUNCHER_FILE" ] && { KILL_LAUNCHER=1; ROCKSTAR="$ROCKSTAR"'|Launcher\\Launcher\.exe'; }
FREEZE='SocialClubHelper\.exe .*--type=renderer'   # v9 default: stop these, close nothing
THAW_FILE=${GTA_TRIM_THAW:-/sdcard/Download/gta-trim.thaw}
KILL_SERVICE_FILE=${GTA_TRIM_KILL_SERVICE:-/sdcard/Download/gta-trim.kill-service}
[ -e "$KILL_SERVICE_FILE" ] && ROCKSTAR="$ROCKSTAR|RockstarService\.exe"
WORLD='pc/data/maps/.+\.img'         # city map archives: only open once a game is loaded
GAMEDIR=${GTA_GAMEDIR:-"/root/.local/share/Steam/steamapps/common/Grand Theft Auto IV/GTAIV"}
FF_CFG=${GTA_FF_CFG:-"$GAMEDIR/plugins/GTAIV.EFLC.FusionFix.cfg"}
FF_OVR=${GTA_FF_OVR:-/sdcard/Download/ff-overrides.txt}
CMDLINE_SRC=${GTA_CMDLINE_SRC:-/sdcard/Download/gta-commandline.txt}
OFF_FILE=${GTA_TRIM_OFF:-/sdcard/Download/gta-trim.off}
SAVES=${GTA_SAVES:-"/root/.local/share/Steam/steamapps/compatdata/12210/pfx/drive_c/users/steamuser/Documents/Rockstar Games/GTA IV/Profiles"}
BACKUPS=${GTA_BACKUPS:-/sdcard/Download/gta-saves}
KEEP=${GTA_BACKUPS_KEEP:-30}
SAVE_EVERY=${GTA_SAVE_EVERY:-60}     # seconds between checks for a changed save

# Rewrite the FusionFix cfg with the overrides; prints one line per changed key.
# Invalid override lines are reported and skipped; the cfg is only replaced when it changes.
apply_ff_overrides() {
  [ -r "$FF_OVR" ] || return 0
  [ -f "$FF_CFG" ] || { echo "ff: $FF_CFG missing, overrides skipped"; return 0; }
  local tmp="$FF_CFG.v5tmp"
  awk -v ovr="$FF_OVR" '
    function trim(s) { gsub(/^[ \t\r]+|[ \t\r]+$/, "", s); return s }
    BEGIN {
      n = 0
      while ((getline line < ovr) > 0) {
        line = trim(line)
        if (line == "" || line ~ /^#/) continue
        if (line !~ /^[A-Z]+\.[A-Za-z0-9]+[ \t]*=[ \t]*-?[0-9]+(\.[0-9]+)?$/) { print "ff: ignored bad line: " line > "/dev/stderr"; continue }
        eq = index(line, "="); k = trim(substr(line, 1, eq - 1)); v = trim(substr(line, eq + 1))
        dot = index(k, "."); sec = substr(k, 1, dot - 1); key = substr(k, dot + 1)
        if (!((sec, key) in want)) { order[++n] = sec SUBSEP key }
        want[sec, key] = v
      }
      close(ovr)
    }
    # flush keys of section s that were not present in the file
    function flush(s,   i, p) {
      for (i = 1; i <= n; i++) { split(order[i], p, SUBSEP)
        if (p[1] == s && !((s, p[2]) in done)) { print p[2] " = " want[s, p[2]] anycr; done[s, p[2]] = 1; print "ff: " s "." p[2] " (added) -> " want[s, p[2]] > "/dev/stderr" } }
    }
    # keep the cfg line endings (FusionFix writes CRLF)
    { cr = ($0 ~ /\r$/) ? "\r" : ""; if (cr != "") anycr = "\r" }
    /^[ \t]*\[[A-Za-z0-9]+\][ \t\r]*$/ {
      if (cur != "") flush(cur)
      cur = trim($0); gsub(/[\[\]]/, "", cur); seen[cur] = 1; print; next
    }
    {
      eq = index($0, "=")
      if (cur != "" && eq > 0) { key = trim(substr($0, 1, eq - 1))
        if ((cur, key) in want) { old = trim(substr($0, eq + 1)); done[cur, key] = 1
          if (old != want[cur, key]) print "ff: " cur "." key " " old " -> " want[cur, key] > "/dev/stderr"
          print key " = " want[cur, key] cr; next } }
      print
    }
    END {
      if (cur != "") flush(cur)
      for (i = 1; i <= n; i++) { split(order[i], p, SUBSEP)
        if (!(p[1] in seen)) { print anycr; print "[" p[1] "]" anycr; seen[p[1]] = 1; flush(p[1]) } }
    }' "$FF_CFG" >"$tmp" 2>"$tmp.log" || { echo "ff: awk failed, cfg untouched"; cat "$tmp.log"; rm -f "$tmp" "$tmp.log"; return 0; }
  cat "$tmp.log"; rm -f "$tmp.log"
  if cmp -s "$tmp" "$FF_CFG"; then rm -f "$tmp"; echo "ff: overrides already in place"; return 0; fi
  cp -p "$FF_CFG" "$FF_CFG.bak-v5-$(date +%Y%m%d-%H%M%S)" && cat "$tmp" >"$FF_CFG" && echo "ff: cfg updated"
  rm -f "$tmp"
}

# Install /sdcard/Download/gta-commandline.txt as the game's commandline.txt.
apply_cmdline() {
  [ -r "$CMDLINE_SRC" ] || return 0
  local dst="$GAMEDIR/commandline.txt"
  tr -d '\r' <"$CMDLINE_SRC" >"$dst.v5tmp"
  if grep -q '[^-A-Za-z0-9. _]' "$dst.v5tmp"; then rm -f "$dst.v5tmp"; echo "cmdline: unexpected characters, skipped"; return 0; fi
  if [ -f "$dst" ] && cmp -s "$dst.v5tmp" "$dst"; then rm -f "$dst.v5tmp"; echo "cmdline: already in place"; return 0; fi
  [ -f "$dst" ] && cp -p "$dst" "$dst.bak-v5-$(date +%Y%m%d-%H%M%S)"
  mv "$dst.v5tmp" "$dst" && echo "cmdline: commandline.txt = $(tr '\n' ' ' <"$dst")"
}

# Checksums of the save slots (SGTA*) under $1; other profile files change without a save.
saves_sum() { (cd "$1" 2>/dev/null && find . -type f -name 'SGTA*' -exec sha256sum {} + | sort -k2); }
list_backups() { ls -1 "$BACKUPS" 2>/dev/null | grep -E '^[0-9]{8}-[0-9]{6}$' | sort; }

# Copy the profile folder when a save differs from the newest backup. $1 = when, for the log.
# The copy is checked before it counts, so a save caught half-written is retried, not kept.
backup_saves() {
  local sum last tmp="$BACKUPS/.partial" name old
  sum=$(saves_sum "$SAVES")
  [ -n "$sum" ] || { echo "$(date '+%T') saves: WARNING no save files in $SAVES ($1)"; return 1; }
  last=$(list_backups | tail -1)
  [ -n "$last" ] && [ "$sum" = "$(saves_sum "$BACKUPS/$last")" ] && return 0
  rm -rf "$tmp"
  mkdir -p "$BACKUPS" && cp -r --preserve=timestamps "$SAVES" "$tmp"
  if [ "$sum" != "$(saves_sum "$tmp")" ]; then
    rm -rf "$tmp"; echo "$(date '+%T') saves: WARNING backup failed ($1)"; return 1
  fi
  name=$(date +%Y%m%d-%H%M%S)
  while [ -e "$BACKUPS/$name" ]; do sleep 1; name=$(date +%Y%m%d-%H%M%S); done
  mv "$tmp" "$BACKUPS/$name" || { echo "$(date '+%T') saves: WARNING backup failed ($1)"; return 1; }
  echo "$(date '+%T') saves: backed up to $name ($1)"
  list_backups | head -n "-$KEEP" | while read -r old; do rm -rf "${BACKUPS:?}/$old"; done
}

# Free swap and available memory in GB, for the log (Android kills DroiDeck near ~5 GB free swap).
mem_free() { awk '/^SwapFree:/ {s=$2} /^MemAvailable:/ {m=$2} END {printf "swap free %.1f GB, mem available %.1f GB", s/1048576, m/1048576}' /proc/meminfo 2>/dev/null; }

# Number of city map archives GTAIV.exe has open (file descriptors + memory maps).
world_open() {
  local p n=0
  p=$(pgrep -f "$GAME" | head -1); [ -n "$p" ] || { echo -1; return; }
  n=$( { ls -l "/proc/$p/fd" 2>/dev/null; cat "/proc/$p/maps" 2>/dev/null; } | grep -ciE "$WORLD")
  echo "${n:-0}"
}

# Keep the log bounded (it is read over adb; 660 KB by 2026-12-15 under v5).
if [ -f "$LOG" ] && [ "$(wc -c <"$LOG")" -gt 524288 ]; then
  tail -n 2000 "$LOG" >"$LOG.tmp" && cat "$LOG.tmp" >"$LOG"; rm -f "$LOG.tmp"
fi

{
  echo "=== $(date '+%F %T') v9 settings"
  [ -e "$OFF_FILE" ] || backup_saves "before launch"
  apply_ff_overrides
  apply_cmdline
} >>"$LOG" 2>&1

# Process state letter from /proc/<pid>/stat (T = stopped), and its CPU ticks (utime + stime).
pstate() { awk '{sub(/^.*\) /, ""); print $1}' "/proc/$1/stat" 2>/dev/null; }
pticks() { awk '{sub(/^.*\) /, ""); print $12 + $13}' "/proc/$1/stat" 2>/dev/null; }

# Stop every Social Club renderer not stopped yet; prints one line per newly frozen pid.
freeze_new() {
  local p
  [ -e "$THAW_FILE" ] && return 0
  for p in $(pgrep -f "$FREEZE"); do
    [ "$(pstate "$p")" = T ] && continue
    kill -STOP "$p" 2>/dev/null && echo "$(date '+%T') froze pid $p"
  done
}
# Resume every Social Club renderer. $1 = why, for the log.
thaw_all() {
  local p n=0
  for p in $(pgrep -f "$FREEZE"); do
    [ "$(pstate "$p")" = T ] || continue
    kill -CONT "$p" 2>/dev/null && n=$((n + 1))
  done
  [ "$n" -gt 0 ] && echo "$(date '+%T') resumed $n Social Club renderer(s) ($1)"
  return 0
}
# 10 s after the freeze: are the renderers still stopped and not using CPU? (proot traces every
# process, so a stop might not hold there.)
check_freeze() {
  local p n=0 held=0 before after
  declare -A t0
  for p in $(pgrep -f "$FREEZE"); do t0[$p]=$(pticks "$p"); done
  sleep 10
  for p in "${!t0[@]}"; do
    [ -d "/proc/$p" ] || continue
    n=$((n + 1)); before=${t0[$p]}; after=$(pticks "$p")
    [ "$(pstate "$p")" = T ] && [ "$after" = "$before" ] && held=$((held + 1))
  done
  if [ "$n" -gt 0 ] && [ "$held" = "$n" ]; then echo "$(date '+%T') freeze holding: $held/$n renderers stopped, no CPU used"
  else echo "$(date '+%T') WARNING freeze not holding: $held/$n renderers stopped with no CPU used"; fi
}

# Wait for gameplay, then freeze Social Club (v9) or close the stub and Rockstar (kill-launcher).
# Returns 1 when the game never ran.
trim() {
  local p t=0 n=0
  for _ in $(seq 1 120); do pgrep -f "$GAME" >/dev/null && break; sleep 5; done
  p=$(pgrep -f "$GAME" | head -1)
  [ -n "$p" ] || { echo "GTAIV.exe never started"; return 1; }
  if ! ls "/proc/$p/fd" >/dev/null 2>&1; then echo "$(date '+%T') cannot read /proc/$p/fd: not trimming (safe)"; return 0; fi
  echo "$(date '+%T') GTAIV.exe up (pid $p), waiting for gameplay"
  while [ "$t" -lt "$MAXWAIT" ]; do
    n=$(world_open)
    [ "$n" = -1 ] && { echo "$(date '+%T') game exited before gameplay, nothing done"; return 0; }
    [ $((t % 60)) -eq 0 ] && echo "$(date '+%T') t=${t}s world archives open: $n"
    [ "$n" -gt 0 ] && break
    sleep 5; t=$((t + 5))
  done
  [ "$n" -gt 0 ] || { echo "$(date '+%T') no gameplay within ${MAXWAIT}s, nothing done"; return 0; }
  echo "$(date '+%T') gameplay detected ($n archives), settling ${SETTLE}s; $(mem_free)"
  sleep "$SETTLE"
  pgrep -f "$GAME" >/dev/null || { echo "$(date '+%T') game already exited, nothing done"; return 0; }
  if [ -z "$KILL_LAUNCHER" ]; then
    if [ -e "$THAW_FILE" ]; then echo "$(date '+%T') gta-trim.thaw present: nothing frozen"
    else
      echo "$(date '+%T') freezing Social Club renderers:"; pgrep -af "$FREEZE" | cut -c1-120
      freeze_new; check_freeze
    fi
    pgrep -f "$GAME" >/dev/null && echo "$(date '+%T') OK: game still running" \
      || echo "$(date '+%T') WARNING: game exited after the freeze"
    echo "$(date '+%T') after trim: $(mem_free)"
    TRIMMED=1; FROZE=1
    return 0
  fi
  echo "$(date '+%T') closing stub:"; pgrep -af "$STUB" | cut -c1-120
  pkill -KILL -f "$STUB"; sleep 1
  echo "$(date '+%T') closing Rockstar:"; pgrep -af "$ROCKSTAR" | cut -c1-120
  pkill -TERM -f "$ROCKSTAR"; sleep 5; pkill -KILL -f "$ROCKSTAR"
  sleep 20
  if pgrep -f "$GAME" >/dev/null; then echo "$(date '+%T') OK: game still running"
  else echo "$(date '+%T') WARNING: game exited after Rockstar processes were closed"; fi
  pgrep -af "$ROCKSTAR" >/dev/null && echo "note: Social Club respawned (expected)"
  echo "$(date '+%T') after trim: $(mem_free)"
  TRIMMED=1
}

# Until the game exits: back up changed saves, and log RockstarService once, ~60 s after the trim.
watch_game() {
  local p t=0
  p=$(pgrep -f "$GAME" | head -1)
  while [ -n "$p" ] && [ -d "/proc/$p" ]; do
    sleep 5; t=$((t + 5))
    if [ -n "$TRIMMED" ] && [ "$t" -ge "${GTA_SERVICE_CHECK:-35}" ]; then
      TRIMMED=
      if pgrep -f 'RockstarService\.exe' >/dev/null; then echo "$(date '+%T') note: RockstarService still running"
      else echo "$(date '+%T') note: RockstarService not running"; fi
      if pgrep -f 'Launcher\\Launcher\.exe' >/dev/null; then echo "$(date '+%T') note: Launcher still running"
      else echo "$(date '+%T') note: Launcher not running"; fi
      echo "$(date '+%T') 60 s after trim: $(mem_free)"
    fi
    [ $((t % SAVE_EVERY)) -eq 0 ] && backup_saves "while playing"
    if [ -n "$FROZE" ]; then
      if [ -e "$THAW_FILE" ]; then thaw_all "gta-trim.thaw present"; else freeze_new; fi
    fi
  done
  echo "$(date '+%T') game exited"
  [ -n "$FROZE" ] && thaw_all "game exited"
  backup_saves "after exit"
}

(
  exec >>"$LOG" 2>&1 </dev/null
  case "$ROCKSTAR" in *RockstarService*) svc="closing RockstarService" ;; *) svc="keeping RockstarService" ;; esac
  case "$ROCKSTAR" in *Launcher*) lch="closing stub + Launcher, $svc" ;; *) lch="freezing Social Club renderers, closing nothing" ;; esac
  echo "=== $(date '+%F %T') start (v9: wait for gameplay, settle ${SETTLE}s, poll 5s, $lch)"
  if [ -e "$OFF_FILE" ]; then echo "disabled (gta-trim.off present)"; exit 0; fi
  TRIMMED=; FROZE=
  trim && watch_game
) &
[ -n "${GAME_LD_PRELOAD+x}" ] && export LD_PRELOAD="$GAME_LD_PRELOAD"
exec "$@"
