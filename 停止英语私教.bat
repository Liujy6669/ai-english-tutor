@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo Stopping AI English tutor...
taskkill /F /IM "AI英语私教.exe" >nul 2>&1

for %%p in (8765 8766 8767 8768 8769 8770 8771 8772 8773 8774 8775) do (
  for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":%%p " ^| findstr LISTENING') do taskkill /F /PID %%a >nul 2>&1
)

echo Stopped. The model API is left running.
