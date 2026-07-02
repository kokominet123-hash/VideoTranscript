<div align="center">

# VideoTranscript

**基于 Faster-Whisper 的视频转文字桌面工具**

GPU 自动加速 · 批量处理 · 实时日志 · 开箱即用

</div>

---

## 软件介绍

VideoTranscript 是一款专业的视频/音频转文字桌面应用，统一使用 [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper)（CTranslate2 后端）作为识别引擎。默认优先 CUDA 推理，不可用时自动回退 CPU；整个批处理期间模型仅加载一次，所有视频共用同一个模型实例，兼顾稳定性与处理效率。

所有转录工作运行在后台线程，主界面仅负责刷新与交互，GUI 全程不卡顿，支持几十到上百个视频连续处理。项目内置 FFmpeg，无需用户额外安装或配置环境变量。

## 功能说明

- **批量转写**：多选 / 拖拽多个 / 导入整个文件夹，按队列顺序依次处理，无需人工干预。
- **实时日志**：右侧日志窗口实时显示当前视频、状态、模型信息、GPU 信息、FFmpeg 输出、Whisper 输出、当前耗时、总耗时、剩余队列与识别文本，自动滚动到底部。每产生一个 Segment 即立即刷新。
- **GPU 信息**：固定显示 Engine / Model / Device / Compute / GPU / Status，方便确认是否启用 GPU。
- **任务控制**：开始转换、暂停队列、继续队列、停止当前任务、停止全部任务；处理完成自动进入下一项；关闭时提醒是否终止当前任务。
- **进度显示**：当前视频进度、整体进度（如 `3 / 25`）、已耗时、预计剩余时间。
- **模型设置**：模型（Tiny / Base / Small / Medium / Large-v3 / Distil-Large-v3，默认 Large-v3）、设备（Auto / GPU / CPU）、Compute Type（Auto / float16 / int8_float16 / int8 / float32）、语言（默认 zh，针对中文口播优化）。
- **输出**：默认输出 `视频名称.txt`（仅保留识别纯文本）；另生成 `run.log`，记录每个任务的开始时间、耗时、模型、GPU、是否成功及失败原因。
- **异常处理**：视频不存在 / 损坏、输出目录缺失、FFmpeg 异常、CUDA 不可用、显存不足、模型下载 / 加载失败、用户停止等均有提示并写入日志，可恢复错误自动跳到下一个视频。
- **工程扩展**：采用分层架构与 "基类 + 注册表" 导出模式，预留 SRT / VTT / Markdown / Word / PDF 导出、AI 总结 / 润色 / 分段 / 去口头禅、多模型切换与插件系统接口。

## 环境说明

- 操作系统：Windows 10 / 11（64 位）
- GPU（可选）：NVIDIA 显卡 + 驱动；无 GPU 自动使用 CPU
- Python（仅开发需要）：3.10+，推荐 3.13
- 内置依赖：Faster-Whisper、CTranslate2、PySide6、NVIDIA CUDA 运行库、FFmpeg 均随项目打包

> 最终用户无需安装 Python 或任何依赖，双击即可运行（见下方"使用方法"）。

## 使用方法

### 方式一：开箱即用（推荐）

打包后的程序位于 `dist\VideoTranscript\`：

1. 双击 `dist\VideoTranscript\VideoTranscript.exe` 启动。
2. 左侧点击 **添加视频** 或直接 **拖拽文件** 到视频列表（也可 **导入文件夹**）。
3. 在 **参数设置** 中选择模型 / 设备 / 语言 / 输出目录（默认即可）。
4. 点击 **开始转换**，右侧实时查看日志与进度。
5. 转换完成后，结果保存在输出目录（默认 `output\`），每个视频生成同名 `.txt`，并追加 `run.log`。

如需重新打包，双击 `build.bat`（会自动安装 PyInstaller 并生成 `dist\VideoTranscript\`）。

### 方式二：开发运行

```bash
# 创建并激活虚拟环境
python -m venv .venv
.venv\Scripts\Activate.ps1

# 安装依赖
pip install -r requirements.txt

# 首次使用: 下载内置 FFmpeg (launch.bat / build.bat 也会自动调用)
python scripts/download_ffmpeg.py

# 启动（双击 launch.bat 亦可）
python run.py
```

### 运行流程

```
添加视频 -> 开始转换
        ├─ 模型加载（整批仅一次：Device / Compute / Model）
        ├─ 逐个任务：
        │    ├─ FFmpeg 提取 16kHz 单声道音频（实时输出日志）
        │    ├─ Faster-Whisper 转录（每段实时刷新）
        │    └─ 导出 视频名.txt + 追加 run.log
        └─ 全部完成
```

启动日志示例：

```
Loading Faster-Whisper model...
Device: CUDA
Compute: float16
Model: large-v3
Model loaded successfully.
```

## 项目目录

```
视频创作/
├── run.py                      # 启动入口
├── launch.bat                  # 开发双击启动（无控制台）
├── build.bat                   # PyInstaller 打包脚本
├── VideoTranscript.spec        # PyInstaller 打包配置
├── requirements.txt            # 依赖清单
├── ffmpeg/bin/                 # FFmpeg 目录（ffmpeg.exe / ffprobe.exe 由脚本下载, 不入库）
├── scripts/
│   └── download_ffmpeg.py      # FFmpeg 下载脚本（首次使用前运行）
├── output/                     # 默认输出目录（*.txt + run.log）
├── appdata/                    # 运行时数据（配置 / 日志 / 运行后生成）
└── videotranscript/            # 主程序包
    ├── __init__.py
    ├── config/
    │   └── settings.py         # 统一配置（AppConfig + JSON 持久化 + 选项常量）
    ├── utils/
    │   ├── paths.py            # 路径解析（开发 / 打包兼容）
    │   ├── logger.py           # 统一日志（控制台 + 文件轮转 + GUI 订阅）
    │   ├── cuda_setup.py       # NVIDIA CUDA 运行库 DLL 注册
    │   └── device.py           # 设备 / Compute 检测 + GPU 信息
    ├── core/
    │   ├── engine.py           # Faster-Whisper 引擎（单例模型，CUDA 优先回退 CPU）
    │   ├── ffmpeg_manager.py   # FFmpeg 检测 + 音频提取
    │   ├── queue_manager.py    # 任务队列 + 暂停 / 继续 / 停止控制
    │   ├── transcriber.py      # 转写编排（提取 -> 转录 -> 导出 -> run.log）
    │   └── exporter.py         # 导出器（TXT 默认，SRT/VTT/Markdown 预留）
    ├── gui/
    │   ├── main_window.py      # 主窗口（布局 / 信号 / 任务控制 / 关闭确认）
    │   ├── workers.py          # 后台 QThread（回调转 Qt 信号）
    │   └── widgets/
    │       ├── video_list.py   # 视频列表 + 拖拽
    │       ├── settings_panel.py  # 模型设置面板
    │       ├── log_view.py     # 实时日志（自动滚动）
    │       ├── progress_panel.py  # 进度面板
    │       └── gpu_info_panel.py  # GPU 信息面板
    └── plugins/
        └── __init__.py         # 插件系统（预留接口）
```

## 常见问题

**Q：第一次启动很慢？**
A：首次使用某模型时会从 HuggingFace 下载（默认走国内镜像 `hf-mirror.com` 加速）。下载完成后缓存于用户目录，之后启动即用。Large-v3 约 3GB。

**Q：提示"未找到 FFmpeg"？**
A：运行 `python scripts/download_ffmpeg.py` 重新下载 `ffmpeg.exe` / `ffprobe.exe` 到 `ffmpegin\`（仓库不内置二进制以保持轻量）。`launch.bat` 与 `build.bat` 会在缺失时自动调用此脚本。

**Q：GPU 没有被启用（显示 CPU 模式）？**
A：请确认已安装 NVIDIA 显卡驱动；CUDA 运行库已随程序打包。若显存不足或 CUDA 加载失败，程序会自动降级到 CPU + int8 继续运行，不会崩溃。

**Q：识别结果不理想？**
A：默认 Large-v3 准确度最高；中文口播建议语言设为 `zh` 并启用 VAD。Compute Type 选 Auto 即可（GPU 用 float16，CPU 用 int8）。

**Q：处理过程中关闭窗口会怎样？**
A：会弹出确认框；确认后将终止当前任务并退出，已完成的视频结果不受影响。

**Q：如何切换 HuggingFace 镜像？**
A：设置环境变量 `HF_ENDPOINT`（默认 `https://hf-mirror.com`，海外可设为 `https://huggingface.co`）。

## 技术栈

- [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper) + CTranslate2 — 转录引擎
- [PySide6](https://www.qt.io/) (Qt for Python) — 桌面 GUI
- FFmpeg — 音频提取
- PyInstaller — 打包分发

## 许可证

[MIT License](LICENSE)