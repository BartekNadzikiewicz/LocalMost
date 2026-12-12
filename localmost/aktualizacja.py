"""Updating an application downloaded with git clone: git pull from the repository it was cloned from.

User files (conversations, settings, logs) are not part of the repository (.gitignore),
so updating does not change them.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .start import dziala_juz

_WERSJA = re.compile(r'WERSJA\s*=\s*"([^"]+)"')


def _wersja(katalog):
    try:
        tekst = (katalog / "localmost" / "__init__.py").read_text(encoding="utf-8")
    except OSError:
        return "?"
    m = _WERSJA.search(tekst)
    return m.group(1) if m else "?"


def _port(katalog):
    try:
        dane = json.loads((katalog / "ustawienia.json").read_text(encoding="utf-8"))
        return int(dane.get("port", 8765))
    except (OSError, ValueError, TypeError, AttributeError):
        return 8765


def _git(katalog, *argumenty):
    # no flashing console window when the update runs from pythonw (double-click on .pyw)
    flagi = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    return subprocess.run(["git", "-C", str(katalog), *argumenty], capture_output=True,
                          text=True, encoding="utf-8", errors="replace", creationflags=flagi)


def aktualizuj(katalog, pisz):
    """Returns 0 after an update or when the latest version is already installed, 1 on a problem."""
    if shutil.which("git") is None:
        pisz("Nie znaleziono programu git. Zainstaluj Git for Windows ze strony "
             "https://git-scm.com/install/windows i uruchom aktualizację ponownie.")
        return 1
    if not (katalog / ".git").exists():
        pisz("Ten folder nie został pobrany przez git clone (np. pochodzi z pliku ZIP), więc nie da się "
             "go zaktualizować automatycznie. Instrukcja przejścia na git clone jest w README.md, "
             "w części „Aktualizacja”.")
        return 1
    if dziala_juz(_port(katalog)):
        pisz("LocalMost jest uruchomiony. Zamknij aplikację przyciskiem „Zamknij aplikację” "
             "i uruchom aktualizację ponownie.")
        return 1

    stara = _wersja(katalog)
    pisz(f"Bieżąca wersja: {stara}. Sprawdzam, czy jest nowsza…")
    wynik = _git(katalog, "pull", "--ff-only")
    if wynik.returncode != 0:
        szczegoly = (wynik.stderr or wynik.stdout).strip()
        pisz("Aktualizacja się nie udała. Komunikat programu git:\n" + szczegoly)
        if "overwritten" in szczegoly or "nadpisane" in szczegoly:
            pisz("\nW folderze są zmienione pliki aplikacji, które aktualizacja musiałaby nadpisać. "
                 "Twoje rozmowy i ustawienia są bezpieczne, bo nie należą do aplikacji. Lista "
                 "zmienionych plików: polecenie git status w tym folderze.")
        elif "resolve host" in szczegoly or "Could not" in szczegoly or "unable to access" in szczegoly:
            pisz("\nSprawdź połączenie z internetem.")
        return 1
    nowa = _wersja(katalog)
    if nowa == stara:
        pisz(f"Masz najnowszą wersję ({stara}).")
    else:
        pisz(f"Zaktualizowano z wersji {stara} do {nowa}. Zmiany opisuje plik CHANGELOG.md.")
    return 0


def _windows():
    return os.name == "nt"


def _okno(tekst, blad):
    if not _windows():
        return
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, tekst, "LocalMost: aktualizacja", 0x10 if blad else 0x40)


def z_dwukliku(katalog):
    """Double-click on Aktualizuj.pyw: Python is started through the .pyw file association, so it does not
    have to be in the PATH variable. pythonw has no console, so the update runs in a new console window
    through python.exe from the same folder; without python.exe the result is shown in a message box."""
    python = Path(sys.executable).with_name("python.exe")
    if _windows() and python.is_file():
        subprocess.Popen([str(python), str(katalog / "aktualizuj.py"), "--czekaj"], cwd=str(katalog),
                         creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10))
        return 0
    komunikaty = []
    kod = aktualizuj(katalog, komunikaty.append)
    _okno("\n".join(komunikaty), blad=kod != 0)
    return kod
