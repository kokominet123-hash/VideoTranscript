# -*- mode: python ; coding: utf-8 -*-
"""VideoTranscript PyInstaller 打包配置。

用法:
    pyinstaller VideoTranscript.spec --noconfirm --clean
或双击 build.bat。

产物: dist\\VideoTranscript\\VideoTranscript.exe (onedir, 无控制台 GUI)。
FFmpeg 与 CUDA 运行库随包附带, 实现开箱即用。
"""
from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = []

# 收集重型第三方包的全部资源 / 动态库 / 隐式导入
for pkg in ("faster_whisper", "ctranslate2", "av", "PySide6", "shiboken6", "nvidia"):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception as e:  # noqa: BLE001
        print(f"[spec] collect_all({pkg}) 跳过: {e}")

# 内置 FFmpeg (随包分发, 无需用户安装)
datas += [("ffmpeg/bin", "ffmpeg/bin")]

a = Analysis(
    ["run.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        "matplotlib", "notebook", "jupyter", "IPython", "pytest",
        "tkinter", "unittest", "pydoc",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="VideoTranscript",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # GUI 程序, 不显示控制台
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="VideoTranscript",
)