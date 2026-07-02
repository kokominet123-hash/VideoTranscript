"""实时日志视图。

QPlainTextEdit (只读, 等宽字体) + 自动滚动到底部。
当用户手动上滚查看历史时, 暂停自动滚动, 避免抢焦点。
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtWidgets import QPlainTextEdit


class LogView(QPlainTextEdit):
    """实时日志控件。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setReadOnly(True)
        self.setMaximumBlockCount(20000)  # 限制行数, 防止长时间运行内存膨胀
        font = QFont("Consolas")
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPointSize(9)
        self.setFont(font)
        self.setCenterOnScroll(False)

    def append_log(self, msg: str) -> None:
        """追加一行日志并自动滚动 (用户上滚时不抢焦点)。"""
        sb = self.verticalScrollBar()
        at_bottom = sb.value() >= sb.maximum() - 2
        self.appendPlainText(msg)
        if at_bottom:
            self.moveCursor(QTextCursor.MoveOperation.End)
            sb.setValue(sb.maximum())

    def clear_log(self) -> None:
        self.clear()