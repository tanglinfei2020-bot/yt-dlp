@echo off
rem Launcher for yt-dlp GUI (Windows)
cd /d "%~dp0"
py -3 -m yt_dlp_gui
if errorlevel 1 (
    echo.
    echo Failed to start. Please make sure Python 3.11+ is installed and run: pip install yt-dlp
    pause
)
