@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "HF_ENDPOINT=https://hf-mirror.com"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

if not exist "ffmpeg\bin\ffmpeg.exe" (
    echo 首次运行, 正在下载内置 FFmpeg ...
    "%PY%" scripts\download_ffmpeg.py
)

if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" "run.py"
) else (
    start "" pythonw "run.py"
)