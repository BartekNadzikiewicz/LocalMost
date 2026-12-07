@echo off
rem Aktualizacja LocalMost (folder pobrany przez git clone).
cd /d "%~dp0"
python aktualizuj.py
echo.
pause
