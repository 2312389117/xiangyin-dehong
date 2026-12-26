# 源码运行与构建

日常使用请直接下载 [Releases](https://github.com/2312389117/xiangyin-dehong/releases)。以下命令从项目根目录运行。使用 CPython 3.12。桌面层针对 macOS 和 Windows 开发。构建测试使用 macOS，Windows 包从官方预编译 Python 运行时和 wheel 交叉组装。

## 开发运行

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python tools/basic_model.py
python app/xiangyin.py
```

Windows 可用 `py -3.12 -m venv .venv` 建环境，随后将各命令中的 python 改为 `.venv\Scripts\python.exe`。不要切换到系统级 Python。源码方式可能需要给启动它的终端授予麦克风权限。单元测试不下载模型，不使用真实麦克风、剪贴板或前台输入框。

模型助手从 [sherpa-onnx 发布页](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models) 读取原始压缩包，核对 SHA-256 后仅提取所需文件。也可传入 `--archive 本地路径.tar.bz2`。基础包文件名和哈希如下。

```text
sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17.tar.bz2
7d1efa2138a65b0b488df37f8b89e3d91a60676e416f515b952358d83dfd347e
```

可选增强模型的来源、解包白名单和校验值见 [app/datafiles.py](../app/datafiles.py)。词库与地名规则见 [app/recognizer.py](../app/recognizer.py)。模型权重和个人设置均不提交到 Git。

## 构建前准备

使用干净的工作目录。以下在 macOS 上执行，Python 环境按上节准备。

```sh
python -m pip install Pillow==13.0.0 PyInstaller==6.22.3
export XIANGYIN_BUILD="$PWD/build"
mkdir -p build/licenses build/models build/win/wheels build/win/pybase
cp NOTICE.txt THIRD_PARTY.md build/licenses/
python tools/branding.py build/branding
python tools/basic_model.py --models build/models
```

如果已用上节的脚本生成了 app 下的基础模型，可将该模型目录复制到 build/models 下，省去最后一步。NOTICE.txt 汇总了各组件的许可，发布包里也可以按组件分开附带，须保留原名、出处及相应许可，参见 [THIRD_PARTY.md](../THIRD_PARTY.md)。

## Mac

分别在 arm64 与 x86_64 Python 环境中运行。Apple 芯片 Mac 上可安装 Intel 架构 Python，在 Rosetta 下构建 Intel 版。每种架构单独准备虚拟环境，避免混用动态库。

```sh
arch="$(python -c 'import platform; print(platform.machine())')"
d="$XIANGYIN_BUILD/mac/$arch"
python -m PyInstaller --distpath "$d" --workpath "$d/temp" tools/mac.spec
codesign --verify --deep --strict "$d/乡音输入.app"
"$d/乡音输入.app/Contents/MacOS/Xiangyin" --self-test
"$d/乡音输入.app/Contents/MacOS/Xiangyin" --gui-test
```

构建产生的是本地临时签名。没有 Developer ID，未提交 Apple 公证。验证签名完整性不代表 Apple 已审核应用。

## Windows x64

构建机使用 [LLVM-MinGW 20261215](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261215) 的 `llvm-mingw-20261215-ucrt-macos-universal.tar.xz`，SHA-256 为 `b4351e7d29b9b0a706802a29e9006b0c617e06608d8d781d521d463c783bf46c`。校验后将其 bin 放入本次构建的 PATH。

下载 [CPython 3.12.16 Windows x64 install_only_stripped](https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz) 到 build/win.tar.gz，按下列步骤组装。换依赖版本时请使用全新的构建目录。

```sh
echo '51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da  build/win.tar.gz' | shasum -a 256 -c - && tar -xzf build/win.tar.gz -C build/win/pybase
grep -v '^pyobjc' requirements.txt >build/win/requirements.txt
python -m pip download --platform win_amd64 --abi cp312 --implementation cp --python-version 3.12 --only-binary=:all: --no-deps -r build/win/requirements.txt -d build/win/wheels
cp tools/launch.manifest tools/launch.rc build/branding/
(
  cd build/branding
  x86_64-w64-mingw32-windres launch.rc -O coff -o launch.o
  x86_64-w64-mingw32-clang -Oz -s -municode -mwindows ../../tools/launcher.c launch.o -lshell32 -luser32 -o Xiangyin.exe
)
python tools/assemble_windows.py build
```

在 Windows 上进入 build\win\Xiangyin，使用 PowerShell 检查退出码，0 表示成功。自检会临时注册快捷键，不会收音，测试时请先退出正在运行的乡音输入。

```powershell
(Start-Process -FilePath '.\乡音输入.exe' -ArgumentList '--self-test' -PassThru -Wait).ExitCode
(Start-Process -FilePath '.\乡音输入.exe' -ArgumentList '--gui-test' -PassThru -Wait).ExitCode
```

## 发布前

```sh
python tools/package.py build outputs
(cd outputs && shasum -a 256 -c SHA256SUMS.txt)
```

使用全新输出目录。确保只包含三个 ZIP 和校验清单。解压后重新执行自检，并核对包内没有个人设置、音频、设备标识或本地开发路径。正式兼容性测试还需在两种系统的真实麦克风上检查首次授权、快捷键、切换输入设备、断网听写、自动粘贴和取消。
