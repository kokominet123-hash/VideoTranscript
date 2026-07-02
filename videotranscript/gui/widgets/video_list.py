"""视频列表面板 (含拖拽导入 + 增删)。

纯 UI 控件: 内部维护待处理文件列表; 运行时由主窗口读取 get_paths() 填充队列。
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

# 支持的媒体扩展名 (本地定义, 避免拉起重型引擎导入)
MEDIA_EXTS = {
    ".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".m4v",
    ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".wma",
}


class VideoListPanel(QFrame):
    """视频列表 + 操作按钮。"""

    count_changed = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)

        self.title = QLabel("视频列表 (0)")
        layout.addWidget(self.title)

        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list_widget.setAcceptDrops(True)
        self.list_widget.setDragDropMode(QAbstractItemView.DragDropMode.NoDragDrop)
        self.list_widget.setAlternatingRowColors(True)
        layout.addWidget(self.list_widget, 1)

        btn_row = QHBoxLayout()
        self.btn_add = QPushButton("添加视频")
        self.btn_folder = QPushButton("导入文件夹")
        self.btn_remove = QPushButton("删除")
        self.btn_clear = QPushButton("清空")
        for b in (self.btn_add, self.btn_folder, self.btn_remove, self.btn_clear):
            btn_row.addWidget(b)
        layout.addLayout(btn_row)

        self.btn_add.clicked.connect(self._on_add_files)
        self.btn_folder.clicked.connect(self._on_add_folder)
        self.btn_remove.clicked.connect(self._on_remove_selected)
        self.btn_clear.clicked.connect(self.clear_all)

        self._update_title()

    # ---- 拖拽 ------------------------------------------------------------ #
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        paths: list[str] = []
        for url in event.mimeData().urls():
            local = url.toLocalFile()
            if local:
                paths.append(local)
        if paths:
            self.add_files(paths)
            event.acceptProposedAction()
        else:
            event.ignore()

    # ---- 操作 ------------------------------------------------------------ #
    def _on_add_files(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择视频/音频文件", "", "媒体文件 (*.mp4 *.mkv *.mov *.avi *.webm *.flv *.m4v *.mp3 *.wav *.m4a *.aac *.flac *.ogg *.wma);;所有文件 (*)"
        )
        if files:
            self.add_files(files)

    def _on_add_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择视频文件夹")
        if not folder:
            return
        paths: list[str] = []
        for p in sorted(Path(folder).rglob("*")):
            if p.is_file() and p.suffix.lower() in MEDIA_EXTS:
                paths.append(str(p))
        if paths:
            self.add_files(paths)

    def add_files(self, paths: list[str]) -> int:
        """添加文件 (自动去重), 返回新增数量。"""
        existing = {self.list_widget.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list_widget.count())}
        added = 0
        for p in paths:
            path = Path(p)
            key = str(path.resolve())
            if key in existing or not path.is_file():
                continue
            if path.suffix.lower() not in MEDIA_EXTS:
                continue
            item = QListWidgetItem(path.name)
            item.setData(Qt.ItemDataRole.UserRole, key)
            item.setToolTip(key)
            self.list_widget.addItem(item)
            existing.add(key)
            added += 1
        self._update_title()
        return added

    def _on_remove_selected(self) -> None:
        for item in self.list_widget.selectedItems():
            self.list_widget.takeItem(self.list_widget.row(item))
        self._update_title()

    def clear_all(self) -> None:
        self.list_widget.clear()
        self._update_title()

    def get_paths(self) -> list[str]:
        """返回当前列表中所有文件路径。"""
        return [
            self.list_widget.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.list_widget.count())
        ]

    def _update_title(self) -> None:
        n = self.list_widget.count()
        self.title.setText(f"视频列表 ({n})")
        self.count_changed.emit(n)