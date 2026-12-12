import socket
import sys
import tempfile
import time
import unittest
from pathlib import Path

from localmost.konfiguracja import DOMYSLNE_LADOWANIE
from localmost.serwer_modelu import SerwerModelu

FALSZYWY = [sys.executable, str(Path(__file__).parent / "falszywy_llama_server.py")]


def wolny_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def czekaj_na(serwer, stany, limit=10):
    koniec = time.monotonic() + limit
    while time.monotonic() < koniec:
        if serwer.stan()["stan"] in stany:
            return serwer.stan()
        time.sleep(0.05)
    raise AssertionError(f"brak stanu {stany}, jest {serwer.stan()}")


class TestSerwerModelu(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.katalog = Path(self._tmp.name)
        self.port = wolny_port()
        self.serwer = SerwerModelu(self.katalog / "logi", self.port)

    def tearDown(self):
        self.serwer.zwolnij()
        self._tmp.cleanup()

    def test_ladowanie_i_zwolnienie(self):
        self.assertEqual(self.serwer.stan()["stan"], "brak")
        self.serwer.zaladuj(FALSZYWY, Path("m.gguf"), "m.gguf", DOMYSLNE_LADOWANIE)
        self.assertEqual(self.serwer.stan()["stan"], "ladowanie")
        stan = czekaj_na(self.serwer, {"gotowy"})
        self.assertEqual(stan["model"], "m.gguf")
        self.assertEqual(stan["ladowanie"], DOMYSLNE_LADOWANIE)
        self.assertEqual(stan["kontekst"], DOMYSLNE_LADOWANIE["kontekst"])  # read from llama-server
        self.assertEqual(stan["warstwy"], {"na_karcie": 31, "wszystkie": 31})  # read from its log
        log = (self.katalog / "logi" / "llama-server.log").read_text(encoding="utf-8")
        self.assertIn("--host 127.0.0.1", log)
        self.serwer.zwolnij()
        self.assertEqual(self.serwer.stan()["stan"], "brak")
        self.assertIsNone(self.serwer.stan()["kontekst"])

    def test_blad_ladowania_pokazuje_koncowke_logu(self):
        self.serwer.zaladuj(FALSZYWY, Path("zepsuty.gguf"), "zepsuty.gguf", DOMYSLNE_LADOWANIE)
        stan = czekaj_na(self.serwer, {"blad"})
        self.assertIn("failed to load model", stan["blad"])

    def test_brak_programu(self):
        self.serwer.zaladuj([str(self.katalog / "nie-ma.exe")], Path("m.gguf"), "m.gguf",
                            DOMYSLNE_LADOWANIE)
        stan = self.serwer.stan()
        self.assertEqual(stan["stan"], "blad")
        self.assertIn("nie-ma.exe", stan["blad"])

    def test_zajety_port(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", self.port))
            s.listen()
            self.serwer.zaladuj(FALSZYWY, Path("m.gguf"), "m.gguf", DOMYSLNE_LADOWANIE)
            stan = self.serwer.stan()
        self.assertEqual(stan["stan"], "blad")
        self.assertIn(str(self.port), stan["blad"])

    def test_ponowne_ladowanie_zastepuje_poprzedni_proces(self):
        self.serwer.zaladuj(FALSZYWY, Path("a.gguf"), "a.gguf", DOMYSLNE_LADOWANIE)
        czekaj_na(self.serwer, {"gotowy"})
        inne = dict(DOMYSLNE_LADOWANIE, kontekst=2048)
        self.serwer.zaladuj(FALSZYWY, Path("b.gguf"), "b.gguf", inne)
        stan = czekaj_na(self.serwer, {"gotowy"})
        self.assertEqual(stan["model"], "b.gguf")
        self.assertEqual(stan["ladowanie"]["kontekst"], 2048)

    def test_awaria_po_zaladowaniu(self):
        self.serwer.zaladuj(FALSZYWY, Path("m.gguf"), "m.gguf", DOMYSLNE_LADOWANIE)
        czekaj_na(self.serwer, {"gotowy"})
        self.serwer._proces.kill()
        stan = czekaj_na(self.serwer, {"blad"})
        self.assertIn("zakończył", stan["blad"])


if __name__ == "__main__":
    unittest.main()
