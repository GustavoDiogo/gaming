# Morrowind (OpenMW) on DroiDeck

OpenMW 0.51 runs natively (arm64) inside DroiDeck's proot instead of Morrowind.exe under Proton:
native controller support with gamepad menus, and no x86 emulation. It reads the Steam copy's
`Data Files`. Mods are handled by a small sync script in place of Vortex. Background and
status: `docs/mobile/morrowind.md`.

| File | Runs | Purpose |
| --- | --- | --- |
| `build-openmw.sh` | Mac (Docker, arm64) | rebuilds Ubuntu 26.10's OpenMW 0.51 source package for 26.04 -> `.deb`s |
| `openmw-setup.sh` | proot, once, Steam closed | installs the `.deb`s and scripts, imports Morrowind.ini, sets controller settings, points Steam's Morrowind (22320) at OpenMW, adds a non-Steam shortcut |
| `openmw-launch.sh` | proot, every launch (Morrowind's Play button) | syncs mods & saves with Google Drive, updates `openmw.cfg`, starts OpenMW, pushes saves back on exit |
| `openmw-mods.py` | called by the scripts above (and PC) | mod sync (`sync`), `settings [mobile\|pc]`, Steam `shortcut` |
| `openmw-sync.py` | called by `openmw-launch.sh` and PC launcher | Google Drive bidirectional save sync (`saves`), incremental MD5 mod pull (`mods`), and initial mod exporter (`export-mods`) |
| `modlist.txt` | default mod list | copied to `/sdcard/Download/morrowind-mods/modlist.txt` on first sync |
| `test/test_openmw_mods.py` | Mac | unit tests |

Test: `python3 -I -B -m unittest discover -s mobile/droiddeck/morrowind/test -v`

## Install or update

```bash
mobile/droiddeck/morrowind/build-openmw.sh          # ~20 min, writes ./out/*.deb (git-ignored)
tools/adb-phone shell mkdir -p /sdcard/Download/openmw-setup/debs
tools/adb-phone push mobile/droiddeck/morrowind/{openmw-setup.sh,openmw-launch.sh,openmw-mods.py,modlist.txt} mobile/droiddeck/steam-launch-options.py /sdcard/Download/openmw-setup/
tools/adb-phone push mobile/droiddeck/morrowind/out/*.deb /sdcard/Download/openmw-setup/debs/
# then in DroiDeck desktop Konsole (Steam closed):
bash /sdcard/Download/openmw-setup/openmw-setup.sh
```

## Adding mods

1. Download the mod archive (`.7z`, `.zip` or `.rar`) on any device and put it in
   `/sdcard/Download/morrowind-mods/` (phone's Download folder, `morrowind-mods`).
2. Optional: add a line for it in `/sdcard/Download/morrowind-mods/modlist.txt` to set its load
   order, option folders and plugins. Without a line it loads last with auto-detected folders.
3. Press Play on Morrowind in Steam. The launch extracts new archives and rewrites
   `openmw.cfg`. Result: `/sdcard/Download/openmw-launch.log`.

`modlist.txt` options (see its header): `.` for the archive's top folder, `a/b` for nested
option folders, `groundcover: X.esp` for grass plugins, `fallback: Key,Value` to override an
`openmw.cfg` fallback line (the HD intro uses it), plugins whose masters are not loaded before
them are skipped with an `ERROR` line in the launch log instead of stopping OpenMW.

A **folder** in the inbox (instead of an archive) is used where it is, never copied or pruned:
for multi-GB packs that should exist once on the phone (the voice packs are pushed this way).

Remove a mod: set its folder column to `off` in `modlist.txt` (its extracted folder is pruned at
the next launch; by default `openmw-mods.py` deletes each inbox archive once cleanly extracted so
phone storage is not duplicated — set `OPENMW_DELETE_ARCHIVES=0` to keep archives). Mods that need
MWSE or MGE XE (Windows engine extensions) do not work in OpenMW.
`openmw.cfg`'s `data=`, `content=` and `fallback-archive=` lines belong to the sync: changes made
in the OpenMW launcher's Data Files tab are overwritten at the next launch.
