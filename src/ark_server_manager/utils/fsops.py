"""Filesystem helpers for integrity and archives."""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path


def count_files_and_bytes(root: Path) -> tuple[int, int]:
    if not root.is_dir():
        return 0, 0
    total_files = 0
    total_bytes = 0
    for p in root.rglob("*"):
        if p.is_file():
            total_files += 1
            try:
                total_bytes += p.stat().st_size
            except OSError:
                continue
    return total_files, total_bytes


def zip_directory(src_dir: Path, dest_zip: Path) -> int:
    """Zip contents of src_dir into dest_zip; returns size in bytes."""
    dest_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in src_dir.rglob("*"):
            if path.is_file():
                arc = path.relative_to(src_dir).as_posix()
                zf.write(path, arcname=arc)
    return dest_zip.stat().st_size


def unzip_to_directory(zip_path: Path, dest_dir: Path) -> None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(dest_dir)


def mirror_directory(src: Path, dst: Path) -> None:
    """Replace ``dst`` with a recursive copy of ``src`` (both directories)."""
    if not src.is_dir():
        raise FileNotFoundError(f"Mirror source is not a directory: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
