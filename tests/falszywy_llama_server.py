"""Zastępca llama-server do testów: przyjmuje te same argumenty, odtwarza nagrany strumień.

- /health: 503 przez pierwsze 0,3 s (ładowanie modelu), potem 200.
- /v1/chat/completions: odtwarza tests/dane/strumien_llama_server_b13044.txt;
  treść zapytania zapisuje do pliku ze zmiennej FALSZYWY_ZAPIS (jeśli ustawiona).
- Model, którego nazwa zawiera "zepsuty", kończy proces z błędem jak prawdziwy serwer.
"""

import argparse
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STRUMIEN = Path(__file__).parent / "dane" / "strumien_llama_server_b13044.txt"
START = time.monotonic()


class Obsluga(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/health":
            kod = 200 if time.monotonic() - START > 0.3 else 503
            self.send_response(kod)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}' if kod == 200 else b'{"error":"loading"}')
        else:
            self.send_error(404)

    def do_POST(self):
        dlugosc = int(self.headers.get("Content-Length", 0))
        tresc = self.rfile.read(dlugosc)
        if os.environ.get("FALSZYWY_ZAPIS"):
            Path(os.environ["FALSZYWY_ZAPIS"]).write_bytes(tresc)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for linia in STRUMIEN.read_bytes().splitlines(keepends=True):
            self.wfile.write(linia)
            self.wfile.flush()
        self.close_connection = True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-m")
    p.add_argument("--host")
    p.add_argument("--port", type=int)
    p.add_argument("--no-webui", action="store_true")
    for opcja in ("-ngl", "-c", "-t", "-fa", "-ctk", "-ctv"):
        p.add_argument(opcja)
    a = p.parse_args()
    print("argumenty:", " ".join(sys.argv[1:]), flush=True)
    if "zepsuty" in a.m:
        print("error: failed to load model", file=sys.stderr, flush=True)
        sys.exit(1)
    ThreadingHTTPServer((a.host, a.port), Obsluga).serve_forever()


if __name__ == "__main__":
    main()
