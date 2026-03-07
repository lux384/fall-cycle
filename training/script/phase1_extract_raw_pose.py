"""
scripts/phase1_extract_raw_pose.py

PHASE 1 — Raw pose extraction (class-agnostic)

Input:
  data/{Normal,Pre-Fall,Fall,Post-Fall}/*.mp4

Output:
  pose_keypoints/{label}/{clip_stem}_raw_pose.csv

Rules:
- NO hardcoded labels: folder name becomes label
- Extract ALL 33 MediaPipe Pose landmarks per frame: x, y, z, visibility
- Columns: Frame_ID, label, L00_x..L32_vis (132 landmark columns + 2)
- If pose not detected in a frame -> NaNs for landmarks in that frame
- Folder-level try/except: if a folder breaks, continue with next folder
- File-level try/except: corrupted video logs and continues
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import mediapipe as mp
import numpy as np
import pandas as pd
from tqdm import tqdm


CATEGORIES = ["Normal", "Pre-Fall", "Fall", "Post-Fall"]


def setup_logger(log_path: Path) -> logging.Logger:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("phase1_extract")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")

    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(fmt)
    fh.setLevel(logging.INFO)

    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    sh.setLevel(logging.INFO)

    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger


def build_columns() -> List[str]:
    cols = ["Frame_ID", "label"]
    for i in range(33):
        cols.extend([f"L{i:02d}_x", f"L{i:02d}_y", f"L{i:02d}_z", f"L{i:02d}_vis"])
    return cols


def extract_raw_pose_df(
    video_path: Path,
    label: str,
    *,
    model_complexity: int = 1,
    min_detection_confidence: float = 0.5,
    min_tracking_confidence: float = 0.5,
) -> pd.DataFrame:
    mp_pose = mp.solutions.pose
    cols = build_columns()

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    rows: List[Dict[str, float]] = []
    frame_id = 0

    try:
        with mp_pose.Pose(
            static_image_mode=False,
            model_complexity=model_complexity,
            smooth_landmarks=True,
            enable_segmentation=False,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        ) as pose:
            while True:
                ok, frame_bgr = cap.read()
                if not ok:
                    break

                frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
                results = pose.process(frame_rgb)

                row: Dict[str, float] = {"Frame_ID": frame_id, "label": label}

                if results.pose_landmarks is None:
                    for i in range(33):
                        row[f"L{i:02d}_x"] = np.nan
                        row[f"L{i:02d}_y"] = np.nan
                        row[f"L{i:02d}_z"] = np.nan
                        row[f"L{i:02d}_vis"] = np.nan
                else:
                    lm = results.pose_landmarks.landmark
                    for i in range(33):
                        row[f"L{i:02d}_x"] = float(lm[i].x)
                        row[f"L{i:02d}_y"] = float(lm[i].y)
                        row[f"L{i:02d}_z"] = float(lm[i].z)
                        row[f"L{i:02d}_vis"] = float(lm[i].visibility)

                rows.append(row)
                frame_id += 1

    finally:
        cap.release()

    return pd.DataFrame(rows, columns=cols)


def process_folder(
    input_dir: Path,
    output_dir: Path,
    label: str,
    logger: logging.Logger,
    overwrite: bool,
    mp_params: dict,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    videos = sorted(input_dir.glob("*.mp4"))

    if not videos:
        logger.info(f"[SKIP] No videos found in {input_dir}")
        return

    logger.info(f"[FOLDER] {label}: {len(videos)} video(s)")

    for video_path in tqdm(videos, desc=f"Phase 1: {label}", unit="video"):
        out_csv = output_dir / f"{video_path.stem}_raw_pose.csv"
        if out_csv.exists() and not overwrite:
            continue

        try:
            df = extract_raw_pose_df(video_path, label, **mp_params)
            df.to_csv(out_csv, index=False)
        except Exception as e:
            logger.error(f"[VIDEO_FAIL] {label}/{video_path.name} | {e}")
            continue


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data_root", default="data")
    ap.add_argument("--out_root", default="pose_keypoints")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--log_path", default="results/phase1_extract.log")

    ap.add_argument("--model_complexity", type=int, default=1, choices=[0, 1, 2])
    ap.add_argument("--min_det_conf", type=float, default=0.5)
    ap.add_argument("--min_track_conf", type=float, default=0.5)
    args = ap.parse_args()

    root = Path.cwd()
    data_root = (root / args.data_root).resolve()
    out_root = (root / args.out_root).resolve()

    logger = setup_logger((root / args.log_path).resolve())

    mp_params = dict(
        model_complexity=args.model_complexity,
        min_detection_confidence=args.min_det_conf,
        min_tracking_confidence=args.min_track_conf,
    )

    for label in CATEGORIES:
        try:
            in_dir = data_root / label
            out_dir = out_root / label
            if not in_dir.exists():
                logger.error(f"[FOLDER_MISSING] {in_dir}")
                continue
            process_folder(in_dir, out_dir, label, logger, args.overwrite, mp_params)
        except Exception as e:
            logger.error(f"[FOLDER_FAIL] {label} | {e}")
            continue

    logger.info("Phase 1 complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())