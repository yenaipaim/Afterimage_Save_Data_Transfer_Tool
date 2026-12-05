@echo off
chcp 65001 >nul
title BKGame - 心渊梦境 存档转换
echo.
echo   心渊梦境 手机存档 -^> 电脑存档
echo.
echo   [1] 打开界面（推荐，浏览器里拖入备份）
echo   [2] 命令行（拖入备份路径直接转换）
echo.
set /p MODE=选 1 或 2 再回车，直接回车 = 1:
if "%MODE%"=="2" goto cli
python "%~dp0main.py" --ui
goto end

:cli
set /p SRC=来源路径: 
python "%~dp0main.py" "%SRC%"
pause

:end
