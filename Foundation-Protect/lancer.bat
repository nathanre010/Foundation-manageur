@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
    echo Python Launcher introuvable. Installez Python 3.12 ou superieur.
    pause
    exit /b 1
)

py -3.12 launch.py
if errorlevel 1 (
    echo Foundation Protect s'est arrete avec une erreur.
    pause
    exit /b 1
)

set "BOT_EXIT_CODE=%ERRORLEVEL%"
echo Foundation Protect est arrete (code %BOT_EXIT_CODE%).
pause
exit /b %BOT_EXIT_CODE%
