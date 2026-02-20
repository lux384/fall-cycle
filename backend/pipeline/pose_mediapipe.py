from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple, List

import cv2
import numpy as np
import pandas as pd
import mediapipe as mp

mp_pose = mp.solutions.pose


@dataclass(frozen=True)
class PoseConfig:
    model_complexity: int = 1
    smooth_landmarks: bool = True
    enable_segmentation: bool = False
    min_detection_confidence: float = 0.5
    min_tracking_confidence: float = 0.5


def _empty_landmarks_row() -> Dict[str, float]:
    row: Dict[str, float] = {}
    for i in range(33):
        row[f"lm{i}_x"] = np.nan
        row[f"lm{i}_y"] = np.nan
        row[f"lm{i}_z"] = np.nan
        row[f"lm{i}_vis"] = np.nan
    return row


def extract_pose_from_frames_dir(
    frames_dir: Path,
    out_csv: Path,
    clip_id: str,
    stage: str,
    cfg: PoseConfig = PoseConfig(),
) -> Path:
    """
    Reads frames (*.jpg / *.png) from frames_dir and writes MediaPipe landmarks per frame to out_csv.
    Output columns:
      clip_id, stage, frame_idx, pose_conf, lm0_x, lm0_y, lm0_z, lm0_vis, ... lm32_*
    """
    out_csv.parent.mkdir(parents=True, exist_ok=True)

    # Accept jpg/png
    frame_files = sorted(list(frames_dir.glob("*.jpg")) + list(frames_dir.glob("*.png")))
    if not frame_files:
        raise FileNotFoundError(f"No frames found in: {frames_dir}")

    rows: List[dict] = []

    with mp_pose.Pose(
        static_image_mode=True,  # per-frame processing (stable for extracted frames)
        model_complexity=cfg.model_complexity,
        smooth_landmarks=cfg.smooth_landmarks,
        enable_segmentation=cfg.enable_segmentation,
        min_detection_confidence=cfg.min_detection_confidence,
        min_tracking_confidence=cfg.min_tracking_confidence,
    ) as pose:

        for frame_idx, fpath in enumerate(frame_files):
            img = cv2.imread(str(fpath))
            if img is None:
                continue

            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            res = pose.process(rgb)

            row = {
                "clip_id": clip_id,
                "stage": stage,
                "frame_idx": int(frame_idx),
            }

            if res.pose_landmarks:
                lms = res.pose_landmarks.landmark
                vis = []
                for i, lm in enumerate(lms):
                    row[f"lm{i}_x"] = float(lm.x)  # normalized
                    row[f"lm{i}_y"] = float(lm.y)  # normalized
                    row[f"lm{i}_z"] = float(lm.z)
                    row[f"lm{i}_vis"] = float(lm.visibility)
                    vis.append(lm.visibility)
                row["pose_conf"] = float(np.mean(vis)) if vis else 0.0
            else:
                row.update(_empty_landmarks_row())
                row["pose_conf"] = 0.0

            rows.append(row)

    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)
    return out_csv


def extract_pose_from_video(
    video_path: Path,
    out_csv: Path,
    clip_id: str,
    stage: str,
    cfg: PoseConfig = PoseConfig(),
    max_frames: Optional[int] = None,
) -> Path:
    """
    Direct MP4 -> pose CSV (for app inference or if you skip frame extraction).
    NOTE: For dataset consistency, you will usually do MP4 -> frames -> pose.
    """
    out_csv.parent.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    rows: List[dict] = []

    with mp_pose.Pose(
        static_image_mode=False,  # video stream mode
        model_complexity=cfg.model_complexity,
        smooth_landmarks=cfg.smooth_landmarks,
        enable_segmentation=cfg.enable_segmentation,
        min_detection_confidence=cfg.min_detection_confidence,
        min_tracking_confidence=cfg.min_tracking_confidence,
    ) as pose:

        frame_idx = 0
        while True:
            ok, img = cap.read()
            if not ok:
                break
            if max_frames is not None and frame_idx >= max_frames:
                break

            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            res = pose.process(rgb)

            row = {
                "clip_id": clip_id,
                "stage": stage,
                "frame_idx": int(frame_idx),
            }

            if res.pose_landmarks:
                lms = res.pose_landmarks.landmark
                vis = []
                for i, lm in enumerate(lms):
                    row[f"lm{i}_x"] = float(lm.x)
                    row[f"lm{i}_y"] = float(lm.y)
                    row[f"lm{i}_z"] = float(lm.z)
                    row[f"lm{i}_vis"] = float(lm.visibility)
                    vis.append(lm.visibility)
                row["pose_conf"] = float(np.mean(vis)) if vis else 0.0
            else:
                row.update(_empty_landmarks_row())
                row["pose_conf"] = 0.0

            rows.append(row)
            frame_idx += 1

    cap.release()

    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)
    return out_csv
