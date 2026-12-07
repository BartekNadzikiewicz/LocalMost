@echo off
rem Aktualizacja LocalMost (folder pobrany przez git clone).
rem Najpierw program py (dodaje go instalator Pythona), potem python ze zmiennej PATH.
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
