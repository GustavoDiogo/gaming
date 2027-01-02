#!/usr/bin/env python3
"""OpenMW mod sync, Steam shortcut and settings helper for DroiDeck's proot.

A small stand-in for a mod manager. Drop mod archives (.7z/.zip/.rar) into the inbox folder on
the phone's storage; `sync` extracts each one once, then rewrites the data=/content= lines of
openmw.cfg from modlist.txt (load order = line order, later lines win).

  openmw-mods.py sync                 # at every launch (openmw-launch.sh calls it)
  openmw-mods.py settings             # set the controller/video defaults in settings.cfg
  openmw-mods.py shortcut EXE         # add a non-Steam game shortcut (Steam must be closed)

Paths can be overridden with environment variables (used by the tests): MW_DATA, OPENMW_CFG_DIR,
MODS_IN, MODS_DIR, STEAM_ROOT.
"""
import fnmatch
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile
import zlib
from pathlib import Path

HOME = Path(os.environ.get("HOME", "/root"))
MW_DATA = Path(os.environ.get(
    "MW_DATA", "/root/.local/share/Steam/steamapps/common/Morrowind/Data Files"))
CFG_DIR = Path(os.environ.get("OPENMW_CFG_DIR", HOME / ".config/openmw"))
MODS_IN = Path(os.environ.get("MODS_IN", "/sdcard/Download/morrowind-mods"))
MODS_DIR = Path(os.environ.get("MODS_DIR", "/root/games/morrowind-mods"))
DELETE_ARCHIVES = os.environ.get("OPENMW_DELETE_ARCHIVES", "1") != "0"
EXTRA_DATA_DIRS = [Path(p) for p in os.environ.get("OPENMW_EXTRA_DATA_DIRS", "").split(os.pathsep) if p.strip()]
STEAM_ROOT = Path(os.environ.get("STEAM_ROOT", "/root/.local/share/Steam"))
DEFAULT_MODLIST = Path(__file__).resolve().with_name("modlist.txt")

MASTERS = ["Morrowind.esm", "Tribunal.esm", "Bloodmoon.esm"]
MASTER_BSAS = ["Morrowind.bsa", "Tribunal.bsa", "Bloodmoon.bsa"]
ARCHIVE_EXT = (".7z", ".zip", ".rar")
CONTENT_EXT = (".esm", ".esp", ".omwaddon", ".omwscripts", ".omwgame")
DATA_DIRS = {"meshes", "textures", "icons", "bookart", "sound", "music", "splash", "fonts",
             "video", "scripts", "l10n", "shaders", "distantland", "grass", "animations"}
MANAGED_KEYS = ("data=", "content=", "fallback-archive=", "groundcover=")
GC = "groundcover:"  # modlist plugin prefix: load as OpenMW groundcover (grass), not as content
BEFORE_RE = re.compile(r"^before\s+(\S+\.es[mp])\s*:\s*(.+)$", re.I)  # "before Bloodmoon.esm: X.esm"
BF = "before:"       # internal form: "before:<master>|<plugin>"
FB = "fallback:"     # modlist entry "fallback: Key,Value": override that fallback= line while the mod is active
MARK = "# managed by openmw-mods.py: data/content/fallback-archive/groundcover lines are rewritten at launch"


def log(msg):
    print(f"openmw-mods: {msg}", flush=True)


# ---------------------------------------------------------------- mod list

class Mod:
    def __init__(self, pattern, folders, plugins, line):
        self.pattern, self.folders, self.plugins, self.line = pattern, folders, plugins, line

    def __repr__(self):
        return f"Mod({self.pattern!r}, {self.folders!r}, {self.plugins!r})"


def parse_modlist(text):
    """`pattern | folders | plugins` per line. folders: auto or ;-list. plugins: auto, ;-list or empty."""
    mods = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) != 3 or not parts[0]:
            log(f"modlist line {n} ignored (need 'pattern | folders | plugins'): {raw!r}")
            continue
        if parts[1].lower() == "off":
            mods.append(Mod(parts[0], "off", [], n))
            continue
        folders = "auto" if parts[1].lower() in ("", "auto") else [f.strip() for f in parts[1].split(";") if f.strip()]
        plugins = "auto" if parts[2].lower() == "auto" else [p.strip() for p in parts[2].split(";") if p.strip()]
        mods.append(Mod(parts[0], folders, plugins, n))
    return mods


def load_modlist():
    path = MODS_IN / "modlist.txt"
    if not path.exists() and DEFAULT_MODLIST.exists():
        MODS_IN.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(DEFAULT_MODLIST, path)
        log(f"created {path} from the default list")
    return parse_modlist(path.read_text(encoding="utf-8")) if path.exists() else []


# ---------------------------------------------------------------- archives

def archive_stem(name):
    for ext in ARCHIVE_EXT:
        if name.lower().endswith(ext):
            return name[: -len(ext)]
    return name


def source_tag(archive):
    st = archive.stat()
    return f"{archive.name}\t{st.st_size}\t{int(st.st_mtime)}\n"


def extract(archive):
    """Extract once into MODS_DIR/<stem>; re-extract when the archive changes. Returns the dir.
    A folder in the inbox is used where it is."""
    if archive.is_dir():
        return archive
    dest = MODS_DIR / archive_stem(archive.name)
    tag = source_tag(archive)
    marker = dest / ".openmw-mods-source"
    if marker.exists() and marker.read_text(encoding="utf-8") == tag:
        return dest
    tmp = MODS_DIR / f".tmp-{os.getpid()}-{dest.name}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    log(f"extracting {archive.name}")
    low = archive.name.lower()
    try:
        if low.endswith(".zip"):
            with zipfile.ZipFile(archive) as z:
                z.extractall(tmp)
        else:
            sevenz = shutil.which("7z") or (r"C:\Program Files\7-Zip\7z.exe" if os.name == "nt" and Path(r"C:\Program Files\7-Zip\7z.exe").exists() else None)
            if sevenz:
                r = subprocess.run([sevenz, "x", "-y", f"-o{tmp}", str(archive)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            elif os.name == "nt" and shutil.which("tar"):
                # Windows 11 bsdtar (libarchive) natively extracts .7z and .rar without 7-Zip.
                r = subprocess.run(["tar", "-xf", str(archive), "-C", str(tmp)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            else:
                r = subprocess.run(["7z", "x", "-y", f"-o{tmp}", str(archive)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            if r.returncode != 0 and low.endswith(".rar") and shutil.which("unrar"):
                r = subprocess.run(["unrar", "x", "-o+", str(archive), f"{tmp}/"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            if r.returncode != 0:
                raise RuntimeError(r.stderr.strip()[-400:])
    except Exception as e:  # keep going with the other mods
        shutil.rmtree(tmp, ignore_errors=True)
        log(f"ERROR extracting {archive.name}: {e}")
        return None
    (tmp / ".openmw-mods-source").write_text(tag, encoding="utf-8")
    shutil.rmtree(dest, ignore_errors=True)
    tmp.rename(dest)
    return dest


def is_data_root(d):
    try:
        for e in d.iterdir():
            n = e.name.lower()
            if e.is_dir() and n in DATA_DIRS:
                return True
            if e.is_file() and (n.endswith(CONTENT_EXT) or n.endswith(".bsa")):
                return True
    except OSError:
        pass
    return False


def subdirs(d):
    return sorted((e for e in d.iterdir() if e.is_dir() and not e.name.startswith(".")),
                  key=lambda p: p.name.lower())


def auto_roots(top):
    """Shallowest data root(s). Option folders (00 Core, 01 ...) -> the '00' one, with a warning."""
    level = [top]
    for _ in range(4):
        hits = [d for d in level if is_data_root(d)]
        if len(hits) == 1:
            return hits
        if len(hits) > 1:
            pick = [d for d in hits if d.name.startswith("00")] or hits[:1]
            log(f"several option folders in {top.name}: {[d.name for d in hits]}; using "
                f"{[d.name for d in pick]} (list folders in modlist.txt to choose)")
            return pick
        level = [s for d in level for s in subdirs(d)]
        if not level:
            break
    return []


def find_named(top, name):
    """Shallowest directory under top named `name` (case-insensitive)."""
    level = [top]
    for _ in range(4):
        for d in level:
            for s in subdirs(d):
                if s.name.lower() == name.lower():
                    return s
        level = [s for d in level for s in subdirs(d)]
    return None


def find_path(top, spec):
    """'.' = the archive's top folder; 'a/b' = folder a (found at any depth), then its child b."""
    if spec.strip() in (".", "./"):
        return top
    first, *rest = [p for p in spec.split("/") if p.strip()]
    d = find_named(top, first.strip())
    for part in rest:
        if d is None:
            return None
        d = next((s for s in subdirs(d) if s.name.lower() == part.strip().lower()), None)
    return d


def content_files(dirs):
    out = []
    for d in dirs:
        out += sorted((e.name for e in d.iterdir() if e.is_file() and e.name.lower().endswith(CONTENT_EXT)),
                      key=str.lower)
    return out


def resolve(mod, top):
    """Data dirs and plugins for one extracted mod."""
    if mod.folders == "auto":
        dirs = auto_roots(top)
    else:
        dirs = []
        for f in mod.folders:
            d = find_path(top, f)
            if d is None:
                log(f"{top.name}: folder {f!r} not found, skipped")
            else:
                dirs.append(d)
    if not dirs:
        log(f"{top.name}: no data folder found, mod skipped")
        return [], []
    present = {n.lower(): n for n in content_files(dirs)}
    if mod.plugins == "auto":
        plugins = content_files(dirs)
    else:
        plugins = []
        for p in mod.plugins:
            if p.lower().startswith(FB):
                plugins.append(FB + p[len(FB):].strip())
                continue
            early = BEFORE_RE.match(p)
            if early:
                target, name = early.group(1), early.group(2).strip()
                if name.lower() in present:
                    plugins.append(f"{BF}{target}|{present[name.lower()]}")
                else:
                    log(f"{top.name}: plugin {name!r} not found, not enabled")
                continue
            gc = p.lower().startswith(GC)
            name = p[len(GC):].strip() if gc else p
            if name.lower() in present:
                plugins.append((GC if gc else "") + present[name.lower()])
            else:
                log(f"{top.name}: plugin {p!r} not found, not enabled (OpenMW would refuse to start)")
    return dirs, plugins


# ---------------------------------------------------------------- masters

def read_masters(path):
    """Master files named in a TES3 plugin header (MAST subrecords); [] if unreadable."""
    try:
        with open(path, "rb") as f:
            head = f.read(16)
            if head[:4] != b"TES3":
                return []
            data = f.read(struct.unpack("<i", head[4:8])[0])
    except OSError:
        return []
    out, i = [], 0
    while i + 8 <= len(data):
        name, size = data[i:i + 4], struct.unpack("<i", data[i + 4:i + 8])[0]
        if name == b"MAST":
            out.append(data[i + 8:i + 8 + size].split(b"\0")[0].decode("latin-1"))
        i += 8 + size
    return out


def check_masters(entries):
    """Drop plugins whose masters are not enabled before them: OpenMW refuses to start otherwise."""
    loaded = {m.lower() for m in MASTERS if (MW_DATA / m).exists()}
    out = []
    for dirs, plugins in entries:
        files = {}
        for d in dirs:
            for e in d.iterdir():
                if e.is_file():
                    files[e.name.lower()] = e
        keep = []
        for p in plugins:
            if p.startswith(FB):
                keep.append(p)
                continue
            if p.startswith(BF):
                target, name = p[len(BF):].split("|", 1)
                # Loads before `target`: only the vanilla masters ahead of it are available.
                ahead = [m.lower() for m in MASTERS[:[x.lower() for x in MASTERS].index(target.lower())]] \
                    if target.lower() in [x.lower() for x in MASTERS] else list(loaded)
                missing = [m for m in read_masters(files.get(name.lower(), Path("/nonexistent")))
                           if m.lower() not in ahead]
                if missing:
                    log(f"ERROR {name} needs {missing}, which cannot load before {target}: not enabled")
                    continue
                keep.append(p)
                loaded.add(name.lower())
                continue
            name = p[len(GC):] if p.startswith(GC) else p
            missing = [m for m in read_masters(files.get(name.lower(), Path("/nonexistent")))
                       if m.lower() not in loaded]
            if missing:
                log(f"ERROR {name} needs {missing} enabled before it: not enabled")
                continue
            keep.append(p)
            if not p.startswith(GC):
                loaded.add(name.lower())
        out.append((dirs, keep))
    return out


# ---------------------------------------------------------------- openmw.cfg

def cfg_quote(path):
    s = str(path).replace("&", "&&").replace('"', '&"')
    return f'"{s}"'


def write_cfg(mod_entries):
    """Rewrite data/content/fallback-archive lines; keep every other line (fallback=, encoding=...)."""
    cfg = CFG_DIR / "openmw.cfg"
    CFG_DIR.mkdir(parents=True, exist_ok=True)
    old = cfg.read_text(encoding="utf-8").splitlines() if cfg.exists() else []
    keep = [l for l in old if not l.startswith(MANAGED_KEYS) and l != MARK]
    while keep and not keep[-1].strip():
        keep.pop()
    data = [MW_DATA] + [d for dirs, _ in mod_entries for d in dirs] + [d for d in EXTRA_DATA_DIRS if d.is_dir()]
    bsas = [b for b in MASTER_BSAS if (MW_DATA / b).exists()]
    for dirs, _ in mod_entries:
        for d in dirs:
            bsas += sorted((e.name for e in d.iterdir() if e.is_file() and e.name.lower().endswith(".bsa")),
                           key=str.lower)
    content = [m for m in MASTERS if (MW_DATA / m).exists()]
    groundcover, fallbacks = [], {}
    for _, plugins in mod_entries:
        for p in plugins:
            if p.startswith(BF):
                target, name = p[len(BF):].split("|", 1)
                if name.lower() in {c.lower() for c in content}:
                    continue
                idx = next((i for i, c in enumerate(content) if c.lower() == target.lower()), None)
                if idx is None:
                    content.append(name)
                else:
                    content.insert(idx, name)
            elif p.startswith(FB):
                key, _, value = p[len(FB):].partition(",")
                fallbacks[key.strip()] = value.strip()
            elif p.startswith(GC):
                if p[len(GC):].lower() not in {g.lower() for g in groundcover}:
                    groundcover.append(p[len(GC):])
            elif p.lower() not in {c.lower() for c in content}:
                content.append(p)
    keep = apply_fallbacks(keep, fallbacks)
    lines = keep + ["", MARK]
    lines += [f"data={cfg_quote(d)}" for d in data]
    lines += [f"fallback-archive={b}" for b in bsas]
    lines += [f"content={c}" for c in content]
    lines += [f"groundcover={g}" for g in groundcover]
    new = "\n".join(lines) + "\n"
    if cfg.exists() and cfg.read_text(encoding="utf-8") == new:
        return False
    if cfg.exists():
        shutil.copyfile(cfg, cfg.with_name("openmw.cfg.bak-mods"))
    tmp = cfg.with_name("openmw.cfg.tmp")
    tmp.write_text(new, encoding="utf-8")
    tmp.replace(cfg)
    return True


def apply_fallbacks(lines, overrides):
    """Set fallback=Key,Value for active overrides; restore the original value once a mod is gone."""
    state_file = CFG_DIR / ".openmw-mods-fallbacks.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    out, seen = [], set()
    for line in lines:
        if line.startswith("fallback="):
            key, _, value = line[len("fallback="):].partition(",")
            if key in overrides:
                state.setdefault(key, value)
                line = f"fallback={key},{overrides[key]}"
                seen.add(key)
            elif key in state:
                original = state.pop(key)
                if original is None:  # the line did not exist before the mod added it
                    continue
                line = f"fallback={key},{original}"
        out.append(line)
    for key in overrides:
        if key not in seen:
            state.setdefault(key, None)
            out.append(f"fallback={key},{overrides[key]}")
    if state:
        state_file.write_text(json.dumps(state), encoding="utf-8")
    elif state_file.exists():
        state_file.unlink()
    return out


def extracted_name(d):
    """Original archive name recorded in .openmw-mods-source, or the directory name."""
    marker = d / ".openmw-mods-source"
    try:
        first = marker.read_text(encoding="utf-8").split("\t", 1)[0].strip()
        if first:
            return first
    except OSError:
        pass
    return d.name


def sync():
    MODS_DIR.mkdir(parents=True, exist_ok=True)
    # Archives and in-place folders (e.g. multi-GB voice packs) in the inbox, plus already-extracted
    # mods in MODS_DIR whose inbox archives were cleaned up after extraction.
    inbox = sorted((p for p in MODS_IN.glob("*")
                    if (p.is_file() and p.name.lower().endswith(ARCHIVE_EXT))
                    or (p.is_dir() and not p.name.startswith("."))),
                   key=lambda p: p.name.lower()) if MODS_IN.is_dir() else []
    inbox_stems = {archive_stem(p.name).lower() for p in inbox if p.is_file()}
    candidates = [(p.name, p) for p in inbox]
    if DELETE_ARCHIVES:
        for d in sorted(MODS_DIR.iterdir(), key=lambda p: p.name.lower()):
            if d.is_dir() and not d.name.startswith(".tmp-") and (d / ".openmw-mods-source").exists() \
                    and d.name.lower() not in inbox_stems:
                candidates.append((extracted_name(d), d))
    candidates.sort(key=lambda item: item[0].lower())
    mods = load_modlist()
    used, plan = set(), []
    for mod in mods:
        hits = [(n, p) for n, p in candidates if p not in used and fnmatch.fnmatch(n.lower(), mod.pattern.lower())]
        if len(hits) > 1:
            log(f"WARN modlist line {mod.line} '{mod.pattern}' matches {len(hits)} archives, using "
                f"{hits[0][0]}; the others load as unlisted: {[h[0] for h in hits[1:]]}")
        if hits:
            used.add(hits[0][1])
            plan.append((mod, hits[0][0], hits[0][1]))
    for n, p in candidates:  # archives/mods the list doesn't know: load last, auto-detected
        if p not in used:
            log(f"{n} is not in modlist.txt: loading it last with auto-detected folders/plugins")
            plan.append((Mod(n, "auto", "auto", 0), n, p))
    entries, keep_dirs = [], set()
    for mod, name, p in plan:
        if mod.folders == "off":
            log(f"{name}: off in modlist.txt, not loaded")
            continue
        if p.parent == MODS_DIR:
            top = p
        else:
            top = extract(p)
            if top is None:
                continue
        keep_dirs.add(top.name)
        dirs, plugins = resolve(mod, top)
        if dirs:
            entries.append((dirs, plugins))
            log(f"{name}: {len(dirs)} folder(s), plugins {plugins or '-'}")
            if DELETE_ARCHIVES and p.is_file() and p.parent == MODS_IN:
                try:
                    p.unlink()
                    log(f"removed archive {p.name} after extraction")
                except OSError as e:
                    log(f"WARN could not remove archive {p.name}: {e}")
    for d in MODS_DIR.iterdir():  # extracted mods that are not active: mod set "off" (or archive removed when DELETE_ARCHIVES=0)
        if d.is_dir() and not d.name.startswith(".tmp-") and d.name not in keep_dirs \
                and (d / ".openmw-mods-source").exists():
            log(f"removing extracted {d.name} (archive removed or mod off; re-extracted if turned on)")
            shutil.rmtree(d, ignore_errors=True)
    changed = write_cfg(check_masters(entries))
    log(f"{len(entries)} mod(s) active; openmw.cfg {'updated' if changed else 'unchanged'}")
    return 0


# ---------------------------------------------------------------- settings.cfg

SETTINGS = [
    ("GUI", "controller menus", "true"),        # 0.50+ gamepad menus
    # User 2026-12-22: reduced from 1.5 / 18 so inventory text and titles fit cleanly on DeX.
    ("GUI", "scaling factor", "1.25"),
    ("GUI", "font size", "15"),
    ("GUI", "subtitles", "true"),
    ("GUI", "color topic enable", "true"),      # highlight NPC-specific/quest topics and gray out already-read ones
    ("GUI", "stretch menu background", "true"),  # fill widescreen/mobile screen instead of forcing 4:3 splash screens
    ("Input", "enable controller", "true"),
    ("Video", "window mode", "1"),              # windowed fullscreen = the session's size
    ("Video", "minimize on focus loss", "false"),
    ("Video", "framerate limit", "60"),         # thermals: no point above the display rate
    ("Game", "weapon sheathing", "true"),       # uses Weapon Sheathing's meshes when installed
    ("Game", "shield sheathing", "true"),
    ("Groundcover", "enabled", "true"),         # grass mods; their plugins load as groundcover=
    ("Groundcover", "density", "0.35"),         # lighter grass density to hold a flat 30 FPS
    ("Groundcover", "rendering distance", "3072.0"),
    ("Groundcover", "stomp intensity", "2"),    # what grass mods were made for (MOMW)
    # Animation mods (Sit Down Please, Daily Chores, Consuming Animated, MAO) need these.
    ("Game", "use additional anim sources", "true"),
    ("Game", "smooth animation transitions", "true"),
    # User 2026-12-17: "smooth and more modern". Smooth movement is also required by N'Garde;
    # turn to movement direction turns the lower body toward diagonal/strafe movement.
    ("Game", "smooth movement", "true"),
    ("Game", "turn to movement direction", "true"),
    ("Terrain", "max composite geometry size", "16.0"),  # Distant Landscapes of Tamriel
    # Graphics layer 1 (2026-12-17) + step-5 high-FPS layer 3 (2026-12-22): even 1x512 shadows
    # still hovered 23-29 FPS because of the extra scene-graph shadow pass. Turning shadows off
    # frees the draw thread while keeping volumetric clouds, godrays, bloom, HDR, normal maps,
    # distant land, grass and water shader.
    # Memory & stability on 11 GB Android (2026-12-24): OpenMW's desktop defaults keep 12-20
    # preloaded cells + instances in RAM/VRAM, pushing SwapFree below Samsung lmkd's 5.12 GiB
    # kill line during cell transitions (killing DroiDeck) and risking 0.51 preload SIGSEGVs.
    ("Cells", "preload enabled", "false"),
    ("Cells", "preload instances", "false"),
    ("Cells", "preload doors", "false"),
    ("Cells", "preload exterior grid", "false"),
    ("Cells", "preload fast travel", "false"),
    ("Cells", "preload cell cache min", "1"),
    ("Cells", "preload cell cache max", "2"),
    ("Cells", "preload cell expiry delay", "1.0"),
    ("Cells", "cache expiry delay", "1.0"),     # release unreferenced meshes/textures quickly
    ("Terrain", "distant terrain", "true"),
    ("Terrain", "object paging", "true"),
    ("Terrain", "object paging active grid", "false"),  # avoids cell-border mesh rebuild stutters
    ("Camera", "viewing distance", "16384.0"),  # 2 cells (25 exterior cells vs 49 at 3 cells)
    ("Camera", "small feature culling", "true"),
    ("Camera", "small feature culling pixel size", "4.0"),
    ("Lua", "gc steps per frame", "250"),       # collect dead cell/actor Lua tables faster
    ("Physics", "async num threads", "1"),      # lean physics worker count on mobile
    ("Fog", "sky blending", "true"),
    ("Fog", "radial fog", "true"),
    ("Fog", "exponential fog", "true"),
    ("General", "anisotropy", "16"),
    ("Shaders", "force per pixel lighting", "true"),
    ("Shaders", "lighting method", "shaders"),
    ("Shaders", "auto use object normal maps", "true"),
    ("Shaders", "auto use terrain normal maps", "true"),
    ("Shaders", "auto use terrain specular maps", "true"),
    ("Shaders", "auto use object specular maps", "true"),  # _spec maps (GitD windows)
    ("Shaders", "apply lighting to environment maps", "true"),
    ("Shaders", "soft particles", "true"),
    ("Shadows", "enable shadows", "false"),
    ("Shadows", "actor shadows", "false"),
    ("Shadows", "object shadows", "false"),
    ("Shadows", "terrain shadows", "false"),
    ("Shadows", "player shadows", "false"),
    ("Shadows", "enable indoor shadows", "false"),
    ("Shadows", "number of shadow maps", "1"),
    ("Shadows", "shadow map resolution", "512"),
    ("Shadows", "maximum shadow map distance", "1536.0"),
    ("Shadows", "shadow fade start", "0.85"),
    ("Post Processing", "enabled", "true"),
    ("Post Processing", "transparent postpass", "false"),
    ("Post Processing", "auto exposure speed", "1.5"),
    ("Post Processing", "chain", "underwater_interior_effects,underwater_effects,clouds,godrays,bloom_soft,hdr,war_adjustments"),
    ("Water", "shader", "true"),
    ("Water", "refraction", "false"),
    ("Water", "reflection detail", "0"),        # sky only (eliminates extra terrain pass)
    ("Water", "rtt size", "256"),               # smaller water render target saves VRAM
]

# PC desktop profile (Dell G15 5530: RTX 3050 6GB, 64 GB RAM, 1080p): high visual quality tuned
# for smooth 60+ FPS — 3x2048 shadows (no terrain shadow pass), 4-cell view distance, 0.7 grass,
# water refraction + terrain/static reflections, 2x MSAA, SSAO + full MOMW post-processing.
PC_SETTINGS = [
    ("GUI", "controller menus", "true"),        # works cleanly with both gamepad and mouse/keyboard
    ("GUI", "scaling factor", "1.25"),
    ("GUI", "font size", "18"),
    ("GUI", "subtitles", "true"),
    ("GUI", "color topic enable", "true"),
    ("GUI", "stretch menu background", "true"),
    ("Input", "enable controller", "true"),
    ("Video", "window mode", "1"),              # borderless windowed fullscreen
    ("Video", "minimize on focus loss", "false"),
    ("Video", "vsync mode", "1"),
    ("Video", "framerate limit", "120"),
    ("Video", "antialiasing", "0"),             # MSAA + Post Processing triggers NVIDIA FBO status = 0x0 / GL_INVALID_OPERATION freeze
    ("Game", "weapon sheathing", "true"),
    ("Game", "shield sheathing", "true"),
    ("Groundcover", "enabled", "true"),
    ("Groundcover", "density", "0.7"),
    ("Groundcover", "rendering distance", "6144.0"),
    ("Groundcover", "stomp intensity", "2"),
    ("Game", "use additional anim sources", "true"),
    ("Game", "smooth animation transitions", "true"),
    ("Game", "smooth movement", "true"),
    ("Game", "turn to movement direction", "true"),
    ("Terrain", "max composite geometry size", "16.0"),
    ("Cells", "preload enabled", "true"),
    ("Cells", "preload instances", "true"),
    ("Cells", "preload doors", "true"),
    ("Cells", "preload exterior grid", "true"),
    ("Cells", "preload fast travel", "true"),
    ("Cells", "preload cell cache min", "12"),
    ("Cells", "preload cell cache max", "24"),
    ("Cells", "cache expiry delay", "5.0"),
    ("Terrain", "distant terrain", "true"),
    ("Terrain", "object paging", "true"),
    ("Terrain", "object paging active grid", "true"),
    ("Terrain", "object paging min size", "0.02"),
    ("Camera", "viewing distance", "32768.0"),  # 4 cells
    ("Camera", "small feature culling", "true"),
    ("Camera", "small feature culling pixel size", "2.0"),
    ("Fog", "sky blending", "true"),
    ("Fog", "radial fog", "true"),
    ("Fog", "exponential fog", "true"),
    ("General", "anisotropy", "16"),
    ("General", "texture mipmap", "linear"),
    ("Shaders", "force per pixel lighting", "true"),
    ("Shaders", "lighting method", "shaders"),
    ("Shaders", "max lights", "8"),
    ("Shaders", "auto use object normal maps", "true"),
    ("Shaders", "auto use terrain normal maps", "true"),
    ("Shaders", "auto use terrain specular maps", "true"),
    ("Shaders", "auto use object specular maps", "true"),
    ("Shaders", "apply lighting to environment maps", "true"),
    ("Shaders", "soft particles", "true"),
    ("Shadows", "enable shadows", "true"),
    ("Shadows", "actor shadows", "true"),
    ("Shadows", "object shadows", "true"),
    ("Shadows", "terrain shadows", "false"),
    ("Shadows", "player shadows", "true"),
    ("Shadows", "enable indoor shadows", "true"),
    ("Shadows", "number of shadow maps", "3"),
    ("Shadows", "shadow map resolution", "2048"),
    ("Shadows", "maximum shadow map distance", "4096.0"),
    ("Shadows", "shadow fade start", "0.85"),
    ("Shadows", "compute scene bounds", "bounds"),
    ("Post Processing", "enabled", "true"),
    ("Post Processing", "transparent postpass", "false"),
    ("Post Processing", "auto exposure speed", "1.5"),
    ("Post Processing", "chain", "underwater_interior_effects,underwater_effects,ssao_hq,clouds,godrays,bloom_soft,hdr,war_adjustments"),
    ("Water", "shader", "true"),
    ("Water", "refraction", "true"),
    ("Water", "reflection detail", "2"),
    ("Water", "rtt size", "512"),
    ("Water", "rain ripple detail", "2"),
    ("Water", "refraction scale", "1.0"),
]


def set_ini(text, section, key, value):
    lines, out, cur, done = text.splitlines(), [], None, False
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            if cur == section and not done:
                out.append(f"{key} = {value}")
                done = True
            cur = s[1:-1]
        elif cur == section and "=" in s and s.split("=", 1)[0].strip() == key:
            if not done:
                out.append(f"{key} = {value}")
                done = True
            continue
        out.append(line)
    if not done:
        if cur != section:
            if out and out[-1].strip():
                out.append("")
            out.append(f"[{section}]")
        out.append(f"{key} = {value}")
    return "\n".join(out) + "\n"


def settings(profile=None):
    profile = (profile or os.environ.get("OPENMW_PROFILE", "mobile")).lower()
    table = PC_SETTINGS if profile == "pc" else SETTINGS
    path = CFG_DIR / "settings.cfg"
    CFG_DIR.mkdir(parents=True, exist_ok=True)
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    new = text
    for section, key, value in table:
        new = set_ini(new, section, key, value)
    if new != text:
        if path.exists():
            shutil.copyfile(path, path.with_name(f"settings.cfg.bak-{time.strftime('%Y%m%d%H%M%S')}"))
        path.write_text(new, encoding="utf-8")
        log(f"settings.cfg updated ({profile}): {', '.join(f'[{s}] {k} = {v}' for s, k, v in table)}")
    else:
        log(f"settings.cfg already up to date ({profile})")
    return 0


# ---------------------------------------------------------------- Steam shortcuts.vdf (binary)

def vdf_load(b):
    def read_str(i):
        j = b.index(b"\0", i)
        return b[i:j].decode("utf-8", "replace"), j + 1

    def read_map(i):
        out = []
        while True:
            t = b[i]; i += 1
            if t == 0x08:
                return out, i
            k, i = read_str(i)
            if t == 0x00:
                v, i = read_map(i)
            elif t == 0x01:
                v, i = read_str(i)
            elif t in (0x02, 0x03):
                v = (t, b[i:i + 4]); i += 4
            elif t == 0x07:
                v = (t, b[i:i + 8]); i += 8
            else:
                raise ValueError(f"unknown vdf type {t:#x} at {i}")
            out.append((t, k, v))
    m, i = read_map(0)
    return m


def vdf_dump(m):
    out = bytearray()
    for t, k, v in m:
        out.append(t); out += k.encode() + b"\0"
        if t == 0x00:
            out += vdf_dump(v)
        elif t == 0x01:
            out += v.encode() + b"\0"
        else:
            out += v[1]
    out.append(0x08)
    return bytes(out)


def i32(n):
    return (0x02, struct.pack("<i", n))


def shortcut(exe, name="OpenMW (Morrowind)"):
    if subprocess.run(["pgrep", "-f", "steamwebhelper|ubuntu12_32/steam"], stdout=subprocess.DEVNULL).returncode == 0:
        log("ABORT: Steam is running; close it (or use desktop mode) and run again")
        return 1
    files = sorted(STEAM_ROOT.glob("userdata/*/config"))
    files = [d for d in files if d.parent.name != "0"]
    if not files:
        log("ABORT: no Steam user config found")
        return 1
    for cfg in files:
        path = cfg / "shortcuts.vdf"
        root = vdf_load(path.read_bytes()) if path.exists() else [(0x00, "shortcuts", [])]
        shortcuts = next(v for t, k, v in root if k.lower() == "shortcuts")
        if any(any(k == "AppName" and v == name for t, k, v in e) for _, _, e in shortcuts):
            log(f"{path}: '{name}' already present")
            continue
        appid = (zlib.crc32(f'"{exe}"{name}'.encode()) | 0x80000000) - (1 << 32)
        entry = [
            (0x02, "appid", i32(appid)), (0x01, "AppName", name), (0x01, "Exe", f'"{exe}"'),
            (0x01, "StartDir", f'"{Path(exe).parent}"'), (0x01, "icon", ""), (0x01, "ShortcutPath", ""),
            (0x01, "LaunchOptions", ""), (0x02, "IsHidden", i32(0)), (0x02, "AllowDesktopConfig", i32(1)),
            (0x02, "AllowOverlay", i32(1)), (0x02, "OpenVR", i32(0)), (0x02, "Devkit", i32(0)),
            (0x01, "DevkitGameID", ""), (0x02, "DevkitOverrideAppID", i32(0)),
            (0x02, "LastPlayTime", i32(0)), (0x01, "FlatpakAppID", ""), (0x00, "tags", []),
        ]
        shortcuts.append((0x00, str(len(shortcuts)), entry))
        if path.exists():
            shutil.copyfile(path, path.with_name(f"shortcuts.vdf.bak-openmw-{time.strftime('%Y%m%d%H%M%S')}"))
        path.write_bytes(vdf_dump(root))
        log(f"{path}: added '{name}' -> {exe}")
    return 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "sync":
        return sync()
    if cmd == "settings":
        return settings(argv[2] if len(argv) >= 3 else None)
    if cmd == "shortcut" and len(argv) == 3:
        return shortcut(argv[2])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
