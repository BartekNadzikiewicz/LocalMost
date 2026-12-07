"""Start LocalMost bez okna konsoli (dwuklik). Zamykanie: przycisk "Zamknij aplikację" na stronie.
Komunikaty i błędy: logi/localmost.log; błąd startu pokazuje się też w oknie komunikatu."""

import sys
from pathlib import Path

from localmost.start import main

sys.exit(main(Path(__file__).resolve().parent, bez_okna=True))
