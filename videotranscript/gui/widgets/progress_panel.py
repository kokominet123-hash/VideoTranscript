"""进度面板。

显示: 当前视频名 / 状态 / 进度; 整体进度 (n/total); 已耗时 / 预计剩余。
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QGroupBox,
    QLabel,
    QProgressBar,
    QVBoxLayout,
)


def _fmt_dur(sec: float) -> str:
    """秒 -> HH:MM:SS。"""
    sec = max(int(sec), 0)
    return f"{sec // 3600:02d}:{(sec % 3600) // 60:02d}:{sec % 60:02d}"


class ProgressPanel(QFrame):
    """整体进度面板。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)

        # ---- 当前视频 ---- #
        cur_box = QGroupBox("当前任务")
        cur_grid = QGridLayout(cur_box)
        cur_grid.setContentsMargins(8, 6, 8, 6)

        self.cur_name = QLabel("-")
        self.cur_status = QLabel("就绪")
        self.cur_ratio = QLabel("0%")
        self.cur_bar = QProgressBar()
        self.cur_bar.setRange(0, 1000)
        self.cur_bar.setValue(0)
        self.cur_bar.setTextVisible(False)

        cur_grid.addWidget(QLabel("文件:"), 0, 0)
        cur_grid.addWidget(self.cur_name, 0, 1)
        cur_grid.addWidget(self.cur_ratio, 0, 2)
        cur_grid.addWidget(QLabel("状态:"), 1, 0)
        cur_grid.addWidget(self.cur_status, 1, 1, 1, 2)
        cur_grid.addWidget(self.cur_bar, 2, 0, 1, 3)
        layout.addWidget(cur_box)

        # ---- 整体进度 ---- #
        all_box = QGroupBox("整体进度")
        all_grid = QGridLayout(all_box)
        all_grid.setContentsMargins(8, 6, 8, 6)

        self.all_count = QLabel("0 / 0")
        self.all_ratio = QLabel("0%")
        self.all_elapsed = QLabel("00:00:00")
        self.all_remaining = QLabel("--:--:--")
        self.all_bar = QProgressBar()
        self.all_bar.setRange(0, 1000)
        self.all_bar.setValue(0)
        self.all_bar.setTextVisible(False)

        all_grid.addWidget(QLabel("进度:"), 0, 0)
        all_grid.addWidget(self.all_count, 0, 1)
        all_grid.addWidget(self.all_ratio, 0, 2)
        all_grid.addWidget(QLabel("已耗时:"), 1, 0)
        all_grid.addWidget(self.all_elapsed, 1, 1)
        all_grid.addWidget(QLabel("预计剩余:"), 1, 2)
        all_grid.addWidget(self.all_remaining, 1, 3)
        all_grid.addWidget(self.all_bar, 2, 0, 1, 4)
        layout.addWidget(all_box)

    def reset(self) -> None:
        self.cur_name.setText("-")
        self.cur_status.setText("就绪")
        self.cur_ratio.setText("0%")
        self.cur_bar.setValue(0)
        self.all_count.setText("0 / 0")
        self.all_ratio.setText("0%")
        self.all_elapsed.setText("00:00:00")
        self.all_remaining.setText("--:--:--")
        self.all_bar.setValue(0)

    def set_current_task(self, name: str, index: int, total: int) -> None:
        self.cur_name.setText(name)
        self.cur_status.setText("处理中...")
        self.cur_ratio.setText("0%")
        self.cur_bar.setValue(0)
        self.all_count.setText(f"{index} / {total}")

    def set_status(self, status: str) -> None:
        self.cur_status.setText(status)

    def set_current_progress(self, ratio: float) -> None:
        v = int(max(0.0, min(ratio, 1.0)) * 1000)
        self.cur_bar.setValue(v)
        self.cur_ratio.setText(f"{v // 10}%")

    def set_overall(self, done: int, total: int, elapsed: float, remaining: float) -> None:
        self.all_count.setText(f"{done} / {total}")
        ratio = done / total if total else 0.0
        v = int(ratio * 1000)
        self.all_bar.setValue(v)
        self.all_ratio.setText(f"{v // 10}%")
        self.all_elapsed.setText(_fmt_dur(elapsed))
        self.all_remaining.setText(_fmt_dur(remaining) if remaining > 0 else "--:--:--")