"""Tests for steam-launch-options.py. Run: python3 -I -B -m unittest discover -s mobile/droiddeck/test -v"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "steam-launch-options.py"

SAMPLE = '''"UserLocalConfigStore"
{
\t"Software"
\t{
\t\t"Valve"
\t\t{
\t\t\t"Steam"
\t\t\t{
\t\t\t\t"apps"
\t\t\t\t{
\t\t\t\t\t"12210"
\t\t\t\t\t{
\t\t\t\t\t\t"LastPlayed"\t\t"1797547082"
\t\t\t\t\t\t"LaunchOptions"\t\t"/root/gta-trim.sh %command%"
\t\t\t\t\t}
\t\t\t\t\t"22320"
\t\t\t\t\t{
\t\t\t\t\t\t"LastPlayed"\t\t"1797547082"
\t\t\t\t\t}
\t\t\t\t}
\t\t\t}
\t\t}
\t}
}
'''


def options(text, app):
    m = re.search(r'"%s"\s*\{([^}]*)\}' % app, text)
    o = re.search(r'"LaunchOptions"\s*"([^"]*)"', m.group(1)) if m else None
    return o.group(1) if o else None


class LaunchOptionsTest(unittest.TestCase):
    def run_on(self, text, app, wrap):
        f = Path(tempfile.mkdtemp()) / "localconfig.vdf"
        f.write_text(text, encoding="utf-8")
        r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT), str(f), app, wrap],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return f.read_text(encoding="utf-8"), r.stdout

    def test_adds_to_existing_app_without_options(self):
        out, _ = self.run_on(SAMPLE, "22320", "/root/openmw/openmw-launch.sh")
        self.assertEqual(options(out, "22320"), "/root/openmw/openmw-launch.sh %command%")
        self.assertEqual(options(out, "12210"), "/root/gta-trim.sh %command%")  # untouched

    def test_idempotent(self):
        once, _ = self.run_on(SAMPLE, "22320", "/root/openmw/openmw-launch.sh")
        twice, log = self.run_on(once, "22320", "/root/openmw/openmw-launch.sh")
        self.assertEqual(once, twice)
        self.assertIn("already set", log)

    def test_creates_missing_app_block(self):
        out, _ = self.run_on(SAMPLE, "99999", "/x/wrap.sh")
        self.assertEqual(options(out, "99999"), "/x/wrap.sh %command%")
        self.assertEqual(options(out, "12210"), "/root/gta-trim.sh %command%")

    def test_keeps_old_options(self):
        text = SAMPLE.replace('"/root/gta-trim.sh %command%"', '"-nointro"')
        out, _ = self.run_on(text, "12210", "/root/gta-trim.sh")
        self.assertEqual(options(out, "12210"), "/root/gta-trim.sh %command% -nointro")

    def test_usage_without_args(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(SCRIPT)], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
