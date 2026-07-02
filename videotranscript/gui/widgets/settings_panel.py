"""模型设置面板。

提供: 模型 / 设备 / Compute Type / 语言 / 输出目录 / beam_size / VAD 选项。
从 AppConfig 加载, 修改后写回 AppConfig。
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
)

from videotranscript.config.settings import (
    AppConfig,
    COMPUTE_DISPLAY,
    COMPUTE_OPTIONS,
    DEVICE_DISPLAY,
    DEVICE_OPTIONS,
    LANGUAGE_OPTIONS,
    MODEL_DISPLAY,
    MODEL_OPTIONS,
)


class SettingsPanel(QFrame):
    """参数设置面板。"""

    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self.config = config
        self.setFrameShape(QFrame.Shape.StyledPanel)
        form = QFormLayout(self)
        form.setContentsMargins(8, 6, 8, 6)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(6)

        # 模型
        self.model_combo = QComboBox()
        for display in MODEL_DISPLAY:
            self.model_combo.addItem(display, MODEL_DISPLAY[display])
        form.addRow("模型:", self.model_combo)

        # 设备
        self.device_combo = QComboBox()
        for display in DEVICE_DISPLAY:
            self.device_combo.addItem(display, DEVICE_DISPLAY[display])
        form.addRow("设备:", self.device_combo)

        # Compute Type
        self.compute_combo = QComboBox()
        for display in COMPUTE_DISPLAY:
            self.compute_combo.addItem(display, COMPUTE_DISPLAY[display])
        form.addRow("Compute Type:", self.compute_combo)

        # 语言
        self.language_combo = QComboBox()
        for lang in LANGUAGE_OPTIONS:
            self.language_combo.addItem(lang, lang)
        form.addRow("语言:", self.language_combo)

        # Beam size
        self.beam_spin = QSpinBox()
        self.beam_spin.setRange(1, 10)
        form.addRow("Beam Size:", self.beam_spin)

        # VAD
        self.vad_check = QCheckBox("启用 VAD 静音过滤 (推荐)")
        form.addRow("", self.vad_check)

        # 输出目录
        out_row = QHBoxLayout()
        self.out_edit = QLineEdit()
        self.out_edit.setPlaceholderText("默认: 程序目录\\output")
        self.out_browse = QPushButton("浏览...")
        self.out_browse.clicked.connect(self._browse_output)
        out_row.addWidget(self.out_edit, 1)
        out_row.addWidget(self.out_browse)
        form.addRow("输出目录:", out_row)

        hint = QLabel("提示: Auto 设备优先 CUDA, 不可用时回退 CPU; Auto Compute 按设备自动选择。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray; font-size: 9pt;")
        form.addRow("", hint)

        self.apply_config(config)

    def _browse_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if folder:
            self.out_edit.setText(folder)

    def apply_config(self, config: AppConfig) -> None:
        """从 config 填充 UI。"""
        self._set_combo(self.model_combo, config.model, MODEL_OPTIONS)
        self._set_combo(self.device_combo, config.device, DEVICE_OPTIONS)
        self._set_combo(self.compute_combo, config.compute_type, COMPUTE_OPTIONS)
        self._set_combo(self.language_combo, config.language, LANGUAGE_OPTIONS)
        self.beam_spin.setValue(config.beam_size)
        self.vad_check.setChecked(config.vad_filter)
        self.out_edit.setText(config.output_dir)

    def update_config(self, config: AppConfig) -> None:
        """将 UI 值写回 config。"""
        config.model = self.model_combo.currentData()
        config.device = self.device_combo.currentData()
        config.compute_type = self.compute_combo.currentData()
        config.language = self.language_combo.currentData()
        config.beam_size = self.beam_spin.value()
        config.vad_filter = self.vad_check.isChecked()
        config.output_dir = self.out_edit.text().strip()

    @staticmethod
    def _set_combo(combo: QComboBox, value: str, options: list[str]) -> None:
        idx = combo.findData(value)
        if idx < 0:
            idx = combo.findData(options[0])
        if idx >= 0:
            combo.setCurrentIndex(idx)