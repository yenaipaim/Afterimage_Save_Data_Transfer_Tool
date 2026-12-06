@echo off
rem ASCII only on purpose: cmd.exe miscounts its file pointer when a .bat
rem mixes a codepage switch with non-ASCII bytes, which shreds later lines.
rem All Chinese UI text lives in Python (UTF-8 console), not here.
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
set PYTHONDONTWRITEBYTECODE=1
title BKGame
cd /d "%~dp0"

where python >nul 2>nul
if not errorlevel 1 goto runpy
where py >nul 2>nul
if not errorlevel 1 goto runpy_launcher
echo Python 3 not found in PATH. Install Python 3.9+ and try again.
pause
exit /b 1

:runpy_launcher
py -3 main.py
set "RC=%ERRORLEVEL%"
goto done

:runpy
python main.py
set "RC=%ERRORLEVEL%"

:done
echo.
pause
exit /b %RC%
