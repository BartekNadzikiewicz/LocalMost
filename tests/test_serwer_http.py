import http.client
import json
import os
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
        for plik in ("/app.js", "/style.css"):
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
        kod, _ = self.json("POST", "/api/model/zwolnij", {})
        self.assertEqual(kod, 200)
        _, stan = self.json("GET", "/api/stan")
        self.assertEqual(stan["model"]["stan"], "brak")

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
        self.assertEqual(wyslane["top_k"], 20)  # zalecenie z pliku modelu
        # model ma zalecenia autora bez kary, więc kara wyłączona zamiast domyślnego 1.1 aplikacji
        self.assertEqual(wyslane["repeat_penalty"], 1.0)
        self.assertEqual(wyslane["repeat_last_n"], 64)
        self.assertEqual(wyslane["presence_penalty"], 0.0)
        self.assertNotIn("chat_template_kwargs", wyslane)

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
        self.assertEqual(zmien({"rozumowanie": "xhigh"}), 400)  # spoza listy szablonu
        self.assertEqual(zmien({"rozumowanie": "low"}), 200)
        self.assertEqual(zmien({"rozumowanie": None}), 200)
        # model bez szablonu z rozumowaniem: tylko ustawienie domyślne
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
        _, dane = zmien({"maks_dlugosc": 30})  # osobna zmiana nie kasuje poprzedniej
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
