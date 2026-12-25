"""Tests for openmw-sync.py. Run: python3 -I -B -m unittest discover -s mobile/droiddeck/morrowind/test -v"""
import importlib.util
import io
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "openmw-sync.py"


def load_sync():
    spec = importlib.util.spec_from_file_location("openmw_sync", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def write_file(path, data, mtime):
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_bytes(data)
    os.utime(path, (mtime, mtime))


class SyncSavesTest(unittest.TestCase):
    def setUp(self):
        self.m = load_sync()
        self.tmp = Path(tempfile.mkdtemp())
        self.remote = self.tmp / "drive"
        (self.remote / "saves").mkdir(parents=True)
        (self.remote / "mods").mkdir(parents=True)

        self.pc_saves = self.tmp / "pc/saves"
        self.pc_cfg = self.tmp / "pc/cfg"
        self.ph_saves = self.tmp / "phone/saves"
        self.ph_cfg = self.tmp / "phone/cfg"

        self.pc_cfg_dict = {
            "backend": "local", "remote": str(self.remote), "device": "pc",
            "cfg_dir": self.pc_cfg, "saves_dir": self.pc_saves,
            "mods_in": self.tmp / "pc/mods_in", "mods_dir": self.tmp / "pc/mods_dir", "rclone": "rclone",
        }
        self.ph_cfg_dict = {
            "backend": "local", "remote": str(self.remote), "device": "phone",
            "cfg_dir": self.ph_cfg, "saves_dir": self.ph_saves,
            "mods_in": self.tmp / "phone/mods_in", "mods_dir": self.tmp / "phone/mods_dir", "rclone": "rclone",
        }

    def run_quiet(self, fn, *a, **kw):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = fn(*a, **kw)
        return rc, out.getvalue()

    def test_roundtrip_phone_to_pc_and_back(self):
        write_file(self.ph_saves / "Hero/Quicksave.omwsave", b"phone-v1", 1700000100)
        rc, _ = self.run_quiet(self.m.sync_saves, self.ph_cfg_dict)
        self.assertEqual(rc, 0)
        self.assertEqual((self.remote / "saves/Hero/Quicksave.omwsave").read_bytes(), b"phone-v1")

        # PC pulls phone's save
        rc, _ = self.run_quiet(self.m.sync_saves, self.pc_cfg_dict)
        self.assertEqual(rc, 0)
        self.assertEqual((self.pc_saves / "Hero/Quicksave.omwsave").read_bytes(), b"phone-v1")

        # PC plays and updates Quicksave.omwsave
        write_file(self.pc_saves / "Hero/Quicksave.omwsave", b"pc-v2-longer", 1700000200)
        self.run_quiet(self.m.sync_saves, self.pc_cfg_dict)
        self.assertEqual((self.remote / "saves/Hero/Quicksave.omwsave").read_bytes(), b"pc-v2-longer")

        # Phone pulls PC's updated save cleanly (no conflict!)
        _, log = self.run_quiet(self.m.sync_saves, self.ph_cfg_dict)
        self.assertEqual((self.ph_saves / "Hero/Quicksave.omwsave").read_bytes(), b"pc-v2-longer")
        self.assertNotIn("CONFLICT", log)
        self.assertEqual(list((self.ph_saves / "Hero").glob("*.conflict-*")), [])

    def test_offline_both_modified_preserves_conflict(self):
        # Establish shared baseline
        write_file(self.ph_saves / "Hero/Quicksave.omwsave", b"v1", 1700000100)
        self.run_quiet(self.m.sync_saves, self.ph_cfg_dict)
        self.run_quiet(self.m.sync_saves, self.pc_cfg_dict)

        # Both play offline and edit the same save file
        write_file(self.ph_saves / "Hero/Quicksave.omwsave", b"phone-offline", 1700000200)
        write_file(self.pc_saves / "Hero/Quicksave.omwsave", b"pc-offline-newer", 1700000300)

        # Phone syncs first, then PC syncs (PC is newer -> wins main, phone copy preserved!)
        self.run_quiet(self.m.sync_saves, self.ph_cfg_dict)
        _, log = self.run_quiet(self.m.sync_saves, self.pc_cfg_dict)
        self.assertIn("CONFLICT", log)
        self.assertEqual((self.pc_saves / "Hero/Quicksave.omwsave").read_bytes(), b"pc-offline-newer")
        self.assertEqual((self.remote / "saves/Hero/Quicksave.omwsave").read_bytes(), b"pc-offline-newer")
        conflicts = list((self.remote / "saves/Hero").glob("Quicksave.conflict-pc-*.omwsave"))
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0].read_bytes(), b"phone-offline")

    def test_offline_remote_unavailable_is_nonfatal(self):
        cfg = dict(self.pc_cfg_dict, remote=str(self.tmp / "missing_drive/OpenMW"))
        rc, log = self.run_quiet(self.m.sync_saves, cfg)
        self.assertEqual(rc, 0)
        self.assertIn("skipped", log)

    def test_identical_content_different_mtime_is_not_a_conflict(self):
        write_file(self.ph_saves / "Hero/Autosave.omwsave", b"identical-bytes", 1700000100)
        write_file(self.remote / "saves/Hero/Autosave.omwsave", b"identical-bytes", 1700009999)
        rc, log = self.run_quiet(self.m.sync_saves, self.ph_cfg_dict)
        self.assertEqual(rc, 0)
        self.assertNotIn("CONFLICT", log)
        self.assertEqual(list((self.ph_saves / "Hero").glob("*.conflict-*")), [])
        self.assertEqual(list((self.remote / "saves/Hero").glob("*.conflict-*")), [])


class SyncModsAndExportTest(unittest.TestCase):
    def setUp(self):
        self.m = load_sync()
        self.tmp = Path(tempfile.mkdtemp())
        self.remote = self.tmp / "drive"
        (self.remote / "mods").mkdir(parents=True)
        self.cfg_dir = self.tmp / "phone/cfg"
        self.mods_in = self.tmp / "phone/mods_in"
        self.mods_dir = self.tmp / "phone/mods_dir"
        self.mods_in.mkdir(parents=True)
        self.mods_dir.mkdir(parents=True)
        self.cfg = {
            "backend": "local", "remote": str(self.remote), "device": "phone",
            "cfg_dir": self.cfg_dir, "saves_dir": self.tmp / "phone/saves",
            "mods_in": self.mods_in, "mods_dir": self.mods_dir, "rclone": "rclone",
        }

    def run_quiet(self, fn, *a, **kw):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = fn(*a, **kw)
        return rc, out.getvalue()

    def test_export_mods_packs_stamps_and_sync_skips_unchanged(self):
        # Create one extracted mod in MODS_DIR and one in-place Voices dir in MODS_IN
        mod1 = self.mods_dir / "CoolMod-1"
        (mod1 / "meshes").mkdir(parents=True)
        (mod1 / "meshes/a.nif").write_bytes(b"meshdata" * 50)
        (mod1 / ".openmw-mods-source").write_text("CoolMod-1.7z\t10\t100\n", encoding="utf-8")

        voices = self.mods_in / "Voices Pack"
        (voices / "Sound").mkdir(parents=True)
        (voices / "Sound/hi.mp3").write_bytes(b"mp3bytes")

        (self.mods_in / "modlist.txt").write_text("CoolMod* | . |\nVoices Pack* | . |\nDisabledMod* | off |\n", encoding="utf-8")

        rc, log = self.run_quiet(self.m.export_mods, self.cfg)
        self.assertEqual(rc, 0)
        self.assertTrue((self.remote / "mods/CoolMod-1.zip").is_file())
        self.assertTrue((self.remote / "mods/Voices Pack.zip").is_file())
        self.assertTrue((self.remote / "mods/modlist.txt").is_file())
        # Verify .openmw-mods-source was excluded from the zip and updated on disk
        with zipfile.ZipFile(self.remote / "mods/CoolMod-1.zip") as z:
            self.assertNotIn(".openmw-mods-source", z.namelist())
            self.assertIn("meshes/a.nif", z.namelist())
        self.assertTrue((mod1 / ".openmw-mods-source").read_text().startswith("CoolMod-1.zip\t"))
        self.assertTrue((voices / ".openmw-mods-source").read_text().startswith("Voices Pack.zip\t"))

        # Add a disabled mod on Drive: sync_mods must skip it AND skip already-installed CoolMod + Voices
        write_file(self.remote / "mods/DisabledMod-9.zip", b"disabled", 1700000100)
        rc, log = self.run_quiet(self.m.sync_mods, self.cfg)
        self.assertEqual(rc, 0)
        self.assertIn("0 downloaded", log)
        self.assertFalse((self.mods_in / "CoolMod-1.zip").exists())
        self.assertFalse((self.mods_in / "DisabledMod-9.zip").exists())

        # Add a brand new active mod on Drive: sync_mods must download ONLY that 1 archive
        write_file(self.remote / "mods/NewMod-2.zip", b"newzip", 1700000200)
        rc, log = self.run_quiet(self.m.sync_mods, self.cfg)
        self.assertEqual(rc, 0)
        self.assertIn("1 downloaded", log)
        self.assertTrue((self.mods_in / "NewMod-2.zip").is_file())

    def test_sync_mods_skips_when_md5_matches_despite_mtime_drift(self):
        mod1 = self.mods_dir / "CoolMod-1"
        mod1.mkdir(parents=True)
        (mod1 / ".openmw-mods-source").write_text("CoolMod-1.zip\t1234\t1700000100\n", encoding="utf-8")
        (self.mods_in / "modlist.txt").write_text("CoolMod* | . |\n", encoding="utf-8")
        self.cfg_dir.mkdir(parents=True, exist_ok=True)
        self.m.save_state(self.cfg_dir / ".openmw-mods-sync.json", {
            "mod:coolmod-1.zip": {"size": 1234, "mtime": 1700000100, "md5": "deadbeef"},
        })

        meta_fn = self.m.meta_of_file

        class FakeDriveBackend:
            def available(self): return True
            def list_files(self, sub, recursive=False, suffix=None):
                return {"CoolMod-1.zip": {"size": 1234, "mtime": 1700099999, "md5": "deadbeef"}}
            def download(self, sub, rel, dst):
                raise AssertionError(f"should not download {rel}")
            def upload(self, src, sub, rel):
                return meta_fn(src)

        rc, log = self.run_quiet(self.m.sync_mods, self.cfg, backend=FakeDriveBackend())
        self.assertEqual(rc, 0)
        self.assertIn("0 downloaded", log)

    def test_sync_mods_pushes_new_and_updated_local_archives_to_drive(self):
        (self.mods_in / "modlist.txt").write_text("PhoneMod* | . |\nDisabledPhoneMod* | off |\n", encoding="utf-8")
        write_file(self.mods_in / "PhoneMod-1.zip", b"phone-mod-v1", 1700000100)
        write_file(self.mods_in / "DisabledPhoneMod-1.zip", b"disabled", 1700000100)

        rc, log = self.run_quiet(self.m.sync_mods, self.cfg)
        self.assertEqual(rc, 0)
        self.assertIn("1 pushed, 0 downloaded", log)
        self.assertEqual((self.remote / "mods/PhoneMod-1.zip").read_bytes(), b"phone-mod-v1")
        self.assertFalse((self.remote / "mods/DisabledPhoneMod-1.zip").exists())

        # Patching PhoneMod-1.zip locally on phone pushes the update to Drive
        write_file(self.mods_in / "PhoneMod-1.zip", b"phone-mod-v2-patched", 1700000200)
        rc, log = self.run_quiet(self.m.sync_mods, self.cfg)
        self.assertEqual(rc, 0)
        self.assertIn("1 pushed, 0 downloaded", log)
        self.assertEqual((self.remote / "mods/PhoneMod-1.zip").read_bytes(), b"phone-mod-v2-patched")


if __name__ == "__main__":
    unittest.main()
