import tempfile
import unittest
from pathlib import Path

from localmost import modele


def utworz(katalog, sciezka, rozmiar=10):
    p = Path(katalog) / sciezka
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"x" * rozmiar)


class TestModele(unittest.TestCase):
    def test_znajduje_modele_w_podkatalogach(self):
        with tempfile.TemporaryDirectory() as d:
            utworz(d, "lmstudio-community/Qwen3-8B-GGUF/Qwen3-8B-Q4_K_M.gguf")
            utworz(d, "luzem.gguf")
            utworz(d, "lmstudio-community/Qwen3-8B-GGUF/README.md")
            ids = [m["id"] for m in modele.znajdz(Path(d))]
            self.assertEqual(ids, ["lmstudio-community/Qwen3-8B-GGUF/Qwen3-8B-Q4_K_M.gguf",
                                   "luzem.gguf"])

    def test_pomija_mmproj(self):
        with tempfile.TemporaryDirectory() as d:
            utworz(d, "gemma/gemma-3-4b-it-Q8_0.gguf")
            utworz(d, "gemma/mmproj-F16.gguf")
            utworz(d, "gemma/mmproj-model-f16.gguf")
            ids = [m["id"] for m in modele.znajdz(Path(d))]
            self.assertEqual(ids, ["gemma/gemma-3-4b-it-Q8_0.gguf"])

    def test_model_wieloczesciowy_jako_jeden_z_suma_rozmiarow(self):
        with tempfile.TemporaryDirectory() as d:
            utworz(d, "duzy/M-00001-of-00003.gguf", 5)
            utworz(d, "duzy/M-00002-of-00003.gguf", 7)
            utworz(d, "duzy/M-00003-of-00003.gguf", 9)
            wynik = modele.znajdz(Path(d))
            self.assertEqual([m["id"] for m in wynik], ["duzy/M-00001-of-00003.gguf"])
            self.assertEqual(wynik[0]["rozmiar"], 21)

    def test_brak_katalogu_daje_pusta_liste(self):
        self.assertEqual(modele.znajdz(Path("/nie/ma/takiego/katalogu")), [])

    def test_sciezka_tylko_dla_modelu_z_listy(self):
        with tempfile.TemporaryDirectory() as d:
            utworz(d, "a/m.gguf")
            self.assertEqual(modele.sciezka(Path(d), "a/m.gguf"), Path(d) / "a" / "m.gguf")
            for zly in ["../m.gguf", "a/../../etc/passwd", "inny.gguf", "", "a/mmproj-x.gguf"]:
                with self.subTest(zly=zly):
                    self.assertIsNone(modele.sciezka(Path(d), zly))


if __name__ == "__main__":
    unittest.main()
