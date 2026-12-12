"""Stand-in for llama-server in tests: accepts the same arguments, replays a recorded stream.

- /health: 503 for the first 0.3 s (model loading), then 200.
- /props: context length from the -c argument.
- A request with the message "za-dlugie" gets a 400 context-exceeded error, as from the real server.
- /v1/chat/completions: replays tests/dane/strumien_llama_server_b13044.txt;
  writes the request body to the file from the FALSZYWY_ZAPIS variable (if set).
- A model whose name contains "zepsuty" ends the process with an error, like the real server.
- The log says how many layers went to the graphics card: the number from -ngl, at most 31 of 31.
"""

import argparse
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

STRUMIEN = Path(__file__).parent / "dane" / "strumien_llama_server_b13044.txt"
START = time.monotonic()
KONTEKST = 0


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
        elif self.path == "/props":
            tresc = json.dumps({"default_generation_settings": {"n_ctx": KONTEKST}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(tresc)))
            self.end_headers()
            self.wfile.write(tresc)
        else:
            self.send_error(404)

    def do_POST(self):
        dlugosc = int(self.headers.get("Content-Length", 0))
        tresc = self.rfile.read(dlugosc)
        if os.environ.get("FALSZYWY_ZAPIS"):
            Path(os.environ["FALSZYWY_ZAPIS"]).write_bytes(tresc)
        if b"za-dlugie" in tresc:
            blad = json.dumps({"error": {"code": 400, "type": "exceed_context_size_error", "n_ctx": KONTEKST,
                                         "n_prompt_tokens": 631, "message": "request (631 tokens) exceeds the "
                                         "available context size, try increasing it"}}).encode()
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(blad)))
            self.end_headers()
            self.wfile.write(blad)
            return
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
    a, _ = p.parse_known_args()
    global KONTEKST
    KONTEKST = int(a.c)
    print("argumenty:", " ".join(sys.argv[1:]), flush=True)
    na_karcie = min(int(a.ngl), 31) if a.ngl.isdigit() else 31
    print(f"0.00.231.839 I load_tensors: offloaded {na_karcie}/31 layers to GPU", flush=True)
    if "zepsuty" in a.m:
        print("error: failed to load model", file=sys.stderr, flush=True)
        sys.exit(1)
    ThreadingHTTPServer((a.host, a.port), Obsluga).serve_forever()


if __name__ == "__main__":
    main()
