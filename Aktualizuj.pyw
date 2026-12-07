"""Aktualizacja LocalMost dwuklikiem, bez okna konsoli Pythona i bez Pythona w zmiennej PATH:
pliki .pyw uruchamia ten sam Python co "Uruchom LocalMost.pyw". Postęp i wynik w osobnym oknie."""

import sys
from pathlib import Path

from localmost.aktualizacja import z_dwukliku

sys.exit(z_dwukliku(Path(__file__).resolve().parent))
