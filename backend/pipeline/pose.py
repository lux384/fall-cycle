from __future__ import annotations

import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULT_TARGET_POSE_FPS = 15.0
DEFAULT_MAX_POSE_DIM = 960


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


def _get_pose_runtime_config() -> tuple[float, int]:
    raw_target_fps = os.getenv("FALLSIGHT_POSE_TARGET_FPS", "").strip()
    raw_max_dim = os.getenv("FALLSIGHT_POSE_MAX_DIM", "").strip()

    try:
        target_fps = float(raw_target_fps) if raw_target_fps else DEFAULT_TARGET_POSE_FPS
    except ValueError:
        target_fps = DEFAULT_TARGET_POSE_FPS

    try:
        max_dim = int(raw_max_dim) if raw_max_dim else DEFAULT_MAX_POSE_DIM
    except ValueError:
        max_dim = DEFAULT_MAX_POSE_DIM

    return max(1.0, target_fps), max(1, max_dim)


def _resize_for_pose(frame_bgr, cv2, max_dim: int):
    height, width = frame_bgr.shape[:2]
    largest_dim = max(height, width)
    if largest_dim <= max_dim:
        return frame_bgr, 1.0

    scale = max_dim / float(largest_dim)
    resized = cv2.resize(
        frame_bgr,
        (max(1, int(round(width * scale))), max(1, int(round(height * scale)))),
        interpolation=cv2.INTER_AREA,
    )
    return resized, scale


def _empty_landmark_row(frame_id: int) -> dict[str, float]:
    row: dict[str, float] = {"frame_id": frame_id}
    for idx in range(33):
        row[f"L{idx:02d}_x"] = np.nan
        row[f"L{idx:02d}_y"] = np.nan
        row[f"L{idx:02d}_z"] = np.nan
        row[f"L{idx:02d}_vis"] = np.nan
    return row


def _interpolate_landmark_gaps(df: pd.DataFrame) -> pd.DataFrame:
    landmark_cols = [col for col in df.columns if col != "frame_id"]
    if not landmark_cols:
        return df
    df = df.copy()
    df[landmark_cols] = (
        df[landmark_cols]
        .interpolate(limit_direction="both")
        .bfill()
        .ffill()
    )
    return df


def _extract_with_tasks(
    cap,
    mp,
    cols: list[str],
    *,
    fps: float,
    cv2,
    frame_step: int,
    max_pose_dim: int,
) -> tuple[list[dict[str, float]], int, int, bool]:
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
    pose_inference_frames = 0
    resize_applied = False
    with mp_tasks_vision.PoseLandmarker.create_from_options(options) as landmarker:
        while True:
            ok, frame_bgr = cap.read()
            if not ok:
                break
            if frame_id % frame_step != 0:
                rows.append(_empty_landmark_row(frame_id))
                frame_id += 1
                continue

            pose_inference_frames += 1
            pose_frame_bgr, scale = _resize_for_pose(frame_bgr, cv2, max_pose_dim)
            resize_applied = resize_applied or scale < 0.999
            frame_rgb = pose_frame_bgr[:, :, ::-1]
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
            timestamp_ms = int(round((frame_id / max(float(fps), 1e-6)) * 1000.0))
            result = landmarker.detect_for_video(mp_image, timestamp_ms)

            row: dict[str, float] = {"frame_id": frame_id}
            if not result.pose_landmarks:
                row = _empty_landmark_row(frame_id)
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

    return rows, valid_landmark_frames, pose_inference_frames, resize_applied


def extract_pose_dataframe(
    video_path: Path,
    *,
    model_complexity: int = 1,
    min_detection_confidence: float = 0.5,
    min_tracking_confidence: float = 0.5,
) -> tuple[pd.DataFrame, float, dict[str, float | int | bool]]:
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
    target_pose_fps, max_pose_dim = _get_pose_runtime_config()

    pose_start = time.perf_counter()
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    if fps <= 0:
        fps = 30.0
    frame_step = max(1, int(round(fps / target_pose_fps)))
    actual_pose_fps = fps / frame_step
    frame_count_estimate = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    has_legacy_pose_api = hasattr(mp, "solutions") and hasattr(mp.solutions, "pose")
    frame_id = 0
    valid_landmark_frames = 0
    pose_inference_frames = 0
    resize_applied = False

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

                    if frame_id % frame_step != 0:
                        rows.append(_empty_landmark_row(frame_id))
                        frame_id += 1
                        continue

                    pose_inference_frames += 1
                    pose_frame_bgr, scale = _resize_for_pose(frame_bgr, cv2, max_pose_dim)
                    resize_applied = resize_applied or scale < 0.999
                    frame_rgb = cv2.cvtColor(pose_frame_bgr, cv2.COLOR_BGR2RGB)
                    result = pose.process(frame_rgb)
                    row: dict[str, float] = {"frame_id": frame_id}

                    if result.pose_landmarks is None:
                        row = _empty_landmark_row(frame_id)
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
                rows, valid_landmark_frames, pose_inference_frames, resize_applied = _extract_with_tasks(
                    cap,
                    mp,
                    cols,
                    fps=fps,
                    cv2=cv2,
                    frame_step=frame_step,
                    max_pose_dim=max_pose_dim,
                )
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
    pose_df = pd.DataFrame(rows, columns=cols)
    if frame_step > 1 and not pose_df.empty:
        pose_df = _interpolate_landmark_gaps(pose_df)
    valid_pct = (valid_landmark_frames / total_frames * 100.0) if total_frames > 0 else 0.0
    print(
        "[POSE DEBUG] "
        f"frames_total={total_frames} "
        f"frames_pose_inferred={pose_inference_frames} "
        f"frames_with_landmarks={valid_landmark_frames} "
        f"valid_landmark_pct={valid_pct:.2f}% "
        f"frame_step={frame_step} "
        f"actual_pose_fps={actual_pose_fps:.2f} "
        f"resize_applied={resize_applied} "
        f"legacy_api={has_legacy_pose_api}"
    )
    metadata: dict[str, float | int | bool] = {
        "fps": float(fps),
        "target_pose_fps": float(target_pose_fps),
        "actual_pose_fps": float(actual_pose_fps),
        "frame_step": int(frame_step),
        "frame_count_estimate": frame_count_estimate,
        "frame_count_processed": total_frames,
        "pose_inference_frames": int(pose_inference_frames),
        "width": width,
        "height": height,
        "max_pose_dim": int(max_pose_dim),
        "resize_applied": bool(resize_applied),
        "duration_sec_estimate": (frame_count_estimate / fps) if fps > 0 and frame_count_estimate > 0 else 0.0,
        "valid_landmark_frames": valid_landmark_frames,
        "valid_landmark_pct": valid_pct,
        "used_legacy_pose_api": bool(has_legacy_pose_api),
        "pose_extraction_ms": (time.perf_counter() - pose_start) * 1000.0,
    }

    return pose_df, fps, metadata
