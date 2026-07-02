"""Windows 下注册 NVIDIA CUDA 运行库 (cuDNN / cuBLAS) DLL 路径。

ctranslate2 的原生库在 Windows 上通过 LoadLibrary 查找 cublas / cudnn,
需同时用 os.add_dll_directory 与 PATH 才能稳定命中。

开发态扫描 site-packages; PyInstaller 打包态扫描资源目录 (sys._MEIPASS)
下的 nvidia 子目录。必须在导入 faster_whisper / ctranslate2 之前调用。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_done = False


def register() -> None:
    """注册 NVIDIA CUDA 运行库目录 (仅 Windows, 幂等)。"""
    global _done
    if _done:
        return
    _done = True
    if os.name != "nt":
        return
    added: list[str] = []

    # 候选根目录: site-packages (开发) + 打包资源目录 (PyInstaller)
    roots: list[Path] = []
    try:
        import site

        roots += [Path(b) for b in site.getsitepackages()]
        roots += [Path(site.getusersitepackages())]
    except Exception:  # noqa: BLE001
        pass
    frozen = getattr(sys, "frozen", False)
    if frozen:
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            roots.append(Path(meipass))

    for base in roots:
        nvidia_root = base / "nvidia"
        if not nvidia_root.is_dir():
            continue
        for sub in nvidia_root.iterdir():
            for cand in (sub / "bin", sub / "lib" / "x64", sub / "Lib" / "x64"):
                if cand.is_dir():
                    p = str(cand)
                    try:
                        os.add_dll_directory(p)
                    except (OSError, FileNotFoundError):
                        pass
                    added.append(p)
    if added:
        os.environ["PATH"] = os.pathsep.join(added) + os.pathsep + os.environ.get("PATH", "")
        print(f"[cuda] 已注册 CUDA 运行库目录: {len(added)} 个", file=sys.stderr)