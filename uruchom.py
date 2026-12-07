"""Start LocalMost z oknem konsoli: python uruchom.py
Bez okna konsoli: dwuklik na pliku "Uruchom LocalMost.pyw"."""

import argparse
import sys
from pathlib import Path

from localmost.start import main

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LocalMost: rozmowa z modelem na własnym komputerze.")
    parser.add_argument("--bez-przegladarki", action="store_true",
                        help="nie otwieraj przeglądarki po starcie")
    argumenty = parser.parse_args()
    sys.exit(main(Path(__file__).resolve().parent, bez_okna=False,
                  otworz_przegladarke=not argumenty.bez_przegladarki))
