from __future__ import annotations

import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from fastapi import UploadFile

APP_ROOT = Path(__file__).resolve().parents[2]
UPLOAD_DIR = APP_ROOT / "backend" / "tmp" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ACCEPTED_UPLOAD_SUFFIXES = {".mp4", ".webm"}


@dataclass(frozen=True)
class StoredUpload:
    path: Path
    suffix: str
    filename: str
    size_bytes: int
    copy_ms: float


def validate_upload_suffix(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in ACCEPTED_UPLOAD_SUFFIXES:
        raise ValueError("Unsupported video format. Accepted formats: .mp4, .webm.")
    return suffix


def build_upload_path(*, run_id: str, suffix: str) -> Path:
    return UPLOAD_DIR / f"{run_id}{suffix}"


def persist_upload(video: UploadFile, *, run_id: str, suffix: str) -> StoredUpload:
    target_path = build_upload_path(run_id=run_id, suffix=suffix)
    copy_start = time.perf_counter()
    with target_path.open("wb") as f:
        shutil.copyfileobj(video.file, f)
    copy_ms = (time.perf_counter() - copy_start) * 1000.0
    size_bytes = target_path.stat().st_size if target_path.exists() else 0
    return StoredUpload(
        path=target_path,
        suffix=suffix,
        filename=video.filename or target_path.name,
        size_bytes=size_bytes,
        copy_ms=copy_ms,
    )


def delete_file(path_str: str | Path) -> None:
    if not path_str:
        return
    path = Path(path_str)
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


def cleanup_files(paths: Iterable[str | Path]) -> int:
    count = 0
    for path in paths:
        if path:
            delete_file(path)
            count += 1
    return count
