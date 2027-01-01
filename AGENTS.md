# Gaming: agent instructions

This is the shared instruction file for every coding agent (Claude Code, Codex, Copilot, Cursor,
Gemini, ...). Claude Code loads it through `CLAUDE.md`. Keep repo rules here, not in per-agent files.

General working rules (verification, testing, git, destructive actions) live in
`~/.claude/CLAUDE.md` (Claude Code) and `~/.gemini/config/GEMINI.md` (Antigravity/Gemini). Read
those files too if your tool does not load them automatically. This file holds only what is
specific to this repo.

## What this repo is

Setup, tools and hard-won context for playing games, mobile first:

- `mobile/`: code that runs on the Galaxy S25+ (Android 17, no root).
  - `android/thermal-hud/`: the Thermal HUD app (`local.thermalhud`): temperature badge over
    games plus the GTA IV overlay closer (accessibility service).
  - `droiddeck/gta-iv/`: `gta-trim.sh`, the Steam launch wrapper for GTA IV inside DroiDeck,
    plus its one-time setup scripts.
  - `droiddeck/morrowind/`: OpenMW for Morrowind inside DroiDeck: `.deb` build script, setup,
    Steam launch wrapper and the mod sync (`openmw-mods.py`, `modlist.txt`).
- `docs/mobile/`: what we learned. Read the relevant page before touching the phone:
  - `phone.md`: adb over Wi-Fi, DeX displays, input injection, network blockers.
  - `droiddeck.md`: DroiDeck (proot Ubuntu + Steam + Proton), how to get files into it.
  - `gta-iv.md`: GTA IV on DroiDeck: FusionFix, memory kills, gta-trim, the Rockstar overlay.
  - `thermals-and-power.md`: throttling thresholds, charging, MacroDroid automation.
  - `morrowind.md`: Morrowind through OpenMW 0.51 (controller menus, mods without Vortex).
  - `emulators.md`: Eden (Switch).
- `docs/pc/`: Windows gaming laptop baseline, tools and notes. Game servers live in the homelab repo.
- `tools/adb-phone`: adb wrapper for the phone (own adb server on port 5038).

## Rules

- **This repo is public.** Never commit device serials, IPs, mDNS/host names, MAC addresses,
  account or profile IDs, Steam user IDs, emails, keystores, credentials, or DDNS/panel URLs.
  Write "the phone", "the home LAN", `<serial>`, `<steam-user-id>` instead. Machine-specific
  values belong in the agent's private memory, or ask the user.
- **Fixes live on the phone.** Every fix or automation for the phone runs ON the phone: in its
  own apps (Thermal HUD), in the DroiDeck proot (gta-trim), or in phone settings. The Mac/PC and
  adb are only for building, installing, diagnosing and testing. No host-side watchers, launchd
  jobs or adb loops as a fix, not even as a stopgap. If something cannot run on the phone, say so
  and ask. (User rule, 2026-12-09.)
- **Never source game keys, firmware, BIOS files or ROMs.** They must come from the user's own
  hardware (e.g. Eden needs keys and firmware dumped from the user's Switch).
- **The user plays while you work.** They often use the DeX monitor at the same time. Take a
  screenshot and check focus before injecting taps or keys. Never quit a running game, stop a
  DroiDeck session or force-stop DroiDeck without asking: unsaved progress is lost.
  `Esc`/Back inside DroiDeck leaves the session.
- **Every phone setting you change gets its undo written down** (in the doc that covers it), with
  the date. Keep backups of game config files before editing (`*.bak-<what>-<date>`).
- **Keep only the current version** of every script, app and config in the repo, the one that is
  installed on the phone or PC. Update it in place and let git history hold the old ones: no
  `-v2`/`-old`/`.bak` copies, archive folders or dated snapshots in the tree. Always update the
  relevant docs, commit, and `git push` every gaming setup change (PC or mobile) in the same
  session so the repo and remote stay in sync. (Always `git push` after committing; user rule,
  2026-12-22.)
- **Mark results honestly** in the docs: VERIFIED (seen working, how), UNTESTED, or FAILED/DEAD
  (and why), each with a date. Dead ends stay documented so nobody retries them.
- **Do everything end-to-end with tools.** Never ask the user to manually click, download,
  configure, or run steps that an agent can do via Playwright MCP, other MCP servers, CLIs, or
  scripts (for both code and non-code tasks). Only hand off when genuinely blocked by login/2FA,
  CAPTCHA, payment, or destructive confirmation. (User rule, 2027-01-01.)

## Commands

- Thermal HUD unit tests: `mobile/android/thermal-hud/build.sh test`
- Thermal HUD build (tests + signed APK): `mobile/android/thermal-hud/build.sh`. Needs
  openjdk@17, Android build-tools 36.1.0 and platform android-36. Signing key
  `~/.android/thermal-hud.keystore` (created on first build; an update over an existing install
  needs the same key). Note: `build.sh test` wipes `build/`, so rebuild before installing.
- gta-trim tests (Linux /proc + procps, so in an Ubuntu container like DroiDeck's proot):
  `docker run --rm -v "$PWD/mobile/droiddeck/gta-iv:/t:ro" ubuntu:24.04 bash /t/test/gta-trim.test.sh`
- Steam launch-options editor tests: `python3 -I -B -m unittest discover -s mobile/droiddeck/test -v`
- openmw-mods tests: `python3 -I -B -m unittest discover -s mobile/droiddeck/morrowind/test -v`
- OpenMW `.deb` build (Docker, arm64): `mobile/droiddeck/morrowind/build-openmw.sh` (`JOBS<=4` on 8 GB)
- Phone shell: `tools/adb-phone shell ...` on macOS, or `adb shell ...` on the Windows gaming PC
  (`adb` is on `PATH` via winget; see `docs/mobile/phone.md` for pairing and blockers).

## Updating the docs

When you learn something or change a setup on the phone, DroiDeck, the Windows gaming PC, or a
game, update the matching `docs/mobile/*.md` or `docs/pc/*.md` page in the same change: dated,
short, and with the undo for anything you changed. Fix or remove statements that turn out to be
wrong instead of appending contradictions, then commit and `git push`.
