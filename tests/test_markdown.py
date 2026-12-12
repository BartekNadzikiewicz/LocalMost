"""Response formatting tests (web/markdown.js). They require the node program; without it they are skipped."""

import shutil
import subprocess
import unittest
from pathlib import Path

TESTY = Path(__file__).parent


@unittest.skipUnless(shutil.which("node"), "brak programu node")
class TestMarkdown(unittest.TestCase):
    def test_formatowanie(self):
        wynik = subprocess.run(["node", str(TESTY / "markdown_test.js")], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=120)
        self.assertEqual(wynik.returncode, 0, wynik.stderr[-3000:])
        self.assertIn("OK", wynik.stdout)


if __name__ == "__main__":
    unittest.main()
