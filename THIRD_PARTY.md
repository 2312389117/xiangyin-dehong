# 第三方组件与模型

乡音输入使用以下软件、模型和地名资料。软件包内的 licenses 目录包含随组件提供的许可声明，具体条款以各自许可为准。程序不会将语音上传给模型作者。

## 语音

- [SenseVoiceSmall](https://github.com/FunAudioLLM/SenseVoice) 来自阿里巴巴 FunAudioLLM 团队。基础包内置 [sherpa-onnx 转换的 int8 模型](https://k2-fsa.github.io/sherpa/onnx/sense-voice/pretrained.html)，保留原模型名 sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17、来源和 [FunASR 模型许可](https://github.com/modelscope/FunASR/blob/main/MODEL_LICENSE)。版权归 Alibaba Group 所有。
- 增强模式可自行选择从 [sherpa-onnx 官方模型发布页](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models) 下载 [Qwen3-ASR 0.6B](https://huggingface.co/Qwen/Qwen3-ASR-0.6B) 的量化转换版本。转换工作见 [Wasser1462/Qwen3-ASR-onnx](https://github.com/Wasser1462/Qwen3-ASR-onnx)。该模型未包含在基础下载包中。
- [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 和 [ONNX Runtime](https://github.com/microsoft/onnxruntime) 在电脑本地执行语音识别。
- [python-sounddevice](https://python-sounddevice.readthedocs.io/) 与 [PortAudio](https://www.portaudio.com/) 负责麦克风输入。

## 语言、界面与打包

- [行政区划资料](https://github.com/modood/Administrative-divisions-of-China) 用于构建德宏州地名表，基于 2023 年公开统计用区划数据选取词汇。区划称谓可能变化。
- [pypinyin](https://github.com/mozillazg/python-pinyin)、[RapidFuzz](https://github.com/rapidfuzz/RapidFuzz)、[NumPy](https://numpy.org/) 用于读音、拼写与音频处理。
- [wxPython](https://www.wxpython.org/) / [wxWidgets](https://www.wxwidgets.org/)、[PyObjC](https://pyobjc.readthedocs.io/) 和系统 API 负责桌面交互。
- [CPython](https://www.python.org/) 使用 [python-build-standalone](https://github.com/astral-sh/python-build-standalone) 构建。其他依赖包括 CFFI、pycparser 和 certifi。Mac 应用使用 [PyInstaller](https://pyinstaller.org/) 打包。Windows 启动器使用 LLVM-MinGW 生成。
- 个人词库与桌面快捷键的设计也参考了 [CapsWriter-Offline](https://github.com/HaujetZhao/CapsWriter-Offline) 和 [Handy](https://github.com/cjpais/Handy) 的使用方式。本项目独立发行，未获上述项目官方背书。
