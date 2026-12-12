@echo off
rem Updates LocalMost (a folder downloaded with git clone).
rem First the py program (added by the Python installer), then python from the PATH variable.
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 aktualizuj.py
    goto koniec
)
where python >nul 2>nul
if not errorlevel 1 (
    python aktualizuj.py
    goto koniec
)
echo Nie znaleziono Pythona: ani polecenia py, ani python.
echo Zainstaluj Python ze strony https://www.python.org/downloads/
:koniec
echo.
pause
