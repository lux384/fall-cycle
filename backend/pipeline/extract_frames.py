from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

import cv2


@dataclass(frozen=True)
class FrameExtractConfig:
    target_fps: int = 30
    img_ext: str = "jpg"          # "jpg" or "png"
    quality: int = 95             # JPEG quality (1-100). Only used for jpg.
    max_frames: Optional[int] = None  # for debugging; None = no limit


def extract_frames(
    video_path: Path,
    out_dir: Path,
    fps: int = 30,
    img_ext: str = "jpg",
    quality: int = 95,
    max_frames: Optional[int] = None,
) -> Dict[str, object]:
    """
    Extract frames from a video at approximately `fps` and save to out_dir.
    Frames are named: 000000.jpg, 000001.jpg, ...

    Returns metadata dict: width, height, native_fps, target_fps, frame_count, step
    """
    video_path = Path(video_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise FileNotFoundError(f"Cannot open video: {video_path}")

    native_fps = cap.get(cv2.CAP_PROP_FPS)
    if not native_fps or native_fps <= 0:
        native_fps = 30.0  # fallback if metadata missing

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    # Compute sampling step (grab every Nth native frame)
    step = max(int(round(native_fps / float(fps))), 1)

    # Write settings
    write_params = []
    ext = img_ext.lower().lstrip(".")
    if ext not in ("jpg", "jpeg", "png"):
        raise ValueError(f"Unsupported img_ext: {img_ext}. Use jpg or png.")

    if ext in ("jpg", "jpeg"):
        write_params = [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)]

    idx_native = 0
    idx_out = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        if idx_native % step == 0:
            fname = f"{idx_out:06d}.{ext}"
            out_path = out_dir / fname

            if write_params:
                cv2.imwrite(str(out_path), frame, write_params)
            else:
                cv2.imwrite(str(out_path), frame)

            idx_out += 1

            if max_frames is not None and idx_out >= max_frames:
                break

        idx_native += 1

    cap.release()

    return {
        "video": str(video_path),
        "out_dir": str(out_dir),
        "width": width,
        "height": height,
        "native_fps": float(native_fps),
        "target_fps": int(fps),
        "step": int(step),
        "frame_count": int(idx_out),
    }
