"""FFmpeg 下载脚本 (轻量化仓库方案)。

仓库不内置 FFmpeg 二进制 (各约 97MB), 首次使用前运行本脚本下载:
    python scripts/download_ffmpeg.py

下载 ffmpeg.exe / ffprobe.exe 到 项目根/ffmpeg/bin/。
- 幂等: 目标已存在则跳过, 加 --force 强制重下;
- 仅使用标准库, 无需安装任何依赖;
- 主源 gyan.dev, 失败自动回退 BtbN。
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

# 项目根 = scripts/ 的父目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent
TARGET_DIR = PROJECT_ROOT / "ffmpeg" / "bin"

SOURCES = [
    "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
    "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip",
]
NEEDED = {"ffmpeg.exe", "ffprobe.exe"}


def download(url: str, dest: Path) -> bool:
    """下载 url 到 dest, 带进度。成功返回 True。"""
    print(f"  下载: {url}")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            total = int(resp.headers.get("Content-Length", 0))
            got = 0
            with open(dest, "wb") as f:
                while True:
                    chunk = resp.read(1024 * 256)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    if total:
                        pct = got * 100 // total
                        print(f"\r  {got // 1024} KB / {total // 1024} KB ({pct}%)", end="", flush=True)
            print()
        return True
    except Exception as e:  # noqa: BLE001
        print(f"\n  下载失败: {e}")
        if dest.exists():
            dest.unlink(missing_ok=True)
        return False


def extract(zip_path: Path) -> bool:
    """从 zip 提取 ffmpeg.exe / ffprobe.exe 到 TARGET_DIR。"""
    TARGET_DIR.mkdir(parents=True, exist_ok=True)
    found: dict[str, str] = {}
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            name = os.path.basename(info.filename)
            if name in NEEDED and name not in found:
                found[name] = info.filename
        for exe, member in found.items():
            with z.open(member) as src, open(TARGET_DIR / exe, "wb") as dst:
                shutil.copyfileobj(src, dst)
            print(f"  解压: {exe} -> {TARGET_DIR / exe}")
    missing = NEEDED - set(found)
    if missing:
        print(f"  压缩包内未找到: {missing}")
        return False
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="下载内置 FFmpeg (ffmpeg.exe / ffprobe.exe)")
    ap.add_argument("--force", action="store_true", help="即使已存在也重新下载")
    args = ap.parse_args()

    existing = {exe for exe in NEEDED if (TARGET_DIR / exe).is_file()}
    if existing and not args.force:
        print(f"FFmpeg 已存在, 跳过下载: {sorted(existing)}")
        print(f"  位置: {TARGET_DIR}")
        print("  如需重下, 加 --force")
        return 0

    print(f"目标目录: {TARGET_DIR}")
    with tempfile.TemporaryDirectory(prefix="ffdl_") as tmp:
        zip_path = Path(tmp) / "ffmpeg.zip"
        for url in SOURCES:
            if download(url, zip_path):
                print("  解压中...")
                if extract(zip_path):
                    print("FFmpeg 下载完成。")
                    return 0
            print("  尝试下一个源...")
        print("所有下载源均失败, 请检查网络或手动下载 ffmpeg.exe / ffprobe.exe 到 ffmpeg/bin/")
        return 1


if __name__ == "__main__":
    sys.exit(main())