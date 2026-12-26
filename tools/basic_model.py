"""Fetch or import the pinned SenseVoice archive for development or packaging."""

from pathlib import Path
import argparse
import shutil
import ssl
import sys
import tarfile
import tempfile
import urllib.request

import certifi

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from datafiles import BASE_URL, BASIC, BASIC_HASH, digest

FILES = {"model.int8.onnx", "tokens.txt", "LICENSE", "README.md"}


def install(archive, models):
    if digest(archive) != BASIC_HASH:
        raise ValueError("SenseVoice archive does not match the expected SHA-256")
    models.mkdir(parents=True, exist_ok=True)
    if (models / BASIC).exists():
        raise FileExistsError(models / BASIC)
    with tempfile.TemporaryDirectory(dir=models) as td:
        dest = Path(td) / BASIC
        dest.mkdir()
        with tarfile.open(archive, "r|bz2") as tf:
            for entry in tf:
                name = entry.name.removeprefix(BASIC + "/")
                if (
                    name not in FILES
                    or not entry.isfile()
                    or entry.name != f"{BASIC}/{name}"
                ):
                    continue
                with tf.extractfile(entry) as src, (dest / name).open("xb") as out:
                    shutil.copyfileobj(src, out)
        if set(p.name for p in dest.iterdir()) != FILES:
            raise ValueError("Incomplete model")
        dest.rename(models / BASIC)
    print("Ready:", models / BASIC)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--archive", type=Path, help="use a previously downloaded .tar.bz2"
    )
    parser.add_argument("--models", type=Path, default=ROOT / "app")
    args = parser.parse_args()
    if args.archive:
        install(args.archive, args.models)
    else:
        url = BASE_URL + BASIC + ".tar.bz2"
        ctx = ssl.create_default_context(cafile=certifi.where())
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / "base.tar.bz2"
            with (
                urllib.request.urlopen(url, timeout=90, context=ctx) as src,
                archive.open("xb") as dst,
            ):
                shutil.copyfileobj(src, dst)
            install(archive, args.models)
