# PC gaming

Windows gaming laptop baseline and PC-side notes, following the same layout as mobile
(`pc/` for code when added, `docs/pc/` for context).

## Machine baseline (2026-12-22, VERIFIED)

- **Hardware**: Dell G15 5530, Intel Core i5-13450HX, NVIDIA GeForce RTX 3050 6GB Laptop GPU
  (+ Intel UHD integrated graphics), 64 GB RAM.
- **OS**: Windows 11 Home (Build 26300).
- **Gaming platforms & mod tools**:
  - Steam (`C:\Program Files (x86)\Steam`).
  - Vortex mod manager (`C:\Program Files\Black Tree Gaming Ltd\Vortex`).
- **Companion / dev tools on Windows**:
  - `git` 2.55 (Git Credential Manager).
  - `adb` 37.0.4 on `PATH` (via winget `Google.PlatformTools`) for phone diagnostics/installs.
  - Node.js / npm.
  - Note: `python` / `python3` are not installed yet (only the Windows Store app execution alias).

## Related things that live elsewhere

- Dedicated game servers (Pterodactyl on the home game-server node, e.g. Satisfactory) are
  documented and deployed from the homelab repo, not here.
- The Windows gaming PC sits behind the home OpenWrt VPN router. LAN game servers need an explicit
  firewall exception there (homelab repo).
- Remote desktop: a black screen in Jump Desktop was the client's Privacy Mode, not the PC.
