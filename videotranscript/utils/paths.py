"""路径解析模块: 统一管理应用所有路径 (配置、日志、模型缓存、FFmpeg、输出)。

打包 (PyInstaller) 与开发环境均兼容:
- 打包后, 根目录 = 可执行文件所在目录;
- 开发时, 根目录 = 项目根目录。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen() -> bool:
    """是否运行于 PyInstaller 打包环境。"""
    return getattr(sys, "frozen", False)


def app_root() -> Path:
    """应用根目录。

    打包后返回可执行文件所在目录; 开发时返回项目根目录
    (videotranscript/utils/paths.py 上溯两级)。
    """
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def package_dir() -> Path:
    """videotranscript 包目录。"""
    return Path(__file__).resolve().parents[1]


def bundle_dir() -> Path:
    """只读资源目录。

    PyInstaller 打包后返回 sys._MEIPASS (解压后的临时资源目录);
    开发时返回包目录。用于查找随程序打包的 FFmpeg 等资源。
    """
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return package_dir()


def data_dir() -> Path:
    """用户数据目录 (配置 / 日志 / 模型缓存)。"""
    root = app_root()
    d = root / "appdata"
    d.mkdir(parents=True, exist_ok=True)
    return d


def config_path() -> Path:
    """settings.json 路径。"""
    return data_dir() / "settings.json"


def log_dir() -> Path:
    """日志目录。"""
    d = data_dir() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def model_cache_dir() -> Path:
    """Whisper 模型缓存目录。"""
    d = data_dir() / "models"
    d.mkdir(parents=True, exist_ok=True)
    return d


def ffmpeg_bin_dir() -> Path:
    """内置 FFmpeg bin 目录 (用户可将 ffmpeg.exe 放入此处)。"""
    return app_root() / "ffmpeg" / "bin"


def default_output_dir() -> Path:
    """默认输出目录。"""
    d = app_root() / "output"
    d.mkdir(parents=True, exist_ok=True)
    return d