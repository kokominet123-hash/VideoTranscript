"""设备 / 计算类型检测, GPU 信息获取。

所有 GPU 探测均通过 CTranslate2 + nvidia-smi 子进程完成, 不引入额外依赖。
"""
from __future__ import annotations

import subprocess
from typing import Optional

from videotranscript.utils import cuda_setup
from videotranscript.utils.logger import get_logger

_log = get_logger(__name__)


def cuda_available() -> bool:
    """检测 CUDA 是否可用 (CTranslate2 能否枚举到 GPU 设备)。"""
    cuda_setup.register()
    try:
        import ctranslate2

        n = ctranslate2.get_cuda_device_count()
        return bool(n and n > 0)
    except Exception as e:  # noqa: BLE001
        _log.debug(f"CUDA 探测失败: {e}")
        return False


def detect_device(preference: str = "auto") -> str:
    """根据用户偏好解析实际设备 ('cuda' 或 'cpu')。"""
    pref = (preference or "auto").lower()
    if pref == "cpu":
        return "cpu"
    if pref == "gpu":
        if cuda_available():
            return "cuda"
        _log.warning("用户指定 GPU 但 CUDA 不可用, 自动回退到 CPU")
        return "cpu"
    # auto
    return "cuda" if cuda_available() else "cpu"


def detect_compute_type(device: str, preference: str = "auto") -> str:
    """根据设备与用户偏好解析 compute_type。

    auto 策略: cuda -> float16, cpu -> int8。
    若 cuda 下 float16 加载失败, 由引擎层负责降级。
    """
    pref = (preference or "auto").lower()
    if pref != "auto":
        return pref
    return "float16" if device == "cuda" else "int8"


def get_gpu_info() -> dict:
    """返回 GPU 信息字典。

    keys: available, name, driver_version, cuda_count。
    name 形如 'NVIDIA GeForce RTX 4060'。
    """
    info = {
        "available": cuda_available(),
        "name": None,
        "driver_version": None,
        "cuda_count": 0,
    }
    try:
        import ctranslate2

        info["cuda_count"] = ctranslate2.get_cuda_device_count()
    except Exception:  # noqa: BLE001
        pass

    name = _query_nvidia_smi()
    if name:
        parts = [p.strip() for p in name.split(",")]
        if parts:
            info["name"] = parts[0]
        if len(parts) > 1:
            info["driver_version"] = parts[1]
    return info


def _query_nvidia_smi() -> Optional[str]:
    """通过 nvidia-smi 查询 GPU 名称与驱动版本 (无 GPU 时返回 None)。"""
    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,driver_version",
                "--format=csv,noheader",
            ],
            capture_output=True,
            text=True,
            timeout=8,
            creationflags=_no_window_flag(),
        )
        if result.returncode == 0:
            line = result.stdout.strip().splitlines()
            return line[0] if line else None
    except FileNotFoundError:
        _log.debug("未找到 nvidia-smi (可能无 NVIDIA 驱动)")
    except Exception as e:  # noqa: BLE001
        _log.debug(f"nvidia-smi 查询失败: {e}")
    return None


def _no_window_flag() -> int:
    """Windows 下隐藏子进程控制台窗口的创建标志。"""
    if _is_windows():
        return 0x08000000  # CREATE_NO_WINDOW
    return 0


def _is_windows() -> bool:
    import os

    return os.name == "nt"