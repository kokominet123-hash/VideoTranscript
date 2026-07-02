"""GUI 后台工作线程。

TranscriptionWorker 继承 QThread 并实现 ProgressListener:
- 在后台线程运行 TranscriptionRunner (FFmpeg + Whisper + 导出);
- 将所有进度回调转为 Qt 信号发射到主线程, 保证 GUI 始终响应。
"""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from videotranscript.config.settings import AppConfig
from videotranscript.core.engine import WhisperEngine
from videotranscript.core.queue_manager import QueueManager
from videotranscript.core.transcriber import ProgressListener, TranscriptionRunner


class TranscriptionWorker(QThread, ProgressListener):
    """转写后台线程。

    所有 Signal 均在 worker 线程发射, 经 Qt 事件循环投递到主线程槽函数。
    """

    # 普通日志 (含状态 / FFmpeg / Whisper / 分段文本)
    log_message = Signal(str)
    # 任务开始: 文件名, 序号, 总数
    task_started = Signal(str, int, int)
    # 任务状态: 文件名, 状态文本
    task_status = Signal(str, str)
    # 当前视频进度 0~1
    task_progress = Signal(float)
    # 整体进度: 已完成, 总数, 已耗时(s), 预计剩余(s)
    overall_progress = Signal(int, int, float, float)
    # 引擎状态: 模型, 设备, compute, 是否已加载
    engine_state = Signal(str, str, str, bool)
    # GPU 信息: 名称, 驱动, 数量, 是否可用
    gpu_info = Signal(str, str, int, bool)
    # 任务完成: 文件名, 是否成功, 错误信息, 耗时(s)
    task_done = Signal(str, bool, str, float)
    # 队列完成: 总数, 成功, 失败
    queue_finished = Signal(int, int, int)

    def __init__(
        self,
        queue: QueueManager,
        engine: WhisperEngine,
        config: AppConfig,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.queue = queue
        self.engine = engine
        self.config = config

    def run(self) -> None:
        """线程入口。"""
        runner = TranscriptionRunner(self.queue, self.engine, self.config, self)
        runner.run()

    # ---- ProgressListener 实现 -> 发射信号 -------------------------------- #
    def on_log(self, msg: str) -> None:
        self.log_message.emit(msg)

    def on_gpu_info(self, info: dict) -> None:
        self.gpu_info.emit(
            info.get("name") or "N/A",
            info.get("driver_version") or "N/A",
            int(info.get("cuda_count", 0)),
            bool(info.get("available", False)),
        )

    def on_engine_state(self, state) -> None:
        self.engine_state.emit(
            state.model_name, state.device, state.compute_type, state.loaded
        )

    def on_task_start(self, task, index: int, total: int) -> None:
        self.task_started.emit(task.name, index, total)

    def on_task_status(self, task, status: str) -> None:
        self.task_status.emit(task.name, status)

    def on_task_progress(self, task, ratio: float) -> None:
        self.task_progress.emit(ratio)

    def on_segment(self, task, seg) -> None:
        # 分段文本已由 runner 通过 on_log 输出 ("HH:MM:SS  text"),
        # 此处无需重复发射, 保留接口以便未来扩展独立字幕预览。
        pass

    def on_task_done(self, task, success: bool, error, elapsed: float, txt_path) -> None:
        self.task_done.emit(task.name, success, error or "", elapsed)

    def on_overall(self, done: int, total: int, elapsed: float, remaining: float) -> None:
        self.overall_progress.emit(done, total, elapsed, remaining)

    def on_queue_finished(self, total: int, success: int, failed: int) -> None:
        self.queue_finished.emit(total, success, failed)