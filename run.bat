@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found on PATH.
    exit /b 1
)

rem python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

python -m fred_desk
exit /b %ERRORLEVEL%
