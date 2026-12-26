"""Package the three already-built releases on macOS, without private metadata."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

VERSION = "0.1.0"


def archive(build: Path, out: Path, platform: str) -> str:
    dst = out / f"Xiangyin-Dehong-{VERSION}-{platform}.zip"
    if dst.exists():
        raise FileExistsError(dst)
    if platform == "Windows-x64":
        root = build / "win" / "Xiangyin"
        if not (root / "乡音输入.exe").is_file():
            raise FileNotFoundError("No Windows application")
        with ZipFile(dst, "x", compression=ZIP_DEFLATED, compresslevel=6) as z:
            for file in sorted(root.rglob("*")):
                if file.is_symlink() or file.name in ("settings.json", "status.txt"):
                    raise ValueError(file)
                if (
                    file.is_file()
                    and file.name != ".DS_Store"
                    and file.suffix != ".pyc"
                ):
                    z.write(file, file.relative_to(root.parent))
    else:
        root = build / "mac" / platform.split("-")[1] / "乡音输入.app"
        subprocess.run(
            ["codesign", "--verify", "--deep", "--strict", str(root)], check=True
        )
        # Preserve bundle links and permissions and set the UTF-8 filename flag.
        with ZipFile(dst, "x", compression=ZIP_DEFLATED, compresslevel=6) as z:
            for file in [root, *sorted(root.rglob("*"))]:
                if file.name in (".DS_Store", "__MACOSX"):
                    continue
                rel = file.relative_to(root.parent).as_posix()
                if file.is_symlink():
                    target = os.readlink(file)
                    if os.path.isabs(target) or not file.resolve(
                        strict=True
                    ).is_relative_to(root):
                        raise ValueError(file)
                    info = ZipInfo(rel)
                    info.create_system = 3
                    info.external_attr = file.lstat().st_mode << 16
                    z.writestr(info, os.fsencode(target))
                else:
                    z.write(file, rel)
    with ZipFile(dst) as z:
        bad = z.testzip()
        if bad:
            raise ValueError(bad)
    with dst.open("rb") as f:
        checksum = hashlib.file_digest(f, "sha256").hexdigest()
    print(dst.name, dst.stat().st_size, flush=True)
    return f"{checksum}  {dst.name}\n"


if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor

    build, out = (Path(p).resolve() for p in sys.argv[1:])
    out.mkdir(exist_ok=True, parents=True)
    platforms = ["Windows-x64", "macOS-arm64", "macOS-x86_64"]
    with ThreadPoolExecutor(max_workers=3) as pool:
        checks = list(pool.map(lambda p: archive(build, out, p), platforms))
    with (out / "SHA256SUMS.txt").open("x", encoding="ascii") as f:
        f.writelines(checks)
