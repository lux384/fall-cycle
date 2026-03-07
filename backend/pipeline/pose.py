from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd


def _build_pose_columns() -> list[str]:
    cols = ["frame_id"]
    for idx in range(33):
        cols.extend([f"L{idx:02d}_x", f"L{idx:02d}_y", f"L{idx:02d}_z", f"L{idx:02d}_vis"])
    return cols


def _resolve_pose_task_model_path() -> Path | None:
    env_path = os.getenv("MEDIAPIPE_POSE_TASK_PATH", "").strip()
    if env_path:
        p = Path(env_path)
        if p.exists():
            return p

    repo_root = Path(__file__).resolve().parents[2]
    candidates = [
        repo_root / "training" / "model" / "pose_landmarker_full.task",
        repo_root / "training" / "model" / "pose_landmarker_lite.task",
        repo_root / "backend" / "model" / "pose_landmarker_full.task",
        repo_root / "backend" / "model" / "pose_landmarker_lite.task",
    ]
    for cand in candidates:
        if cand.exists():
            return cand
    return None


def _extract_with_tasks(
    cap,
    mp,
    cols: list[str],
    *,
    fps: float,
) -> tuple[list[dict[str, float]], int]:
    from mediapipe.tasks import python as mp_tasks_python  # pylint: disable=import-outside-toplevel
    from mediapipe.tasks.python import vision as mp_tasks_vision  # pylint: disable=import-outside-toplevel

    model_path = _resolve_pose_task_model_path()
    if model_path is None:
        raise RuntimeError(
            "MediaPipe Tasks API detected but no pose .task model found. "
            "Set MEDIAPIPE_POSE_TASK_PATH or place pose_landmarker_full.task under training/model/."
        )

    base_options = mp_tasks_python.BaseOptions(model_asset_path=str(model_path))
    options = mp_tasks_vision.PoseLandmarkerOptions(
        base_options=base_options,
        running_mode=mp_tasks_vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.5,
        min_pose_presence_confidence=0.5,
        min_tracking_confidence=0.5,
        output_segmentation_masks=False,
    )

    rows: list[dict[str, float]] = []
    frame_id = 0
    valid_landmark_frames = 0
    with mp_tasks_vision.PoseLandmarker.create_from_options(options) as landmarker:
        while True:
            ok, frame_bgr = cap.read()
            if not ok:
                break
            frame_rgb = frame_bgr[:, :, ::-1]
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
            timestamp_ms = int(round((frame_id / max(float(fps), 1e-6)) * 1000.0))
            result = landmarker.detect_for_video(mp_image, timestamp_ms)

            row: dict[str, float] = {"frame_id": frame_id}
            if not result.pose_landmarks:
                for idx in range(33):
                    row[f"L{idx:02d}_x"] = np.nan
                    row[f"L{idx:02d}_y"] = np.nan
                    row[f"L{idx:02d}_z"] = np.nan
                    row[f"L{idx:02d}_vis"] = np.nan
            else:
                lm = result.pose_landmarks[0]
                valid_landmark_frames += 1
                for idx in range(33):
                    point = lm[idx]
                    row[f"L{idx:02d}_x"] = float(point.x)
                    row[f"L{idx:02d}_y"] = float(point.y)
                    row[f"L{idx:02d}_z"] = float(point.z)
                    row[f"L{idx:02d}_vis"] = float(getattr(point, "visibility", np.nan))
            rows.append(row)
            frame_id += 1

    return rows, valid_landmark_frames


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
    valid_landmark_frames = 0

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
                        valid_landmark_frames += 1
                        for idx in range(33):
                            row[f"L{idx:02d}_x"] = float(lm[idx].x)
                            row[f"L{idx:02d}_y"] = float(lm[idx].y)
                            row[f"L{idx:02d}_z"] = float(lm[idx].z)
                            row[f"L{idx:02d}_vis"] = float(lm[idx].visibility)

                    rows.append(row)
                    frame_id += 1
        else:
            try:
                rows, valid_landmark_frames = _extract_with_tasks(cap, mp, cols, fps=fps)
                frame_id = len(rows)
            except Exception as exc:  # noqa: BLE001
                print(f"[POSE WARNING] Tasks fallback failed: {exc}")
                # Final fallback: keep pipeline alive with NaN landmarks.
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

    total_frames = frame_id
    valid_pct = (valid_landmark_frames / total_frames * 100.0) if total_frames > 0 else 0.0
    print(
        "[POSE DEBUG] "
        f"frames_total={total_frames} "
        f"frames_with_landmarks={valid_landmark_frames} "
        f"valid_landmark_pct={valid_pct:.2f}% "
        f"legacy_api={has_legacy_pose_api}"
    )

    return pd.DataFrame(rows, columns=cols), fps
