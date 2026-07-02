@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo === VideoTranscript PyInstaller 打包 ===
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

echo [1/4] 检查内置 FFmpeg ...
if not exist "ffmpeg\bin\ffmpeg.exe" (
    echo     未找到, 自动下载 ...
    "%PY%" scripts\download_ffmpeg.py
    if errorlevel 1 (
        echo     FFmpeg 下载失败, 请检查网络后重试。
        pause
        exit /b 1
    )
) else (
    echo     已存在, 跳过。
)

echo [2/4] 安装 PyInstaller ...
"%PY%" -m pip install pyinstaller

echo [3/4] 打包 (onedir, 含 CUDA 与 FFmpeg) ...
"%PY%" -m PyInstaller VideoTranscript.spec --noconfirm --clean

echo [4/4] 完成。输出目录: dist\VideoTranscript
echo 双击 dist\VideoTranscript\VideoTranscript.exe 即可运行。
pause