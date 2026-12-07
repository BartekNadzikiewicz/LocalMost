"""Serwer strony i API. Słucha tylko na 127.0.0.1.

Ochrona przed innymi stronami otwartymi w tej samej przeglądarce:
- nagłówek Host musi wskazywać ten serwer (ochrona przed DNS rebinding),
- zapytania zmieniające stan wymagają JSON i, jeśli przeglądarka podaje Origin, tego samego
  źródła; zapytanie z innej strony z typem JSON wymaga zgody CORS, której serwer nie daje.
"""

import http.client
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from . import WERSJA, gguf, konfiguracja, modele
from .konfiguracja import BladUstawien
from .rozmowy import BladRozmowy, Rozmowy
from .serwer_modelu import SerwerModelu

KATALOG_WEB = Path(__file__).resolve().parent.parent / "web"
PLIKI_WEB = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
MAKS_ROZMIAR_ZAPYTANIA = 50 * 1024 * 1024
ROLE = {"user": "user", "assistant": "assistant"}


class BladZapytania(Exception):
    def __init__(self, kod, tresc):
        super().__init__(tresc)
        self.kod = kod
        self.tresc = tresc


class Aplikacja:
    """Stan aplikacji wspólny dla wszystkich zapytań."""

    def __init__(self, ustawienia, polecenie_llama=None):
        self.ustawienia = ustawienia
        self.ustawienia_modeli = konfiguracja.UstawieniaModeli(
            ustawienia.katalog_aplikacji / konfiguracja.PLIK_USTAWIEN_MODELI)
        self.rozmowy = Rozmowy(ustawienia.katalog_rozmow)
        self.serwer_modelu = SerwerModelu(ustawienia.katalog_aplikacji / "logi",
                                          ustawienia.port_modelu)
        self.polecenie_llama = polecenie_llama or (
            [ustawienia.llama_server] if ustawienia.llama_server else None)
        self.zamknij_serwer = None  # ustawia Serwer: kończy serve_forever po odpowiedzi

    def problem_konfiguracji(self):
        if not self.polecenie_llama:
            return ("Nie wskazano programu llama-server. Wpisz jego pełną ścieżkę w polu "
                    "llama_server w pliku ustawienia.json i uruchom aplikację ponownie.")
        if len(self.polecenie_llama) == 1 and not Path(self.polecenie_llama[0]).is_file():
            return (f"Nie ma pliku {self.polecenie_llama[0]}. Popraw pole llama_server "
                    "w pliku ustawienia.json i uruchom aplikację ponownie.")
        if not self.ustawienia.katalog_modeli.is_dir():
            return (f"Nie ma katalogu modeli {self.ustawienia.katalog_modeli}. Popraw pole "
                    "katalog_modeli w pliku ustawienia.json i uruchom aplikację ponownie.")
        return None

    def zamknij(self):
        self.serwer_modelu.zwolnij()


class Obsluga(BaseHTTPRequestHandler):
    server_version = "LocalMost"
    sys_version = ""

    @property
    def aplikacja(self):
        return self.server.aplikacja

    def log_message(self, *args):
        pass

    # --- odpowiedzi ---

    def _naglowki_wspolne(self):
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")

    def _wyslij(self, kod, tresc, typ):
        self.send_response(kod)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(tresc)))
        self._naglowki_wspolne()
        self.end_headers()
        self.wfile.write(tresc)

    def _json(self, kod, dane):
        self._wyslij(kod, json.dumps(dane, ensure_ascii=False).encode("utf-8"),
                     "application/json; charset=utf-8")

    # --- zabezpieczenia i wejście ---

    def _dozwolone_zrodla(self):
        port = self.aplikacja.ustawienia.port
        return {f"127.0.0.1:{port}", f"localhost:{port}"}

    def _sprawdz_zabezpieczenia(self, zmienia_stan):
        if self.headers.get("Host", "") not in self._dozwolone_zrodla():
            raise BladZapytania(403, "Niedozwolony adres serwera.")
        if not zmienia_stan:
            return
        origin = self.headers.get("Origin")
        if origin is not None and origin not in {"http://" + z for z in self._dozwolone_zrodla()}:
            raise BladZapytania(403, "Zapytanie z innej strony odrzucone.")

    def _czytaj_json(self):
        typ = self.headers.get("Content-Type", "")
        if not typ.lower().startswith("application/json"):
            raise BladZapytania(415, "Oczekiwano danych JSON.")
        try:
            dlugosc = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise BladZapytania(400, "Niepoprawna długość danych.") from None
        if dlugosc < 0 or dlugosc > MAKS_ROZMIAR_ZAPYTANIA:
            raise BladZapytania(413, "Za duże zapytanie.")
        surowe = self.rfile.read(dlugosc) if dlugosc else b"{}"
        try:
            return json.loads(surowe.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise BladZapytania(400, "Niepoprawny JSON.") from None

    def _obsluz(self, metoda):
        sciezka = unquote(self.path.split("?", 1)[0])
        try:
            self._sprawdz_zabezpieczenia(zmienia_stan=metoda != "GET")
            if metoda == "GET" and sciezka in PLIKI_WEB:
                plik, typ = PLIKI_WEB[sciezka]
                self._wyslij(200, (KATALOG_WEB / plik).read_bytes(), typ)
                return
            if not sciezka.startswith("/api/"):
                raise BladZapytania(404, "Nie ma takiej strony.")
            dane = self._czytaj_json() if metoda in ("POST", "PUT") else None
            self._api(metoda, sciezka[len("/api/"):], dane)
        except BladZapytania as e:
            self._json(e.kod, {"blad": e.tresc})
        except (BladUstawien, BladRozmowy) as e:
            self._json(400, {"blad": str(e)})
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_GET(self):
        self._obsluz("GET")

    def do_POST(self):
        self._obsluz("POST")

    def do_PUT(self):
        self._obsluz("PUT")

    def do_DELETE(self):
        self._obsluz("DELETE")

    # --- API ---

    def _api(self, metoda, sciezka, dane):
        a = self.aplikacja
        if (metoda, sciezka) == ("GET", "stan"):
            return self._json(200, {"wersja": WERSJA, "model": a.serwer_modelu.stan(),
                                    "problem": a.problem_konfiguracji(),
                                    "katalog_modeli": str(a.ustawienia.katalog_modeli)})
        if (metoda, sciezka) == ("GET", "modele"):
            lista = modele.znajdz(a.ustawienia.katalog_modeli)
            for m in lista:
                m["ladowanie"] = a.ustawienia_modeli.ladowanie(m["id"])
            return self._json(200, {"modele": lista,
                                    "domyslne": konfiguracja.DOMYSLNE_LADOWANIE,
                                    "typy_kv_cache": konfiguracja.TYPY_KV_CACHE,
                                    "tryby_wczytywania": konfiguracja.TRYBY_WCZYTYWANIA})
        if (metoda, sciezka) == ("POST", "model/zaladuj"):
            return self._zaladuj(dane)
        if (metoda, sciezka) == ("POST", "model/zwolnij"):
            a.serwer_modelu.zwolnij()
            return self._json(200, a.serwer_modelu.stan())
        if sciezka == "odpowiedz":
            if metoda == "GET":
                model = parse_qs(urlsplit(self.path).query).get("model", [""])[0]
                return self._json(200, self._odpowiedz_dla(model))
            if metoda == "PUT":
                if not isinstance(dane, dict):
                    raise BladZapytania(400, "Oczekiwano obiektu.")
                model = dane.get("model")
                sciezka = self._sciezka_modelu(model)
                zmiany = dane.get("zmiany")
                if isinstance(zmiany, dict) and isinstance(zmiany.get("rozumowanie"), str) \
                        and not gguf.dozwolone_rozumowanie(zmiany["rozumowanie"], gguf.rozumowanie(sciezka)):
                    raise BladZapytania(400, "Szablon rozmowy tego modelu nie obsługuje takiego "
                                             "ustawienia rozumowania.")
                a.ustawienia_modeli.zmien_nadpisania(model, zmiany)
                return self._json(200, self._odpowiedz_dla(model))
            raise BladZapytania(405, "Niedozwolona metoda.")
        if sciezka == "instrukcja":
            if metoda == "PUT":
                if not isinstance(dane, dict):
                    raise BladZapytania(400, "Oczekiwano obiektu.")
                a.ustawienia_modeli.ustaw_instrukcje_domyslna(dane.get("tresc"))
            elif metoda != "GET":
                raise BladZapytania(405, "Niedozwolona metoda.")
            return self._json(200, {"tresc": a.ustawienia_modeli.instrukcja_domyslna()})
        if (metoda, sciezka) == ("POST", "czat"):
            return self._czat(dane)
        if (metoda, sciezka) == ("POST", "zamknij"):
            self._json(200, {"zamykanie": True})
            if a.zamknij_serwer:
                a.zamknij_serwer()
            return None
        if sciezka == "rozmowy":
            if metoda == "GET":
                return self._json(200, a.rozmowy.lista())
            if metoda == "POST":
                return self._json(200, a.rozmowy.utworz())
        if sciezka.startswith("rozmowy/"):
            return self._rozmowa(metoda, sciezka[len("rozmowy/"):], dane)
        raise BladZapytania(404, "Nie ma takiej funkcji.")

    def _sciezka_modelu(self, model):
        sciezka = modele.sciezka(self.aplikacja.ustawienia.katalog_modeli, model) \
            if isinstance(model, str) else None
        if sciezka is None:
            raise BladZapytania(400, "Nie ma takiego modelu w katalogu modeli.")
        return sciezka

    def _odpowiedz_dla(self, model):
        """Ustawienia odpowiedzi modelu: zmiany użytkownika, zalecenia z pliku, wartości domyślne."""
        sciezka = self._sciezka_modelu(model)
        zalecenia = gguf.zalecenia(sciezka)
        rozumowanie = gguf.rozumowanie(sciezka)
        nadpisania = self.aplikacja.ustawienia_modeli.nadpisania(model)
        wartosci, zrodla = konfiguracja.odpowiedz_modelu(nadpisania, zalecenia)
        if not gguf.dozwolone_rozumowanie(wartosci["rozumowanie"], rozumowanie):
            # np. plik modelu podmieniony na wersję z innym szablonem
            wartosci["rozumowanie"] = ""
        return {"model": model, "wartosci": wartosci, "zrodla": zrodla, "zalecenia": zalecenia,
                "rozumowanie": rozumowanie, "domyslne": konfiguracja.domyslna_odpowiedz(zalecenia)}

    def _zaladuj(self, dane):
        a = self.aplikacja
        if not isinstance(dane, dict):
            raise BladZapytania(400, "Oczekiwano obiektu.")
        problem = a.problem_konfiguracji()
        if problem:
            raise BladZapytania(409, problem)
        model = dane.get("model")
        sciezka = self._sciezka_modelu(model)
        ladowanie = konfiguracja.sprawdz_ladowanie(dane.get("ladowanie", {}))
        a.ustawienia_modeli.ustaw_ladowanie(model, ladowanie)
        a.serwer_modelu.zaladuj(a.polecenie_llama, sciezka, model, ladowanie)
        return self._json(200, a.serwer_modelu.stan())

    def _rozmowa(self, metoda, identyfikator, dane):
        r = self.aplikacja.rozmowy
        if metoda == "GET":
            rozmowa = r.wczytaj(identyfikator)
            if rozmowa is None:
                raise BladZapytania(404, "Nie ma takiej rozmowy.")
            return self._json(200, rozmowa)
        if metoda == "PUT":
            if r.wczytaj(identyfikator) is None:
                raise BladZapytania(404, "Nie ma takiej rozmowy.")
            return self._json(200, r.zapisz(identyfikator, dane))
        if metoda == "DELETE":
            if not r.usun(identyfikator):
                raise BladZapytania(404, "Nie ma takiej rozmowy.")
            return self._json(200, {"usunieto": identyfikator})
        raise BladZapytania(405, "Niedozwolona metoda.")

    def _czat(self, dane):
        a = self.aplikacja
        stan = a.serwer_modelu.stan()
        if stan["stan"] != "gotowy":
            raise BladZapytania(409, "Najpierw załaduj model.")
        if not isinstance(dane, dict):
            raise BladZapytania(400, "Oczekiwano obiektu.")
        wiadomosci = dane.get("wiadomosci")
        instrukcja = dane.get("instrukcja_systemowa", "")
        if not isinstance(wiadomosci, list) or not wiadomosci or not isinstance(instrukcja, str):
            raise BladZapytania(400, "Oczekiwano listy wiadomości.")
        messages = [{"role": "system", "content": instrukcja}] if instrukcja.strip() else []
        for w in wiadomosci:
            if not isinstance(w, dict) or w.get("rola") not in ROLE \
                    or not isinstance(w.get("tresc"), str):
                raise BladZapytania(400, "Wiadomość: rola user albo assistant i tekst.")
            messages.append({"role": ROLE[w["rola"]], "content": w["tresc"]})
        odpowiedz = self._odpowiedz_dla(stan["model"])["wartosci"]
        zapytanie = {"messages": messages, "stream": True,
                     **konfiguracja.parametry_zapytania(odpowiedz)}
        self._przekaz_strumien(json.dumps(zapytanie).encode("utf-8"))

    def _przekaz_strumien(self, tresc):
        """Przekazuje odpowiedź llama-server bez zmian. Gdy przeglądarka przerwie (Zatrzymaj),
        zamknięcie połączenia z llama-server przerywa generowanie."""
        polaczenie = http.client.HTTPConnection("127.0.0.1", self.aplikacja.serwer_modelu.port,
                                                timeout=600)
        try:
            try:
                polaczenie.request("POST", "/v1/chat/completions", body=tresc,
                                   headers={"Content-Type": "application/json"})
                odpowiedz = polaczenie.getresponse()
            except OSError as e:
                raise BladZapytania(502, f"Brak połączenia z llama-server: {e}") from None
            if odpowiedz.status != 200:
                szczegoly = odpowiedz.read(2000).decode("utf-8", errors="replace")
                raise BladZapytania(502, f"llama-server zwrócił błąd {odpowiedz.status}: "
                                         f"{szczegoly}")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self._naglowki_wspolne()
            self.end_headers()
            self.close_connection = True
            while True:
                linia = odpowiedz.readline()
                if not linia:
                    break
                self.wfile.write(linia)
                if linia in (b"\n", b"\r\n"):
                    self.wfile.flush()
            self.wfile.flush()
        finally:
            polaczenie.close()


class Serwer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, adres, aplikacja):
        self.aplikacja = aplikacja
        super().__init__(adres, Obsluga)
        # shutdown() czeka na koniec serve_forever, więc nie może działać w wątku obsługi zapytania
        aplikacja.zamknij_serwer = lambda: threading.Thread(target=self.shutdown, daemon=True).start()


def utworz_serwer(aplikacja):
    return Serwer(("127.0.0.1", aplikacja.ustawienia.port), aplikacja)
