#!/usr/bin/env python3
"""Cross-platform OpenMW Google Drive sync for saves and mods (PC + DroiDeck phone).

Two storage backends, same sync semantics:
  - local:  directly reads/writes a mounted Google Drive folder (Windows PC: G:\\My Drive\\Jogos\\OpenMW)
  - gdrive: talks directly to Google Drive REST API v3 using Python stdlib + ~/.config/rclone/rclone.conf
            (Phone inside DroiDeck proot — uses glibc/Android DNS natively, zero external binaries)
  - rclone: optional CLI backend using `rclone`

Commands:
  openmw-sync.py saves        # bidirectional .omwsave sync (newest-wins + conflict preservation)
  openmw-sync.py mods         # sync modlist.txt and pull only missing/updated active mod archives
  openmw-sync.py configs      # bidirectional Lua mod config sync (excluding video/HUD/keybinds/caches)
  openmw-sync.py export-mods  # pack extracted mods + in-place folders into .zips and upload to Drive

Configuration via environment variables:
  OPENMW_SYNC_BACKEND   local | gdrive | rclone (default: gdrive)
  OPENMW_SYNC_REMOTE    e.g. "gdrive:Jogos/OpenMW" or "G:\\My Drive\\Jogos\\OpenMW"
  OPENMW_SYNC_DEVICE    short device tag for conflict filenames, e.g. "phone" or "pc"
  OPENMW_SAVES_DIR      local OpenMW saves dir
  OPENMW_CFG_DIR        local OpenMW config dir (stores .openmw-sync-state.json)
  MODS_IN               inbox dir containing modlist.txt and downloaded/in-place mods
  MODS_DIR              extracted mods dir (/root/games/morrowind-mods or C:\\Games\\OpenMW-Mods)
  RCLONE_CONFIG         path to rclone.conf with [gdrive] OAuth token (default: ~/.config/rclone/rclone.conf)
  RCLONE_BIN            rclone executable when using rclone backend (default: rclone)
"""
import configparser
import datetime
import fnmatch
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ARCHIVE_EXT = (".7z", ".zip", ".rar")
STORED_EXT = {
    ".mp3", ".ogg", ".flac", ".opus", ".aac", ".m4a",
    ".bsa", ".bik", ".mp4", ".webm", ".mkv",
    ".png", ".jpg", ".jpeg", ".webp",
    ".zip", ".7z", ".rar", ".gz", ".bz2", ".xz", ".zst",
}
MTIME_TOL = 3  # seconds: absorbs FAT/FUSE/Google Drive timestamp rounding


def log(msg):
    print(f"openmw-sync: {msg}", flush=True)


def env_cfg():
    home = Path(os.environ.get("HOME", str(Path.home())))
    backend = os.environ.get("OPENMW_SYNC_BACKEND", "gdrive").strip().lower()
    remote = os.environ.get("OPENMW_SYNC_REMOTE", "gdrive:Jogos/OpenMW").strip()
    device = os.environ.get("OPENMW_SYNC_DEVICE", "pc" if os.name == "nt" else "phone").strip()
    cfg_dir = Path(os.environ.get("OPENMW_CFG_DIR", home / ".config/openmw"))
    saves_dir = Path(os.environ.get(
        "OPENMW_SAVES_DIR",
        Path(os.environ.get("XDG_DATA_HOME", home / ".local/share")) / "openmw/saves",
    ))
    mods_in = Path(os.environ.get("MODS_IN", "/sdcard/Download/morrowind-mods"))
    mods_dir = Path(os.environ.get("MODS_DIR", "/root/games/morrowind-mods"))
    rclone_bin = os.environ.get("RCLONE_BIN", "rclone")
    rclone_conf = Path(os.environ.get("RCLONE_CONFIG", home / ".config/rclone/rclone.conf"))
    return {
        "backend": backend,
        "remote": remote,
        "device": device,
        "cfg_dir": cfg_dir,
        "saves_dir": saves_dir,
        "mods_in": mods_in,
        "mods_dir": mods_dir,
        "rclone": rclone_bin,
        "rclone_conf": rclone_conf,
    }


def archive_stem(name):
    for ext in ARCHIVE_EXT:
        if name.lower().endswith(ext):
            return name[: -len(ext)]
    return name


def parse_iso_epoch(s):
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return int(dt.timestamp())
    except ValueError:
        return 0


def same_meta(a, b):
    return a is not None and b is not None and a["size"] == b["size"] and abs(a["mtime"] - b["mtime"]) <= MTIME_TOL


def meta_of_file(path):
    st = path.stat()
    return {"size": int(st.st_size), "mtime": int(st.st_mtime)}


def file_md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def conflict_rel(rel, device, ts=None):
    ts = ts or time.strftime("%Y%m%d-%H%M%S")
    p = Path(rel)
    new_name = f"{p.stem}.conflict-{device}-{ts}{p.suffix}"
    return (p.parent / new_name).as_posix() if str(p.parent) != "." else new_name


# ---------------------------------------------------------------- backends

class RemoteError(RuntimeError):
    pass


class LocalBackend:
    def __init__(self, root):
        self.root = Path(root)

    def available(self):
        return self.root.exists() or self.root.parent.exists()

    def _p(self, sub, rel=""):
        base = self.root / sub
        return base / Path(rel) if rel else base

    def list_files(self, sub, recursive=True, suffix=None):
        base = self._p(sub)
        if not base.exists():
            return {}
        out = {}
        it = base.rglob("*") if recursive else base.glob("*")
        for p in it:
            if not p.is_file():
                continue
            if suffix and not p.name.lower().endswith(suffix):
                continue
            rel = p.relative_to(base).as_posix()
            out[rel] = meta_of_file(p)
        return out

    def download(self, sub, rel, dst):
        src = self._p(sub, rel)
        dst = Path(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(f".{dst.name}.part")
        shutil.copy2(src, tmp)
        tmp.replace(dst)
        return meta_of_file(dst)

    def upload(self, src, sub, rel):
        src = Path(src)
        dst = self._p(sub, rel)
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(f".{dst.name}.part")
        shutil.copy2(src, tmp)
        tmp.replace(dst)
        return meta_of_file(dst)

    def remote_md5(self, sub, rel):
        p = self._p(sub, rel)
        return file_md5(p) if p.is_file() else None


class RcloneBackend:
    def __init__(self, root, rclone_bin="rclone"):
        self.root = root.rstrip("/")
        self.rclone = rclone_bin

    def _base_args(self):
        return [
            self.rclone,
            "--contimeout", "8s",
            "--timeout", "30s",
            "--retries", "2",
            "--low-level-retries", "2",
        ]

    def _remote_path(self, sub, rel=""):
        path = f"{self.root}/{sub}" if sub else self.root
        return f"{path}/{rel}" if rel else path

    def available(self):
        if not shutil.which(self.rclone) and not Path(self.rclone).exists():
            return False
        r = subprocess.run(
            self._base_args() + ["lsd", self.root, "--max-depth", "1"],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
        )
        if r.returncode != 0:
            log(f"remote unavailable ({self.root}): {r.stderr.strip().splitlines()[-1] if r.stderr.strip() else f'rc={r.returncode}'}")
            return False
        return True

    def list_files(self, sub, recursive=True, suffix=None):
        args = self._base_args() + ["lsf", "--files-only", "--format", "pst", "--separator", "\t"]
        if recursive:
            args.append("-R")
        args.append(self._remote_path(sub))
        r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if r.returncode != 0:
            err = r.stderr.strip()
            if "directory not found" in err.lower() or "not found" in err.lower():
                return {}
            raise RemoteError(err[-300:] or f"rclone lsf failed rc={r.returncode}")
        out = {}
        for line in r.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            rel, size_s, time_s = parts[0], parts[1], parts[2]
            if suffix and not rel.lower().endswith(suffix):
                continue
            try:
                size = int(size_s)
            except ValueError:
                continue
            out[rel] = {"size": size, "mtime": parse_iso_epoch(time_s)}
        return out

    def download(self, sub, rel, dst):
        dst = Path(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(f".{dst.name}.part")
        if tmp.exists():
            tmp.unlink()
        args = self._base_args() + ["copyto", self._remote_path(sub, rel), str(tmp)]
        r = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if r.returncode != 0:
            tmp.unlink(missing_ok=True)
            raise RemoteError(r.stderr.strip()[-300:] or f"rclone download failed rc={r.returncode}")
        tmp.replace(dst)
        return meta_of_file(dst)

    def upload(self, src, sub, rel):
        src = Path(src)
        args = self._base_args() + ["--drive-chunk-size", "64M", "copyto", str(src), self._remote_path(sub, rel)]
        r = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if r.returncode != 0:
            raise RemoteError(r.stderr.strip()[-300:] or f"rclone upload failed rc={r.returncode}")
        return meta_of_file(src)

    def remote_md5(self, sub, rel):
        return None


def format_iso_utc(epoch):
    return datetime.datetime.fromtimestamp(int(epoch), tz=datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class GoogleDriveBackend:
    """Direct Google Drive REST API v3 backend using Python stdlib + rclone.conf OAuth token.
    Uses glibc/Android DNS natively inside DroiDeck's proot (no Go static DNS issue, no extra binary)."""

    DRIVE_API = "https://www.googleapis.com/drive/v3"
    UPLOAD_API = "https://www.googleapis.com/upload/drive/v3"
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    FOLDER_MIME = "application/vnd.google-apps.folder"
    CHUNK_SIZE = 16 * 1024 * 1024  # 16 MiB (must be multiple of 256 KiB)

    def __init__(self, remote, conf_path):
        self.conf_path = Path(conf_path)
        if ":" in remote:
            self.section, path_part = remote.split(":", 1)
        else:
            self.section, path_part = "gdrive", remote
        self.root_parts = [p for p in path_part.strip("/").split("/") if p]
        self._creds = None
        self._folder_cache = {}   # tuple(parts) -> folder_id
        self._file_cache = {}     # (sub, rel) -> (file_id, mtime)

    def _load_creds(self):
        if self._creds is not None:
            return self._creds
        if not self.conf_path.is_file():
            raise RemoteError(f"missing {self.conf_path}")
        cp = configparser.ConfigParser()
        cp.read(self.conf_path, encoding="utf-8")
        if self.section not in cp:
            raise RemoteError(f"section [{self.section}] not found in {self.conf_path}")
        sec = cp[self.section]
        tok = json.loads(sec["token"])
        self._creds = {
            "cp": cp,
            "client_id": sec.get("client_id", ""),
            "client_secret": sec.get("client_secret", ""),
            "token": tok,
        }
        return self._creds

    def _save_token(self):
        c = self._creds
        c["cp"][self.section]["token"] = json.dumps(c["token"], separators=(",", ":"))
        tmp = self.conf_path.with_name(self.conf_path.name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            c["cp"].write(f)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        tmp.replace(self.conf_path)

    def _access_token(self, force_refresh=False):
        c = self._load_creds()
        tok = c["token"]
        expiry = parse_iso_epoch(tok.get("expiry", ""))
        if not force_refresh and tok.get("access_token") and expiry > time.time() + 60:
            return tok["access_token"]
        if not tok.get("refresh_token"):
            raise RemoteError("no refresh_token in rclone.conf")
        body = urllib.parse.urlencode({
            "client_id": c["client_id"],
            "client_secret": c["client_secret"],
            "refresh_token": tok["refresh_token"],
            "grant_type": "refresh_token",
        }).encode("utf-8")
        req = urllib.request.Request(self.TOKEN_URL, data=body, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            raise RemoteError(f"token refresh failed: {e}") from e
        tok["access_token"] = data["access_token"]
        tok["expiry"] = format_iso_utc(time.time() + int(data.get("expires_in", 3600)))
        self._save_token()
        return tok["access_token"]

    def _request(self, method, url, body=None, headers=None, timeout=30, raw_resp=False):
        for attempt in range(3):
            token = self._access_token(force_refresh=(attempt == 1))
            hdrs = {"Authorization": f"Bearer {token}"}
            if headers:
                hdrs.update(headers)
            req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
            try:
                resp = urllib.request.urlopen(req, timeout=timeout)
                if raw_resp:
                    return resp
                with resp:
                    raw = resp.read()
                    return json.loads(raw.decode("utf-8")) if raw else {}
            except urllib.error.HTTPError as e:
                if e.code == 401 and attempt == 0:
                    continue
                if e.code in (429, 500, 502, 503, 504) and attempt < 2:
                    time.sleep(2 ** attempt)
                    continue
                err_body = ""
                try:
                    err_body = e.read().decode("utf-8", "replace")[:250]
                except Exception:
                    pass
                raise RemoteError(f"HTTP {e.code} {method} {url}: {err_body}") from e
            except Exception as e:
                if attempt < 2:
                    time.sleep(1)
                    continue
                raise RemoteError(f"{method} {url} failed: {e}") from e
        raise RemoteError(f"{method} {url} exhausted retries")

    def _q_escape(self, s):
        return s.replace("\\", "\\\\").replace("'", "\\'")

    def _find_child(self, parent_id, name, is_folder=None):
        q = f"'{parent_id}' in parents and name = '{self._q_escape(name)}' and trashed = false"
        if is_folder is True:
            q += f" and mimeType = '{self.FOLDER_MIME}'"
        elif is_folder is False:
            q += f" and mimeType != '{self.FOLDER_MIME}'"
        params = urllib.parse.urlencode({"q": q, "fields": "files(id,name,size,modifiedTime,mimeType)", "pageSize": 10})
        res = self._request("GET", f"{self.DRIVE_API}/files?{params}")
        files = res.get("files", [])
        return files[0] if files else None

    def _ensure_folder(self, parts, create=False):
        key = tuple(parts)
        if key in self._folder_cache:
            return self._folder_cache[key]
        cur = "root"
        for i, part in enumerate(parts):
            subkey = tuple(parts[: i + 1])
            if subkey in self._folder_cache:
                cur = self._folder_cache[subkey]
                continue
            hit = self._find_child(cur, part, is_folder=True)
            if hit:
                cur = hit["id"]
            elif create:
                meta = json.dumps({"name": part, "mimeType": self.FOLDER_MIME, "parents": [cur]}).encode("utf-8")
                created = self._request("POST", f"{self.DRIVE_API}/files?fields=id", body=meta,
                                        headers={"Content-Type": "application/json"})
                cur = created["id"]
            else:
                return None
            self._folder_cache[subkey] = cur
        return cur

    def available(self):
        try:
            fid = self._ensure_folder(self.root_parts, create=False)
            if fid is None:
                log(f"remote folder not found on Drive: {'/'.join(self.root_parts)}")
                return False
            return True
        except RemoteError as e:
            log(f"remote unavailable ({self.section}:{'/'.join(self.root_parts)}): {e}")
            return False

    def _list_folder_raw(self, folder_id):
        items, page_token = [], None
        while True:
            q = f"'{folder_id}' in parents and trashed = false"
            p = {"q": q, "fields": "nextPageToken,files(id,name,size,modifiedTime,mimeType,md5Checksum)", "pageSize": 1000}
            if page_token:
                p["pageToken"] = page_token
            res = self._request("GET", f"{self.DRIVE_API}/files?{urllib.parse.urlencode(p)}")
            items.extend(res.get("files", []))
            page_token = res.get("nextPageToken")
            if not page_token:
                break
        return items

    def list_files(self, sub, recursive=True, suffix=None):
        parts = self.root_parts + ([p for p in sub.strip("/").split("/") if p] if sub else [])
        base_id = self._ensure_folder(parts, create=False)
        if base_id is None:
            return {}
        out = {}

        def walk(fid, prefix):
            for f in self._list_folder_raw(fid):
                name = f["name"]
                rel = f"{prefix}/{name}" if prefix else name
                if f.get("mimeType") == self.FOLDER_MIME:
                    if recursive:
                        self._folder_cache[tuple(parts + rel.split("/"))] = f["id"]
                        walk(f["id"], rel)
                    continue
                if suffix and not name.lower().endswith(suffix):
                    continue
                mtime = parse_iso_epoch(f.get("modifiedTime", ""))
                size = int(f.get("size", 0))
                md5 = f.get("md5Checksum")
                out[rel] = {"size": size, "mtime": mtime, **({"md5": md5} if md5 else {})}
                self._file_cache[(sub, rel)] = (f["id"], mtime, md5)

        walk(base_id, "")
        return out

    def remote_md5(self, sub, rel):
        cached = self._file_cache.get((sub, rel))
        return cached[2] if cached and len(cached) > 2 else None

    def download(self, sub, rel, dst):
        cached = self._file_cache.get((sub, rel))
        if cached:
            fid, rmtime = cached[0], cached[1]
        else:
            rel_parts = [p for p in rel.strip("/").split("/") if p]
            parent_parts = self.root_parts + ([p for p in sub.strip("/").split("/") if p] if sub else []) + rel_parts[:-1]
            parent_id = self._ensure_folder(parent_parts, create=False)
            if not parent_id:
                raise RemoteError(f"parent folder not found for {sub}/{rel}")
            hit = self._find_child(parent_id, rel_parts[-1], is_folder=False)
            if not hit:
                raise RemoteError(f"file not found on Drive: {sub}/{rel}")
            fid = hit["id"]
            rmtime = parse_iso_epoch(hit.get("modifiedTime", ""))

        dst = Path(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(f".{dst.name}.part")
        if tmp.exists():
            tmp.unlink()
        resp = self._request("GET", f"{self.DRIVE_API}/files/{fid}?alt=media", timeout=120, raw_resp=True)
        try:
            with resp, open(tmp, "wb") as out_f:
                while True:
                    chunk = resp.read(4 * 1024 * 1024)
                    if not chunk:
                        break
                    out_f.write(chunk)
        except Exception as e:
            tmp.unlink(missing_ok=True)
            raise RemoteError(f"download {sub}/{rel} failed: {e}") from e
        if rmtime > 0:
            os.utime(tmp, (rmtime, rmtime))
        tmp.replace(dst)
        return meta_of_file(dst)

    def upload(self, src, sub, rel):
        src = Path(src)
        st = src.stat()
        total = int(st.st_size)
        mtime_iso = format_iso_utc(st.st_mtime)

        rel_parts = [p for p in rel.strip("/").split("/") if p]
        parent_parts = self.root_parts + ([p for p in sub.strip("/").split("/") if p] if sub else []) + rel_parts[:-1]
        parent_id = self._ensure_folder(parent_parts, create=True)
        fname = rel_parts[-1]

        cached = self._file_cache.get((sub, rel))
        existing_id = cached[0] if cached else None
        if not existing_id:
            hit = self._find_child(parent_id, fname, is_folder=False)
            if hit:
                existing_id = hit["id"]

        if existing_id:
            init_method = "PATCH"
            init_url = f"{self.UPLOAD_API}/files/{existing_id}?uploadType=resumable&fields=id,size,modifiedTime"
            meta = {"modifiedTime": mtime_iso}
        else:
            init_method = "POST"
            init_url = f"{self.UPLOAD_API}/files?uploadType=resumable&fields=id,size,modifiedTime"
            meta = {"name": fname, "parents": [parent_id], "modifiedTime": mtime_iso}

        init_body = json.dumps(meta).encode("utf-8")
        init_hdrs = {
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "application/octet-stream",
            "X-Upload-Content-Length": str(total),
        }
        resp = self._request(init_method, init_url, body=init_body, headers=init_hdrs, timeout=30, raw_resp=True)
        with resp:
            upload_url = resp.headers.get("Location")
        if not upload_url:
            raise RemoteError(f"missing resumable Location header for {sub}/{rel}")

        if total == 0:
            r = self._request("PUT", upload_url, body=b"",
                              headers={"Content-Length": "0", "Content-Type": "application/octet-stream"}, timeout=60)
            self._file_cache[(sub, rel)] = (r.get("id", existing_id), int(st.st_mtime), r.get("md5Checksum"))
            return meta_of_file(src)

        result = None
        with open(src, "rb") as f:
            offset = 0
            while offset < total:
                chunk = f.read(self.CHUNK_SIZE)
                end = offset + len(chunk) - 1
                hdrs = {
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {offset}-{end}/{total}",
                    "Content-Type": "application/octet-stream",
                }
                for attempt in range(4):
                    req = urllib.request.Request(upload_url, data=chunk, headers=hdrs, method="PUT")
                    try:
                        with urllib.request.urlopen(req, timeout=180) as r:
                            raw = r.read()
                            result = json.loads(raw.decode("utf-8")) if raw else {}
                        break
                    except urllib.error.HTTPError as e:
                        if e.code == 308:
                            break  # Resume Incomplete: chunk accepted, proceed to next chunk
                        if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                            time.sleep(2 ** attempt)
                            continue
                        raise RemoteError(f"upload chunk HTTP {e.code} for {sub}/{rel}") from e
                    except Exception as e:
                        if attempt < 3:
                            time.sleep(2 ** attempt)
                            continue
                        raise RemoteError(f"upload chunk failed for {sub}/{rel}: {e}") from e
                offset = end + 1

        if result and result.get("id"):
            self._file_cache[(sub, rel)] = (result["id"], int(st.st_mtime), result.get("md5Checksum"))
        return meta_of_file(src)


def make_backend(cfg):
    if cfg["backend"] == "local":
        return LocalBackend(cfg["remote"])
    if cfg["backend"] == "gdrive":
        return GoogleDriveBackend(cfg["remote"], cfg["rclone_conf"])
    if cfg["backend"] == "rclone":
        return RcloneBackend(cfg["remote"], cfg["rclone"])
    raise ValueError(f"unknown backend: {cfg['backend']}")


# ---------------------------------------------------------------- state

def load_state(path):
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_state(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


# ---------------------------------------------------------------- bidirectional file sync

def sync_one_file(backend, sub, rel, local_path, remote_meta, prev_meta, device):
    """Sync a single file bidirectionally. Never deletes; preserves conflicts. Returns (meta, action)."""
    local_meta = meta_of_file(local_path) if local_path.is_file() else None

    if local_meta is None and remote_meta is None:
        return prev_meta, "same"

    if local_meta is None:
        log(f"pull {sub}/{rel}")
        return backend.download(sub, rel, local_path), "pulled"

    if remote_meta is None:
        log(f"push {sub}/{rel}")
        return backend.upload(local_path, sub, rel), "pushed"

    if same_meta(local_meta, remote_meta):
        return local_meta, "same"

    # If sizes match but mtimes drifted (e.g. Drive upload timestamp on first sync), verify MD5 before transferring.
    if local_meta["size"] == remote_meta["size"]:
        rmd5 = remote_meta.get("md5") or backend.remote_md5(sub, rel)
        if rmd5 and file_md5(local_path) == rmd5:
            if remote_meta["mtime"] > 0:
                os.utime(local_path, (remote_meta["mtime"], remote_meta["mtime"]))
                return {"size": local_meta["size"], "mtime": remote_meta["mtime"]}, "same"
            return local_meta, "same"

    local_changed = not same_meta(local_meta, prev_meta)
    remote_changed = not same_meta(remote_meta, prev_meta)

    if remote_changed and not local_changed:
        log(f"pull updated {sub}/{rel}")
        return backend.download(sub, rel, local_path), "pulled"

    if local_changed and not remote_changed:
        log(f"push updated {sub}/{rel}")
        return backend.upload(local_path, sub, rel), "pushed"

    # Both changed (or first sync with differing copies): newer wins, older preserved as conflict copy.
    crel = conflict_rel(rel, device)
    cpath = local_path.parent / Path(crel).name
    if local_meta["mtime"] >= remote_meta["mtime"]:
        log(f"CONFLICT {sub}/{rel}: local is newer; saving remote copy as {crel}")
        backend.download(sub, rel, cpath)
        backend.upload(cpath, sub, crel)
        return backend.upload(local_path, sub, rel), "conflict"
    else:
        log(f"CONFLICT {sub}/{rel}: remote is newer; saving local copy as {crel}")
        shutil.copy2(local_path, cpath)
        backend.upload(cpath, sub, crel)
        return backend.download(sub, rel, local_path), "conflict"


def sync_saves(cfg, backend=None):
    backend = backend or make_backend(cfg)
    if not backend.available():
        log("saves sync skipped (remote unavailable / offline)")
        return 0
    saves_dir = cfg["saves_dir"]
    saves_dir.mkdir(parents=True, exist_ok=True)
    state_path = cfg["cfg_dir"] / ".openmw-saves-sync.json"
    state = load_state(state_path)
    try:
        remote_files = backend.list_files("saves", recursive=True, suffix=".omwsave")
    except RemoteError as e:
        log(f"WARN saves sync skipped: {e}")
        return 0

    local_files = {}
    for p in saves_dir.rglob("*.omwsave"):
        if p.is_file():
            local_files[p.relative_to(saves_dir).as_posix()] = meta_of_file(p)

    all_rels = sorted(set(local_files) | set(remote_files))
    pulled = pushed = conflicts = 0
    for rel in all_rels:
        lpath = saves_dir / Path(rel)
        before_l = local_files.get(rel)
        before_r = remote_files.get(rel)
        if same_meta(before_l, before_r):
            state[rel] = before_l
            continue
        try:
            new_meta, action = sync_one_file(backend, "saves", rel, lpath, before_r, state.get(rel), cfg["device"])
            if new_meta:
                state[rel] = new_meta
            if action == "pulled":
                pulled += 1
            elif action == "pushed":
                pushed += 1
            elif action == "conflict":
                conflicts += 1
        except (RemoteError, OSError) as e:
            log(f"WARN failed syncing saves/{rel}: {e}")

    save_state(state_path, state)
    log(f"saves sync done: {len(all_rels)} file(s) checked ({pulled} pulled, {pushed} pushed, {conflicts} conflict(s))")
    return 0


# ---------------------------------------------------------------- modlist & mods pull

def parse_off_patterns(modlist_path):
    """Return patterns explicitly marked 'off' in modlist.txt so we never download disabled mods."""
    off = []
    if not modlist_path.is_file():
        return off
    for raw in modlist_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 3 and parts[0] and parts[1].lower() == "off":
            off.append(parts[0].lower())
    return off


def is_off(name, off_patterns):
    low = name.lower()
    return any(fnmatch.fnmatch(low, pat) for pat in off_patterns)


def read_installed_markers(mods_dir, mods_in):
    """Map archive name (and lowercase stem) -> {name, size, mtime} from extracted/in-place markers."""
    by_name, by_stem = {}, {}
    roots = []
    if mods_dir.is_dir():
        roots += [d for d in mods_dir.iterdir() if d.is_dir() and not d.name.startswith(".tmp-")]
    if mods_in.is_dir():
        roots += [d for d in mods_in.iterdir() if d.is_dir() and not d.name.startswith(".")]
    for d in roots:
        marker = d / ".openmw-mods-source"
        if not marker.is_file():
            continue
        try:
            parts = marker.read_text(encoding="utf-8").strip().split("\t")
            if len(parts) >= 3:
                info = {"name": parts[0], "size": int(parts[1]), "mtime": int(parts[2])}
                by_name[parts[0].lower()] = info
                by_stem[archive_stem(parts[0]).lower()] = info
                by_stem[d.name.lower()] = info
        except (OSError, ValueError):
            pass
    # Also include archives already sitting in MODS_IN.
    if mods_in.is_dir():
        for f in mods_in.iterdir():
            if f.is_file() and f.name.lower().endswith(ARCHIVE_EXT):
                m = meta_of_file(f)
                info = {"name": f.name, "size": m["size"], "mtime": m["mtime"]}
                by_name[f.name.lower()] = info
                by_stem[archive_stem(f.name).lower()] = info
    return by_name, by_stem


def sync_mods(cfg, backend=None):
    backend = backend or make_backend(cfg)
    if not backend.available():
        log("mods sync skipped (remote unavailable / offline)")
        return 0
    mods_in = cfg["mods_in"]
    mods_dir = cfg["mods_dir"]
    mods_in.mkdir(parents=True, exist_ok=True)
    state_path = cfg["cfg_dir"] / ".openmw-mods-sync.json"
    state = load_state(state_path)

    try:
        remote_files = backend.list_files("mods", recursive=False)
    except RemoteError as e:
        log(f"WARN mods sync skipped: {e}")
        return 0

    # 1. Bidirectional sync of modlist.txt
    ml_local = mods_in / "modlist.txt"
    ml_remote = remote_files.get("modlist.txt")
    if ml_remote or ml_local.is_file():
        try:
            new_ml, _ = sync_one_file(backend, "mods", "modlist.txt", ml_local, ml_remote, state.get("modlist.txt"), cfg["device"])
            if new_ml:
                state["modlist.txt"] = new_ml
        except (RemoteError, OSError) as e:
            log(f"WARN modlist.txt sync failed: {e}")

    # 2. If backend is local and MODS_IN IS the remote mods dir (PC), nothing to download.
    if cfg["backend"] == "local":
        try:
            if mods_in.resolve() == (Path(cfg["remote"]) / "mods").resolve():
                save_state(state_path, state)
                log("mods sync: local Drive folder is MODS_IN directly")
                return 0
        except OSError:
            pass

    off_patterns = parse_off_patterns(ml_local)

    # 3. Push any new or locally updated archives in MODS_IN -> Drive (phone -> PC direction)
    #    before openmw-mods.py extracts and deletes them locally.
    pushed = 0
    for f in sorted(mods_in.iterdir(), key=lambda p: p.name.lower()):
        if not f.is_file() or not f.name.lower().endswith(ARCHIVE_EXT):
            continue
        if is_off(f.name, off_patterns):
            continue
        lmeta = meta_of_file(f)
        rmeta = remote_files.get(f.name)
        key = f"mod:{f.name.lower()}"
        prev = state.get(key)
        if rmeta is None:
            try:
                lmd5 = file_md5(f)
                log(f"push new mod {f.name} ({lmeta['size'] / 1048576:.1f} MB)")
                umeta = backend.upload(f, "mods", f.name)
                remote_files[f.name] = {**umeta, "md5": lmd5}
                state[key] = {"size": umeta["size"], "mtime": umeta["mtime"], "md5": lmd5}
                pushed += 1
            except (RemoteError, OSError) as e:
                log(f"WARN failed pushing mod {f.name}: {e}")
            continue
        # Present on both sides: push if content differs and local is newer (or remote unchanged since last sync).
        rmd5 = rmeta.get("md5") or backend.remote_md5("mods", f.name)
        if same_meta(lmeta, rmeta):
            if rmd5:
                state[key] = {"size": rmeta["size"], "mtime": rmeta["mtime"], "md5": rmd5}
            continue
        lmd5 = file_md5(f)
        if rmd5 and lmd5 == rmd5:
            state[key] = {"size": rmeta["size"], "mtime": rmeta["mtime"], "md5": rmd5}
            continue
        remote_unchanged = prev is not None and rmd5 and prev.get("md5") == rmd5
        if remote_unchanged or lmeta["mtime"] > rmeta["mtime"]:
            try:
                log(f"push updated mod {f.name} ({lmeta['size'] / 1048576:.1f} MB)")
                umeta = backend.upload(f, "mods", f.name)
                remote_files[f.name] = {**umeta, "md5": lmd5}
                state[key] = {"size": umeta["size"], "mtime": umeta["mtime"], "md5": lmd5}
                pushed += 1
            except (RemoteError, OSError) as e:
                log(f"WARN failed pushing updated mod {f.name}: {e}")

    by_name, by_stem = read_installed_markers(mods_dir, mods_in)

    downloaded = skipped = 0
    for name, rmeta in sorted(remote_files.items()):
        if not name.lower().endswith(ARCHIVE_EXT):
            continue
        if is_off(name, off_patterns):
            skipped += 1
            continue
        local = by_name.get(name.lower()) or by_stem.get(archive_stem(name).lower())
        prev = state.get(f"mod:{name.lower()}")
        rmd5 = rmeta.get("md5")
        if local and prev and rmd5 and prev.get("size") == rmeta["size"] and prev.get("md5") == rmd5:
            skipped += 1
            continue
        if local and same_meta(local, rmeta):
            if rmd5:
                state[f"mod:{name.lower()}"] = {"size": rmeta["size"], "mtime": rmeta["mtime"], "md5": rmd5}
            skipped += 1
            continue
        try:
            log(f"pull mod {name} ({rmeta['size'] / 1048576:.1f} MB)")
            dmeta = backend.download("mods", name, mods_in / name)
            state[f"mod:{name.lower()}"] = {
                "size": dmeta["size"], "mtime": dmeta["mtime"],
                **({"md5": rmd5} if rmd5 else {}),
            }
            downloaded += 1
        except (RemoteError, OSError) as e:
            log(f"WARN failed pulling mod {name}: {e}")

    save_state(state_path, state)
    log(f"mods sync done: {pushed} pushed, {downloaded} downloaded, {skipped} already up to date/off")
    return 0


# ---------------------------------------------------------------- export extracted mods -> Drive

def pack_dir_to_zip(src_dir, zip_path):
    """Pack src_dir into zip_path (excluding .openmw-mods-source). Uses STORE for incompressible files."""
    with zipfile.ZipFile(zip_path, "w", allowZip64=True, strict_timestamps=False) as z:
        for root, dirs, files in os.walk(src_dir):
            dirs.sort()
            files.sort()
            for fname in files:
                if fname == ".openmw-mods-source":
                    continue
                full = Path(root) / fname
                arc = full.relative_to(src_dir).as_posix()
                ext = full.suffix.lower()
                comp = zipfile.ZIP_STORED if ext in STORED_EXT else zipfile.ZIP_DEFLATED
                kwargs = {"compress_type": comp}
                if comp == zipfile.ZIP_DEFLATED:
                    kwargs["compresslevel"] = 1
                z.write(full, arc, **kwargs)


def export_mods(cfg, backend=None):
    """Pack every extracted mod in MODS_DIR and in-place folder in MODS_IN into Drive mods/."""
    backend = backend or make_backend(cfg)
    if not backend.available():
        log("ABORT: remote unavailable for export-mods")
        return 1

    mods_dir = cfg["mods_dir"]
    mods_in = cfg["mods_in"]
    existing = backend.list_files("mods", recursive=False)

    # Upload modlist.txt first
    ml = mods_in / "modlist.txt"
    if ml.is_file():
        log("uploading modlist.txt")
        backend.upload(ml, "mods", "modlist.txt")

    sources = []
    if mods_dir.is_dir():
        for d in sorted(mods_dir.iterdir(), key=lambda p: p.name.lower()):
            if d.is_dir() and not d.name.startswith(".tmp-"):
                sources.append((d, f"{d.name}.zip"))
    if mods_in.is_dir():
        for d in sorted(mods_in.iterdir(), key=lambda p: p.name.lower()):
            if d.is_dir() and not d.name.startswith("."):
                sources.append((d, f"{d.name}.zip"))

    total = len(sources)
    uploaded = skipped = 0
    tmp_root = Path(tempfile.mkdtemp(prefix="openmw-export-"))
    try:
        for idx, (src_dir, zip_name) in enumerate(sources, 1):
            marker = src_dir / ".openmw-mods-source"
            rem = existing.get(zip_name)
            # Resumable: if zip is already on Drive and our marker matches (or remote exists and non-empty), stamp & skip.
            if rem and rem["size"] > 0:
                cur_tag = f"{zip_name}\t{rem['size']}\t{rem['mtime']}\n"
                if not marker.is_file() or marker.read_text(encoding="utf-8") != cur_tag:
                    marker.write_text(cur_tag, encoding="utf-8")
                log(f"[{idx}/{total}] already on Drive: {zip_name} ({rem['size'] / 1048576:.1f} MB)")
                skipped += 1
                continue

            zpath = tmp_root / zip_name
            log(f"[{idx}/{total}] packing {zip_name} ...")
            pack_dir_to_zip(src_dir, zpath)
            meta = meta_of_file(zpath)
            log(f"[{idx}/{total}] uploading {zip_name} ({meta['size'] / 1048576:.1f} MB) ...")
            backend.upload(zpath, "mods", zip_name)
            marker.write_text(f"{zip_name}\t{meta['size']}\t{meta['mtime']}\n", encoding="utf-8")
            zpath.unlink(missing_ok=True)
            uploaded += 1
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    log(f"export-mods done: {uploaded} uploaded, {skipped} already present ({total} total)")
    return 0


# ---------------------------------------------------------------- Lua mod configs sync

# OpenMW components/lua/serialization.cpp binary value tags (fixed-size payloads)
_LUA_FIXED_TAGS = {
    0: 8,    # Number (IEEE-754 double)
    2: 1,    # Boolean (1 byte)
    16: 16,  # Vec2 (2 doubles)
    17: 24,  # Vec3 (3 doubles)
    18: 32,  # Vec4 (4 doubles)
    19: 128, # TransformM (4x4 doubles)
    20: 56,  # TransformQ (3d pos + 4d quat)
    21: 16,  # Color (4 floats)
}

# Sections in player_storage.bin that MUST stay per-device (never overwritten by another device):
#   - huge local caches (QuestGuider ~7.7 MB, AdvancedWorldMap ~5.8 MB)
#   - hardware/controller keybinds (PC Mouse 4/5/Tab/Right-Click vs Phone D-pad)
#   - per-device HUD sizes, window positions, and migration flags
PLAYER_STORAGE_EXCLUDED = frozenset({
    # Local generated caches (~13.5 MB)
    "QuestGuider:dataStorage",
    "AdvancedWorldMap:mapDataStorage",
    # Per-device keybinds / controller bindings
    "OMWInputBindings",
    "AdvWMap:InputBindings",
    "H3UIInputBindingState",
    "SettingsPlayerOwnlysQuickLootKeybindings",
    "SettingsPlayerOwnlysQuickLootMisc",
    "Settings/InventoryExtender/Keybinds",
    "Settings/MagicWindowExtender/1_Keybinds",
    "Settings/StatsWindow/1_Keybinds",
    "Settings/GrandArt/Keybinds",
    "Settings/PerfectPlacement/Keybinds",
    "Settings/QuickStack/Keybinds",
    "Settings:AdvWMap:Input",
    "Settings:QGL:Input",
    "Settings/TPA_AlchemyRedone/Controller",
    "Settings/UIToolkit/Controller",
    "SettingsButtonsControllerQuickSelectWheel",
    # Per-device HUD scale, window positions, and device migration flags
    "BetterBars_Shared",
    "SettingsBetterBarsSize",
    "UIToolkit:WindowData",
    "Settings/InventoryExtender/Window",
    "Settings/MagicWindowExtender/2_WindowOptions",
    "Settings/StatsWindow/2_WindowOptions",
    "Settings:AdvWMap:UI",
    "SettingsCustomControllerQuickSelectWheel",
    "SettingsTravOpenmwBooksEnhanced_01Window",
})

GLOBAL_STORAGE_EXCLUDED = frozenset()


def _parse_lua_val(data, pos):
    if pos >= len(data):
        raise ValueError(f"unexpected EOF at {pos}")
    t = data[pos]
    pos += 1
    if t in _LUA_FIXED_TAGS:
        end = pos + _LUA_FIXED_TAGS[t]
        if end > len(data):
            raise ValueError(f"truncated fixed tag {t} at {pos - 1}")
        return end
    if t == 1:  # Long string
        if pos + 4 > len(data):
            raise ValueError(f"truncated string length at {pos - 1}")
        (n,) = struct.unpack_from("<I", data, pos)
        end = pos + 4 + n
        if end > len(data):
            raise ValueError(f"truncated string payload ({n} bytes) at {pos - 1}")
        return end
    if t == 3:  # Table
        while pos < len(data):
            if data[pos] == 4:
                return pos + 1
            pos = _parse_lua_val(data, pos)
            pos = _parse_lua_val(data, pos)
        raise ValueError("unterminated Lua table")
    if 32 <= t < 64:  # Short string (0..31 bytes)
        end = pos + (t - 32)
        if end > len(data):
            raise ValueError(f"truncated short string at {pos - 1}")
        return end
    raise ValueError(f"unsupported OpenMW Lua storage tag {t} (0x{t:02x}) at {pos - 1}")


def parse_lua_storage(data):
    """Parse an OpenMW *_storage.bin file into {section_name: raw_value_bytes}."""
    if len(data) < 3 or data[0] != 0 or data[1] != 3:
        raise ValueError("invalid OpenMW Lua storage header")
    pos = 2
    sections = {}
    while pos < len(data) and data[pos] != 4:
        t = data[pos]
        if t == 1:
            (n,) = struct.unpack_from("<I", data, pos + 1)
            k = data[pos + 5 : pos + 5 + n].decode("utf-8", "surrogateescape")
            vstart = pos + 5 + n
        elif 32 <= t < 64:
            n = t - 32
            k = data[pos + 1 : pos + 1 + n].decode("utf-8", "surrogateescape")
            vstart = pos + 1 + n
        else:
            raise ValueError(f"non-string top-level key tag {t} at {pos}")
        vend = _parse_lua_val(data, vstart)
        sections[k] = data[vstart:vend]
        pos = vend
    if pos >= len(data) or data[pos] != 4 or pos + 1 != len(data):
        raise ValueError(f"unexpected trailing data at {pos}/{len(data)}")
    return sections


def serialize_lua_storage(sections):
    """Serialize {section_name: raw_value_bytes} deterministically into OpenMW *_storage.bin format."""
    parts = [b"\x00\x03"]
    for k in sorted(sections.keys()):
        kb = k.encode("utf-8", "surrogateescape")
        if len(kb) < 32:
            parts.append(bytes([32 + len(kb)]) + kb)
        else:
            parts.append(b"\x01" + struct.pack("<I", len(kb)) + kb)
        parts.append(sections[k])
    parts.append(b"\x04")
    return b"".join(parts)


def is_excluded_section(name, excluded):
    return name in excluded or name.endswith("Arguments")


def merge_lua_storage(local_sections, remote_sections, excluded):
    """Merge shared sections from remote into local, preserving all excluded local sections."""
    merged = {k: v for k, v in local_sections.items() if is_excluded_section(k, excluded)}
    # Keep any local non-excluded section that does not exist on remote (e.g. device-specific mod),
    # and overwrite/add every shared section present in remote.
    for k, v in local_sections.items():
        if not is_excluded_section(k, excluded) and k not in remote_sections:
            merged[k] = v
    for k, v in remote_sections.items():
        if not is_excluded_section(k, excluded):
            merged[k] = v
    return merged


def _bytes_md5(b):
    return hashlib.md5(b).hexdigest()


def sync_configs(cfg, backend=None):
    """Bidirectional sync of Lua mod configs (global_storage.bin + filtered player_storage.bin)."""
    backend = backend or make_backend(cfg)
    if not backend.available():
        log("remote unavailable; skipping configs sync")
        return 0

    cfg_dir = cfg["cfg_dir"]
    cfg_dir.mkdir(parents=True, exist_ok=True)
    state_path = cfg_dir / ".openmw-configs-sync.json"
    state = load_state(state_path)
    device = cfg["device"]

    try:
        remote_files = backend.list_files("configs", recursive=False)
    except RemoteError as e:
        log(f"WARN cannot list remote configs ({e}); continuing offline")
        return 0

    targets = [
        ("global_storage.bin", "global_storage.bin", GLOBAL_STORAGE_EXCLUDED),
        ("player_storage.bin", "player_storage_shared.bin", PLAYER_STORAGE_EXCLUDED),
    ]

    pushed = pulled = same = 0
    tmp_root = Path(tempfile.mkdtemp(prefix="openmw-cfg-sync-"))
    try:
        for local_name, remote_name, excluded in targets:
            local_path = cfg_dir / local_name
            rmeta = remote_files.get(remote_name)
            prev = state.get(remote_name)

            local_sections = None
            local_blob = None
            local_md5 = None
            local_mtime = 0
            if local_path.is_file():
                try:
                    local_sections = parse_lua_storage(local_path.read_bytes())
                except (OSError, ValueError) as e:
                    log(f"WARN cannot parse local {local_name} ({e}); skipping")
                    continue
                local_shared = {k: v for k, v in local_sections.items() if not is_excluded_section(k, excluded)}
                local_blob = serialize_lua_storage(local_shared)
                local_md5 = _bytes_md5(local_blob)
                local_mtime = int(local_path.stat().st_mtime)

            if local_sections is None and rmeta is None:
                same += 1
                continue

            if rmeta is None:
                # First push to Drive
                up_tmp = tmp_root / remote_name
                up_tmp.write_bytes(local_blob)
                os.utime(up_tmp, (local_mtime, local_mtime))
                try:
                    log(f"push configs/{remote_name} ({len(local_blob) / 1024:.1f} KB)")
                    backend.upload(up_tmp, "configs", remote_name)
                    state[remote_name] = {"local_md5": local_md5, "remote_md5": local_md5, "mtime": local_mtime}
                    pushed += 1
                except (RemoteError, OSError) as e:
                    log(f"WARN failed pushing configs/{remote_name}: {e}")
                continue

            try:
                remote_md5 = rmeta.get("md5") or backend.remote_md5("configs", remote_name)
            except RemoteError as e:
                log(f"WARN cannot stat remote configs/{remote_name} ({e}); skipping")
                continue

            if local_md5 is not None and remote_md5 and local_md5 == remote_md5:
                state[remote_name] = {"local_md5": local_md5, "remote_md5": remote_md5, "mtime": max(local_mtime, rmeta["mtime"])}
                same += 1
                continue

            local_changed = (prev is None) or (local_md5 != prev.get("local_md5"))
            remote_changed = (prev is None) or (remote_md5 != prev.get("remote_md5"))

            if local_sections is not None and local_changed and not remote_changed:
                action = "push"
            elif remote_changed and (local_sections is None or not local_changed):
                action = "pull"
            else:
                # Both changed or first sync on a second device: newest mtime wins
                if local_sections is not None and local_mtime > rmeta["mtime"] + MTIME_TOL:
                    action = "push"
                else:
                    action = "pull"

            if action == "push":
                up_tmp = tmp_root / remote_name
                up_tmp.write_bytes(local_blob)
                os.utime(up_tmp, (local_mtime, local_mtime))
                try:
                    log(f"push configs/{remote_name} ({len(local_blob) / 1024:.1f} KB)")
                    backend.upload(up_tmp, "configs", remote_name)
                    state[remote_name] = {"local_md5": local_md5, "remote_md5": local_md5, "mtime": local_mtime}
                    pushed += 1
                except (RemoteError, OSError) as e:
                    log(f"WARN failed pushing configs/{remote_name}: {e}")
            else:
                dl_tmp = tmp_root / f"dl-{remote_name}"
                try:
                    log(f"pull configs/{remote_name} ({rmeta['size'] / 1024:.1f} KB)")
                    backend.download("configs", remote_name, dl_tmp)
                    remote_bytes = dl_tmp.read_bytes()
                    remote_sections = parse_lua_storage(remote_bytes)
                    if local_sections is not None:
                        bak = local_path.with_name(f"{local_name}.bak-sync")
                        if not bak.exists():
                            shutil.copy2(local_path, bak)
                        elif prev is not None and local_changed:
                            cname = conflict_rel(local_name, device)
                            shutil.copy2(local_path, cfg_dir / cname)
                            log(f"CONFLICT configs/{local_name}: saved local backup as {cname}")
                        merged = merge_lua_storage(local_sections, remote_sections, excluded)
                    else:
                        merged = {k: v for k, v in remote_sections.items() if not is_excluded_section(k, excluded)}
                    out_bytes = serialize_lua_storage(merged)
                    part = local_path.with_name(f".{local_name}.part")
                    part.write_bytes(out_bytes)
                    os.utime(part, (rmeta["mtime"], rmeta["mtime"]))
                    part.replace(local_path)
                    merged_shared = {k: v for k, v in merged.items() if not is_excluded_section(k, excluded)}
                    new_local_md5 = _bytes_md5(serialize_lua_storage(merged_shared))
                    state[remote_name] = {
                        "local_md5": new_local_md5,
                        "remote_md5": remote_md5 or _bytes_md5(remote_bytes),
                        "mtime": rmeta["mtime"],
                    }
                    pulled += 1
                except (RemoteError, OSError, ValueError) as e:
                    log(f"WARN failed pulling/merging configs/{remote_name}: {e}")
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)

    save_state(state_path, state)
    log(f"configs sync done: {pulled} pulled, {pushed} pushed, {same} up to date")
    return 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    cfg = env_cfg()
    if cmd == "saves":
        return sync_saves(cfg)
    if cmd == "mods":
        return sync_mods(cfg)
    if cmd == "configs":
        return sync_configs(cfg)
    if cmd == "export-mods":
        return export_mods(cfg)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
