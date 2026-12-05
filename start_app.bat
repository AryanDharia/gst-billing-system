@echo off
cd /d "%~dp0"
title GST Billing Application

echo ===================================================
echo        Starting GST Billing Application
echo ===================================================
echo.
echo URL: http://127.0.0.1:5000
echo Opening default web browser...
echo.

:: Automatically open default browser after 2 seconds
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:5000"

:: Start the Flask application
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" run.py
) else (
    python run.py
)

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Application stopped with an error.
    pause
)
