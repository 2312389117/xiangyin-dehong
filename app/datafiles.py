"""User data, resources and the opt-in offline language model."""

from __future__ import annotations
import os, sys, hashlib, json, shutil, tempfile, tarfile
from pathlib import Path

VERSION = "0.1.0"
NAME = "乡音输入"
BASIC = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
PLUS = "sherpa-onnx-qwen3-asr-0.6B-int8-2026-03-25"
BASIC_HASH = "7d1efa2138a65b0b488df37f8b89e3d91a60676e416f515b952358d83dfd347e"
PLUS_HASH = "393f8a14e2f5fb96746aaab342997a40641001fbd5bf9592a080a8329178ee96"
PLUS_SIZE = 878702423
BASE_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
REQUIRED = (
    "conv_frontend.onnx",
    "encoder.int8.onnx",
    "decoder.int8.onnx",
    "tokenizer/vocab.json",
    "tokenizer/merges.txt",
    "tokenizer/tokenizer_config.json",
)
FROZEN = hasattr(sys, "_MEIPASS")
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
WIN = sys.platform == "win32"
USER = (
    Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    / "XiangyinDehong"
    if WIN
    else Path.home() / "Library" / "Application Support" / "XiangyinDehong"
)
PREFS = USER / "settings.json"
DEFAULTS = {
    "vocab": "",
    "mic": "",
    "auto": True,
    "enhanced": False,
    "key": 0,
    "toggle": False,
}


def prefs():
    try:
        data = json.loads(PREFS.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError()
        cfg = {
            k: data[k] if type(data.get(k)) is type(v) else v
            for k, v in DEFAULTS.items()
        }
        if not 0 <= cfg["key"] <= 3:
            cfg["key"] = 0
        return cfg
    except (OSError, ValueError):
        return DEFAULTS.copy()


def save(cfg):
    USER.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", dir=USER, encoding="utf-8", delete=False
    ) as dst:
        json.dump({k: cfg[k] for k in DEFAULTS}, dst, ensure_ascii=False, indent=2)
    os.replace(dst.name, PREFS)


def present(folder):
    return all((folder / f).is_file() for f in REQUIRED)


def digest(path):
    with path.open("rb") as inp:
        return hashlib.file_digest(inp, "sha256").hexdigest()


def install_plus(file, folder, progress, cancel):
    """Process only known regular files, never follow asset paths."""
    progress("正在核对增强模型", 0.85)
    if file.stat().st_size != PLUS_SIZE or digest(file) != PLUS_HASH:
        raise ValueError("增强包没有通过校验，请重新下载原始压缩包。")
    folder.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if present(folder):
        return
    with tempfile.TemporaryDirectory(dir=folder.parent, prefix=".unpack-") as tmp:
        path = Path(tmp) / PLUS
        found = set()
        progress("正在解压，请稍等", 0.90)
        with tarfile.open(file, mode="r|bz2", bufsize=1024 * 256) as tf:
            for entry in tf:
                if cancel.is_set():
                    raise InterruptedError
                if not entry.name.startswith(PLUS + "/"):
                    continue
                rel = entry.name[len(PLUS) + 1 :]
                if rel not in REQUIRED:
                    continue
                if rel in found or not entry.isfile() or entry.size > 1_200_000_000:
                    raise ValueError("增强包文件异常，请重新下载。")
                dest = path / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                with tf.extractfile(entry) as inp, dest.open("xb") as out:
                    while chunk := inp.read(1024 * 1024):
                        if cancel.is_set():
                            raise InterruptedError
                        out.write(chunk)
                found.add(rel)
        if not present(path):
            raise ValueError("增强包内容不完整。")
        if cancel.is_set():
            raise InterruptedError
        if folder.exists():
            raise ValueError("模型目录已有不完整的文件，请先移走再试。")
        path.rename(folder)
    progress("增强模型已就绪", 1.0)


def acquire_plus(progress, cancel, local=None):
    """Only reached after an explicit button press."""
    import urllib.request, ssl, certifi

    USER.mkdir(mode=0o700, parents=True, exist_ok=True)
    if present(USER / PLUS):
        return
    if shutil.disk_usage(USER).free < (1_500_000_000 if local else 2_400_000_000):
        raise ValueError("可用空间不足，请预留至少 2.4 GB。")
    if local:
        install_plus(Path(local), USER / PLUS, progress, cancel)
        return
    with tempfile.TemporaryDirectory(dir=USER, prefix=".download-") as tmp:
        out = Path(tmp) / "enhanced.tar.bz2"
        tls = ssl.create_default_context(cafile=certifi.where())
        with (
            urllib.request.urlopen(
                BASE_URL + PLUS + ".tar.bz2", timeout=35, context=tls
            ) as src,
            out.open("xb") as dst,
        ):
            if not src.geturl().startswith("https://"):
                raise OSError()
            while chunk := src.read(256 * 1024):
                if cancel.is_set():
                    raise InterruptedError
                dst.write(chunk)
                if dst.tell() > PLUS_SIZE:
                    raise ValueError("文件大小不匹配。")
                progress(
                    "下载增强模型  %d / 879 MB" % (dst.tell() // 1000000),
                    0.84 * dst.tell() / PLUS_SIZE,
                )
        install_plus(out, USER / PLUS, progress, cancel)
