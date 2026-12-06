@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set DIST=dist\AI英语私教

if not exist ".venv\Scripts\python.exe" (
  echo [ERROR] .venv not found. See README.md
  pause
  exit /b 1
)

echo.
echo   Building native desktop AI English Tutor...
echo   Model API is NOT bundled; the app connects to config.json / settings.
echo.

".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --windowed --name "AI英语私教" --hidden-import server --hidden-import rank_bm25 --hidden-import multipart --hidden-import python_multipart --collect-data jieba --collect-submodules uvicorn run_desktop.py
if errorlevel 1 goto fail

if exist "%DIST%\kb" rmdir /s /q "%DIST%\kb"
xcopy "kb" "%DIST%\kb" /E /I /Y >nul
copy /Y "config.json" "%DIST%\config.json" >nul
copy /Y "README.md" "%DIST%\README.md" >nul
copy /Y "API.md" "%DIST%\API.md" >nul
copy /Y "停止英语私教.bat" "%DIST%\停止英语私教.bat" >nul
if not exist "%DIST%\data" mkdir "%DIST%\data"
if not exist "%DIST%\logs" mkdir "%DIST%\logs"

> "%DIST%\启动英语私教.bat" echo @echo off
>> "%DIST%\启动英语私教.bat" echo chcp 65001 ^>nul
>> "%DIST%\启动英语私教.bat" echo cd /d "%%~dp0"
>> "%DIST%\启动英语私教.bat" echo start "" "AI英语私教.exe"

echo.
echo   Done: %DIST%\AI英语私教.exe
echo   Double-click the exe or 启动英语私教.bat.
echo.
pause
exit /b 0

:fail
echo.
echo   Build failed. See the PyInstaller output above.
pause
exit /b 1