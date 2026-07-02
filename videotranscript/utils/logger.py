"""统一日志管理。

特性:
- 控制台输出 + 按天轮转的文件日志;
- GUI 订阅机制: 任意线程产生的日志可实时转发给界面 (订阅回调应线程安全,
  通常用于发出 Qt 信号)。
"""
from __future__ import annotations

import logging
import threading
from logging.handlers import TimedRotatingFileHandler
from typing import Callable

from videotranscript.utils.paths import log_dir

_LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_initialized = False
_lock = threading.Lock()
_subscribers: list[Callable[[str], None]] = []


class _GuiHandler(logging.Handler):
    """将日志转发给所有 GUI 订阅者。"""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
        except Exception:
            return
        for cb in list(_subscribers):
            try:
                cb(msg)
            except Exception:
                pass


def init_logging(level: int = logging.INFO) -> None:
    """初始化全局日志 (幂等)。"""
    global _initialized
    with _lock:
        if _initialized:
            return
        _initialized = True
        root = logging.getLogger()
        root.setLevel(level)

        fmt = logging.Formatter(_LOG_FORMAT, _DATE_FORMAT)

        ch = logging.StreamHandler()
        ch.setFormatter(fmt)
        root.addHandler(ch)

        fh = TimedRotatingFileHandler(
            log_dir() / "app.log", when="midnight", backupCount=7, encoding="utf-8"
        )
        fh.setFormatter(fmt)
        root.addHandler(fh)

        gh = _GuiHandler()
        gh.setFormatter(fmt)
        root.addHandler(gh)


def get_logger(name: str) -> logging.Logger:
    """获取已配置的 logger (首次调用自动初始化)。"""
    if not _initialized:
        init_logging()
    return logging.getLogger(name)


def subscribe(cb: Callable[[str], None]) -> None:
    """订阅实时日志 (回调收到已格式化的整行字符串)。"""
    _subscribers.append(cb)


def unsubscribe(cb: Callable[[str], None]) -> None:
    """取消订阅。"""
    if cb in _subscribers:
        _subscribers.remove(cb)