import json
import socket
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from localmost import konfiguracja, start
from localmost.serwer_http import Aplikacja, utworz_serwer

FALSZYWY = [sys.executable, str(Path(__file__).parent / "falszywy_llama_server.py")]


def wolny_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class InnySerwer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_error(404)


def katalog_z_ustawieniami(d, port):
    (Path(d) / "modele").mkdir()
    (Path(d) / "ustawienia.json").write_text(json.dumps({
        "llama_server": "", "katalog_modeli": "modele", "katalog_rozmow": "rozmowy",
        "port": port, "port_modelu": wolny_port()}), encoding="utf-8")


class TestStart(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.katalog = Path(self._tmp.name)
        self.port = wolny_port()
        katalog_z_ustawieniami(self.katalog, self.port)

    def tearDown(self):
        self._tmp.cleanup()

    def uruchom_localmost(self):
        aplikacja = Aplikacja(konfiguracja.wczytaj_ustawienia(self.katalog), polecenie_llama=FALSZYWY)
        serwer = utworz_serwer(aplikacja)
        watek = threading.Thread(target=serwer.serve_forever, daemon=True)
        watek.start()
        self.addCleanup(serwer.server_close)
        self.addCleanup(serwer.shutdown)
        return serwer, watek

    def test_rozpoznaje_dzialajaca_aplikacje(self):
        self.assertFalse(start.dziala_juz(self.port))
        self.uruchom_localmost()
        self.assertTrue(start.dziala_juz(self.port))

    def test_inny_program_na_porcie_to_nie_localmost(self):
        inny = ThreadingHTTPServer(("127.0.0.1", self.port), InnySerwer)
        threading.Thread(target=inny.serve_forever, daemon=True).start()
        self.addCleanup(inny.server_close)
        self.addCleanup(inny.shutdown)
        self.assertFalse(start.dziala_juz(self.port))

    def test_ponowny_start_otwiera_dzialajaca_aplikacje(self):
        self.uruchom_localmost()
        wyjscie = mock.Mock()
        with mock.patch.object(start.webbrowser, "open") as otworz:
            kod = start.uruchom(self.katalog, wyjscie, otworz_przegladarke=True)
        self.assertEqual(kod, 0)
        otworz.assert_called_once_with(f"http://127.0.0.1:{self.port}/")
        wyjscie.blad.assert_not_called()

    def test_port_zajety_przez_inny_program(self):
        inny = ThreadingHTTPServer(("127.0.0.1", self.port), InnySerwer)
        threading.Thread(target=inny.serve_forever, daemon=True).start()
        self.addCleanup(inny.server_close)
        self.addCleanup(inny.shutdown)
        wyjscie = mock.Mock()
        with mock.patch.object(start.webbrowser, "open") as otworz:
            kod = start.uruchom(self.katalog, wyjscie, otworz_przegladarke=True)
        self.assertEqual(kod, 1)
        otworz.assert_not_called()
        self.assertIn(str(self.port), wyjscie.blad.call_args[0][0])

    def test_blad_ustawien_pokazany(self):
        (self.katalog / "ustawienia.json").write_text("{zle", encoding="utf-8")
        wyjscie = mock.Mock()
        self.assertEqual(start.uruchom(self.katalog, wyjscie, otworz_przegladarke=False), 1)
        self.assertIn("ustawienia.json", wyjscie.blad.call_args[0][0])

    def test_zamkniecie_przyciskiem_konczy_uruchom(self):
        wyjscie = mock.Mock()
        wynik = {}
        watek = threading.Thread(target=lambda: wynik.setdefault(
            "kod", start.uruchom(self.katalog, wyjscie, otworz_przegladarke=False)), daemon=True)
        watek.start()
        import http.client
        import time
        koniec = time.monotonic() + 5
        while not start.dziala_juz(self.port) and time.monotonic() < koniec:
            time.sleep(0.05)
        p = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        p.request("POST", "/api/zamknij", body=b"{}",
                  headers={"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json"})
        self.assertEqual(p.getresponse().status, 200)
        p.close()
        watek.join(10)
        self.assertFalse(watek.is_alive())
        self.assertEqual(wynik["kod"], 0)
        self.assertFalse(start.dziala_juz(self.port))


class TestWyjscie(unittest.TestCase):
    def test_log_do_pliku(self):
        with tempfile.TemporaryDirectory() as d:
            plik = Path(d) / "logi" / "localmost.log"
            w = start.Wyjscie(plik, bez_okna=True)
            w.komunikat("start")
            with mock.patch.object(start, "_okno_bledu") as okno:
                w.blad("coś poszło nie tak")
            okno.assert_called_once()
            tekst = plik.read_text(encoding="utf-8")
            self.assertIn("start", tekst)
            self.assertIn("coś poszło nie tak", tekst)

    def test_kolejne_uruchomienie_dopisuje_a_duzy_log_odklada(self):
        with tempfile.TemporaryDirectory() as d:
            plik = Path(d) / "localmost.log"
            start.Wyjscie(plik, bez_okna=False).komunikat("pierwsze")
            start.Wyjscie(plik, bez_okna=False).komunikat("drugie")
            tekst = plik.read_text(encoding="utf-8")
            self.assertIn("pierwsze", tekst)
            self.assertIn("drugie", tekst)
            plik.write_text("x" * (start.MAKS_ROZMIAR_LOGU + 1), encoding="utf-8")
            start.Wyjscie(plik, bez_okna=False).komunikat("trzecie")
            self.assertTrue((Path(d) / "localmost.log.1").exists())
            self.assertIn("trzecie", plik.read_text(encoding="utf-8"))
            self.assertNotIn("x" * 10, plik.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
