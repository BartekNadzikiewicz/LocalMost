"""Test z prawdziwym llama-server. Uruchamiany tylko, gdy ustawione są zmienne:
LLAMA_SERVER (ścieżka do programu) i TEST_MODEL (mały plik .gguf)."""

import http.client
import json
import os
import socket
import tempfile
import time
import unittest
from pathlib import Path

from localmost.konfiguracja import DOMYSLNE_LADOWANIE
from localmost.serwer_modelu import SerwerModelu

LLAMA = os.environ.get("LLAMA_SERVER")
MODEL = os.environ.get("TEST_MODEL")


def wolny_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@unittest.skipUnless(LLAMA and MODEL, "brak LLAMA_SERVER i TEST_MODEL")
class TestPrawdziwyLlamaServer(unittest.TestCase):
    def test_ladowanie_i_odpowiedz(self):
        with tempfile.TemporaryDirectory() as d:
            serwer = SerwerModelu(Path(d), wolny_port())
            try:
                ladowanie = dict(DOMYSLNE_LADOWANIE, warstwy_gpu=0, kontekst=2048, watki=4)
                serwer.zaladuj([LLAMA], Path(MODEL), "test.gguf", ladowanie)
                koniec = time.monotonic() + 120
                while serwer.stan()["stan"] == "ladowanie" and time.monotonic() < koniec:
                    time.sleep(0.2)
                self.assertEqual(serwer.stan()["stan"], "gotowy", serwer.stan()["blad"])
                p = http.client.HTTPConnection("127.0.0.1", serwer.port, timeout=60)
                p.request("POST", "/v1/chat/completions", headers={"Content-Type": "application/json"},
                          body=json.dumps({"messages": [{"role": "user", "content": "Hi"}],
                                           "stream": True, "max_tokens": 5}))
                tekst = p.getresponse().read().decode()
                p.close()
                self.assertIn('"delta"', tekst)
                self.assertTrue(tekst.rstrip().endswith("data: [DONE]"))
            finally:
                serwer.zwolnij()

    def test_zle_ustawienia_daja_czytelny_blad(self):
        with tempfile.TemporaryDirectory() as d:
            serwer = SerwerModelu(Path(d), wolny_port())
            try:
                serwer.zaladuj([LLAMA], Path(d) / "nie-ma.gguf", "x.gguf", DOMYSLNE_LADOWANIE)
                koniec = time.monotonic() + 60
                while serwer.stan()["stan"] == "ladowanie" and time.monotonic() < koniec:
                    time.sleep(0.2)
                stan = serwer.stan()
                self.assertEqual(stan["stan"], "blad")
                self.assertIn("Końcówka logu", stan["blad"])
            finally:
                serwer.zwolnij()


if __name__ == "__main__":
    unittest.main()
