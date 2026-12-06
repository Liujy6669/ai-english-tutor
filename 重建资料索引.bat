@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo Rebuilding knowledge index from English materials...
echo (Run this once after adding or changing files; about 1-2 minutes)
echo.
".venv\Scripts\python.exe" build_index.py
echo.
echo Building word bank for the vocab quiz...
".venv\Scripts\python.exe" build_wordbank.py
echo.
echo Building rare-sense bank for the rare-sense quiz...
".venv\Scripts\python.exe" build_rare.py
echo.
echo Building translation bank for the translation lab...
".venv\Scripts\python.exe" build_translation.py
echo.
echo Done. Restart the tutor window if it is open.
pause
