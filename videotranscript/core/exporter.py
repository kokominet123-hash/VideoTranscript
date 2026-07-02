"""转录结果导出。

采用 "基类 + 注册表" 模式: 新增格式只需继承 BaseExporter 并注册,
无需改动调用方, 满足未来 SRT / VTT / Markdown / Word / PDF 扩展需求。
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict

from videotranscript.core.engine import Segment, TranscribeInfo


class BaseExporter:
    """导出器基类。"""

    name: str = "base"
    ext: str = ".txt"

    def export(
        self, segments: list[Segment], info: TranscribeInfo, output_path: Path
    ) -> Path:
        """将结果写入 output_path, 返回该路径。"""
        raise NotImplementedError

    @staticmethod
    def full_text(segments: list[Segment]) -> str:
        """拼接所有段为纯文本。"""
        return "".join(s.text for s in segments)


class TxtExporter(BaseExporter):
    """纯文本导出 (默认)。仅保留识别后的纯文本。"""

    name = "txt"
    ext = ".txt"

    def export(self, segments, info, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(self.full_text(segments), encoding="utf-8")
        return output_path


class SrtExporter(BaseExporter):
    """SRT 字幕导出 (预留实现)。"""

    name = "srt"
    ext = ".srt"

    @staticmethod
    def _fmt(ts: float) -> str:
        h = int(ts // 3600)
        m = int((ts % 3600) // 60)
        s = ts % 60
        return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")

    def export(self, segments, info, output_path: Path) -> Path:
        lines = []
        for i, seg in enumerate(segments, 1):
            lines.append(str(i))
            lines.append(f"{self._fmt(seg.start)} --> {self._fmt(seg.end)}")
            lines.append(seg.text)
            lines.append("")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path


class VttExporter(BaseExporter):
    """WebVTT 字幕导出 (预留实现)。"""

    name = "vtt"
    ext = ".vtt"

    @staticmethod
    def _fmt(ts: float) -> str:
        h = int(ts // 3600)
        m = int((ts % 3600) // 60)
        s = ts % 60
        return f"{h:02d}:{m:02d}:{s:06.3f}"

    def export(self, segments, info, output_path: Path) -> Path:
        lines = ["WEBVTT", ""]
        for seg in segments:
            lines.append(f"{self._fmt(seg.start)} --> {self._fmt(seg.end)}")
            lines.append(seg.text)
            lines.append("")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path


class MarkdownExporter(BaseExporter):
    """Markdown 导出 (预留实现)。"""

    name = "markdown"
    ext = ".md"

    def export(self, segments, info, output_path: Path) -> Path:
        lines = [f"# 转录文本", ""]
        lines.append(f"- 语言: {info.language} ({info.language_probability:.1%})")
        lines.append(f"- 时长: {info.duration:.1f}s")
        lines.append("")
        lines.append(self.full_text(segments))
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path


# ---- 注册表 --------------------------------------------------------------- #
_REGISTRY: Dict[str, BaseExporter] = {}


def register(name: str, exporter: BaseExporter) -> None:
    _REGISTRY[name.lower()] = exporter


def get_exporter(name: str = "txt") -> BaseExporter:
    """按名称获取导出器; 未知名称回退到 txt。"""
    return _REGISTRY.get(name.lower(), _REGISTRY["txt"])


def available_formats() -> list[str]:
    return list(_REGISTRY.keys())


# 注册内置导出器
for _exp in (TxtExporter(), SrtExporter(), VttExporter(), MarkdownExporter()):
    register(_exp.name, _exp)