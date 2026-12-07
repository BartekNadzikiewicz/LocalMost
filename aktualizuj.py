"""Aktualizacja LocalMost pobranego przez git clone: python aktualizuj.py (albo dwuklik
na Aktualizuj.pyw lub Aktualizuj.bat). --czekaj: na końcu czeka na Enter, żeby okno się nie zamknęło."""

import sys
from pathlib import Path

from localmost.aktualizacja import aktualizuj

if __name__ == "__main__":
    kod = aktualizuj(Path(__file__).resolve().parent, print)
    if "--czekaj" in sys.argv[1:]:
        input("\nNaciśnij Enter, aby zamknąć to okno.")
    sys.exit(kod)
