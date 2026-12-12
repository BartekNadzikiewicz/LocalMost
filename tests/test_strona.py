"""The page of the application: every setting in the panel has its help entry."""
import re
import unittest
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"


class TestPomocyUstawien(unittest.TestCase):
    def test_kazde_ustawienie_ma_pomoc(self):
        strona = (WEB / "index.html").read_text(encoding="utf-8")
        wiersze = re.findall(r'<div class="wiersz[^>]*>.*?<(?:input|select|textarea|div)[^>]*>', strona, re.S)
        self.assertTrue(wiersze)
        ustawienia = []
        for wiersz in wiersze:
            wskazane = re.search(r'data-pomoc="([^"]+)"', wiersz)
            pole = re.search(r'<(?:input|select|textarea) id="([^"]+)"', wiersz)
            ustawienia.append(wskazane.group(1) if wskazane else pole.group(1))
        hasla = re.findall(r'^\s*pole: "([^"]+)",$', (WEB / "pomoc.js").read_text(encoding="utf-8"), re.M)
        self.assertEqual(len(hasla), len(set(hasla)))
        self.assertEqual(sorted(ustawienia), sorted(hasla))


if __name__ == "__main__":
    unittest.main()
