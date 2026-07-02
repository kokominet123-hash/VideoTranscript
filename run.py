"""VideoTranscript 启动入口。

开发运行:
    python run.py
或双击 launch.bat。
"""
from __future__ import annotations

import sys


def main() -> int:
    import os

    from videotranscript.utils import cuda_setup
    from videotranscript.utils.logger import get_logger, init_logging

    # 默认使用国内 HuggingFace 镜像加速模型下载 (用户可通过环境变量 HF_ENDPOINT 覆盖)
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    init_logging()
    cuda_setup.register()
    log = get_logger("main")
    log.info("VideoTranscript 启动")

    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from videotranscript.gui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("VideoTranscript")
    # 使用平台原生风格 (Windows), 保持 Windows 原生工具软件观感
    font = QFont("Microsoft YaHei UI")
    font.setPointSize(9)
    app.setFont(font)

    win = MainWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())