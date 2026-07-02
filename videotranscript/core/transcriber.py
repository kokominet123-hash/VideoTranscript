"""转写编排层。

遍历队列 -> (整批仅加载一次模型) -> 逐个任务:
FFmpeg 提取音频 -> Faster-Whisper 转录 -> 导出 TXT -> 追加 run.log。

所有过程通过 ProgressListener 实时回调, GUI worker 实现该接口并转发为 Qt 信号。
本类不依赖 GUI, 可独立测试。
"""
from __future__ import annotations

import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from videotranscript.config.settings import AppConfig
from videotranscript.core.engine import EngineState, Segment, WhisperEngine
from videotranscript.core.ffmpeg_manager import (
    extract_audio,
    get_duration,
    is_available as ffmpeg_available,
)
from videotranscript.core.queue_manager import QueueManager, Task
from videotranscript.core.exporter import get_exporter
from videotranscript.utils.device import get_gpu_info
from videotranscript.utils.logger import get_logger

_log = get_logger(__name__)

# 支持的媒体扩展名
MEDIA_EXTS = {
    ".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".m4v",
    ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".wma",
}

# 提取阶段占总进度的比例
_EXTRACT_RATIO = 0.15


def fmt_duration(sec: float) -> str:
    """秒 -> HH:MM:SS。"""
    sec = max(int(sec), 0)
    return f"{sec // 3600:02d}:{(sec % 3600) // 60:02d}:{sec % 60:02d}"


class ProgressListener:
    """进度监听基类 (所有方法默认空实现, 供 worker 覆写)。"""

    def on_log(self, msg: str) -> None: ...
    def on_gpu_info(self, info: dict) -> None: ...
    def on_engine_state(self, state: EngineState) -> None: ...
    def on_task_start(self, task: Task, index: int, total: int) -> None: ...
    def on_task_status(self, task: Task, status: str) -> None: ...
    def on_task_progress(self, task: Task, ratio: float) -> None: ...
    def on_segment(self, task: Task, seg: Segment) -> None: ...
    def on_task_done(
        self, task: Task, success: bool, error: Optional[str], elapsed: float, txt_path: Optional[Path]
    ) -> None: ...
    def on_overall(
        self, done: int, total: int, elapsed: float, remaining_est: float
    ) -> None: ...
    def on_queue_finished(self, total: int, success: int, failed: int) -> None: ...


class TranscriptionRunner:
    """转写运行器。"""

    def __init__(
        self,
        queue: QueueManager,
        engine: WhisperEngine,
        config: AppConfig,
        listener: ProgressListener,
    ) -> None:
        self.queue = queue
        self.engine = engine
        self.config = config
        self.listener = listener

    # ------------------------------------------------------------------ #
    def run(self) -> None:
        """主运行循环 (在后台线程调用)。"""
        q = self.queue
        q.reset_for_run()
        total = len(q.tasks)
        started_at = time.time()
        success_count = 0
        fail_count = 0

        self.listener.on_log("=" * 60)
        self.listener.on_log(f"开始批处理, 共 {total} 个任务")
        self.listener.on_gpu_info(get_gpu_info())

        if total == 0:
            self.listener.on_log("队列为空, 无需处理")
            self._finish(total, success_count, fail_count)
            return

        # FFmpeg 检测
        if not ffmpeg_available():
            self.listener.on_log(
                "[错误] 未找到 FFmpeg, 无法提取音频。请将 ffmpeg.exe 放入 ffmpeg\\bin 目录。"
            )
            self._finish(total, 0, total)
            return

        # 模型仅加载一次
        try:
            self.listener.on_log("Loading Faster-Whisper model...")
            state = self.engine.load(
                self.config.model, self.config.device, self.config.compute_type
            )
            self.listener.on_log(f"Device: {state.device.upper()}")
            self.listener.on_log(f"Compute: {state.compute_type}")
            self.listener.on_log(f"Model: {state.model_name}")
            self.listener.on_engine_state(state)
            self.listener.on_log("Model loaded successfully.")
        except Exception as e:  # noqa: BLE001
            self.listener.on_log(f"[严重错误] 模型加载失败: {e}")
            _log.exception("模型加载失败")
            self._finish(total, 0, total)
            return

        done = 0
        for i, task in enumerate(list(q.tasks)):
            if q.stop_all_requested():
                self.listener.on_log("收到停止全部指令, 终止批处理")
                break
            if not q.wait_if_paused():
                self.listener.on_log("暂停期间收到停止指令, 终止批处理")
                break
            # 进入新任务: 清除 "停止当前" 标志
            q._stop_current.clear()
            q.current_cancel_event().clear()

            self.listener.on_task_start(task, i + 1, total)
            task_start = time.time()
            success, error, txt_path = self._process_one(task)
            elapsed = time.time() - task_start
            if success:
                success_count += 1
            else:
                fail_count += 1
            self.listener.on_task_done(task, success, error, elapsed, txt_path)

            done += 1
            overall_elapsed = time.time() - started_at
            remaining = (overall_elapsed / done) * (total - done) if done > 0 else 0.0
            self.listener.on_overall(done, total, overall_elapsed, remaining)

            if q.stop_all_requested():
                break

        self._finish(total, success_count, fail_count)

    def _finish(self, total: int, success: int, failed: int) -> None:
        self.queue.end_run()
        self.listener.on_log(
            f"批处理结束: 共 {total}, 成功 {success}, 失败 {failed}"
        )
        self.listener.on_queue_finished(total, success, failed)

    # ------------------------------------------------------------------ #
    def _process_one(
        self, task: Task
    ) -> tuple[bool, Optional[str], Optional[Path]]:
        """处理单个任务, 返回 (成功, 错误信息, txt路径)。"""
        q = self.queue
        cancel = q.current_cancel_event()
        out_dir = self.config.resolved_output_dir()

        # 1. 文件存在性
        if not task.path.is_file():
            msg = f"视频文件不存在: {task.path}"
            self.listener.on_log(f"[错误] {msg}")
            self._write_run_log(task, out_dir, False, msg, 0.0)
            return False, msg, None

        self.listener.on_log("-" * 60)
        self.listener.on_log(f"当前任务: {task.name}")
        self.listener.on_task_status(task, "提取音频...")

        tmp_dir: Optional[Path] = None
        try:
            duration = get_duration(str(task.path)) or 0.0
            tmp_dir = Path(tempfile.mkdtemp(prefix="vt_"))
            wav_path = tmp_dir / f"{task.stem}.wav"

            # 2. 提取音频
            def on_ff_out(line: str) -> None:
                self.listener.on_log(f"[ffmpeg] {line}")

            def on_ff_prog(ratio: float) -> None:
                if not cancel.is_set():
                    self.listener.on_task_progress(task, ratio * _EXTRACT_RATIO)

            if cancel.is_set():
                return False, "用户停止", None
            extract_audio(
                str(task.path),
                str(wav_path),
                on_output=on_ff_out,
                on_progress=on_ff_prog,
                duration=duration,
            )

            if cancel.is_set():
                self.listener.on_log("用户停止当前任务")
                return False, "用户停止", None

            # 3. 转录
            self.listener.on_task_status(task, "开始识别...")
            self.listener.on_log("开始识别...")

            def on_seg(seg: Segment) -> None:
                if not cancel.is_set():
                    ts = fmt_duration(seg.start)
                    self.listener.on_log(f"{ts}  {seg.text}")
                    self.listener.on_segment(task, seg)

            def on_tr_prog(ratio: float) -> None:
                if not cancel.is_set():
                    self.listener.on_task_progress(
                        task, _EXTRACT_RATIO + ratio * (1 - _EXTRACT_RATIO)
                    )

            segs, info = self.engine.transcribe(
                str(wav_path),
                language=self.config.language,
                beam_size=self.config.beam_size,
                vad_filter=self.config.vad_filter,
                on_segment=on_seg,
                on_progress=on_tr_prog,
                cancel_event=cancel,
            )

            if cancel.is_set():
                return False, "用户停止", None

            self.listener.on_log(
                f"识别完成: {len(segs)} 段 | 语言 {info.language} "
                f"({info.language_probability:.1%}) | 时长 {info.duration:.1f}s"
            )
            self.listener.on_task_status(task, "保存中...")
            self.listener.on_log("开始保存。")

            # 4. 导出
            exporter = get_exporter("txt")
            txt_path = out_dir / f"{task.stem}{exporter.ext}"
            exporter.export(segs, info, txt_path)
            self.listener.on_log(f"完成。已保存: {txt_path}")
            self.listener.on_task_status(task, "完成")

            self._write_run_log(task, out_dir, True, None, info.duration)
            return True, None, txt_path

        except Exception as e:  # noqa: BLE001
            _log.exception(f"处理任务失败: {task.name}")
            msg = str(e)
            self.listener.on_log(f"[错误] {task.name} 处理失败: {msg}")
            self.listener.on_task_status(task, "失败")
            self._write_run_log(task, out_dir, False, msg, 0.0)
            return False, msg, None
        finally:
            if tmp_dir is not None and tmp_dir.exists():
                import shutil

                shutil.rmtree(tmp_dir, ignore_errors=True)

    # ------------------------------------------------------------------ #
    def _write_run_log(
        self,
        task: Task,
        out_dir: Path,
        success: bool,
        error: Optional[str],
        duration: float,
    ) -> None:
        """追加一条 run.log 记录。"""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        gpu = get_gpu_info()
        gpu_name = gpu.get("name") or "N/A"
        state = self.engine.state
        line = (
            f"[{now}] {task.name} | "
            f"耗时: {fmt_duration(duration)} | "
            f"模型: {state.model_name or self.config.model} | "
            f"设备: {state.device}/{state.compute_type} | "
            f"GPU: {gpu_name} | "
            f"结果: {'成功' if success else '失败'}"
            f"{'' if success else f' | 原因: {error}'}"
            "\n"
        )
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            with open(out_dir / "run.log", "a", encoding="utf-8") as f:
                f.write(line)
        except OSError as e:
            _log.warning(f"写入 run.log 失败: {e}")