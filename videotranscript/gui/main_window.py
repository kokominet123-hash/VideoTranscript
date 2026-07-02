"""VideoTranscript 主窗口。

布局: 左侧 (GPU 信息 / 视频列表 / 设置 / 控制按钮 / 进度) + 右侧实时日志。
所有转录在后台 QThread 完成, 主线程仅刷新界面, 保证不卡顿。
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from videotranscript.config.settings import AppConfig
from videotranscript.core.engine import WhisperEngine
from videotranscript.core.queue_manager import QueueManager
from videotranscript.gui.widgets.gpu_info_panel import GpuInfoPanel
from videotranscript.gui.widgets.log_view import LogView
from videotranscript.gui.widgets.progress_panel import ProgressPanel
from videotranscript.gui.widgets.settings_panel import SettingsPanel
from videotranscript.gui.widgets.video_list import VideoListPanel
from videotranscript.gui.workers import TranscriptionWorker
from videotranscript.utils.device import get_gpu_info
from videotranscript.utils.logger import get_logger

_log = get_logger(__name__)


class MainWindow(QMainWindow):
    """主窗口。"""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("VideoTranscript")
        self.resize(1180, 760)

        self.config = AppConfig.load()
        self.queue = QueueManager()
        self.engine = WhisperEngine()
        self.worker: TranscriptionWorker | None = None
        self._state = "idle"  # idle / running / paused

        self._build_ui()
        self._wire_signals()
        self._set_state("idle")

        # 启动后异步刷新一次 GPU 信息
        QTimer.singleShot(100, self._refresh_gpu_info)

    # ------------------------------------------------------------------ #
    # UI 构建
    # ------------------------------------------------------------------ #
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(6, 6, 6, 6)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter, 1)

        # ---- 左侧 ---- #
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QFrame.Shape.NoFrame)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        left = QWidget()
        left.setMinimumWidth(460)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 4, 0)
        left_layout.setSpacing(6)

        self.gpu_panel = GpuInfoPanel()
        left_layout.addWidget(self.gpu_panel)

        self.video_panel = VideoListPanel()
        self.video_panel.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        left_layout.addWidget(self.video_panel, 1)

        self.settings_panel = SettingsPanel(self.config)
        left_layout.addWidget(self.settings_panel)

        # 控制按钮
        btn_row = QHBoxLayout()
        self.btn_start = QPushButton("开始转换")
        self.btn_pause = QPushButton("暂停")
        self.btn_resume = QPushButton("继续")
        self.btn_stop_cur = QPushButton("停止当前")
        self.btn_stop_all = QPushButton("停止全部")
        for b in (
            self.btn_start, self.btn_pause, self.btn_resume,
            self.btn_stop_cur, self.btn_stop_all,
        ):
            btn_row.addWidget(b)
        left_layout.addLayout(btn_row)

        self.progress_panel = ProgressPanel()
        left_layout.addWidget(self.progress_panel)

        left_scroll.setWidget(left)
        splitter.addWidget(left_scroll)

        # ---- 右侧: 实时日志 ---- #
        right = QFrame()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(4, 0, 0, 0)
        header = QHBoxLayout()
        self.log_title = QLabel("实时日志")
        self.btn_clear_log = QPushButton("清空日志")
        self.btn_clear_log.clicked.connect(self._clear_log)
        header.addWidget(self.log_title)
        header.addStretch(1)
        header.addWidget(self.btn_clear_log)
        right_layout.addLayout(header)

        self.log_view = LogView()
        right_layout.addWidget(self.log_view, 1)
        splitter.addWidget(right)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([540, 640])

    def _wire_signals(self) -> None:
        self.btn_start.clicked.connect(self._on_start)
        self.btn_pause.clicked.connect(self._on_pause)
        self.btn_resume.clicked.connect(self._on_resume)
        self.btn_stop_cur.clicked.connect(self._on_stop_current)
        self.btn_stop_all.clicked.connect(self._on_stop_all)

    # ------------------------------------------------------------------ #
    # 状态
    # ------------------------------------------------------------------ #
    def _set_state(self, state: str) -> None:
        self._state = state
        idle = state == "idle"
        running = state == "running"
        paused = state == "paused"
        self.btn_start.setEnabled(idle)
        self.btn_pause.setEnabled(running)
        self.btn_resume.setEnabled(paused)
        self.btn_stop_cur.setEnabled(running or paused)
        self.btn_stop_all.setEnabled(running or paused)
        self.gpu_panel.set_running(running or paused)
        self.video_panel.setEnabled(idle)
        self.settings_panel.setEnabled(idle)

    # ------------------------------------------------------------------ #
    # 控制
    # ------------------------------------------------------------------ #
    def _on_start(self) -> None:
        # 读取设置并持久化
        self.settings_panel.update_config(self.config)
        self.config.save()

        paths = self.video_panel.get_paths()
        if not paths:
            QMessageBox.information(self, "提示", "请先添加视频文件。")
            return

        self.queue.clear_all()
        self.queue.add_paths(paths)

        self.progress_panel.reset()
        self.log_view.append_log("=" * 60)
        self.log_view.append_log(f"启动转换, 共 {len(paths)} 个文件")

        self.worker = TranscriptionWorker(self.queue, self.engine, self.config, self)
        self._connect_worker(self.worker)
        self._set_state("running")
        self.worker.start()

    def _connect_worker(self, worker: TranscriptionWorker) -> None:
        worker.log_message.connect(self.log_view.append_log)
        worker.task_started.connect(self.progress_panel.set_current_task)
        worker.task_status.connect(lambda _name, status: self.progress_panel.set_status(status))
        worker.task_progress.connect(self.progress_panel.set_current_progress)
        worker.overall_progress.connect(self.progress_panel.set_overall)
        worker.engine_state.connect(self.gpu_panel.set_engine_state)
        worker.gpu_info.connect(self.gpu_panel.set_gpu_info)
        worker.task_done.connect(self._on_task_done)
        worker.queue_finished.connect(self._on_queue_finished)
        worker.finished.connect(self._on_worker_finished)

    def _on_task_done(self, name: str, success: bool, error: str, elapsed: float) -> None:
        if success:
            self.progress_panel.set_status("完成")
            self.progress_panel.set_current_progress(1.0)
        else:
            self.progress_panel.set_status("失败")

    def _on_pause(self) -> None:
        self.queue.pause()
        self._set_state("paused")
        self.log_view.append_log("[控制] 已暂停队列 (当前任务完成后暂停)")

    def _on_resume(self) -> None:
        self.queue.resume()
        self._set_state("running")
        self.log_view.append_log("[控制] 继续队列")

    def _on_stop_current(self) -> None:
        self.queue.stop_current()
        self.log_view.append_log("[控制] 停止当前任务, 跳到下一个")

    def _on_stop_all(self) -> None:
        self.queue.stop_all()
        self.log_view.append_log("[控制] 停止全部任务")

    def _on_queue_finished(self, total: int, success: int, failed: int) -> None:
        self.log_view.append_log(
            f"全部完成: 共 {total}, 成功 {success}, 失败 {failed}"
        )

    def _on_worker_finished(self) -> None:
        # 线程真正结束后恢复 idle
        if self._state != "idle":
            self._set_state("idle")
        self.worker = None

    def _clear_log(self) -> None:
        self.log_view.clear_log()

    def _refresh_gpu_info(self) -> None:
        info = get_gpu_info()
        self.gpu_panel.set_gpu_info(
            info.get("name") or "N/A",
            info.get("driver_version") or "N/A",
            int(info.get("cuda_count", 0)),
            bool(info.get("available", False)),
        )

    # ------------------------------------------------------------------ #
    # 关闭
    # ------------------------------------------------------------------ #
    def closeEvent(self, event) -> None:  # noqa: N802
        if self.worker is not None and self.worker.isRunning():
            reply = QMessageBox.question(
                self,
                "确认退出",
                "仍有任务正在运行, 是否终止当前任务并退出?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.queue.stop_all()
            self.worker.wait(8000)
        try:
            self.engine.release()
        except Exception:  # noqa: BLE001
            pass
        event.accept()