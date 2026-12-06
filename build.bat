@echo off
rem Build a single-file BKGame.exe with PyInstaller.
rem ASCII only, same reason as run.bat.
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
title BKGame build
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python 3 not found in PATH.
  pause
  exit /b 1
)

python -c "import PyInstaller" >nul 2>nul
if errorlevel 1 (
  echo PyInstaller is not installed. Run:  python -m pip install pyinstaller
  pause
  exit /b 1
)

python -m PyInstaller --noconfirm --clean --onefile --name BKGame ^
  --add-data "bkgame/web;bkgame/web" --exclude-module tkinter main.py
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
  echo.
  echo Build failed.
  pause
  exit /b %RC%
)

echo.
echo Built: dist\BKGame.exe
echo Copy it next to run.bat to ship a no-Python version.
pause
exit /b 0
