"""Aktualizacja LocalMost pobranego przez git clone: python aktualizuj.py (albo dwuklik na Aktualizuj.bat)."""

import sys
from pathlib import Path

from localmost.aktualizacja import aktualizuj

if __name__ == "__main__":
    sys.exit(aktualizuj(Path(__file__).resolve().parent, print))
