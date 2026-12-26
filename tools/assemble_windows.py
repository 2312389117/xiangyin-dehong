"""Assemble an isolated, portable Windows x64 directory from binary packages."""

from pathlib import Path
import shutil, zipfile, sys

B = Path(sys.argv[1]).resolve()
SOURCE = Path(__file__).resolve().parents[1]
DIST = B / "win" / "Xiangyin"
R = DIST / "runtime"
SITE = R / "Lib" / "site-packages"
PY = B / "win" / "pybase" / "python"
BASIC = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"


def copyfile(a, b):
    b.parent.mkdir(exist_ok=True, parents=True)
    shutil.copyfile(a, b)


def copytree(a, b):
    shutil.copytree(
        a,
        b,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(
            "__pycache__",
            "*.pyc",
            "*.pdb",
            "*.lib",
            "*.exp",
            "pip",
            "pip-*.dist-info",
            "ensurepip",
            "idlelib",
            "_tkinter*",
            "tkinter",
            "tcl86t.dll",
            "tk86t.dll",
            "turtledemo",
            "test",
            "tests",
            "_test*.pyd",
            "_ctypes_test.pyd",
        ),
    )


if not R.exists():
    for d in ["Lib", "DLLs"]:
        copytree(PY / d, R / d)
    for e in (
        "python312.dll",
        "python3.dll",
        "LICENSE.txt",
        "vcruntime140.dll",
        "vcruntime140_1.dll",
    ):
        copyfile(PY / e, R / e)
    (R / "python312._pth").write_text(
        "Lib\nDLLs\n.\nLib/site-packages\n../app\nimport site\n", encoding="ascii"
    )
    for w in sorted((B / "win" / "wheels").glob("*.whl")):
        with zipfile.ZipFile(w) as z:
            for n in z.namelist():
                # All required native libraries live in package directories.
                if (
                    n.endswith(("/", ".lib", ".dylib"))
                    or ".data/" in n
                    or ".." in Path(n).parts
                    or n.startswith(("/", "\\"))
                ):
                    continue
                if any(x in n.split("/") for x in ("tests", "__pycache__", "test")):
                    continue
                if (
                    n.startswith("_sounddevice_data/")
                    and n.endswith(".dll")
                    and not n.endswith("/libportaudio64bit.dll")
                ):
                    continue
                dest = SITE / n
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(z.read(n))
    # The Microsoft runtime already distributed with the NumPy wheel also
    # satisfies wxWidgets' import under its conventional file name.
    copyfile(next((SITE / "numpy.libs").glob("msvcp140-*.dll")), R / "msvcp140.dll")
    for f in ("model.int8.onnx", "tokens.txt", "README.md", "LICENSE"):
        copyfile(B / "models" / BASIC / f, DIST / "app" / BASIC / f)
for f in (SOURCE / "app").glob("*.py"):
    copyfile(f, DIST / "app" / f.name)
copyfile(B / "branding" / "Xiangyin.png", DIST / "app" / "Xiangyin.png")
if (B / "branding" / "Xiangyin.exe").exists():
    copyfile(B / "branding" / "Xiangyin.exe", DIST / "乡音输入.exe")
if (B / "licenses").is_dir():
    copytree(B / "licenses", DIST / "licenses")
if (SOURCE / "docs" / "使用说明.txt").exists():
    copyfile(SOURCE / "docs" / "使用说明.txt", DIST / "使用说明.txt")
print(
    "Assembled", sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file()), "bytes"
)
