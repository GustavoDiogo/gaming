#!/usr/bin/env bash
# Tests gta-trim.sh against fake GTA IV / Rockstar processes. Linux only (needs /proc, procps
# pgrep): run it in an Ubuntu container, like DroiDeck's proot:
#   docker run --rm -v "$PWD/mobile/droiddeck/gta-iv:/t:ro" ubuntu:24.04 bash /t/test/gta-trim.test.sh
set -u
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=$(mktemp -d); trap 'pkill -f "fake-gta-test" 2>/dev/null; rm -rf "$W"' EXIT
fails=0
export GTA_SAVES="$W/saves" GTA_BACKUPS="$W/backups" GTA_SAVE_EVERY=5 GTA_SERVICE_CHECK=5 GTA_TRIM_THAW="$W/thaw"
mkdir -p "$W/saves/ABCD1234"; echo one >"$W/saves/ABCD1234/SGTA400"; echo cfg >"$W/saves/ABCD1234/other.dat"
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
  fake 'C:\Program Files\Rockstar Games\Social Club\SocialClubHelper.exe --type=renderer --rgsc-is-launcher=1'
  fake 'C:\Program Files\Rockstar Games\Social Club\SocialClubHelper.exe --type=gpu-process'
  fake 'C:\Program Files\Rockstar Games\Social Club\SocialClubHelper.exe --rgsc-is-launcher=1'
}
REND='SocialClubHelper\.exe --type=renderer'
# state letters (T = stopped) of every process matching $1, sorted and joined
states() { local p; for p in $(pgrep -f "$1"); do awk '{sub(/^.*\) /, ""); print $1}' "/proc/$p/stat"; done | sort | tr -d '\n'; }
# the game: holds a city map archive open, like GTAIV.exe once a game is loaded
start_game() { (exec 3<"$W/game/pc/data/maps/a.img"; exec -a 'S:\steamapps\common\Grand Theft Auto IV\GTAIV\GTAIV.exe fake-gta-test' sleep 600) & }
alive() { pgrep -f "$1" >/dev/null; }

run_case() {  # $1 = name, $2 = 1 to create the kill-service file, $3 = 1 for kill-launcher
  local log="$W/$1.log" ksf="$W/$1.kill-service" klf="$W/$1.kill-launcher"
  [ "$2" = 1 ] && : >"$ksf"
  [ "${3:-0}" = 1 ] && : >"$klf"
  start_rockstar; start_game; sleep 1
  GTA_TRIM_LOG="$log" GTA_TRIM_SETTLE=1 GTA_TRIM_KILL_SERVICE="$ksf" GTA_TRIM_KILL_LAUNCHER="$klf" GTA_TRIM_OFF="$W/none" \
    GTA_GAMEDIR="$W/game" GTA_FF_OVR="$W/none" GTA_CMDLINE_SRC="$W/none" \
    LD_PRELOAD=/nonexistent/gameoverlayrenderer.so \
    bash "$HERE/gta-trim.sh" true
  for _ in $(seq 1 40); do grep -q "OK: game still running\|WARNING: game" "$log" 2>/dev/null && break; sleep 1; done
  echo "--- $1 log:"; sed 's/^/    /' "$log"
}

run_case keep 0
log="$W/keep.log"
grep -q "start (v9: .*freezing Social Club renderers, closing nothing)" "$log" && ok "freeze: logs v9 freeze mode" || fail "freeze: start line"
alive 'RockstarService\.exe' && ok "freeze: RockstarService still running" || fail "freeze: RockstarService was killed"
alive 'Launcher\\Launcher\.exe' && ok "freeze: Launcher still running" || fail "freeze: Launcher was killed"
alive '\\PlayGTAIV\.exe' && ok "freeze: stub still running" || fail "freeze: stub was killed"
alive 'RockstarErrorHandler\.exe' && ok "freeze: error handler still running" || fail "freeze: error handler was killed"
[ "$(states "$REND")" = T ] && ok "freeze: Social Club renderer stopped, not killed" || fail "freeze: renderer state '$(states "$REND")'"
[ "$(states 'SocialClubHelper\.exe --type=gpu-process')" != T ] && [ "$(states 'SocialClubHelper\.exe --rgsc')" != T ] \
  && ok "freeze: Social Club browser and GPU process not stopped" || fail "freeze: stopped more than renderers"
grep -q "froze pid" "$log" && ok "freeze: logs frozen pid" || fail "freeze: no froze line"
grep -q "freeze holding: 1/1 renderers stopped" "$log" && ok "freeze: verified holding" || fail "freeze: no holding line"
grep -qE "closing (stub|Rockstar)" "$log" && fail "freeze: logged closing something" || ok "freeze: nothing closed"
grep -qE "gameplay detected .*swap free [0-9.]+ GB, mem available [0-9.]+ GB" "$log" && ok "freeze: memory logged at gameplay" || fail "freeze: no memory at gameplay"
grep -qE "after trim: swap free [0-9.]+ GB" "$log" && ok "freeze: memory logged after trim" || fail "freeze: no memory after trim"
alive '\\GTAIV\.exe' && [ "$(states '\\GTAIV\.exe')" != T ] && ok "freeze: game untouched" || fail "freeze: game killed or stopped"
grep -q "ld.so" "$log" && fail "freeze: ld.so noise in log" || ok "freeze: no ld.so noise"
grep -q "OK: game still running" "$log" && ok "freeze: reports game still running" || fail "freeze: no OK line"
# a renderer that appears later is frozen too
fake 'C:\Program Files\Rockstar Games\Social Club\SocialClubHelper.exe --type=renderer --rgsc-is-launcher=0'
for _ in $(seq 1 12); do [ "$(states "$REND")" = TT ] && break; sleep 1; done
[ "$(states "$REND")" = TT ] && ok "freeze: new renderer frozen too" || fail "freeze: new renderer state '$(states "$REND")'"
# gta-trim.thaw resumes them mid-game and keeps them running
: >"$W/thaw"
for _ in $(seq 1 12); do [ "$(states "$REND")" = SS ] && break; sleep 1; done
[ "$(states "$REND")" = SS ] && grep -q "resumed 2 Social Club renderer(s) (gta-trim.thaw present)" "$log" \
  && ok "thaw file: renderers resumed" || fail "thaw file: state '$(states "$REND")'"
sleep 6; [ "$(states "$REND")" = SS ] && ok "thaw file: not frozen again" || fail "thaw file: refrozen"
rm -f "$W/thaw"
for _ in $(seq 1 12); do [ "$(states "$REND")" = TT ] && break; sleep 1; done
[ "$(states "$REND")" = TT ] && ok "thaw file removed: frozen again" || fail "thaw removed: state '$(states "$REND")'"

# Save backups, in the same session (the game is still running here).
backups() { ls -1 "$W/backups" 2>/dev/null | wc -l; }
newest() { ls -1 "$W/backups" | tail -1; }
waitlog() { for _ in $(seq 1 25); do grep -q "$1" "$2" && return 0; sleep 1; done; return 1; }  # $1 pattern, $2 log
grep -q "saves: backed up .*before launch" "$log" && [ "$(backups)" = 1 ] && ok "saves: backed up before launch" || fail "saves: before launch ($(backups))"
[ "$(cat "$W/backups/$(newest)/ABCD1234/other.dat")" = cfg ] && ok "saves: whole profile copied" || fail "saves: profile incomplete"
waitlog "RockstarService still running" "$log" && ok "service: logged as still running" || fail "service: not logged"
waitlog "note: Launcher still running" "$log" && ok "launcher: logged as still running" || fail "launcher: not logged"
waitlog "60 s after trim: swap free" "$log" && ok "memory logged at the later check" || fail "no memory at the later check"
echo noise >"$W/saves/ABCD1234/other.dat"; sleep 12
[ "$(backups)" = 1 ] && ok "saves: no new backup without a changed save" || fail "saves: $(backups) backups without a change"
echo two >"$W/saves/ABCD1234/SGTA400"
waitlog "saves: backed up .*while playing" "$log" && [ "$(cat "$W/backups/$(newest)/ABCD1234/SGTA400")" = two ] \
  && ok "saves: backed up while playing" || fail "saves: while playing"
echo three >"$W/saves/ABCD1234/SGTA401"; pkill -f 'GTAIV\\GTAIV\.exe fake-gta-test'
waitlog "resumed 2 Social Club renderer(s) (game exited)" "$log" && [ "$(states "$REND")" = SS ] \
  && ok "game exit: renderers resumed" || fail "game exit: state '$(states "$REND")'"
pkill -f fake-gta-test
waitlog "saves: backed up .*\(while playing\|after exit\)" "$log"; waitlog "game exited" "$log"; sleep 2
[ "$(cat "$W/backups/$(newest)/ABCD1234/SGTA401" 2>/dev/null)" = three ] && ok "saves: last save kept after exit" || fail "saves: after exit"
[ "$(cat "$W/backups/$(ls -1 "$W/backups" | head -1)/ABCD1234/SGTA400")" = one ] && ok "saves: older version still there" || fail "saves: old version lost"
[ ! -e "$W/backups/.partial" ] && ok "saves: no partial copy left" || fail "saves: partial left"
pgrep -f "gta-trim.sh true" >/dev/null && fail "wrapper still running after the game" || ok "wrapper ends with the game"

run_case launcher 0 1
log="$W/launcher.log"
grep -q "v9: .*closing stub + Launcher, keeping RockstarService" "$log" && ok "kill-launcher file: logged" || fail "kill-launcher file: start line"
alive 'Launcher\\Launcher\.exe' && fail "kill-launcher file: Launcher survived" || ok "kill-launcher file: Launcher closed (v7 behavior)"
alive '\\PlayGTAIV\.exe' && fail "kill-launcher file: stub survived" || ok "kill-launcher file: stub closed"
alive 'RockstarService\.exe' && ok "kill-launcher file: RockstarService kept" || fail "kill-launcher file: RockstarService killed"
waitlog "note: Launcher not running" "$log" && ok "launcher: logged as not running" || fail "launcher: wrong state logged"
alive 'SocialClubHelper\.exe' && fail "kill-launcher file: Social Club survived" || ok "kill-launcher file: Social Club closed, not frozen"
grep -q "froze pid" "$log" && fail "kill-launcher file: froze something" || ok "kill-launcher file: no freeze"
pkill -f fake-gta-test; sleep 1

run_case kill 1 1
log="$W/kill.log"
grep -q "closing RockstarService" "$log" && ok "kill-service file: logged" || fail "kill-service file: start line"
alive 'RockstarService\.exe' && fail "kill-service file: RockstarService survived" || ok "kill-service file: RockstarService closed (v5 behavior)"
waitlog "RockstarService not running" "$log" && ok "service: logged as not running" || fail "service: wrong state logged"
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

# Backup edge cases: "true" stands in for the game; the trim then just waits and is killed.
once() { env "$@" GTA_TRIM_LOG="$W/once.log" GTA_GAMEDIR="$W/game" GTA_FF_OVR="$W/none" GTA_CMDLINE_SRC="$W/none" \
  bash "$HERE/gta-trim.sh" echo launched; pkill -f "$HERE/gta-trim.sh"; }
: >"$W/once.log"
B="$W/prune"; mkdir -p "$B/20200101-000001" "$B/20200101-000002" "$B/20200101-000003" "$B/my-own-copy"
once GTA_BACKUPS="$B" GTA_BACKUPS_KEEP=2 GTA_TRIM_OFF="$W/none" >/dev/null
[ "$(ls -1 "$B" | grep -c '^20')" = 2 ] && [ ! -e "$B/20200101-000002" ] && [ -e "$B/20200101-000003" ] && [ -e "$B/my-own-copy" ] \
  && ok "prune: newest kept, other folders untouched" || fail "prune: $(ls -1 "$B" | tr '\n' ' ')"
: >"$W/notadir"
out=$(once GTA_BACKUPS="$W/notadir/x" GTA_TRIM_OFF="$W/none")
[ "$out" = launched ] && grep -q "WARNING backup failed" "$W/once.log" && ok "backup failure: logged, game still launches" || fail "backup failure: '$out'"
mkdir -p "$W/empty"; once GTA_SAVES="$W/empty" GTA_BACKUPS="$W/b-empty" GTA_TRIM_OFF="$W/none" >/dev/null
[ ! -e "$W/b-empty" ] && grep -q "WARNING no save files" "$W/once.log" && ok "no saves: warns, writes nothing" || fail "no saves case"
: >"$W/off2"; once GTA_BACKUPS="$W/b-off" GTA_TRIM_OFF="$W/off2" >/dev/null
[ ! -e "$W/b-off" ] && ok "gta-trim.off: no backup" || fail "gta-trim.off still backs up"

echo; [ "$fails" -eq 0 ] && echo "all gta-trim tests passed" || { echo "$fails FAILED"; exit 1; }
