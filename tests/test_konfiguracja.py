import importlib.util
import json
import subprocess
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

    def test_dodatkowe_ustawienia_ladowania(self):
        zle = [{"paczka": 0}, {"wczytywanie": "szybko"}, {"moe_na_procesorze": -1},
               {"przesuwanie_kontekstu": "tak"}, {"przesuwanie_kontekstu": 1}, {"rope_baza": -1},
               {"rope_skala": "x"}]
        for z in zle:
            with self.subTest(z=z):
                with self.assertRaises(k.BladUstawien):
                    k.sprawdz_ladowanie(z)

    def test_dodatkowe_argumenty_tylko_po_zmianie(self):
        u = k.sprawdz_ladowanie({"paczka": 512, "wczytywanie": "mmap+mlock", "moe_na_procesorze": 10,
                                  "przesuwanie_kontekstu": True, "rope_baza": 1000000,
                                  "rope_skala": 0.25})
        args = k.argumenty_llama_server(Path("m.gguf"), u, 8766)
        self.assertEqual(args[args.index("-lv") + 2:], [
            "-b", "512", "-lm", "mmap+mlock", "--n-cpu-moe", "10", "--context-shift",
            "--rope-freq-base", "1e+06", "--rope-freq-scale", "0.25",
        ])
        domyslne = k.argumenty_llama_server(Path("m.gguf"), k.DOMYSLNE_LADOWANIE, 8766)
        self.assertEqual(domyslne[-4:], ["-ctv", "f16", "-lv", "4"])

    def test_limit_rozumowania_i_pamiec_kontekstu(self):
        u = k.sprawdz_ladowanie({"limit_rozumowania": 2000, "kontekst_na_karcie": False})
        args = k.argumenty_llama_server(Path("m.gguf"), u, 8766)
        self.assertEqual(args[args.index("-lv") + 2:], ["--reasoning-budget", "2000", "--no-kv-offload"])
        u = k.sprawdz_ladowanie({"limit_rozumowania": 0})
        self.assertIn("--reasoning-budget", k.argumenty_llama_server(Path("m.gguf"), u, 8766))
        for z in ({"limit_rozumowania": -2}, {"limit_rozumowania": 1.5}, {"kontekst_na_karcie": "nie"}):
            with self.subTest(z=z):
                with self.assertRaises(k.BladUstawien):
                    k.sprawdz_ladowanie(z)

    def test_argumenty_llama_server(self):
        u = k.sprawdz_ladowanie({"warstwy_gpu": 20, "kontekst": 8192, "watki": 6,
                                  "flash_attention": "on", "kv_cache_k": "q8_0",
                                  "kv_cache_v": "q8_0"})
        args = k.argumenty_llama_server(Path("m.gguf"), u, 8766)
        self.assertEqual(args, [
            "-m", "m.gguf", "--host", "127.0.0.1", "--port", "8766", "--no-webui",
            "-ngl", "20", "-c", "8192", "-t", "6", "-fa", "on", "-ctk", "q8_0", "-ctv", "q8_0",
            "-lv", "4",
        ])


class TestUstawieniaOdpowiedzi(unittest.TestCase):
    def test_domyslne(self):
        self.assertEqual(k.sprawdz_odpowiedz({}), k.DOMYSLNA_ODPOWIEDZ)

    def test_zakresy(self):
        zle = [{"temperatura": -0.1}, {"temperatura": 6}, {"top_p": 1.5}, {"min_p": -1},
               {"top_k": -1}, {"maks_dlugosc": 0}, {"kara_powtorzen": "x"}, {"seed": 1.2},
               {"nieznane": 1}, {"zakres_kary": -2}, {"xtc_prawdopodobienstwo": 2},
               {"xtc_prog": -0.1}, {"teksty_stopu": "###"}, {"teksty_stopu": [""]},
               {"teksty_stopu": ["x"] * 17}, {"teksty_stopu": [3]}]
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

    def test_domyslna_kara_za_powtorzenia_wlaczona(self):
        self.assertEqual(k.DOMYSLNA_ODPOWIEDZ["kara_powtorzen"], 1.1)

    def test_parametry_dodatkowe(self):
        p = k.parametry_zapytania(k.sprawdz_odpowiedz({}))
        self.assertEqual((p["repeat_penalty"], p["repeat_last_n"]), (1.1, 64))
        self.assertEqual((p["xtc_probability"], p["xtc_threshold"]), (0.0, 0.1))
        self.assertNotIn("stop", p)
        p = k.parametry_zapytania(k.sprawdz_odpowiedz({"teksty_stopu": ["###", "Użytkownik:"]}))
        self.assertEqual(p["stop"], ["###", "Użytkownik:"])

    def test_nowe_sposoby_losowania_tylko_po_zmianie(self):
        p = k.parametry_zapytania(k.sprawdz_odpowiedz({}))
        for nazwa in list(k.PARAMETRY_DODATKOWE.values()) + ["samplers"]:
            self.assertNotIn(nazwa, p)
        p = k.parametry_zapytania(k.sprawdz_odpowiedz({
            "kara_czestosci": 0.4, "dry_mnoznik": 0.8, "dry_podstawa": 2, "dry_dlugosc": 3, "dry_zakres": -1,
            "mirostat": 2, "mirostat_tau": 4, "mirostat_eta": 0.2, "typical_p": 0.9, "top_n_sigma": 1.5,
            "dynatemp_zakres": 0.5, "dynatemp_wykladnik": 1.2,
            "kolejnosc_samplerow": ["top_k", "temperature"]}))
        self.assertEqual({n: p[n] for n in k.PARAMETRY_DODATKOWE.values()}, {
            "frequency_penalty": 0.4, "dry_multiplier": 0.8, "dry_base": 2.0, "dry_allowed_length": 3,
            "dry_penalty_last_n": -1, "mirostat": 2, "mirostat_tau": 4.0, "mirostat_eta": 0.2,
            "typical_p": 0.9, "top_n_sigma": 1.5, "dynatemp_range": 0.5, "dynatemp_exponent": 1.2})
        self.assertEqual(p["samplers"], ["top_k", "temperature"])

    def test_nowe_sposoby_losowania_zakresy(self):
        zle = [{"kara_czestosci": 3}, {"dry_mnoznik": -1}, {"dry_podstawa": 0.5}, {"dry_dlugosc": 0},
               {"dry_zakres": -2}, {"mirostat": 3}, {"mirostat": 1.5}, {"mirostat_eta": 2}, {"typical_p": 1.1},
               {"top_n_sigma": -2}, {"dynatemp_zakres": 6}, {"kolejnosc_samplerow": "top_k"},
               {"kolejnosc_samplerow": ["top_k", "top_k"]}, {"kolejnosc_samplerow": ["nieznany"]},
               {"kolejnosc_samplerow": [["top_k"]]}]
        for z in zle:
            with self.subTest(z=z):
                with self.assertRaises(k.BladUstawien):
                    k.sprawdz_odpowiedz(z)

    def test_nadpisania_tylko_podane_pola(self):
        self.assertEqual(k.sprawdz_nadpisania({"temperatura": "0,3"}), {"temperatura": 0.3})
        self.assertEqual(k.sprawdz_nadpisania({}), {})
        with self.assertRaises(k.BladUstawien):
            k.sprawdz_nadpisania({"top_p": 2})
        with self.assertRaises(k.BladUstawien):
            k.sprawdz_nadpisania({"cos": 1})

    def test_kolejnosc_twoje_model_aplikacja(self):
        wartosci, zrodla = k.odpowiedz_modelu({"temperatura": 0.2},
                                              {"temperatura": 0.6, "top_k": 20})
        self.assertEqual((wartosci["temperatura"], zrodla["temperatura"]), (0.2, "twoje"))
        self.assertEqual((wartosci["top_k"], zrodla["top_k"]), (20, "model"))
        self.assertEqual((wartosci["min_p"], zrodla["min_p"]), (0.05, "aplikacja"))
        self.assertEqual(set(zrodla), set(k.DOMYSLNA_ODPOWIEDZ))

    def test_kara_dla_modelu_z_zaleceniami_autora(self):
        # the author gave recommendations without a penalty: the application's default 1.1 is not added
        wartosci, zrodla = k.odpowiedz_modelu({}, {"temperatura": 1.0})
        self.assertEqual((wartosci["kara_powtorzen"], zrodla["kara_powtorzen"]), (1.0, "aplikacja"))
        self.assertEqual(k.odpowiedz_modelu({}, {})[0]["kara_powtorzen"], 1.1)
        self.assertEqual(k.odpowiedz_modelu({}, {"kara_powtorzen": 1.05})[0]["kara_powtorzen"], 1.05)
        self.assertEqual(k.odpowiedz_modelu({"kara_powtorzen": 1.3}, {"top_k": 20})[0]["kara_powtorzen"], 1.3)
        self.assertEqual(k.domyslna_odpowiedz({"top_k": 20})["kara_powtorzen"], 1.0)

    def test_kara_za_obecnosc(self):
        self.assertEqual(k.parametry_zapytania(k.sprawdz_odpowiedz({}))["presence_penalty"], 0.0)
        p = k.parametry_zapytania(k.sprawdz_odpowiedz({"kara_obecnosci": "1,5"}))
        self.assertEqual(p["presence_penalty"], 1.5)
        for zla in (-0.5, 2.5, "dużo"):
            with self.subTest(zla=zla), self.assertRaises(k.BladUstawien):
                k.sprawdz_odpowiedz({"kara_obecnosci": zla})

    def test_rozumowanie(self):
        p = k.parametry_zapytania(k.sprawdz_odpowiedz({}))
        self.assertNotIn("chat_template_kwargs", p)
        p = k.parametry_zapytania(k.sprawdz_odpowiedz({"rozumowanie": "low"}))
        self.assertEqual(p["chat_template_kwargs"], {"reasoning_effort": "low"})
        p = k.parametry_zapytania(k.sprawdz_odpowiedz({"rozumowanie": "wylaczone"}))
        self.assertEqual(p["chat_template_kwargs"], {"enable_thinking": False})
        for zle in ("Low", "x" * 21, 3, None, "a b", "'low'"):
            with self.subTest(zle=zle), self.assertRaises(k.BladUstawien):
                k.sprawdz_odpowiedz({"rozumowanie": zle})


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
            zapisane.zmien_nadpisania("a/b.gguf", {"temperatura": 0.3})
            zapisane.zmien_nadpisania("c.gguf", {"top_k": 10})
            zapisane.ustaw_instrukcje_domyslna("Pisz po polsku.")
            ponownie = k.UstawieniaModeli(plik)
            self.assertEqual(ponownie.ladowanie("a/b.gguf")["kontekst"], 2048)
            self.assertEqual(ponownie.ladowanie("c.gguf"), k.DOMYSLNE_LADOWANIE)
            self.assertEqual(ponownie.ladowanie("inny.gguf"), k.DOMYSLNE_LADOWANIE)
            self.assertEqual(ponownie.nadpisania("a/b.gguf"), {"temperatura": 0.3})
            self.assertEqual(ponownie.nadpisania("c.gguf"), {"top_k": 10})
            self.assertEqual(ponownie.nadpisania("inny.gguf"), {})
            self.assertEqual(ponownie.instrukcja_domyslna(), "Pisz po polsku.")

    def test_plik_z_wersji_0_3(self):
        with tempfile.TemporaryDirectory() as d:
            plik = Path(d) / "ustawienia_modeli.json"
            plik.write_text(json.dumps({
                "modele": {"a.gguf": {"warstwy_gpu": 20, "kontekst": 8192, "watki": -1,
                                      "flash_attention": "auto", "kv_cache_k": "f16",
                                      "kv_cache_v": "f16"}},
                "odpowiedz": dict(k.ODPOWIEDZ_0_3, kara_powtorzen=1.15, maks_dlugosc=2000)}),
                encoding="utf-8")
            u = k.UstawieniaModeli(plik)
            self.assertEqual(u.ladowanie("a.gguf")["warstwy_gpu"], 20)
            self.assertEqual(u.ladowanie("a.gguf")["paczka"], 2048)
            self.assertEqual(u.nadpisania("a.gguf"), {"kara_powtorzen": 1.15, "maks_dlugosc": 2000})
            self.assertEqual(u.instrukcja_domyslna(), "")
            self.assertFalse((Path(d) / "ustawienia_modeli.json.uszkodzony").exists())

    def test_zapisany_plik_czyta_wersja_0_3(self):
        """Going back to version 0.3.0 must not move the file aside as damaged."""
        repo = Path(__file__).resolve().parent.parent
        try:
            kod = subprocess.run(["git", "-C", str(repo), "show", "v0.3.0:localmost/konfiguracja.py"],
                                 capture_output=True, text=True, encoding="utf-8", check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("brak repozytorium git z wersją 0.3.0")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "konfiguracja_0_3.py").write_text(kod, encoding="utf-8")
            spec = importlib.util.spec_from_file_location("konfiguracja_0_3",
                                                          Path(d) / "konfiguracja_0_3.py")
            stara = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(stara)
            plik = Path(d) / "ustawienia_modeli.json"
            nowe = k.UstawieniaModeli(plik)
            nowe.ustaw_ladowanie("a.gguf", k.sprawdz_ladowanie({"kontekst": 2048, "paczka": 512}))
            nowe.zmien_nadpisania("a.gguf", {"teksty_stopu": ["###"], "temperatura": 0.5})
            nowe.ustaw_instrukcje_domyslna("x")
            odczyt = stara.UstawieniaModeli(plik)
            self.assertFalse((Path(d) / "ustawienia_modeli.json.uszkodzony").exists())
            self.assertEqual(odczyt.ladowanie("a.gguf")["kontekst"], 2048)

    def test_zmiana_pojedynczych_pol(self):
        with tempfile.TemporaryDirectory() as d:
            u = k.UstawieniaModeli(Path(d) / "ustawienia_modeli.json")
            u.zmien_nadpisania("a.gguf", {"temperatura": 0.3})
            u.zmien_nadpisania("a.gguf", {"top_k": 5})
            self.assertEqual(u.nadpisania("a.gguf"), {"temperatura": 0.3, "top_k": 5})
            u.zmien_nadpisania("a.gguf", {"temperatura": None, "seed": None})
            self.assertEqual(u.nadpisania("a.gguf"), {"top_k": 5})
            for zle in ({"top_k": -5}, {"cos": None}, None, [1]):
                with self.subTest(zle=zle):
                    with self.assertRaises(k.BladUstawien):
                        u.zmien_nadpisania("a.gguf", zle)
            self.assertEqual(u.nadpisania("a.gguf"), {"top_k": 5})

    def test_zla_instrukcja(self):
        with tempfile.TemporaryDirectory() as d:
            u = k.UstawieniaModeli(Path(d) / "ustawienia_modeli.json")
            with self.assertRaises(k.BladUstawien):
                u.ustaw_instrukcje_domyslna(5)

    def test_nowe_pola_ladowania_w_pliku_tylko_po_zmianie(self):
        # as long as the new options are not used, version 0.7 can still read the file
        with tempfile.TemporaryDirectory() as d:
            plik = Path(d) / "ustawienia_modeli.json"
            u = k.UstawieniaModeli(plik)
            u.ustaw_ladowanie("a.gguf", k.sprawdz_ladowanie({"kontekst": 2048}))
            w_pliku = json.loads(plik.read_text(encoding="utf-8"))["profile"]["a.gguf"]["ladowanie"]
            self.assertEqual(set(w_pliku), set(k.DOMYSLNE_LADOWANIE) - set(k.POLA_LADOWANIA_OD_0_7))
            u.ustaw_ladowanie("a.gguf", k.sprawdz_ladowanie({"limit_rozumowania": 500,
                                                               "kontekst_na_karcie": False}))
            w_pliku = json.loads(plik.read_text(encoding="utf-8"))["profile"]["a.gguf"]["ladowanie"]
            self.assertEqual((w_pliku["limit_rozumowania"], w_pliku["kontekst_na_karcie"]), (500, False))
            ponownie = k.UstawieniaModeli(plik).ladowanie("a.gguf")
            self.assertEqual((ponownie["limit_rozumowania"], ponownie["kontekst_na_karcie"]), (500, False))

    def test_pola_z_nowszej_wersji_sa_pomijane(self):
        with tempfile.TemporaryDirectory() as d:
            plik = Path(d) / "ustawienia_modeli.json"
            plik.write_text(json.dumps({"profile": {"a.gguf": {
                "ladowanie": {"kontekst": 2048, "pole_z_przyszlosci": 1},
                "odpowiedz": {"temperatura": 0.3, "inne_z_przyszlosci": [1]}}},
                "instrukcja_domyslna": ""}), encoding="utf-8")
            u = k.UstawieniaModeli(plik)
            self.assertEqual(u.ladowanie("a.gguf")["kontekst"], 2048)
            self.assertEqual(u.nadpisania("a.gguf"), {"temperatura": 0.3})
            self.assertFalse((Path(d) / "ustawienia_modeli.json.uszkodzony").exists())

    def test_zmiana_katalogu_modeli(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "nowe modele").mkdir()
            (d / "ustawienia.json").write_text(json.dumps({
                "llama_server": "C:/llama/llama-server.exe", "katalog_modeli": "modele", "port": 9001,
                "port_modelu": 9002}), encoding="utf-8")
            u = k.zmien_katalog_modeli(d, f' "{d / "nowe modele"}" ')
            self.assertEqual(u.katalog_modeli, d / "nowe modele")
            w_pliku = json.loads((d / "ustawienia.json").read_text(encoding="utf-8"))
            self.assertEqual(w_pliku, {"llama_server": "C:/llama/llama-server.exe",
                                       "katalog_modeli": str(d / "nowe modele"), "port": 9001,
                                       "port_modelu": 9002})
            for zle in (str(d / "nie ma"), "", "   ", None, 5, str(d / "ustawienia.json"), "x" * 1001):
                with self.subTest(zle=zle):
                    with self.assertRaises(k.BladUstawien):
                        k.zmien_katalog_modeli(d, zle)
            self.assertEqual(k.wczytaj_ustawienia(d).katalog_modeli, d / "nowe modele")

    def test_uszkodzony_plik_modeli_nie_blokuje_startu(self):
        with tempfile.TemporaryDirectory() as d:
            plik = Path(d) / "ustawienia_modeli.json"
            plik.write_text("{to nie json", encoding="utf-8")
            zapisane = k.UstawieniaModeli(plik)
            self.assertEqual(zapisane.nadpisania("a.gguf"), {})
            self.assertTrue((Path(d) / "ustawienia_modeli.json.uszkodzony").exists())


if __name__ == "__main__":
    unittest.main()
