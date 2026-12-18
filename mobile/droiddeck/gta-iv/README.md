# gta-trim

Steam launch wrapper for GTA IV inside DroiDeck. It freezes the Social Club renderers (v9; older versions
closed the Rockstar Launcher and Social Club) once the city has loaded, so Android's memory killer stops closing DroiDeck, and backs up the
saves to `/sdcard/Download/gta-saves`. Full background,
version history and known issues: `docs/mobile/gta-iv.md`.

| File | Runs | Purpose |
| --- | --- | --- |
| `gta-trim.sh` | in the proot, at every launch | the wrapper (v9); installed at `/root/gta-trim.sh` |
| `gta-trim-setup.sh` | in the proot, once, Steam closed | installs the wrapper and sets GTA IV's launch options |
| `../steam-launch-options.py` | called by the setup script | edits `localconfig.vdf` (backup made first); shared with Morrowind |
| `test/gta-trim.test.sh` | Ubuntu container | runs the wrapper against fake game/Rockstar processes |

Test: `docker run --rm -v "$PWD/mobile/droiddeck/gta-iv:/t:ro" ubuntu:24.04 bash /t/test/gta-trim.test.sh`

Update the installed wrapper:

```bash
tools/adb-phone push mobile/droiddeck/gta-iv/gta-trim.sh /sdcard/Download/gta-trim.sh
# then in DroiDeck desktop Konsole:
install -m 755 /sdcard/Download/gta-trim.sh /root/gta-trim.sh
```

Turn it off for now: `tools/adb-phone shell touch /sdcard/Download/gta-trim.off` (delete the file
to turn it back on). Logs: `/sdcard/Download/gta-trim.log`.
