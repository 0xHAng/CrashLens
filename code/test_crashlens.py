import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class PlatformTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def execute(self, source=None, expected=1, entry="main.py", extra=()):
        target = HERE / "demo" if source is None else self.root
        if source is not None:
            program = target / entry
            program.write_text(source)
            program.chmod(0o700)
        result = subprocess.run([sys.executable, HERE / "crashlens.py", target,
                                 "--out", self.root / "reports", *extra],
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, expected, result.stderr)
        self.folder = next((self.root / "reports").iterdir())
        return json.loads((self.folder / "report.json").read_text())["cases"]

    def test_demo(self):
        rows = self.execute()
        self.assertEqual([r["group"] for r in rows], ["", "", "#1", "#2", "#1"])
        self.assertIn("ZeroDivisionError", rows[2]["stderr"])
        self.assertIn("ValueError", rows[3]["stderr"])
        self.assertEqual((self.folder / rows[4]["input"]).read_bytes(), b"  \n")

    def test_timeout(self):
        rows = self.execute("import time; time.sleep(5)", extra=["--timeout", ".3"])
        self.assertEqual(rows[0]["status"], "TIMEOUT")

    def test_exit(self):
        self.assertEqual(self.execute("raise SystemExit(3)")[0]["status"], "EXIT")

    def test_signal(self):
        self.assertEqual(self.execute("#!/bin/sh\nkill -TERM $$", entry="main")[0]["status"], "SIGNAL")

    def test_fatal(self):
        source = "#!/bin/sh\nulimit -c 0\nkill -ABRT $$"
        row = self.execute(source, entry="main")[0]
        self.assertEqual((row["status"], row["detail"]), ("CRASH", "SIGABRT"))

    def test_html(self):
        self.execute("print('<script>')", expected=0)
        self.assertIn("&lt;script&gt;", (self.folder / "index.html").read_text())

    def test_missing(self):
        result = subprocess.run([sys.executable, HERE / "crashlens.py", self.root],
                                capture_output=True)
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
