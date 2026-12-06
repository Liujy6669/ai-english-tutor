@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\pythonw.exe" (
  echo [ERROR] .venv not found. See README.md
  pause
  exit /b 1
)

start "" ".venv\Scripts\pythonw.exe" "run_desktop.py"
exit /b 0