"""Updates a LocalMost downloaded with git clone: python aktualizuj.py (or a double-click
on Aktualizuj.pyw or Aktualizuj.bat). --czekaj: waits for Enter at the end so that the window does not close."""

import sys
from pathlib import Path

from localmost.aktualizacja import aktualizuj

if __name__ == "__main__":
    kod = aktualizuj(Path(__file__).resolve().parent, print)
    if "--czekaj" in sys.argv[1:]:
        input("\nNaciśnij Enter, aby zamknąć to okno.")
    sys.exit(kod)
