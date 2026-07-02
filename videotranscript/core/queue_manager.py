"""任务队列管理。

职责: 维护待处理任务列表, 提供暂停 / 继续 / 停止当前 / 停止全部控制。
不包含具体转录逻辑 (由 transcriber.TranscriptionRunner 负责),
也不依赖 GUI, 便于单元测试与复用。

控制语义:
- pause:  暂停队列 (当前任务继续完成, 之后不再开始新任务);
- resume: 继续队列;
- stop_current: 中止当前任务, 跳到下一个;
- stop_all: 中止当前任务并放弃剩余队列。
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Task:
    """单个转写任务。"""

    path: Path

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def stem(self) -> str:
        return self.path.stem


class QueueManager:
    """转写任务队列 + 控制。"""

    def __init__(self) -> None:
        self.tasks: list[Task] = []
        self._lock = threading.Lock()
        # 暂停: set=运行, clear=暂停
        self._pause = threading.Event()
        self._pause.set()
        # 停止标志
        self._stop_all = threading.Event()
        self._stop_current = threading.Event()
        # 当前任务的取消信号 (供 ffmpeg / whisper 中断)
        self._current_cancel = threading.Event()
        self._running = False

    # ---- 队列操作 ------------------------------------------------------- #
    def add_paths(self, paths: Iterable[str | Path]) -> int:
        """添加文件路径 (自动去重), 返回新增数量。"""
        added = 0
        existing = {str(t.path) for t in self.tasks}
        with self._lock:
            for p in paths:
                task = Task(Path(p))
                key = str(task.path)
                if key in existing:
                    continue
                self.tasks.append(task)
                existing.add(key)
                added += 1
        return added

    def remove_at(self, index: int) -> bool:
        with self._lock:
            if 0 <= index < len(self.tasks):
                self.tasks.pop(index)
                return True
            return False

    def clear_all(self) -> None:
        with self._lock:
            self.tasks.clear()

    def __len__(self) -> int:
        return len(self.tasks)

    # ---- 控制 ----------------------------------------------------------- #
    def pause(self) -> None:
        self._pause.clear()

    def resume(self) -> None:
        self._pause.set()

    def is_paused(self) -> bool:
        return not self._pause.is_set()

    def stop_current(self) -> None:
        """中止当前任务 (解除暂停以便尽快退出等待)。"""
        self._stop_current.set()
        self._current_cancel.set()
        self._pause.set()

    def stop_all(self) -> None:
        """中止当前任务并放弃剩余队列。"""
        self._stop_all.set()
        self._stop_current.set()
        self._current_cancel.set()
        self._pause.set()

    def stop_all_requested(self) -> bool:
        return self._stop_all.is_set()

    def stop_current_requested(self) -> bool:
        return self._stop_current.is_set()

    def current_cancel_event(self) -> threading.Event:
        return self._current_cancel

    def reset_for_run(self) -> None:
        """开始新一轮运行前重置控制标志。"""
        self._stop_all.clear()
        self._stop_current.clear()
        self._current_cancel.clear()
        self._pause.set()
        self._running = True

    def end_run(self) -> None:
        self._running = False

    @property
    def running(self) -> bool:
        return self._running

    def wait_if_paused(self) -> bool:
        """暂停时阻塞等待; 返回 False 表示应停止, True 表示可继续。"""
        while self._pause.is_set() is False and not self._stop_all.is_set():
            threading.Event().wait(0.2)
        return not self._stop_all.is_set()