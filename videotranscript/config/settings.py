"""统一配置管理。

AppConfig 集中存放所有可调参数, 支持从 JSON 持久化加载 / 保存。
GUI 下拉选项常量也在此定义, 供设置面板复用。
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from videotranscript.utils.paths import config_path, default_output_dir

# ---- 可选项常量 (供 GUI 复用) ---------------------------------------------- #
MODEL_OPTIONS = ["tiny", "base", "small", "medium", "large-v3", "distil-large-v3"]
DEVICE_OPTIONS = ["auto", "gpu", "cpu"]
COMPUTE_OPTIONS = ["auto", "float16", "int8_float16", "int8", "float32"]
LANGUAGE_OPTIONS = ["auto", "zh", "en", "ja", "ko", "fr", "de", "es", "ru", "it", "pt"]

# 模型友好显示名 -> 内部名映射
MODEL_DISPLAY = {
    "Tiny": "tiny",
    "Base": "base",
    "Small": "small",
    "Medium": "medium",
    "Large-v3": "large-v3",
    "Distil-Large-v3": "distil-large-v3",
}
DEVICE_DISPLAY = {"Auto": "auto", "GPU": "gpu", "CPU": "cpu"}
COMPUTE_DISPLAY = {
    "Auto": "auto",
    "float16": "float16",
    "int8_float16": "int8_float16",
    "int8": "int8",
    "float32": "float32",
}


@dataclass
class AppConfig:
    """应用配置 (所有字段均有默认值, 开箱即用)。"""

    # Whisper 模型
    model: str = "large-v3"
    device: str = "auto"  # auto / gpu / cpu
    compute_type: str = "auto"  # auto / float16 / int8_float16 / int8 / float32
    language: str = "zh"  # auto / zh / en / ja ...
    beam_size: int = 5
    vad_filter: bool = True
    cpu_threads: int = 0  # 0 = 自动

    # 输出
    output_dir: str = ""  # 空 = 使用默认输出目录
    open_output_after_done: bool = False

    # 界面
    log_font_size: int = 9

    def resolved_output_dir(self) -> Path:
        """返回实际输出目录 Path (空则用默认)。"""
        p = Path(self.output_dir) if self.output_dir else default_output_dir()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @classmethod
    def load(cls) -> "AppConfig":
        """从 settings.json 加载配置; 文件缺失或损坏时返回默认配置。"""
        p = config_path()
        if not p.exists():
            return cls()
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return cls()
            known = {f.name for f in fields(cls)}
            filtered = {k: v for k, v in data.items() if k in known}
            return cls(**filtered)
        except Exception:
            return cls()

    def save(self) -> None:
        """保存配置到 settings.json。"""
        p = config_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8"
        )