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

    def _make_table_bool(self, key, val):
        kb = key.encode("utf-8")
        kenc = bytes([32 + len(kb)]) + kb
        return b"\x03" + kenc + b"\x02" + (b"\x01" if val else b"\x00") + b"\x04"

    def test_sync_configs_preserves_device_only_sections_and_merges_shared(self):
        # PC has shared mod setting (enabled=True) + PC keybind + PC BetterBars size + huge cache + Arguments
        pc_sections = {
            "SettingsCombatJuiceEffects": self._make_table_bool("blood", True),
            "OMWInputBindings": self._make_table_bool("mouse4", True),
            "SettingsBetterBarsSize": self._make_table_bool("pc21", True),
            "BetterBars_Shared": self._make_table_bool("pcBindingsV3", True),
            "QuestGuider:dataStorage": self._make_table_bool("bigcache_pc", True),
            "SettingsCombatJuiceEffectsArguments": self._make_table_bool("meta", True),
        }
        pc_global = {
            "SettingsBullseye_damageMult": self._make_table_bool("xpMod", True),
            "SettingsBullseye_damageMultArguments": self._make_table_bool("meta", True),
        }
        pc_cfg = dict(self.cfg, device="pc")
        write_file(self.cfg_dir / "player_storage.bin", self.m.serialize_lua_storage(pc_sections), 1700000100)
        write_file(self.cfg_dir / "global_storage.bin", self.m.serialize_lua_storage(pc_global), 1700000100)

        rc, log = self.run_quiet(self.m.sync_configs, pc_cfg)
        self.assertEqual(rc, 0)
        self.assertIn("0 pulled, 2 pushed", log)

        # Remote shared player_storage must NOT contain excluded sections or *Arguments
        remote_player = self.m.parse_lua_storage((self.remote / "configs/player_storage_shared.bin").read_bytes())
        self.assertIn("SettingsCombatJuiceEffects", remote_player)
        self.assertNotIn("OMWInputBindings", remote_player)
        self.assertNotIn("SettingsBetterBarsSize", remote_player)
        self.assertNotIn("BetterBars_Shared", remote_player)
        self.assertNotIn("QuestGuider:dataStorage", remote_player)
        self.assertNotIn("SettingsCombatJuiceEffectsArguments", remote_player)

        # Phone has older shared setting (blood=False) + phone D-pad keybind + phone BetterBars + phone cache
        phone_cfg_dir = self.cfg_dir.parent / "phone_cfg"
        phone_cfg_dir.mkdir()
        phone_sections = {
            "SettingsCombatJuiceEffects": self._make_table_bool("blood", False),
            "OMWInputBindings": self._make_table_bool("dpadDown", True),
            "SettingsBetterBarsSize": self._make_table_bool("mobile28", True),
            "BetterBars_Shared": self._make_table_bool("mobileBindingsV2", True),
            "QuestGuider:dataStorage": self._make_table_bool("bigcache_phone", True),
        }
        write_file(phone_cfg_dir / "player_storage.bin", self.m.serialize_lua_storage(phone_sections), 1700000050)
        phone_cfg = dict(self.cfg, cfg_dir=phone_cfg_dir, device="phone")

        rc, log = self.run_quiet(self.m.sync_configs, phone_cfg)
        self.assertEqual(rc, 0)
        self.assertIn("2 pulled, 0 pushed", log)

        merged_phone = self.m.parse_lua_storage((phone_cfg_dir / "player_storage.bin").read_bytes())
        # Shared mod setting updated from PC
        self.assertEqual(merged_phone["SettingsCombatJuiceEffects"], pc_sections["SettingsCombatJuiceEffects"])
        # Device-specific sections strictly preserved on phone
        self.assertEqual(merged_phone["OMWInputBindings"], phone_sections["OMWInputBindings"])
        self.assertEqual(merged_phone["SettingsBetterBarsSize"], phone_sections["SettingsBetterBarsSize"])
        self.assertEqual(merged_phone["BetterBars_Shared"], phone_sections["BetterBars_Shared"])
        self.assertEqual(merged_phone["QuestGuider:dataStorage"], phone_sections["QuestGuider:dataStorage"])
        # Backup created on first merge
        self.assertTrue((phone_cfg_dir / "player_storage.bin.bak-sync").is_file())

    def test_sync_configs_skips_corrupt_or_unknown_tag_safely(self):
        bad_bytes = b"\x00\x03\x21a\x1f\x00\x04"  # unsupported tag 0x1f
        write_file(self.cfg_dir / "player_storage.bin", bad_bytes, 1700000100)
        rc, log = self.run_quiet(self.m.sync_configs, self.cfg)
        self.assertEqual(rc, 0)
        self.assertIn("WARN cannot parse local player_storage.bin", log)
        self.assertEqual((self.cfg_dir / "player_storage.bin").read_bytes(), bad_bytes)


if __name__ == "__main__":
    unittest.main()
