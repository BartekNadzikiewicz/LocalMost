import http.client
import json
import os
import re
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from localmost import gguf, konfiguracja
from localmost.serwer_http import Aplikacja, utworz_serwer
from tests.test_gguf import plik_gguf

TESTY = Path(__file__).parent
FALSZYWY = [sys.executable, str(TESTY / "falszywy_llama_server.py")]
SZABLON_Z_ROZUMOWANIEM = (
    "{%- set reasoning_effort = reasoning_effort|default('high') %}"
    "{%- if reasoning_effort not in ('high', 'low') %}{{ raise_exception('zly poziom') }}{% endif %}"
    "{%- if enable_thinking is defined and enable_thinking is false %}<think></think>{% endif %}")
STRUMIEN = (TESTY / "dane" / "strumien_llama_server_b13044.txt").read_bytes()


def wolny_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class TestSerwerHttp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        d = Path(self._tmp.name)
        (d / "modele" / "autor" / "repo").mkdir(parents=True)
        (d / "modele" / "autor" / "repo" / "Maly-Q4_K_M.gguf").write_bytes(b"gguf")
        plik_gguf(d / "modele", [("general.sampling.temp", "f32", 0.6),
                                 ("general.sampling.top_k", "i32", 20),
                                 ("tokenizer.chat_template", "str", SZABLON_Z_ROZUMOWANIEM)],
                  nazwa="Zalecenia.gguf")
        gguf.zalecenia.cache_clear()
        self.port = wolny_port()
        (d / "ustawienia.json").write_text(json.dumps({
            "llama_server": "", "katalog_modeli": "modele", "katalog_rozmow": "rozmowy",
            "port": self.port, "port_modelu": wolny_port()}), encoding="utf-8")
        self.zapis = d / "zapytanie.json"
        os.environ["FALSZYWY_ZAPIS"] = str(self.zapis)
        ustawienia = konfiguracja.wczytaj_ustawienia(d)
        self.aplikacja = Aplikacja(ustawienia, polecenie_llama=FALSZYWY)
        self.serwer = utworz_serwer(self.aplikacja)
        threading.Thread(target=self.serwer.serve_forever, daemon=True).start()
        self.katalog = d

    def tearDown(self):
        self.serwer.shutdown()
        self.serwer.server_close()
        self.aplikacja.zamknij()
        os.environ.pop("FALSZYWY_ZAPIS", None)
        self._tmp.cleanup()

    def zapytaj(self, metoda, sciezka, dane=None, naglowki=None):
        p = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"127.0.0.1:{self.port}"}
        tresc = None
        if dane is not None:
            tresc = json.dumps(dane).encode()
            h["Content-Type"] = "application/json"
        h.update(naglowki or {})
        p.request(metoda, sciezka, body=tresc, headers=h)
        r = p.getresponse()
        cialo = r.read()
        p.close()
        return r, cialo

    def json(self, *a, **k):
        r, cialo = self.zapytaj(*a, **k)
        return r.status, json.loads(cialo)

    def czekaj_na_model(self, stany=("gotowy",)):
        koniec = time.monotonic() + 10
        while time.monotonic() < koniec:
            _, stan = self.json("GET", "/api/stan")
            if stan["model"]["stan"] in stany:
                return stan
            time.sleep(0.05)
        self.fail(f"model nie osiągnął stanu {stany}")

    def test_strona_z_ochrona_csp(self):
        r, cialo = self.zapytaj("GET", "/")
        self.assertEqual(r.status, 200)
        self.assertIn(b"LocalMost", cialo)
        self.assertIn("default-src 'self'", r.getheader("Content-Security-Policy"))

    def test_strony_dostaja_swoje_pliki(self):
        for strona in ("/", "/instrukcja"):
            r, cialo = self.zapytaj("GET", strona)
            self.assertEqual(r.status, 200)
            self.assertIn("default-src 'self'", r.getheader("Content-Security-Policy"))
            pliki = re.findall(r'<(?:script src|link rel="stylesheet" href)="([^"]+)"', cialo.decode("utf-8"))
            self.assertTrue(pliki)
            for plik in pliki:
                with self.subTest(strona=strona, plik=plik):
                    self.assertEqual(self.zapytaj("GET", plik)[0].status, 200)

    def test_inne_pliki_niedostepne(self):
        for sciezka in ("/ustawienia.json", "/../ustawienia.json", "/web/index.html", "/x"):
            with self.subTest(sciezka=sciezka):
                self.assertEqual(self.zapytaj("GET", sciezka)[0].status, 404)

    def test_obcy_host_odrzucony(self):
        r, _ = self.zapytaj("GET", "/api/stan", naglowki={"Host": "zly.example:80"})
        self.assertEqual(r.status, 403)

    def test_obce_origin_odrzucone(self):
        r, _ = self.zapytaj("POST", "/api/rozmowy", {},
                            naglowki={"Origin": "https://zla-strona.example"})
        self.assertEqual(r.status, 403)
        r, _ = self.zapytaj("POST", "/api/rozmowy", {},
                            naglowki={"Origin": f"http://127.0.0.1:{self.port}"})
        self.assertEqual(r.status, 200)

    def test_wymagany_json(self):
        r, _ = self.zapytaj("POST", "/api/rozmowy", naglowki={"Content-Type": "text/plain"})
        self.assertEqual(r.status, 415)

    def test_lista_modeli(self):
        kod, dane = self.json("GET", "/api/modele")
        self.assertEqual(kod, 200)
        self.assertEqual([m["id"] for m in dane["modele"]],
                         ["autor/repo/Maly-Q4_K_M.gguf", "Zalecenia.gguf"])
        self.assertEqual(dane["modele"][0]["ladowanie"], konfiguracja.DOMYSLNE_LADOWANIE)

    def test_ladowanie_modelu_zapisuje_ustawienia(self):
        kod, dane = self.json("POST", "/api/model/zaladuj",
                              {"model": "nie/ma.gguf", "ladowanie": {}})
        self.assertEqual(kod, 400)
        kod, dane = self.json("POST", "/api/model/zaladuj",
                              {"model": "autor/repo/Maly-Q4_K_M.gguf",
                               "ladowanie": {"kontekst": -3}})
        self.assertEqual(kod, 400)
        self.assertIn("kontekst", dane["blad"])
        kod, dane = self.json("POST", "/api/model/zaladuj",
                              {"model": "autor/repo/Maly-Q4_K_M.gguf",
                               "ladowanie": {"warstwy_gpu": 12, "kontekst": 2048}})
        self.assertEqual(kod, 200)
        self.czekaj_na_model()
        _, modele = self.json("GET", "/api/modele")
        self.assertEqual(modele["modele"][0]["ladowanie"]["warstwy_gpu"], 12)
        log = (self.katalog / "logi" / "llama-server.log").read_text(encoding="utf-8")
        self.assertIn("-ngl 12 -c 2048", log)
        _, stan = self.json("GET", "/api/stan")
        self.assertEqual(stan["model"]["warstwy"], {"na_karcie": 12, "wszystkie": 31})
        kod, _ = self.json("POST", "/api/model/zwolnij", {})
        self.assertEqual(kod, 200)
        _, stan = self.json("GET", "/api/stan")
        self.assertEqual(stan["model"]["stan"], "brak")

    def test_zmiana_folderu_modeli(self):
        inny = self.katalog / "inne modele" / "ktos"
        inny.mkdir(parents=True)
        (inny / "Drugi-Q8_0.gguf").write_bytes(b"gguf")
        kod, dane = self.json("PUT", "/api/katalog-modeli", {"sciezka": str(self.katalog / "nie ma")})
        self.assertEqual(kod, 400)
        self.assertIn("Nie ma folderu", dane["blad"])
        _, modele = self.json("GET", "/api/modele")
        self.assertEqual(len(modele["modele"]), 2)  # the list has not changed
        kod, dane = self.json("PUT", "/api/katalog-modeli", {"sciezka": str(self.katalog / "inne modele")})
        self.assertEqual((kod, dane["katalog_modeli"]), (200, str(self.katalog / "inne modele")))
        _, modele = self.json("GET", "/api/modele")
        self.assertEqual([m["id"] for m in modele["modele"]], ["ktos/Drugi-Q8_0.gguf"])
        _, stan = self.json("GET", "/api/stan")
        self.assertEqual(stan["katalog_modeli"], str(self.katalog / "inne modele"))
        w_pliku = json.loads((self.katalog / "ustawienia.json").read_text(encoding="utf-8"))
        self.assertEqual(w_pliku["katalog_modeli"], str(self.katalog / "inne modele"))
        self.assertEqual(w_pliku["llama_server"], "")  # the other fields stay as they were
        # a loaded model that is not in the new folder is unloaded
        self.json("POST", "/api/model/zaladuj", {"model": "ktos/Drugi-Q8_0.gguf", "ladowanie": {}})
        self.czekaj_na_model()
        (self.katalog / "kopia" / "ktos").mkdir(parents=True)
        (self.katalog / "kopia" / "ktos" / "Drugi-Q8_0.gguf").write_bytes(b"gguf")
        kod, dane = self.json("PUT", "/api/katalog-modeli", {"sciezka": str(self.katalog / "kopia")})
        self.assertEqual((kod, dane["model"]["stan"]), (200, "gotowy"))  # the same model is there too
        kod, dane = self.json("PUT", "/api/katalog-modeli", {"sciezka": str(self.katalog / "modele")})
        self.assertEqual((kod, dane["model"]["stan"]), (200, "brak"))
        self.json("PUT", "/api/katalog-modeli", {"sciezka": str(self.katalog / "inne modele")})
        # a request from another site cannot change the folder
        r, _ = self.zapytaj("PUT", "/api/katalog-modeli", {"sciezka": str(self.katalog / "modele")},
                            naglowki={"Origin": "http://zla-strona.example"})
        self.assertEqual(r.status, 403)

    def test_podglad_strony_z_odpowiedzi(self):
        strona = "<!doctype html><title>x</title><script>document.title = 'ą'</script>"
        kod, dane = self.json("POST", "/api/podglad", {"tresc": strona, "rodzaj": "html"})
        self.assertEqual(kod, 200)
        self.assertTrue(dane["adres"].startswith("/podglad/"))
        r, cialo = self.zapytaj("GET", dane["adres"])
        self.assertEqual((r.status, cialo.decode("utf-8")), (200, strona))
        self.assertEqual(r.getheader("Content-Type"), "text/html; charset=utf-8")
        csp = r.getheader("Content-Security-Policy")
        # the page gets an origin of its own and cannot connect to anything, including this application
        self.assertIn("sandbox allow-scripts;", csp)
        self.assertIn("default-src 'none'", csp)
        self.assertNotIn("connect-src", csp)
        self.assertNotIn("allow-same-origin", csp)
        self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff")
        kod, dane_svg = self.json("POST", "/api/podglad", {"tresc": "<svg/>", "rodzaj": "svg"})
        r, _ = self.zapytaj("GET", dane_svg["adres"])
        self.assertEqual(r.getheader("Content-Type"), "image/svg+xml; charset=utf-8")
        r, _ = self.zapytaj("GET", "/podglad/nie-ma-takiego")
        self.assertEqual(r.status, 404)
        for zle in ({"tresc": strona, "rodzaj": "pdf"}, {"tresc": 5, "rodzaj": "html"}, {"rodzaj": "html"}, []):
            with self.subTest(zle=zle):
                self.assertEqual(self.json("POST", "/api/podglad", zle)[0], 400)
        r, _ = self.zapytaj("POST", "/api/podglad", {"tresc": strona, "rodzaj": "html"},
                            naglowki={"Origin": "http://zla-strona.example"})
        self.assertEqual(r.status, 403)
        # only the most recent previews are kept
        for _ in range(8):
            self.json("POST", "/api/podglad", {"tresc": "<p>nowszy</p>", "rodzaj": "html"})
        r, _ = self.zapytaj("GET", dane["adres"])
        self.assertEqual(r.status, 404)

    def test_czat_bez_modelu(self):
        kod, dane = self.json("POST", "/api/czat", {"wiadomosci": [{"rola": "user", "tresc": "x"}]})
        self.assertEqual(kod, 409)

    def test_czat_przekazuje_strumien_i_ustawienia(self):
        kod, _ = self.json("PUT", "/api/odpowiedz", {
            "model": "Zalecenia.gguf",
            "zmiany": {"temperatura": 0.3, "maks_dlugosc": 100, "seed": 5,
                       "teksty_stopu": ["###"]}})
        self.assertEqual(kod, 200)
        self.json("POST", "/api/model/zaladuj", {"model": "Zalecenia.gguf", "ladowanie": {}})
        self.czekaj_na_model()
        r, cialo = self.zapytaj("POST", "/api/czat", {
            "instrukcja_systemowa": "Pisz krótko.",
            "wiadomosci": [{"rola": "user", "tresc": "Cześć"},
                           {"rola": "assistant", "tresc": "Hej", "rozumowanie": "myśl"},
                           {"rola": "user", "tresc": "Co słychać?"}]})
        self.assertEqual(r.status, 200)
        self.assertEqual(r.getheader("Content-Type"), "text/event-stream")
        self.assertEqual(cialo, STRUMIEN)
        wyslane = json.loads(self.zapis.read_text(encoding="utf-8"))
        self.assertEqual(wyslane["messages"], [
            {"role": "system", "content": "Pisz krótko."},
            {"role": "user", "content": "Cześć"},
            {"role": "assistant", "content": "Hej"},
            {"role": "user", "content": "Co słychać?"}])
        self.assertTrue(wyslane["stream"])
        self.assertEqual(wyslane["temperature"], 0.3)
        self.assertEqual(wyslane["max_tokens"], 100)
        self.assertEqual(wyslane["seed"], 5)
        self.assertEqual(wyslane["stop"], ["###"])
        self.assertEqual(wyslane["top_k"], 20)  # recommendation from the model file
        # the model has the author's recommendations without a penalty, so the penalty is off instead of the application's default 1.1
        self.assertEqual(wyslane["repeat_penalty"], 1.0)
        self.assertEqual(wyslane["repeat_last_n"], 64)
        self.assertEqual(wyslane["presence_penalty"], 0.0)
        self.assertNotIn("chat_template_kwargs", wyslane)
        self.assertIs(wyslane["timings_per_token"], True)
        self.assertEqual(r.getheader("X-Teksty-Zatrzymania"), "tak")

    def test_stan_podaje_kontekst_i_czat_bez_tekstow_zatrzymania(self):
        self.json("POST", "/api/model/zaladuj",
                  {"model": "autor/repo/Maly-Q4_K_M.gguf", "ladowanie": {"kontekst": 8192}})
        stan = self.czekaj_na_model()
        self.assertEqual(stan["model"]["kontekst"], 8192)
        r, _ = self.zapytaj("POST", "/api/czat", {"wiadomosci": [{"rola": "user", "tresc": "x"}]})
        self.assertEqual(r.getheader("X-Teksty-Zatrzymania"), "nie")

    def test_za_dluga_rozmowa_daje_zrozumialy_blad(self):
        self.json("POST", "/api/model/zaladuj",
                  {"model": "autor/repo/Maly-Q4_K_M.gguf", "ladowanie": {"kontekst": 256}})
        self.czekaj_na_model()
        kod, dane = self.json("POST", "/api/czat", {"wiadomosci": [{"rola": "user", "tresc": "za-dlugie"}]})
        self.assertEqual(kod, 502)
        self.assertIn("631 tokenów", dane["blad"])
        self.assertIn("256 tokenów", dane["blad"])
        self.assertIn("Długość kontekstu", dane["blad"])

    def test_czat_przekazuje_rozumowanie(self):
        self.json("POST", "/api/model/zaladuj", {"model": "Zalecenia.gguf", "ladowanie": {}})
        self.czekaj_na_model()
        for ustawienie, oczekiwane in (("low", {"reasoning_effort": "low"}),
                                       ("wylaczone", {"enable_thinking": False})):
            with self.subTest(ustawienie=ustawienie):
                kod, _ = self.json("PUT", "/api/odpowiedz", {"model": "Zalecenia.gguf",
                                                             "zmiany": {"rozumowanie": ustawienie}})
                self.assertEqual(kod, 200)
                r, _ = self.zapytaj("POST", "/api/czat",
                                    {"wiadomosci": [{"rola": "user", "tresc": "x"}]})
                self.assertEqual(r.status, 200)
                wyslane = json.loads(self.zapis.read_text(encoding="utf-8"))
                self.assertEqual(wyslane["chat_template_kwargs"], oczekiwane)

    def test_opcje_rozumowania_z_szablonu_modelu(self):
        kod, dane = self.json("GET", "/api/odpowiedz?model=Zalecenia.gguf")
        self.assertEqual(dane["rozumowanie"],
                         {"poziomy": ["low", "high"], "domyslny": "high", "wylaczanie": True})
        self.assertEqual(dane["wartosci"]["rozumowanie"], "")
        self.assertEqual(dane["domyslne"]["kara_powtorzen"], 1.0)
        def zmien(zmiany, model="Zalecenia.gguf"):
            return self.json("PUT", "/api/odpowiedz", {"model": model, "zmiany": zmiany})[0]
        self.assertEqual(zmien({"rozumowanie": "xhigh"}), 400)  # not on the template's list
        self.assertEqual(zmien({"rozumowanie": "low"}), 200)
        self.assertEqual(zmien({"rozumowanie": None}), 200)
        # model without a template with reasoning: only the default setting
        kod, dane = self.json("GET", "/api/odpowiedz?model=autor/repo/Maly-Q4_K_M.gguf")
        self.assertEqual(dane["rozumowanie"], {"poziomy": [], "domyslny": None, "wylaczanie": False})
        self.assertEqual(dane["domyslne"]["kara_powtorzen"], 1.1)
        self.assertEqual(zmien({"rozumowanie": "wylaczone"}, model="autor/repo/Maly-Q4_K_M.gguf"), 400)
        self.assertEqual(zmien({"rozumowanie": "low"}, model="autor/repo/Maly-Q4_K_M.gguf"), 400)

    def test_czat_zle_wiadomosci(self):
        self.json("POST", "/api/model/zaladuj",
                  {"model": "autor/repo/Maly-Q4_K_M.gguf", "ladowanie": {}})
        self.czekaj_na_model()
        for zle in ({"wiadomosci": []}, {"wiadomosci": [{"rola": "system", "tresc": "x"}]},
                    {"wiadomosci": "x"}):
            with self.subTest(zle=zle):
                kod, _ = self.json("POST", "/api/czat", zle)
                self.assertEqual(kod, 400)

    def test_ustawienia_odpowiedzi_osobno_dla_modelu(self):
        kod, dane = self.json("GET", "/api/odpowiedz?model=Zalecenia.gguf")
        self.assertEqual(kod, 200)
        self.assertEqual((dane["wartosci"]["temperatura"], dane["zrodla"]["temperatura"]),
                         (0.6, "model"))
        self.assertEqual(dane["zrodla"]["kara_powtorzen"], "aplikacja")
        def zmien(zmiany, model="Zalecenia.gguf"):
            return self.json("PUT", "/api/odpowiedz", {"model": model, "zmiany": zmiany})

        self.assertEqual(zmien({"top_p": 3})[0], 400)
        self.assertEqual(zmien({"nieznane": None})[0], 400)
        self.assertEqual(zmien({"top_p": 0.5}, model="nie/ma.gguf")[0], 400)
        self.assertEqual(zmien(None)[0], 400)
        kod, dane = zmien({"temperatura": 0.2})
        self.assertEqual(kod, 200)
        self.assertEqual((dane["wartosci"]["temperatura"], dane["zrodla"]["temperatura"]),
                         (0.2, "twoje"))
        _, dane = zmien({"maks_dlugosc": 30})  # a separate change does not clear the previous one
        self.assertEqual((dane["wartosci"]["temperatura"], dane["wartosci"]["maks_dlugosc"]),
                         (0.2, 30))
        _, inny = self.json("GET", "/api/odpowiedz?model=autor%2Frepo%2FMaly-Q4_K_M.gguf")
        self.assertEqual(inny["wartosci"]["temperatura"], 0.8)
        _, dane = zmien({"temperatura": None})
        self.assertEqual((dane["wartosci"]["temperatura"], dane["zrodla"]["temperatura"]),
                         (0.6, "model"))
        self.assertEqual(dane["wartosci"]["maks_dlugosc"], 30)
        self.assertEqual(self.json("GET", "/api/odpowiedz?model=nie.gguf")[0], 400)

    def test_instrukcja_dla_nowych_rozmow(self):
        self.assertEqual(self.json("GET", "/api/instrukcja"), (200, {"tresc": ""}))
        self.assertEqual(self.json("PUT", "/api/instrukcja", {"tresc": "Pisz po polsku."})[0], 200)
        self.assertEqual(self.json("PUT", "/api/instrukcja", {"tresc": 3})[0], 400)
        self.assertEqual(self.json("GET", "/api/instrukcja")[1], {"tresc": "Pisz po polsku."})

    def test_rozmowy(self):
        kod, nowa = self.json("POST", "/api/rozmowy", {})
        self.assertEqual(kod, 200)
        sciezka = f"/api/rozmowy/{nowa['id']}"
        kod, _ = self.json("PUT", sciezka, {"tytul": "Test", "wiadomosci": [
            {"rola": "user", "tresc": "a"}]})
        self.assertEqual(kod, 200)
        _, lista = self.json("GET", "/api/rozmowy")
        self.assertEqual(lista[0]["tytul"], "Test")
        _, rozmowa = self.json("GET", sciezka)
        self.assertEqual(rozmowa["wiadomosci"][0]["tresc"], "a")
        self.assertEqual(self.json("PUT", sciezka, {"wiadomosci": 1})[0], 400)
        self.assertEqual(self.json("DELETE", sciezka)[0], 200)
        self.assertEqual(self.json("GET", sciezka)[0], 404)
        self.assertEqual(self.json("GET", "/api/rozmowy/..%2Fustawienia")[0], 404)


if __name__ == "__main__":
    unittest.main()
