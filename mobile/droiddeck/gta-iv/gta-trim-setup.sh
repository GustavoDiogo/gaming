#!/bin/bash
exec > >(tee /sdcard/Download/gta-trim-setup.log) 2>&1
echo "setup $(date '+%F %T')"
command -v pgrep pkill python3 || { echo "MISSING TOOL"; exit 1; }
if pgrep -x steam >/dev/null || pgrep -f steamwebhelper >/dev/null; then echo "ABORT: Steam is running"; exit 1; fi
install -m 755 /sdcard/Download/gta-trim.sh /root/gta-trim.sh && echo "wrapper installed"
n=0
for f in /root/.local/share/Steam/userdata/*/config/localconfig.vdf; do
  [ -e "$f" ] || continue
  cp -p "$f" "$f.bak-gtatrim-$(date +%Y%m%d%H%M%S)"
  echo "== $f"; python3 /sdcard/Download/steam-launch-options.py "$f" 12210 /root/gta-trim.sh && n=$((n+1))
done
echo "DONE: $n config(s) updated"
