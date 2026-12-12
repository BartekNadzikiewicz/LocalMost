"""Updates LocalMost with a double-click, without a Python console window and without Python in the PATH variable:
.pyw files are run by the same Python as "Uruchom LocalMost.pyw". Progress and result are shown in a separate window."""

import sys
from pathlib import Path

from localmost.aktualizacja import z_dwukliku

sys.exit(z_dwukliku(Path(__file__).resolve().parent))
