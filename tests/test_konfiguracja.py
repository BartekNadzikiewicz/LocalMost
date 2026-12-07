import json
import tempfile
import unittest
from pathlib import Path

from localmost import konfiguracja as k


class TestUstawieniaLadowania(unittest.TestCase):
    def test_domyslne_sa_poprawne(self):
        self.assertEqual(k.sprawdz_ladowanie(k.DOMYSLNE_LADOWANIE), k.DOMYSLNE_LADOWANIE)

    def test_brakujace_pola_dostaja_wartosci_domyslne(self):
        wynik = k.sprawdz_ladowanie({"kontekst": 8192})
        self.assertEqual(wynik["kontekst"], 8192)
        self.assertEqual(wynik["warstwy_gpu"], "auto")

    def test_warstwy_gpu_liczba_auto_all(self):
        self.assertEqual(k.sprawdz_ladowanie({"warstwy_gpu": 33})["warstwy_gpu"], 33)
        self.assertEqual(k.sprawdz_ladowanie({"warstwy_gpu": "all"})["warstwy_gpu"], "all")
        self.assertEqual(k.sprawdz_ladowanie({"warstwy_gpu": "12"})["warstwy_gpu"], 12)

    def test_odrzuca_bledne_wartosci(self):
        zle = [
            {"warstwy_gpu": -1},
            {"warstwy_gpu": "dużo"},
            {"kontekst": -5},
            {"kontekst": 1.5},
            {"kontekst": True},
            {"watki": 0},
            {"flash_attention": "tak"},
            {"kv_cache_k": "q3_0"},
            {"kv_cache_v": "--help"},
        ]
        for z in zle:
            with self.subTest(z=z):
                with self.assertRaises(k.BladUstawien):
                    k.sprawdz_ladowanie(z)

    def test_odrzuca_nieznane_pole(self):
        with self.assertRaises(k.BladUstawien):
            k.sprawdz_ladowanie({"model": "x.gguf"})

    def test_argumenty_llama_server(self):
        u = k.sprawdz_ladowanie({"warstwy_gpu": 20, "kontekst": 8192, "watki": 6,
                                  "flash_attention": "on", "kv_cache_k": "q8_0",
                                  "kv_cache_v": "q8_0"})
        args = k.argumenty_llama_server(Path("m.gguf"), u, 8766)
        self.assertEqual(args, [
            "-m", "m.gguf", "--host", "127.0.0.1", "--port", "8766", "--no-webui",
            "-ngl", "20", "-c", "8192", "-t", "6", "-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0",
        ])


class TestUstawieniaOdpowiedzi(unittest.TestCase):
    def test_domyslne(self):
        self.assertEqual(k.sprawdz_odpowiedz({}), k.DOMYSLNA_ODPOWIEDZ)

    def test_zakresy(self):
        zle = [{"temperatura": -0.1}, {"temperatura": 6}, {"top_p": 1.5}, {"min_p": -1},
               {"top_k": -1}, {"maks_dlugosc": 0}, {"kara_powtorzen": "x"}, {"seed": 1.2},
               {"nieznane": 1}]
        for z in zle:
            with self.subTest(z=z):
                with self.assertRaises(k.BladUstawien):
                    k.sprawdz_odpowiedz(z)

    def test_parametry_zapytania(self):
        p = k.parametry_zapytania(k.sprawdz_odpowiedz({"maks_dlugosc": -1, "seed": -1}))
        self.assertNotIn("max_tokens", p)
        self.assertNotIn("seed", p)
        self.assertEqual(p["temperature"], 0.8)
        p = k.parametry_zapytania(k.sprawdz_odpowiedz({"maks_dlugosc": 512, "seed": 7}))
        self.assertEqual(p["max_tokens"], 512)
        self.assertEqual(p["seed"], 7)


class TestPliki(unittest.TestCase):
    def test_tworzy_ustawienia_przy_pierwszym_uruchomieniu(self):
        with tempfile.TemporaryDirectory() as d:
            u = k.wczytaj_ustawienia(Path(d))
            self.assertTrue((Path(d) / "ustawienia.json").exists())
            self.assertEqual(u.port, 8765)
            self.assertEqual(u.port_modelu, 8766)

    def test_wzgledne_sciezki_wzgledem_katalogu_aplikacji(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "ustawienia.json").write_text(json.dumps({
                "llama_server": "", "katalog_modeli": "modele", "katalog_rozmow": "rozmowy",
                "port": 9000, "port_modelu": 9001}), encoding="utf-8")
            u = k.wczytaj_ustawienia(Path(d))
            self.assertEqual(u.katalog_modeli, Path(d) / "modele")
            self.assertEqual(u.port, 9000)

    def test_zle_porty(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "ustawienia.json").write_text(json.dumps({"port": 8765, "port_modelu": 8765}),
                                                     encoding="utf-8")
            with self.assertRaises(k.BladUstawien):
                k.wczytaj_ustawienia(Path(d))

    def test_ustawienia_modeli_zapis_i_odczyt(self):
        with tempfile.TemporaryDirectory() as d:
            plik = Path(d) / "ustawienia_modeli.json"
            zapisane = k.UstawieniaModeli(plik)
            zapisane.ustaw_ladowanie("a/b.gguf", k.sprawdz_ladowanie({"kontekst": 2048}))
            zapisane.ustaw_odpowiedz(k.sprawdz_odpowiedz({"temperatura": 0.3}))
            ponownie = k.UstawieniaModeli(plik)
            self.assertEqual(ponownie.ladowanie("a/b.gguf")["kontekst"], 2048)
            self.assertEqual(ponownie.ladowanie("inny.gguf"), k.DOMYSLNE_LADOWANIE)
            self.assertEqual(ponownie.odpowiedz()["temperatura"], 0.3)

    def test_uszkodzony_plik_modeli_nie_blokuje_startu(self):
        with tempfile.TemporaryDirectory() as d:
            plik = Path(d) / "ustawienia_modeli.json"
            plik.write_text("{to nie json", encoding="utf-8")
            zapisane = k.UstawieniaModeli(plik)
            self.assertEqual(zapisane.odpowiedz(), k.DOMYSLNA_ODPOWIEDZ)
            self.assertTrue((Path(d) / "ustawienia_modeli.json.uszkodzony").exists())


if __name__ == "__main__":
    unittest.main()
