"""插件系统 (预留接口)。

未来扩展 (SRT / VTT / Markdown / Word / PDF 导出, AI 总结 / 润色 / 分段 /
去口头禅, 多模型切换等) 可通过实现 PluginBase 并注册到 PluginManager 接入,
无需改动核心流程。
"""
from __future__ import annotations

from typing import Protocol


class PluginBase(Protocol):
    """插件协议 (预留)。"""

    name: str

    def initialize(self) -> None: ...


_REGISTRY: dict[str, PluginBase] = {}


def register(plugin: PluginBase) -> None:
    """注册插件。"""
    _REGISTRY[getattr(plugin, "name", str(id(plugin)))] = plugin


def get(name: str) -> PluginBase | None:
    return _REGISTRY.get(name)


def all_plugins() -> list[str]:
    return list(_REGISTRY.keys())