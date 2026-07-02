"""FFmpeg 检测与音频提取。

优先使用内置 FFmpeg (项目根 ffmpeg\\bin\\ffmpeg.exe), 其次系统 PATH。
音频被提取为 16kHz 单声道 PCM wav, 供 Faster-Whisper 直接转录;
这样既能实时输出 FFmpeg 日志, 又符合 "提取音频 -> 开始识别" 的状态流程。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Optional

from videotranscript.utils import paths
from videotranscript.utils.logger import get_logger

_log = get_logger(__name__)

_FFMPEG_EXE = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
_FFPROBE_EXE = "ffprobe.exe" if os.name == "nt" else "ffprobe"
_TIME_RE = re.compile(r"time=(\d{1,2}):(\d{2}):(\d{2}(?:\.\d+)?)")


def _no_window_flag() -> int:
    """Windows 下隐藏子进程控制台窗口。"""
    return 0x08000000 if os.name == "nt" else 0


def find_ffmpeg() -> Optional[str]:
    """查找 ffmpeg: exe 同级内置目录 -> 打包资源目录 -> 系统 PATH。"""
    bundled = paths.ffmpeg_bin_dir() / _FFMPEG_EXE
    if bundled.is_file():
        return str(bundled)
    packed = paths.bundle_dir() / "ffmpeg" / "bin" / _FFMPEG_EXE
    if packed.is_file():
        return str(packed)
    return shutil.which("ffmpeg") or shutil.which(_FFMPEG_EXE)


def find_ffprobe() -> Optional[str]:
    """查找 ffprobe: exe 同级内置目录 -> 打包资源目录 -> 系统 PATH。"""
    bundled = paths.ffmpeg_bin_dir() / _FFPROBE_EXE
    if bundled.is_file():
        return str(bundled)
    packed = paths.bundle_dir() / "ffmpeg" / "bin" / _FFPROBE_EXE
    if packed.is_file():
        return str(packed)
    return shutil.which("ffprobe") or shutil.which(_FFPROBE_EXE)


def is_available() -> bool:
    """FFmpeg 是否可用。"""
    return find_ffmpeg() is not None


def ensure_available() -> str:
    """返回 ffmpeg 路径; 不存在时抛出 RuntimeError (由调用方捕获并提示用户)。"""
    exe = find_ffmpeg()
    if not exe:
        raise RuntimeError(
            "未找到 FFmpeg。请将 ffmpeg.exe 放入 ffmpeg\\bin 目录, "
            "或安装 FFmpeg 并将其加入系统 PATH。"
        )
    return exe


def get_duration(media_path: str) -> Optional[float]:
    """通过 ffprobe 获取媒体时长 (秒); 失败返回 None。"""
    exe = find_ffprobe()
    if not exe:
        return None
    try:
        result = subprocess.run(
            [
                exe, "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                media_path,
            ],
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=_no_window_flag(),
        )
        if result.returncode == 0:
            return float(result.stdout.strip())
    except (ValueError, subprocess.SubprocessError):
        pass
    return None


def extract_audio(
    media_path: str,
    output_wav: str,
    on_output: Optional[Callable[[str], None]] = None,
    on_progress: Optional[Callable[[float], None]] = None,
    duration: Optional[float] = None,
) -> str:
    """提取音频为 16kHz 单声道 wav。

    Args:
        media_path: 输入视频/音频路径。
        output_wav: 输出 wav 路径。
        on_output: FFmpeg 每行输出的回调 (用于实时日志)。
        on_progress: 提取进度回调 0~1 (需提供 duration)。
        duration: 媒体时长 (秒), 用于进度计算。

    Returns:
        output_wav 路径。

    Raises:
        RuntimeError: FFmpeg 不存在或提取失败。
    """
    ffmpeg = ensure_available()
    cmd = [
        ffmpeg, "-y", "-i", media_path,
        "-vn", "-ac", "1", "-ar", "16000",
        "-f", "wav", output_wav,
    ]
    _log.info(f"FFmpeg 提取音频: {Path(media_path).name} -> wav")
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_no_window_flag(),
            bufsize=1,
        )
    except OSError as e:
        raise RuntimeError(f"启动 FFmpeg 失败: {e}") from e

    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.rstrip()
        if not line:
            continue
        if on_output:
            on_output(line)
        if on_progress and duration and duration > 0:
            m = _TIME_RE.search(line)
            if m:
                cur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
                on_progress(min(cur / duration, 0.999))

    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg 提取失败 (返回码 {ret})")
    if not Path(output_wav).is_file():
        raise RuntimeError("FFmpeg 未生成输出文件, 可能媒体损坏或无音轨")
    _log.info("音频提取完成")
    return output_wav