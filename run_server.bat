@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
if not exist "logs" mkdir "logs"
".venv\Scripts\python.exe" server.py >> "logs\app.log" 2>&1
