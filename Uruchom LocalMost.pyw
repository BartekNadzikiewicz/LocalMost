"""Starts LocalMost without a console window (double-click). Closing: the "Zamknij aplikację" button on the page.
Messages and errors: logi/localmost.log; a startup error is also shown in a message box."""

import sys
from pathlib import Path

from localmost.start import main

sys.exit(main(Path(__file__).resolve().parent, bez_okna=True))
