@AGENTS.md

## Claude Code specifics

- The repo rules are in `AGENTS.md` (imported above) so every agent shares them. Add new rules
  there, not here.
- Machine-specific values this public repo must not hold (phone serial, current IPs, display IDs,
  Steam user ID) are in Claude's auto-memory (`s25-adb-and-droiddeck`,
  `phone-fixes-live-on-the-phone`). Verify them against the phone before use: they drift
  (mDNS names re-randomize on reboot, DeX display IDs change on replug).
