#!/bin/bash
# One-time OpenMW setup inside DroiDeck's proot. Run from Konsole in DroiDeck's desktop mode
# with Steam closed, after pushing this folder and the .debs to /sdcard/Download/openmw-setup/:
#
#   bash /sdcard/Download/openmw-setup/openmw-setup.sh
#
# Idempotent: rerun it to update the installed scripts or packages. Log: /sdcard/Download/openmw-setup.log
src=/sdcard/Download/openmw-setup
dst=/root/openmw
exec > >(tee /sdcard/Download/openmw-setup.log) 2>&1
echo "openmw-setup $(date '+%F %T')"
set -u

if pgrep -f 'steamwebhelper|ubuntu12_32/steam' >/dev/null; then
  echo "ABORT: Steam is running (the shortcut edit needs it closed)"; exit 1
fi

mkdir -p "$dst/debs"
install -m 755 "$src/openmw-launch.sh" "$src/openmw-mods.py" "$src/openmw-sync.py" "$src/steam-launch-options.py" "$dst/"
install -m 644 "$src/modlist.txt" "$dst/"
echo "scripts installed in $dst"

# Install private Google Drive OAuth config if staged (used by openmw-sync.py gdrive backend).
if [ -f "$src/rclone.conf" ]; then
  mkdir -p "$HOME/.config/rclone"
  install -m 600 "$src/rclone.conf" "$HOME/.config/rclone/rclone.conf"
  rm -f "$src/rclone.conf"
  echo "installed $HOME/.config/rclone/rclone.conf (removed staged copy)"
fi

if ls "$src"/debs/*.deb >/dev/null 2>&1; then
  rm -f "$dst"/debs/*.deb
  cp "$src"/debs/openmw_*.deb "$src"/debs/openmw-data_*.deb "$src"/debs/openmw-launcher_*.deb "$dst/debs/"
  apt-get update -qq
  # Local files: apt resolves their dependencies from Ubuntu 26.04 only.
  DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "$dst"/debs/*.deb || {
    echo "ABORT: apt install failed"; exit 1; }
fi
[ -x /usr/games/openmw ] || { echo "ABORT: openmw not installed"; exit 1; }
# RAR support for 7-Zip (multiverse). The proot's unrar is unrar-free: it fails on solid and
# newer RARs (Better Heads, Better Sounds patch, 2026-12-17).
# (dpkg-query -W alone succeeds for known-but-not-installed packages: check the status.)
if ! dpkg-query -W -f '${Status}' 7zip-rar 2>/dev/null | grep -q 'install ok installed'; then
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends 7zip-rar || echo "WARN: 7zip-rar not installed"
fi
dpkg-query -W openmw openmw-data openmw-launcher

ini="/root/.local/share/Steam/steamapps/common/Morrowind/Morrowind.ini"
cfg="$HOME/.config/openmw/openmw.cfg"
mkdir -p "$(dirname "$cfg")"
if [ ! -s "$cfg" ]; then
  : >"$cfg"
  # Fallback values from Morrowind.ini; data/content lines are owned by openmw-mods.py.
  /usr/games/openmw-iniimporter -i "$ini" -c "$cfg" && echo "Morrowind.ini imported"
else
  echo "openmw.cfg exists, not re-importing Morrowind.ini"
fi

python3 "$dst/openmw-mods.py" settings
python3 "$dst/openmw-mods.py" sync
# Install MOMW Post Processing Pack's shaders.yaml preset (tuned for Adreno 830 clouds quality).
sh_src="/root/games/morrowind-mods/momw-post-processing-pack/00 RecommendedConfig/shaders.yaml"
sh_dst="$HOME/.config/openmw/shaders.yaml"
if [ -f "$sh_src" ]; then
  sh_tmp=$(mktemp)
  sed -e 's/sampling_quality: 3\.5/sampling_quality: 2.0/' \
      -e 's/cloud_detail: 3/cloud_detail: 2/' \
      -e 's/mist_swirling: true/mist_swirling: false/' \
      -e 's/^    N: 50$/    N: 25/' "$sh_src" >"$sh_tmp"
  if ! cmp -s "$sh_tmp" "$sh_dst" 2>/dev/null; then
    [ -f "$sh_dst" ] && cp -p "$sh_dst" "$sh_dst.bak-postproc-$(date +%Y%m%d%H%M%S)"
    cp "$sh_tmp" "$sh_dst"
    echo "installed tuned MOMW shaders.yaml preset"
  fi
  rm -f "$sh_tmp"
fi
python3 "$dst/openmw-mods.py" shortcut "$dst/openmw-launch.sh"
# Steam's own Morrowind entry starts OpenMW too (Play button, playtime).
for f in /root/.local/share/Steam/userdata/*/config/localconfig.vdf; do
  [ -e "$f" ] || continue
  cp -p "$f" "$f.bak-openmw-$(date +%Y%m%d%H%M%S)"
  echo "== $f"; python3 "$dst/steam-launch-options.py" "$f" 22320 "$dst/openmw-launch.sh"
done
echo "DONE"
