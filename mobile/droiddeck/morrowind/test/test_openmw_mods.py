"""Tests for openmw-mods.py. Run: python3 -I -B -m unittest discover -s mobile/droiddeck/morrowind/test -v"""
import importlib.util
import io
import os
import struct
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "openmw-mods.py"


def load(env):
    with mock.patch.dict(os.environ, env):
        spec = importlib.util.spec_from_file_location("openmw_mods", SCRIPT)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    return m


def plugin(*masters):
    """Minimal TES3 plugin: a header record holding MAST subrecords."""
    sub = b"".join(b"MAST" + struct.pack("<i", len(m) + 1) + m.encode() + b"\0" for m in masters)
    return b"TES3" + struct.pack("<i", len(sub)) + b"\0" * 8 + sub


def make_zip(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.mw = self.tmp / "Morrowind/Data Files"
        self.mw.mkdir(parents=True)
        for f in ("Morrowind.esm", "Tribunal.esm", "Bloodmoon.esm", "Morrowind.bsa", "Tribunal.bsa", "Bloodmoon.bsa"):
            (self.mw / f).write_bytes(b"x")
        self.inbox = self.tmp / "inbox"
        self.inbox.mkdir()
        self.cfgdir = self.tmp / "cfg"
        self.m = load({"MW_DATA": str(self.mw), "OPENMW_CFG_DIR": str(self.cfgdir), "MODS_IN": str(self.inbox),
                       "MODS_DIR": str(self.tmp / "mods"), "STEAM_ROOT": str(self.tmp / "Steam")})
        self.out = io.StringIO()

    def run_quiet(self, fn, *a):
        with redirect_stdout(self.out):
            return fn(*a)

    def cfg_lines(self, prefix):
        return [l for l in (self.cfgdir / "openmw.cfg").read_text().splitlines() if l.startswith(prefix)]


class ModlistTest(Base):
    def test_parse(self):
        mods = self.run_quiet(self.m.parse_modlist,
                              "# comment\n\nA* | auto | x.esp\nB* | 00 Core; 01 Opt | \nC* | auto | auto\nbad line\n")
        self.assertEqual([(x.pattern, x.folders, x.plugins) for x in mods],
                         [("A*", "auto", ["x.esp"]), ("B*", ["00 Core", "01 Opt"], []), ("C*", "auto", "auto")])
        self.assertIn("line 6 ignored", self.out.getvalue())

    def test_default_modlist_parses_and_is_seeded(self):
        mods = self.run_quiet(self.m.load_modlist)
        lines = [l for l in self.m.DEFAULT_MODLIST.read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")]
        self.assertEqual(len(mods), len(lines))  # every non-comment line parses
        self.assertNotIn("ignored", self.out.getvalue())
        self.assertTrue((self.inbox / "modlist.txt").exists())
        purists = next(m for m in mods if m.pattern.startswith("Patch for Purists"))
        self.assertEqual(purists.plugins, ["Patch for Purists.esm"])


class SyncTest(Base):
    def setUp(self):
        super().setUp()
        (self.cfgdir).mkdir()
        (self.cfgdir / "openmw.cfg").write_text(
            'fallback=LightAttenuation_UseConstant,0\nencoding=win1252\ndata="/old/path"\ncontent=Old.esp\n')
        (self.inbox / "modlist.txt").write_text(
            "Patch for Purists* | auto | Patch for Purists.esm\n"
            "Morrowind Optimization Patch* | 00 Core; 01 Lake Fjalding Anti-Suck; 05 Missing | "
            "Lake Fjalding Anti-Suck.ESP; Ghost.esp\n")
        make_zip(self.inbox / "Patch for Purists-45096-4-0-2.zip",
                 {"Patch for Purists/Patch for Purists.esm": "x", "Patch for Purists/readme.txt": "x"})
        make_zip(self.inbox / "Morrowind Optimization Patch-45384-1-16.zip",
                 {"00 Core/meshes/a.nif": "x", "01 Lake Fjalding Anti-Suck/Lake Fjalding Anti-Suck.esp": "x",
                  "02 Weapon Sheathing Patch/meshes/b.nif": "x"})
        make_zip(self.inbox / "Some Unknown Mod-1.zip",
                 {"Data Files/textures/t.dds": "x", "Data Files/Extra.omwaddon": "x", "Data Files/Extra.bsa": "x"})

    def test_sync_writes_cfg_in_order(self):
        self.run_quiet(self.m.sync)
        mods = self.tmp / "mods"
        self.assertEqual(self.cfg_lines("data="), [
            f'data="{self.mw}"',
            f'data="{mods / "Patch for Purists-45096-4-0-2" / "Patch for Purists"}"',
            f'data="{mods / "Morrowind Optimization Patch-45384-1-16" / "00 Core"}"',
            f'data="{mods / "Morrowind Optimization Patch-45384-1-16" / "01 Lake Fjalding Anti-Suck"}"',
            f'data="{mods / "Some Unknown Mod-1" / "Data Files"}"',
        ])
        self.assertEqual(self.cfg_lines("content="), [
            "content=Morrowind.esm", "content=Tribunal.esm", "content=Bloodmoon.esm",
            "content=Patch for Purists.esm", "content=Lake Fjalding Anti-Suck.esp", "content=Extra.omwaddon"])
        self.assertEqual(self.cfg_lines("fallback-archive="), [
            "fallback-archive=Morrowind.bsa", "fallback-archive=Tribunal.bsa", "fallback-archive=Bloodmoon.bsa",
            "fallback-archive=Extra.bsa"])
        # non-managed lines survive
        self.assertEqual(self.cfg_lines("fallback="), ["fallback=LightAttenuation_UseConstant,0"])
        self.assertEqual(self.cfg_lines("encoding="), ["encoding=win1252"])
        log = self.out.getvalue()
        self.assertIn("folder '05 Missing' not found", log)
        self.assertIn("plugin 'Ghost.esp' not found", log)
        self.assertIn("Some Unknown Mod-1.zip is not in modlist.txt", log)

    def test_sync_is_idempotent_and_skips_reextract(self):
        self.run_quiet(self.m.sync)
        first = (self.cfgdir / "openmw.cfg").read_text()
        self.out = io.StringIO()
        self.run_quiet(self.m.sync)
        self.assertEqual((self.cfgdir / "openmw.cfg").read_text(), first)
        self.assertNotIn("extracting", self.out.getvalue())
        self.assertIn("openmw.cfg unchanged", self.out.getvalue())

    def test_off_mod_prunes_extracted_dir(self):
        self.run_quiet(self.m.sync)
        self.assertFalse((self.inbox / "Some Unknown Mod-1.zip").exists())
        self.assertTrue((self.tmp / "mods/Some Unknown Mod-1").exists())
        txt = (self.inbox / "modlist.txt").read_text() + "Some Unknown Mod* | off |\n"
        (self.inbox / "modlist.txt").write_text(txt)
        self.run_quiet(self.m.sync)
        self.assertFalse((self.tmp / "mods/Some Unknown Mod-1").exists())
        self.assertNotIn("content=Extra.omwaddon", self.cfg_lines("content="))

    def test_archive_deleted_after_extract_and_reused(self):
        self.run_quiet(self.m.sync)
        self.assertFalse((self.inbox / "Patch for Purists-45096-4-0-2.zip").exists())
        self.assertTrue((self.tmp / "mods/Patch for Purists-45096-4-0-2").exists())
        first = (self.cfgdir / "openmw.cfg").read_text()
        self.out = io.StringIO()
        self.run_quiet(self.m.sync)
        self.assertEqual((self.cfgdir / "openmw.cfg").read_text(), first)
        self.assertIn("openmw.cfg unchanged", self.out.getvalue())

    def test_broken_archive_not_deleted(self):
        broken = self.inbox / "Broken-1.zip"
        broken.write_bytes(b"not a zip")
        self.run_quiet(self.m.sync)
        self.assertTrue(broken.exists())
        self.assertIn("ERROR extracting Broken-1.zip", self.out.getvalue())

    def test_keep_archives_mode_prunes_when_removed(self):
        m_keep = load({"MW_DATA": str(self.mw), "OPENMW_CFG_DIR": str(self.cfgdir), "MODS_IN": str(self.inbox),
                       "MODS_DIR": str(self.tmp / "mods"), "STEAM_ROOT": str(self.tmp / "Steam"),
                       "OPENMW_DELETE_ARCHIVES": "0"})
        self.run_quiet(m_keep.sync)
        self.assertTrue((self.inbox / "Some Unknown Mod-1.zip").exists())
        (self.inbox / "Some Unknown Mod-1.zip").unlink()
        self.run_quiet(m_keep.sync)
        self.assertFalse((self.tmp / "mods/Some Unknown Mod-1").exists())
        self.assertNotIn("content=Extra.omwaddon", self.cfg_lines("content="))

    def test_commented_mod_is_off(self):
        txt = (self.inbox / "modlist.txt").read_text().replace("Patch for Purists*", "# Patch for Purists*", 1)
        (self.inbox / "modlist.txt").write_text(txt)
        (self.inbox / "Patch for Purists-45096-4-0-2.zip").unlink()
        self.run_quiet(self.m.sync)
        self.assertNotIn("content=Patch for Purists.esm", self.cfg_lines("content="))

    def test_archive_matched_by_two_lines_loads_once(self):
        (self.inbox / "modlist.txt").write_text(
            "Patch for Purists* | auto | Patch for Purists.esm\nPatch* | auto | auto\n")
        self.run_quiet(self.m.sync)
        purists = [l for l in self.cfg_lines("data=") if "Patch for Purists" in l]
        self.assertEqual(len(purists), 1)

    def test_off_line_keeps_archive_unloaded(self):
        txt = (self.inbox / "modlist.txt").read_text() + "Some Unknown Mod* | off |\n"
        (self.inbox / "modlist.txt").write_text(txt)
        self.run_quiet(self.m.sync)
        self.assertNotIn("content=Extra.omwaddon", self.cfg_lines("content="))
        self.assertFalse(any("Some Unknown Mod" in l for l in self.cfg_lines("data=")))
        self.assertIn("off in modlist.txt", self.out.getvalue())
        self.assertNotIn("is not in modlist.txt", self.out.getvalue())

    def test_pattern_matching_two_archives_warns(self):
        (self.inbox / "modlist.txt").write_text("Patch* | auto | auto\n")
        make_zip(self.inbox / "Patch Extra-1.zip", {"textures/t.dds": "x"})
        self.run_quiet(self.m.sync)
        self.assertIn("WARN modlist line 1 'Patch*' matches 2 archives", self.out.getvalue())

    def test_inbox_folder_used_in_place(self):
        (self.inbox / "modlist.txt").write_text("Voices Pack* | auto | auto\n")
        pack = self.inbox / "Voices Pack 1.0"
        (pack / "Sound" / "Vo").mkdir(parents=True)
        (pack / "Sound" / "Vo" / "a.mp3").write_bytes(b"x")
        (pack / "Voices.bsa").write_bytes(b"x")
        self.run_quiet(self.m.sync)
        self.assertIn(f'data="{pack}"', self.cfg_lines("data="))
        self.assertIn("fallback-archive=Voices.bsa", self.cfg_lines("fallback-archive="))
        self.assertFalse((self.tmp / "mods" / "Voices Pack 1.0").exists())  # no copy made
        self.run_quiet(self.m.sync)  # and never pruned
        self.assertTrue(pack.exists())

    def test_broken_archive_does_not_stop_others(self):
        (self.inbox / "Broken-1.zip").write_bytes(b"not a zip")
        self.run_quiet(self.m.sync)
        self.assertIn("ERROR extracting Broken-1.zip", self.out.getvalue())
        self.assertIn("content=Patch for Purists.esm", self.cfg_lines("content="))

    def test_option_folders_auto_picks_00(self):
        make_zip(self.inbox / "Zed Options-2.zip", {"00 Core/meshes/a.nif": "x", "01 Alt/meshes/a.nif": "x"})
        self.run_quiet(self.m.sync)
        data = self.cfg_lines("data=")
        self.assertIn(f'data="{self.tmp / "mods" / "Zed Options-2" / "00 Core"}"', data)
        self.assertNotIn(f'data="{self.tmp / "mods" / "Zed Options-2" / "01 Alt"}"', data)

    def test_groundcover_plugins(self):
        (self.inbox / "modlist.txt").write_text("Grass* | auto | groundcover: Rem_AC.esp; Grass.esp; groundcover: Missing.esp\n")
        make_zip(self.inbox / "Grass Mod-1.zip", {"Rem_AC.esp": "x", "Grass.esp": "x", "meshes/g.nif": "x"})
        self.run_quiet(self.m.sync)
        self.assertEqual(self.cfg_lines("groundcover="), ["groundcover=Rem_AC.esp"])
        self.assertIn("content=Grass.esp", self.cfg_lines("content="))
        self.assertNotIn("content=Rem_AC.esp", self.cfg_lines("content="))
        self.assertIn("plugin 'groundcover: Missing.esp' not found", self.out.getvalue())
        # a rerun drops the old groundcover lines instead of duplicating them
        self.run_quiet(self.m.sync)
        self.assertEqual(self.cfg_lines("groundcover="), ["groundcover=Rem_AC.esp"])

    def test_root_and_nested_folders(self):
        (self.inbox / "modlist.txt").write_text(
            "Alive* | .; Addons | Alive.esm; Alive - TR.esp\n"
            "Bodies* | Underwear/Data Files | Bodies.esp\n")
        make_zip(self.inbox / "Alive-8.zip", {"Alive.esm": "x", "Meshes/m.nif": "x", "Addons/Alive - TR.esp": "x"})
        make_zip(self.inbox / "Bodies-2.zip", {"Nude/Data Files/Bodies.esp": "nude", "Underwear/Data Files/Bodies.esp": "uw",
                                               "Underwear/Data Files/Meshes/b.nif": "x"})
        self.run_quiet(self.m.sync)
        mods = self.tmp / "mods"
        self.assertEqual(self.cfg_lines("data=")[1:4], [
            f'data="{mods / "Alive-8"}"',
            f'data="{mods / "Alive-8" / "Addons"}"',
            f'data="{mods / "Bodies-2" / "Underwear" / "Data Files"}"'])
        self.assertEqual(self.cfg_lines("content=")[3:6], ["content=Alive.esm", "content=Alive - TR.esp", "content=Bodies.esp"])

    def test_plugin_with_missing_master_is_not_enabled(self):
        (self.inbox / "modlist.txt").write_text(
            "Base* | auto | Base.esm\nAddon* | auto | Good.esp; Old.esp; Early.esp\n")
        make_zip(self.inbox / "Base-1.zip", {"Base.esm": plugin("Morrowind.esm")})
        make_zip(self.inbox / "Addon-1.zip", {"Good.esp": plugin("Morrowind.esm", "Base.esm"),
                                              "Old.esp": plugin("TR_Data.esm"),
                                              "Early.esp": plugin("Later.esm")})
        self.run_quiet(self.m.sync)
        content = self.cfg_lines("content=")
        self.assertIn("content=Good.esp", content)
        self.assertNotIn("content=Old.esp", content)
        self.assertNotIn("content=Early.esp", content)
        self.assertIn("ERROR Old.esp needs ['TR_Data.esm']", self.out.getvalue())

    def test_read_masters(self):
        p = self.tmp / "x.esp"
        p.write_bytes(plugin("Morrowind.esm", "Tamriel_Data.esm"))
        self.assertEqual(self.m.read_masters(p), ["Morrowind.esm", "Tamriel_Data.esm"])
        (self.tmp / "y.esp").write_bytes(b"junk")
        self.assertEqual(self.m.read_masters(self.tmp / "y.esp"), [])

    def test_fallback_override_and_restore(self):
        cfg = self.cfgdir / "openmw.cfg"
        cfg.write_text(cfg.read_text() + "fallback=Movies_New_Game,mw_intro.bik\n")
        (self.inbox / "modlist.txt").write_text("Intro* | auto | fallback: Movies_New_Game,mw_intro_hd.bik\n")
        make_zip(self.inbox / "Intro HD-1.zip", {"Video/mw_intro_hd.bik": "x"})
        self.run_quiet(self.m.sync)
        self.assertEqual(self.cfg_lines("fallback=Movies"), ["fallback=Movies_New_Game,mw_intro_hd.bik"])
        self.run_quiet(self.m.sync)  # idempotent
        self.assertEqual(self.cfg_lines("fallback=Movies"), ["fallback=Movies_New_Game,mw_intro_hd.bik"])
        (self.inbox / "modlist.txt").write_text("Intro* | off |\n")
        self.run_quiet(self.m.sync)
        self.assertEqual(self.cfg_lines("fallback=Movies"), ["fallback=Movies_New_Game,mw_intro.bik"])
        self.assertFalse((self.cfgdir / ".openmw-mods-fallbacks.json").exists())

    def test_fallback_added_then_removed_when_absent_originally(self):
        (self.inbox / "modlist.txt").write_text("Intro* | auto | fallback: Movies_New_Game,hd.bik\n")
        make_zip(self.inbox / "Intro HD-1.zip", {"Video/hd.bik": "x"})
        self.run_quiet(self.m.sync)
        self.assertEqual(self.cfg_lines("fallback=Movies"), ["fallback=Movies_New_Game,hd.bik"])
        (self.inbox / "modlist.txt").write_text("Intro* | off |\n")
        self.run_quiet(self.m.sync)
        self.assertEqual(self.cfg_lines("fallback=Movies"), [])

    def test_plugin_loaded_before_bloodmoon(self):
        (self.inbox / "modlist.txt").write_text(
            "Seafloor* | auto | before Bloodmoon.esm: Seafloor.esm; Seafloor fix.esp\n"
            "Bad* | auto | before Bloodmoon.esm: NeedsBM.esm\n")
        make_zip(self.inbox / "Seafloor-2.zip", {"Seafloor.esm": plugin(), "Seafloor fix.esp": plugin("Seafloor.esm")})
        make_zip(self.inbox / "Bad-1.zip", {"NeedsBM.esm": plugin("Morrowind.esm", "Bloodmoon.esm")})
        self.run_quiet(self.m.sync)
        content = [l[len("content="):] for l in self.cfg_lines("content=")]
        self.assertEqual(content[:5], ["Morrowind.esm", "Tribunal.esm", "Seafloor.esm", "Bloodmoon.esm", "Seafloor fix.esp"])
        self.assertNotIn("NeedsBM.esm", content)
        self.assertIn("ERROR NeedsBM.esm needs ['Bloodmoon.esm'], which cannot load before Bloodmoon.esm", self.out.getvalue())
        self.run_quiet(self.m.sync)  # idempotent: no duplicate entry
        self.assertEqual([l for l in self.cfg_lines("content=")].count("content=Seafloor.esm"), 1)

    def test_cfg_quoting(self):
        self.assertEqual(self.m.cfg_quote('/a & "b"'), '"/a && &"b&""')

    def test_extra_data_dirs_appended_last(self):
        extra = self.tmp / "pc-hud-override"
        extra.mkdir()
        m_extra = load({
            "MW_DATA": str(self.mw), "OPENMW_CFG_DIR": str(self.cfgdir), "MODS_IN": str(self.inbox),
            "MODS_DIR": str(self.tmp / "mods"), "STEAM_ROOT": str(self.tmp / "Steam"),
            "OPENMW_EXTRA_DATA_DIRS": str(extra),
        })
        self.run_quiet(m_extra.sync)
        self.assertEqual(self.cfg_lines("data=")[-1], f'data="{extra}"')


class SettingsTest(Base):
    def test_set_ini(self):
        txt = "[GUI]\nscaling factor = 1.2\ncontroller menus = false\n\n[Video]\nvsync mode = 1\n"
        out = self.m.set_ini(txt, "GUI", "controller menus", "true")
        out = self.m.set_ini(out, "Video", "window mode", "1")
        out = self.m.set_ini(out, "Input", "enable controller", "true")
        self.assertEqual(out, "[GUI]\nscaling factor = 1.2\ncontroller menus = true\n\n[Video]\nvsync mode = 1\n"
                              "window mode = 1\n\n[Input]\nenable controller = true\n")
        self.assertEqual(self.m.set_ini(out, "GUI", "controller menus", "true"), out)

    def test_settings_file(self):
        self.run_quiet(self.m.settings)
        txt = (self.cfgdir / "settings.cfg").read_text()
        self.assertIn("[GUI]\ncontroller menus = true", txt)
        self.run_quiet(self.m.settings)
        self.assertIn("already up to date", self.out.getvalue())
        self.assertEqual(list(self.cfgdir.glob("settings.cfg.bak-*")), [])

    def test_pc_settings_profile(self):
        self.run_quiet(self.m.settings, "pc")
        txt = (self.cfgdir / "settings.cfg").read_text()
        self.assertIn("enable shadows = true", txt)
        self.assertIn("viewing distance = 32768.0", txt)
        self.assertIn("shadow map resolution = 2048", txt)
        self.assertIn("scaling factor = 1.25", txt)
        self.assertIn("ssao_hq", txt)


class ShortcutTest(Base):
    def setUp(self):
        super().setUp()
        self.conf = self.tmp / "Steam/userdata/123/config"
        self.conf.mkdir(parents=True)
        self.no_steam = mock.patch.object(self.m.subprocess, "run", return_value=mock.Mock(returncode=1))
        self.no_steam.start()
        self.addCleanup(self.no_steam.stop)

    def existing(self):
        def s(k, v): return b"\x01" + k + b"\0" + v + b"\0"
        def i(k, n): return b"\x02" + k + b"\0" + struct.pack("<i", n)
        entry = i(b"appid", -12345) + s(b"AppName", b"Other") + s(b"Exe", b'"/x"') + b"\x00tags\0" + s(b"0", b"fav") + b"\x08"
        return b"\x00shortcuts\0" + b"\x000\0" + entry + b"\x08" + b"\x08" + b"\x08"

    def test_roundtrip_and_append(self):
        raw = self.existing()
        self.assertEqual(self.m.vdf_dump(self.m.vdf_load(raw)), raw)
        (self.conf / "shortcuts.vdf").write_bytes(raw)
        self.assertEqual(self.run_quiet(self.m.shortcut, "/root/openmw/openmw-launch.sh"), 0)
        root = self.m.vdf_load((self.conf / "shortcuts.vdf").read_bytes())
        sc = root[0][2]
        self.assertEqual([k for _, k, _ in sc], ["0", "1"])
        new = {k: v for _, k, v in sc[1][2]}
        self.assertEqual(new["AppName"], "OpenMW (Morrowind)")
        self.assertEqual(new["Exe"], '"/root/openmw/openmw-launch.sh"')
        self.assertEqual(new["StartDir"], f'"{Path("/root/openmw/openmw-launch.sh").parent}"')
        self.assertLess(struct.unpack("<i", new["appid"][1])[0], 0)  # high bit set, stored signed
        self.assertEqual(len(list(self.conf.glob("shortcuts.vdf.bak-openmw-*"))), 1)
        # second run: no duplicate
        self.run_quiet(self.m.shortcut, "/root/openmw/openmw-launch.sh")
        self.assertEqual(len(self.m.vdf_load((self.conf / "shortcuts.vdf").read_bytes())[0][2]), 2)

    def test_creates_file(self):
        self.run_quiet(self.m.shortcut, "/root/openmw/openmw-launch.sh")
        root = self.m.vdf_load((self.conf / "shortcuts.vdf").read_bytes())
        self.assertEqual(root[0][1], "shortcuts")
        self.assertEqual(len(root[0][2]), 1)

    def test_aborts_when_steam_runs(self):
        self.no_steam.stop()
        with mock.patch.object(self.m.subprocess, "run", return_value=mock.Mock(returncode=0)):
            self.assertEqual(self.run_quiet(self.m.shortcut, "/x"), 1)
        self.no_steam.start()
        self.assertFalse((self.conf / "shortcuts.vdf").exists())


if __name__ == "__main__":
    unittest.main()
