@echo off
rem yt-dlp 图形界面一键启动脚本（Windows）
cd /d "%~dp0"
py -3 -m yt_dlp_gui
if errorlevel 1 (
    echo.
    echo 启动失败，请确认已安装 Python 3.11+ 且执行过 pip install yt-dlp
    pause
)
