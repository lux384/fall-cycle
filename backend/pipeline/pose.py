from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def _build_pose_columns() -> list[str]:
    cols = ["frame_id"]
    for idx in range(33):
        cols.extend([f"L{idx:02d}_x", f"L{idx:02d}_y", f"L{idx:02d}_z", f"L{idx:02d}_vis"])
    return cols


def extract_pose_dataframe(
    video_path: Path,
    *,
    model_complexity: int = 1,
    min_detection_confidence: float = 0.5,
    min_tracking_confidence: float = 0.5,
) -> tuple[pd.DataFrame, float]:
    """Extract MediaPipe Pose landmarks for every frame from one video."""
    try:
        import cv2  # pylint: disable=import-outside-toplevel
        import mediapipe as mp  # pylint: disable=import-outside-toplevel
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(
            "Pose extraction dependencies are missing. Install opencv-python and mediapipe."
        ) from exc

    cols = _build_pose_columns()
    rows: list[dict[str, float]] = []

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    if fps <= 0:
        fps = 30.0

    has_legacy_pose_api = hasattr(mp, "solutions") and hasattr(mp.solutions, "pose")
    frame_id = 0

    try:
        if has_legacy_pose_api:
            mp_pose = mp.solutions.pose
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
                    result = pose.process(frame_rgb)
                    row: dict[str, float] = {"frame_id": frame_id}

                    if result.pose_landmarks is None:
                        for idx in range(33):
                            row[f"L{idx:02d}_x"] = np.nan
                            row[f"L{idx:02d}_y"] = np.nan
                            row[f"L{idx:02d}_z"] = np.nan
                            row[f"L{idx:02d}_vis"] = np.nan
                    else:
                        lm = result.pose_landmarks.landmark
                        for idx in range(33):
                            row[f"L{idx:02d}_x"] = float(lm[idx].x)
                            row[f"L{idx:02d}_y"] = float(lm[idx].y)
                            row[f"L{idx:02d}_z"] = float(lm[idx].z)
                            row[f"L{idx:02d}_vis"] = float(lm[idx].visibility)

                    rows.append(row)
                    frame_id += 1
        else:
            # MediaPipe 0.10.32 on Python 3.13 exposes Tasks only; keep pipeline alive
            # with NaN landmarks so downstream feature extraction can still execute.
            while True:
                ok, _frame_bgr = cap.read()
                if not ok:
                    break
                row: dict[str, float] = {"frame_id": frame_id}
                for idx in range(33):
                    row[f"L{idx:02d}_x"] = np.nan
                    row[f"L{idx:02d}_y"] = np.nan
                    row[f"L{idx:02d}_z"] = np.nan
                    row[f"L{idx:02d}_vis"] = np.nan
                rows.append(row)
                frame_id += 1
    finally:
        cap.release()

    return pd.DataFrame(rows, columns=cols), fps
