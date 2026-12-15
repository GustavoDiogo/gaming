#!/usr/bin/env bash
# Tests gta-trim.sh against fake GTA IV / Rockstar processes. Linux only (needs /proc, procps
# pgrep): run it in an Ubuntu container, like DroiDeck's proot:
#   docker run --rm -v "$PWD/mobile/droiddeck/gta-iv:/t:ro" ubuntu:24.04 bash /t/test/gta-trim.test.sh
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=$(mktemp -d); trap 'pkill -f "fake-gta-test" 2>/dev/null; rm -rf "$W"' EXIT
fails=0
ok()   { echo "ok   $1"; }
fail() { echo "FAIL $1"; fails=$((fails + 1)); }

mkdir -p "$W/game/pc/data/maps" "$W/game/plugins"; : >"$W/game/pc/data/maps/a.img"
printf '[MAIN]\r\nBloom = 1\r\n' >"$W/game/plugins/GTAIV.EFLC.FusionFix.cfg"

# fake NAME: a long-lived process whose command line is NAME (Windows path, like under Proton)
fake() { (exec -a "$1 fake-gta-test" sleep 600) & }
start_rockstar() {
  fake 'S:\steamapps\common\Grand Theft Auto IV\GTAIV\PlayGTAIV.exe'
  fake 'C:\Program Files\Rockstar Games\Launcher\Launcher.exe'
  fake 'C:\Program Files\Rockstar Games\Launcher\RockstarService.exe'
  fake 'C:\Program Files\Rockstar Games\Launcher\ThirdParty\Crashpad\RockstarErrorHandler.exe'
  fake 'C:\Program Files\Rockstar Games\Social Club\SocialClubHelper.exe --type=renderer'
}
# the game: holds a city map archive open, like GTAIV.exe once a game is loaded
start_game() { (exec 3<"$W/game/pc/data/maps/a.img"; exec -a 'S:\steamapps\common\Grand Theft Auto IV\GTAIV\GTAIV.exe fake-gta-test' sleep 600) & }
alive() { pgrep -f "$1" >/dev/null; }

run_case() {  # $1 = name, $2 = 1 to create the kill-service file
  local log="$W/$1.log" ksf="$W/$1.kill-service"
  [ "$2" = 1 ] && : >"$ksf"
  start_rockstar; start_game; sleep 1
  GTA_TRIM_LOG="$log" GTA_TRIM_SETTLE=1 GTA_TRIM_KILL_SERVICE="$ksf" GTA_TRIM_OFF="$W/none" \
    GTA_GAMEDIR="$W/game" GTA_FF_OVR="$W/none" GTA_CMDLINE_SRC="$W/none" \
    LD_PRELOAD=/nonexistent/gameoverlayrenderer.so \
    bash "$HERE/gta-trim.sh" true
  for _ in $(seq 1 40); do grep -q "OK: game still running\|WARNING" "$log" 2>/dev/null && break; sleep 1; done
  echo "--- $1 log:"; sed 's/^/    /' "$log"
}

run_case keep 0
log="$W/keep.log"
grep -q "start (v6: .*keeping RockstarService)" "$log" && ok "keep: logs v6, keeping RockstarService" || fail "keep: start line"
alive 'RockstarService\.exe' && ok "keep: RockstarService still running" || fail "keep: RockstarService was killed"
alive 'Launcher\\Launcher\.exe' && fail "keep: Launcher survived" || ok "keep: Launcher closed"
alive 'SocialClubHelper\.exe' && fail "keep: Social Club survived" || ok "keep: Social Club closed"
alive '\\PlayGTAIV\.exe' && fail "keep: stub survived" || ok "keep: stub closed"
alive '\\GTAIV\.exe' && ok "keep: game untouched" || fail "keep: game was killed"
grep -q "ld.so" "$log" && fail "keep: ld.so noise in log" || ok "keep: no ld.so noise"
grep -q "OK: game still running" "$log" && ok "keep: reports game still running" || fail "keep: no OK line"
pkill -f fake-gta-test; sleep 1

run_case kill 1
log="$W/kill.log"
grep -q "closing RockstarService" "$log" && ok "kill-service file: logged" || fail "kill-service file: start line"
alive 'RockstarService\.exe' && fail "kill-service file: RockstarService survived" || ok "kill-service file: RockstarService closed (v5 behavior)"
pkill -f fake-gta-test; sleep 1

# The game itself still gets Steam's LD_PRELOAD (only the wrapper's own tools drop it).
out=$(GTA_TRIM_LOG="$W/env.log" GTA_TRIM_OFF="$W/off" GTA_GAMEDIR="$W/game" GTA_FF_OVR="$W/none" \
  GTA_CMDLINE_SRC="$W/none" LD_PRELOAD=/nonexistent/x.so bash "$HERE/gta-trim.sh" \
  /usr/bin/env 2>/dev/null | grep '^LD_PRELOAD=')
[ "$out" = "LD_PRELOAD=/nonexistent/x.so" ] && ok "game keeps LD_PRELOAD" || fail "game lost LD_PRELOAD ('$out')"
out=$(GTA_TRIM_LOG="$W/env.log" GTA_TRIM_OFF="$W/off" GTA_GAMEDIR="$W/game" GTA_FF_OVR="$W/none" \
  GTA_CMDLINE_SRC="$W/none" env -u LD_PRELOAD bash "$HERE/gta-trim.sh" /usr/bin/env | grep -c '^LD_PRELOAD=')
[ "$out" = 0 ] && ok "no LD_PRELOAD invented when Steam set none" || fail "LD_PRELOAD appeared"

# Log rotation: a log over 512 KB is cut to its last 2000 lines before anything is appended.
big="$W/big.log"; seq 1 200000 >"$big"
GTA_TRIM_LOG="$big" GTA_TRIM_OFF="$W/off" GTA_GAMEDIR="$W/game" GTA_FF_OVR="$W/none" GTA_CMDLINE_SRC="$W/none" \
  bash -c ': >"$GTA_TRIM_OFF"; bash "$0" true' "$HERE/gta-trim.sh"; sleep 1
n=$(wc -l <"$big"); first=$(head -1 "$big")
[ "$n" -le 2010 ] && [ "$first" = 198001 ] && ok "rotation: cut to last 2000 lines ($n lines)" || fail "rotation: $n lines, first '$first'"
small="$W/small.log"; seq 1 100 >"$small"
GTA_TRIM_LOG="$small" GTA_TRIM_OFF="$W/off" GTA_GAMEDIR="$W/game" GTA_FF_OVR="$W/none" GTA_CMDLINE_SRC="$W/none" \
  bash "$HERE/gta-trim.sh" true; sleep 1
[ "$(head -1 "$small")" = 1 ] && ok "rotation: small log untouched" || fail "rotation: small log was cut"

echo; [ "$fails" -eq 0 ] && echo "all gta-trim tests passed" || { echo "$fails FAILED"; exit 1; }
