"""Uruchamianie aplikacji z konsolą (uruchom.py) albo bez okna (Uruchom LocalMost.pyw)."""

import http.client
import json
import os
import signal
import sys
import threading
import traceback
import webbrowser
from datetime import datetime

from . import WERSJA
from .konfiguracja import BladUstawien, wczytaj_ustawienia
from .serwer_http import Aplikacja, utworz_serwer

PLIK_LOGU = "localmost.log"
MAKS_ROZMIAR_LOGU = 1_000_000


def _okno_bledu(tekst):
    """Okno z komunikatem błędu; tylko Windows (bez okna konsoli nie ma gdzie pokazać błędu)."""
    if os.name != "nt":
        return
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, tekst, "LocalMost", 0x10)  # MB_ICONERROR


class Wyjscie:
    """Komunikaty aplikacji: do konsoli (jeśli jest) i do logi/localmost.log; błędy bez konsoli także w oknie."""

    def __init__(self, plik_logu, bez_okna):
        self._plik = plik_logu
        self._bez_okna = bez_okna
        self._blokada = threading.Lock()
        try:
            plik_logu.parent.mkdir(parents=True, exist_ok=True)
            if plik_logu.exists() and plik_logu.stat().st_size > MAKS_ROZMIAR_LOGU:
                os.replace(plik_logu, plik_logu.with_name(plik_logu.name + ".1"))
        except OSError:
            pass

    def _zapisz(self, tekst):
        with self._blokada:
            try:
                with open(self._plik, "a", encoding="utf-8") as f:
                    f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {tekst}\n")
            except OSError:
                pass

    def komunikat(self, tekst):
        self._zapisz(tekst)
        if sys.stdout is not None:
            print(tekst, flush=True)

    def blad(self, tekst):
        self._zapisz("BŁĄD: " + tekst)
        if sys.stderr is not None:
            print(tekst, file=sys.stderr, flush=True)
        if self._bez_okna:
            _okno_bledu(tekst)


def dziala_juz(port):
    """True, gdy na porcie działa już LocalMost (a nie inny program)."""
    try:
        p = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        p.request("GET", "/api/stan", headers={"Host": f"127.0.0.1:{port}"})
        odpowiedz = p.getresponse()
        dane = json.loads(odpowiedz.read()) if odpowiedz.status == 200 else {}
        p.close()
    except (OSError, ValueError):
        return False
    return isinstance(dane, dict) and "wersja" in dane and "model" in dane


def _przerwij(*_):
    raise KeyboardInterrupt


def uruchom(katalog, wyjscie, otworz_przegladarke=True):
    """Uruchamia aplikację i czeka do zamknięcia. Zwraca kod wyjścia programu."""
    try:
        ustawienia = wczytaj_ustawienia(katalog)
    except BladUstawien as e:
        wyjscie.blad(f"Błąd w pliku {katalog / 'ustawienia.json'}: {e}")
        return 1

    adres = f"http://127.0.0.1:{ustawienia.port}/"
    if dziala_juz(ustawienia.port):
        wyjscie.komunikat(f"LocalMost już działa pod adresem {adres}; otwieram przeglądarkę.")
        if otworz_przegladarke:
            webbrowser.open(adres)
        return 0

    aplikacja = Aplikacja(ustawienia)
    try:
        serwer = utworz_serwer(aplikacja)
    except OSError as e:
        wyjscie.blad(f"Nie mogę uruchomić LocalMost na porcie {ustawienia.port}, bo zajmuje go "
                     f"inny program ({e}). Zmień port w pliku {katalog / 'ustawienia.json'}.")
        return 1

    wyjscie.komunikat(f"LocalMost {WERSJA} działa pod adresem {adres}")
    wyjscie.komunikat(f"Ustawienia: {katalog / 'ustawienia.json'}")
    problem = aplikacja.problem_konfiguracji()
    if problem:
        wyjscie.komunikat("Uwaga: " + problem)
    wyjscie.komunikat("Zamknięcie: przycisk „Zamknij aplikację” na stronie albo Ctrl+C w konsoli.")
    if threading.current_thread() is threading.main_thread():
        for nazwa in ("SIGTERM", "SIGBREAK"):
            if hasattr(signal, nazwa):
                signal.signal(getattr(signal, nazwa), _przerwij)
    if otworz_przegladarke:
        webbrowser.open(adres)
    try:
        serwer.serve_forever()
    except KeyboardInterrupt:
        pass
    except Exception:
        wyjscie.blad("Nieoczekiwany błąd:\n" + traceback.format_exc())
        return 1
    finally:
        wyjscie.komunikat("Zamykanie: zwalniam model.")
        serwer.server_close()
        aplikacja.zamknij()
    return 0


def main(katalog, bez_okna, otworz_przegladarke=True):
    wyjscie = Wyjscie(katalog / "logi" / PLIK_LOGU, bez_okna)
    try:
        return uruchom(katalog, wyjscie, otworz_przegladarke)
    except Exception:
        wyjscie.blad("Nieoczekiwany błąd przy starcie:\n" + traceback.format_exc())
        return 1
