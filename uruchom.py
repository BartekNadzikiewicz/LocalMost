"""Start LocalMost: python uruchom.py"""

import argparse
import signal
import sys
import webbrowser
from pathlib import Path

from localmost import WERSJA
from localmost.konfiguracja import BladUstawien, wczytaj_ustawienia
from localmost.serwer_http import Aplikacja, utworz_serwer


def _przerwij(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description="LocalMost: rozmowa z modelem na własnym komputerze.")
    parser.add_argument("--bez-przegladarki", action="store_true",
                        help="nie otwieraj przeglądarki po starcie")
    argumenty = parser.parse_args()

    katalog = Path(__file__).resolve().parent
    try:
        ustawienia = wczytaj_ustawienia(katalog)
    except BladUstawien as e:
        print(f"Błąd w ustawieniach: {e}", file=sys.stderr)
        return 1

    aplikacja = Aplikacja(ustawienia)
    try:
        serwer = utworz_serwer(aplikacja)
    except OSError as e:
        print(f"Nie mogę uruchomić serwera na porcie {ustawienia.port}: {e}\n"
              "Może LocalMost już działa w innym oknie? Jeśli nie, zmień port w ustawienia.json.",
              file=sys.stderr)
        return 1

    adres = f"http://127.0.0.1:{ustawienia.port}/"
    print(f"LocalMost {WERSJA} działa pod adresem {adres}")
    print(f"Ustawienia: {katalog / 'ustawienia.json'}")
    problem = aplikacja.problem_konfiguracji()
    if problem:
        print("Uwaga: " + problem)
    print("Zamknięcie: Ctrl+C w tym oknie.", flush=True)
    for nazwa in ("SIGTERM", "SIGBREAK"):
        if hasattr(signal, nazwa):
            signal.signal(getattr(signal, nazwa), _przerwij)
    if not argumenty.bez_przegladarki:
        webbrowser.open(adres)
    try:
        serwer.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        print("Zamykanie: zwalniam model…")
        serwer.server_close()
        aplikacja.zamknij()
    return 0


if __name__ == "__main__":
    sys.exit(main())
