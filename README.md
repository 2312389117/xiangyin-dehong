# 乡音输入 · 德宏版

直接用电脑或耳机麦克风说话，把带云南德宏口音的普通话、部分当地汉话转成简体中文。**不用 ESP32、遥控器、Python 或账号。** 解压后就能离线听写。

[查看最新版本](https://github.com/2312389117/xiangyin-dehong/releases/latest) · [使用说明](docs/使用说明.txt) · [从源码运行](docs/BUILD.md) · [第三方组件](THIRD_PARTY.md)

## 下载 0.1.0 试用版

| 电脑 | 下载完整包 | 启动方式 |
| --- | --- | --- |
| Windows 10 / 11，64 位 Intel 或 AMD | [Windows x64 · 216 MB](https://github.com/2312389117/xiangyin-dehong/releases/download/v0.1.0/Xiangyin-Dehong-0.1.0-Windows-x64.zip) | 全部解压，打开 Xiangyin 文件夹，双击「乡音输入.exe」 |
| macOS 14 或更新，Apple 芯片 | [Mac M 系列 · 199 MB](https://github.com/2312389117/xiangyin-dehong/releases/download/v0.1.0/Xiangyin-Dehong-0.1.0-macOS-arm64.zip) | 解压，将「乡音输入.app」拖入「应用程序」 |
| macOS 14 或更新，Intel 芯片 | [Mac Intel · 204 MB](https://github.com/2312389117/xiangyin-dehong/releases/download/v0.1.0/Xiangyin-Dehong-0.1.0-macOS-x86_64.zip) | 同上 |

Mac 可在苹果菜单的「关于本机」查看芯片。GitHub 自动生成的 Source code 仅供开发，**日常使用请选上表的完整包**。

这是未取得 Windows 发布者签名、未经 Apple 公证的试用版，系统可能提示来源未验证。先核对仓库地址和 [SHA-256 校验值](https://github.com/2312389117/xiangyin-dehong/releases/download/v0.1.0/SHA256SUMS.txt)，再决定是否信任。Mac 若提示无法验证开发者，请参考 [Apple 的打开说明](https://support.apple.com/zh-cn/102445)。请保留系统安全防护，受管理设备请遵循单位规定。

<img src="docs/preview.png" width="450" alt="乡音输入主窗口示意，含麦克风状态、听写文字、复制、词库和设置">

## 第一次听写

1. 有内置麦克风可以直接用。Mac mini 可连接带麦耳机、显示器麦克风或外接麦克风。在「设置」里选好输入设备。
2. 打开应用，点「开始听写」，同意麦克风权限。看到计时再说「明天从芒市去瑞丽，下午去姐告口岸」，讲完点「停止听写」。主窗口先预览，点「复制」后可在文档里修改。
3. 保持程序运行，点进文档输入框。Windows 按住 **Ctrl + Alt + D**，Mac 按住 **Control + Option + D**，看到收音提示再说话，讲完松开所有键。默认尝试粘贴到原窗口，**不会替你按回车**。可以在设置中改为按一次开始、再按一次结束，也能换键或关闭自动粘贴。
4. Mac 自动粘贴还需在「系统设置 → 隐私与安全性 → 辅助功能」中允许乡音输入。只预览、复制可不给此权限。Windows 请检查麦克风隐私设置中是否允许桌面应用使用麦克风。

**没有上屏时**先看主窗口。切换应用、剪贴板被改动、原剪贴板包含图片等情况可能跳过粘贴，仍可点「复制」。同一程序内切换输入框未必能检测到。请勿在终端、密码框或敏感字段试用。

## 德宏适配做了什么

- 内置 [SenseVoiceSmall](https://github.com/FunAudioLLM/SenseVoice) 量化模型，用 [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 在本地运行。按读音和句子里的出行、行政区划等线索处理芒市、瑞丽、陇川、盈江、梁河、畹町、姐告、章凤等地名。
- 例如把「从忙市去瑞里」校为「从芒市去瑞丽」，保留「买两盒茶」「这把刀很锐利」。对「明天克芒市」这类有明确目的地的口语尝试输出「明天去芒市」。中英混说兼顾 Blender、Codex 等词，区分软件名和 .blend 文件。
- 打开个人词库，每行写一条。写「芒仕=芒市」可在两种模式中执行明确替换。只写词名主要用于增强模式的识别提示。最多 25 条，正确词合计 160 字。建议用有辨识度的短语，避免误改日常用字。
- 每次最多 30 秒。可选的 **Qwen3-ASR 0.6B 增强模式**会再做一次本地识别，结合语境比对结果，可能较慢，也可能出错。超过 20 秒自动使用基础模型。设置中可手动下载增强包，或导入[官方原始压缩包](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-qwen3-asr-0.6B-int8-2026-03-25.tar.bz2)，约 879 MB，安装时预留 2.4 GB。

本版使用通用语音模型和德宏词汇规则，没有用全州真人语料训练专属声学模型。对话里方言越重，越需要核对结果。暂不提供傣语、景颇语等语言的翻译。

## 隐私与反馈

听写在本机处理，应用不保存录音或听写历史，不上传音频和文本。主动下载增强包时会连接 GitHub。自动粘贴会短暂使用系统剪贴板，系统历史、云剪贴板或第三方工具可能保留文字。词库、设置和可选模型留在本机，移除方式见[使用说明](docs/使用说明.txt)。

试用前已在 Apple 芯片 Mac、Rosetta 下的 Intel 版及 Wine 下的 Windows x64 版检查解压、模型加载、界面与快捷键注册，并做合成语音和文本回归测试。还需验证 Windows、Intel Mac 真机和不同县市的真人连续听写。尚无可信的德宏口音准确率数据。

欢迎在 [Issues](https://github.com/2312389117/xiangyin-dehong/issues) 留下**脱敏后的**「实际输出 → 希望输出」、系统、基础或增强模式、可选的大致口音区域。无需提供原声、姓名、住址或真实聊天记录。
