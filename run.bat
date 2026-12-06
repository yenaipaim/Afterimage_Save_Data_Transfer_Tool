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

rem Prefer a packaged exe: no Python needed on the user machine.
if exist "%~dp0BKGame.exe" goto exe_here
if exist "%~dp0dist\BKGame.exe" goto exe_dist

where python >nul 2>nul
if not errorlevel 1 goto runpy
where py >nul 2>nul
if not errorlevel 1 goto runpy_launcher
echo.
echo  BKGame.exe is missing and Python 3 is not in PATH.
echo  Either put BKGame.exe next to this file, or install Python 3.9+.
echo.
pause
exit /b 1

:exe_here
"%~dp0BKGame.exe" %*
set "RC=%ERRORLEVEL%"
goto done

:exe_dist
"%~dp0dist\BKGame.exe" %*
set "RC=%ERRORLEVEL%"
goto done

:runpy_launcher
py -3 main.py %*
set "RC=%ERRORLEVEL%"
goto done

:runpy
python main.py %*
set "RC=%ERRORLEVEL%"

:done
echo.
pause
exit /b %RC%
