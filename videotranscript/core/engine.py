"""Faster-Whisper 引擎封装。

核心约束:
- 整个批处理期间模型仅加载一次, 所有视频共用同一个模型实例;
- 默认优先 CUDA, 不可用时自动回退 CPU;
- 自动检测设备与 compute_type (用户选 Auto 时);
- GPU 加载失败 (cuDNN/显存等) 自动降级到 CPU + int8;
- 转录按段实时回调, 实现 "每产生一个 Segment 即刷新 GUI"。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterator, Optional

# 必须在导入 faster_whisper 之前注册 NVIDIA CUDA 运行库
from videotranscript.utils import cuda_setup
from videotranscript.utils.device import (
    cuda_available,
    detect_compute_type,
    detect_device,
)
from videotranscript.utils.logger import get_logger

cuda_setup.register()
# faster_whisper 导入较重 (加载 ctranslate2 / CUDA 运行库), 延迟到首次加载模型时,
# 使 GUI 启动秒开, 重型初始化推迟到用户点击 开始转换。


_log = get_logger(__name__)


@dataclass
class Segment:
    """单段识别结果。"""

    start: float
    end: float
    text: str


@dataclass
class TranscribeInfo:
    """转录元信息。"""

    language: str
    language_probability: float
    duration: float


@dataclass
class EngineState:
    """引擎当前状态 (供 GUI 显示)。"""

    model_name: str = ""
    device: str = ""  # cuda / cpu
    compute_type: str = ""  # float16 / int8 ...
    loaded: bool = False


class WhisperEngine:
    """Faster-Whisper 单例引擎。"""

    def __init__(self) -> None:
        self._model: Optional[WhisperModel] = None
        self.state = EngineState()

    # ------------------------------------------------------------------ #
    # 加载
    # ------------------------------------------------------------------ #
    def load(
        self,
        model_name: str,
        device_pref: str = "auto",
        compute_pref: str = "auto",
    ) -> EngineState:
        """加载模型 (整批仅调用一次)。

        依次: 解析设备 -> 解算 compute_type -> 创建模型 (GPU 失败则降级 CPU)。
        """
        if (
            self._model is not None
            and self.state.loaded
            and self.state.model_name == model_name
        ):
            _log.info("模型已加载, 复用现有实例")
            return self.state

        print("Loading Faster-Whisper model...", flush=True)
        _log.info("Loading Faster-Whisper model...")

        device = detect_device(device_pref)
        compute_type = detect_compute_type(device, compute_pref)

        self.state.model_name = model_name
        self.state.device = device
        self.state.compute_type = compute_type

        print(f"Device: {device.upper()}", flush=True)
        print(f"Compute: {compute_type}", flush=True)
        print(f"Model: {model_name}", flush=True)
        _log.info(f"Device: {device.upper()} | Compute: {compute_type} | Model: {model_name}")

        self._model = self._create_model(model_name, device, compute_type)
        self.state.loaded = True
        print("Model loaded successfully.", flush=True)
        _log.info("Model loaded successfully.")
        return self.state

    def _create_model(
        self, model_name: str, device: str, compute_type: str
    ) -> "WhisperModel":
        """创建模型; GPU 模式失败时自动降级 CPU + int8。"""
        from faster_whisper import WhisperModel

        kwargs = dict(
            model_size_or_path=model_name,
            device=device,
            compute_type=compute_type,
            download_root=None,  # 默认 HuggingFace 缓存, 复用已下载模型
        )
        try:
            return WhisperModel(**kwargs)
        except Exception as e:
            if device == "cuda":
                _log.warning(f"GPU 加载失败 ({e}), 自动降级到 CPU + int8")
                self.state.device = "cpu"
                self.state.compute_type = "int8"
                return WhisperModel(
                    model_size_or_path=model_name,
                    device="cpu",
                    compute_type="int8",
                    download_root=None,  # 默认 HuggingFace 缓存, 复用已下载模型
                )
            raise

    # ------------------------------------------------------------------ #
    # 转录
    # ------------------------------------------------------------------ #
    def transcribe(
        self,
        audio_path: str,
        language: Optional[str] = None,
        beam_size: int = 5,
        vad_filter: bool = True,
        on_segment: Optional[Callable[[Segment], None]] = None,
        on_progress: Optional[Callable[[float], None]] = None,
        cancel_event: Optional["object"] = None,
    ) -> tuple[list[Segment], TranscribeInfo]:
        """转录音频, 按段实时回调。

        Args:
            audio_path: 16kHz wav 路径 (或任意媒体, 由 faster-whisper 解码)。
            language: 语言代码; None / 'auto' 表示自动检测。
            on_segment: 每识别出一段立即调用。
            on_progress: 进度回调 0~1。
            cancel_event: 可选 threading.Event, 置位时尽快中止。

        Returns:
            (segments, info)
        """
        if self._model is None:
            raise RuntimeError("模型尚未加载, 请先调用 load()")

        lang = None if (not language or language == "auto") else language
        segments_iter, info = self._model.transcribe(
            audio_path,
            beam_size=beam_size,
            language=lang,
            vad_filter=vad_filter,
            vad_parameters=dict(min_silence_duration_ms=500),
            without_timestamps=False,
        )

        total = max(float(getattr(info, "duration", 0.0) or 0.0), 1e-6)
        segs: list[Segment] = []
        for s in segments_iter:
            if cancel_event is not None and cancel_event.is_set():
                _log.info("转录被用户中止")
                break
            seg = Segment(start=s.start, end=s.end, text=s.text.strip())
            segs.append(seg)
            if on_segment:
                on_segment(seg)
            if on_progress:
                on_progress(min(seg.end / total, 0.999))

        if on_progress:
            on_progress(1.0)

        tinfo = TranscribeInfo(
            language=getattr(info, "language", "unknown"),
            language_probability=float(getattr(info, "language_probability", 0.0)),
            duration=total,
        )
        return segs, tinfo

    # ------------------------------------------------------------------ #
    # 释放
    # ------------------------------------------------------------------ #
    def release(self) -> None:
        """释放模型, 释放显存。"""
        self._model = None
        self.state = EngineState()
        _log.info("模型已释放")

    @property
    def is_loaded(self) -> bool:
        return self._model is not None and self.state.loaded