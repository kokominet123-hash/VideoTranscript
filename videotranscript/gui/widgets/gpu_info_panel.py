"""GPU / 引擎信息面板。

固定显示: Engine / Model / Device / Compute / GPU / Status,
方便用户确认是否启用 GPU。
"""
from __future__ import annotations

from PySide6.QtWidgets import QFormLayout, QFrame, QLabel

from videotranscript import __version__


class GpuInfoPanel(QFrame):
    """GPU 信息面板。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        form = QFormLayout(self)
        form.setContentsMargins(8, 6, 8, 6)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(4)

        self.engine_label = QLabel(f"Faster-Whisper (v{__version__})")
        self.model_label = QLabel("-")
        self.device_label = QLabel("-")
        self.compute_label = QLabel("-")
        self.gpu_label = QLabel("-")
        self.status_label = QLabel("就绪")

        form.addRow("Engine:", self.engine_label)
        form.addRow("Model:", self.model_label)
        form.addRow("Device:", self.device_label)
        form.addRow("Compute:", self.compute_label)
        form.addRow("GPU:", self.gpu_label)
        form.addRow("Status:", self.status_label)

    def set_engine_state(
        self, model: str, device: str, compute: str, loaded: bool
    ) -> None:
        self.model_label.setText(model or "-")
        self.device_label.setText(device.upper() if device else "-")
        self.compute_label.setText(compute or "-")

    def set_gpu_info(
        self, name: str, driver: str, count: int, available: bool
    ) -> None:
        if available:
            text = name or "CUDA GPU"
            if count:
                text += f" (x{count})"
            if driver and driver != "N/A":
                text += f"  driver {driver}"
        else:
            text = "未检测到 CUDA (CPU 模式)"
        self.gpu_label.setText(text)

    def set_running(self, running: bool) -> None:
        self.status_label.setText("运行中" if running else "就绪")