from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

import joblib
import numpy as np
import pandas as pd

from backend.pipeline.config import (
    CHECKPOINTS_DIR,
    RUNS_DIR,
    DEFAULT_FPS,
    STAGES,
)
from backend.pipeline.extract_frames import extract_frames
from backend.pipeline.pose_mediapipe import extract_pose_from_frames_dir, PoseConfig
from backend.pipeline.features import extract_features_from_pose_csv, FeatureConfig


@dataclass(frozen=True)
class InferenceConfig:
    model_version: str = "rf_v1"
    fps: int = DEFAULT_FPS
    rolling_window: int = 10
    min_visibility: float = 0.30
    overwrite_run: bool = False


def _now_run_id(prefix: str = "run") -> str:
    # e.g. run_20260219_061530_123456
    return time.strftime(f"{prefix}_%Y%m%d_%H%M%S_") + f"{int(time.time() * 1_000_000) % 1_000_000:06d}"


def _safe_mkdir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def _load_model_artifacts(model_version: str) -> Tuple[object, list]:
    model_dir = CHECKPOINTS_DIR / model_version
    model_path = model_dir / "model.joblib"
    cols_path = model_dir / "feature_columns.json"

    if not model_path.exists():
        raise FileNotFoundError(f"Model not found: {model_path}")
    if not cols_path.exists():
        raise FileNotFoundError(f"Feature columns not found: {cols_path}")

    model = joblib.load(model_path)
    feature_cols = json.loads(cols_path.read_text(encoding="utf-8"))

    if not isinstance(feature_cols, list) or not feature_cols:
        raise ValueError("feature_columns.json is empty or invalid.")

    return model, feature_cols


def _align_features_for_model(feat_df: pd.DataFrame, feature_cols: list) -> pd.DataFrame:
    """
    Ensures X has exactly the columns the model expects.
    Missing columns -> filled with 0.0
    Extra columns -> dropped
    """
    X = feat_df.copy()

    # Drop non-numeric columns that might sneak in
    for c in ["clip_id", "stage", "frame_idx"]:
        if c in X.columns:
            X = X.drop(columns=[c])

    # Fill missing expected columns
    for c in feature_cols:
        if c not in X.columns:
            X[c] = 0.0

    # Keep only expected cols and ensure numeric
    X = X[feature_cols].apply(pd.to_numeric, errors="coerce")
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0.0)

    return X


def _summarize_predictions(pred: pd.Series) -> Dict[str, object]:
    counts = pred.value_counts().to_dict()
    total = int(pred.shape[0]) if pred is not None else 0

    # dominant stage (most frames)
    dominant = None
    if total > 0:
        dominant = str(pred.value_counts().idxmax())

    return {
        "total_frames": total,
        "counts": {str(k): int(v) for k, v in counts.items()},
        "dominant_stage": dominant,
    }


def run_inference(
    video_path: Path,
    stage_hint: str = "unknown",
    run_id: Optional[str] = None,
    cfg: InferenceConfig = InferenceConfig(),
) -> Dict[str, object]:
    """
    Full inference pipeline for app usage.

    Inputs:
      - video_path: raw mp4 path (uploaded)
      - stage_hint: optional label hint (e.g., for demo); not used by model
      - run_id: optional; if None, auto-generated
      - cfg: InferenceConfig

    Outputs (saved to backend/storage/runs/<run_id>/):
      - frames/               extracted frames
      - pose.csv              MediaPipe landmarks
      - features.csv          extracted features
      - predictions.csv       per-frame predicted stage + probs
      - summary.json

    Returns:
      summary dict (also written to summary.json)
    """
    video_path = Path(video_path)
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    model, feature_cols = _load_model_artifacts(cfg.model_version)

    # Create run folder
    run_id = run_id or _now_run_id()
    run_dir = RUNS_DIR / run_id
    if run_dir.exists() and not cfg.overwrite_run:
        raise FileExistsError(f"Run directory already exists: {run_dir}")
    _safe_mkdir(run_dir)

    # Paths inside run
    frames_dir = run_dir / "frames"
    pose_csv = run_dir / "pose.csv"
    features_csv = run_dir / "features.csv"
    predictions_csv = run_dir / "predictions.csv"
    summary_json = run_dir / "summary.json"

    # 1) MP4 -> frames
    meta = extract_frames(video_path, frames_dir, fps=cfg.fps, img_ext="jpg")

    # 2) frames -> pose CSV
    pose_cfg = PoseConfig()
    clip_id = video_path.stem
    extract_pose_from_frames_dir(frames_dir, pose_csv, clip_id=clip_id, stage=stage_hint, cfg=pose_cfg)

    # 3) pose -> features
    feat_cfg = FeatureConfig(rolling_window=cfg.rolling_window, min_visibility=cfg.min_visibility)
    feat_df = extract_features_from_pose_csv(pose_csv, out_csv=features_csv, cfg=feat_cfg)

    # Optional: you may want to ignore low-conf frames for prediction display
    # but still keep them for transparency.
    # We'll predict on all frames; low confidence is visible in is_low_conf.

    # 4) Predict per frame
    X = _align_features_for_model(feat_df, feature_cols=feature_cols)

    # Predict class + probabilities if available
    y_pred = model.predict(X)
    probs = None
    class_labels = None
    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(X)
        # sklearn stores classes_ as label strings
        class_labels = [str(c) for c in getattr(model, "classes_", [])]

    pred_df = pd.DataFrame({
        "clip_id": feat_df["clip_id"].astype(str),
        "frame_idx": feat_df["frame_idx"].astype(int),
        "pose_conf": feat_df.get("pose_conf", 0.0).astype(float),
        "is_low_conf": feat_df.get("is_low_conf", 0).astype(int),
        "pred_stage": pd.Series(y_pred).astype(str),
    })

    # Add proba columns (one per class) if available
    if probs is not None and class_labels:
        for ci, cname in enumerate(class_labels):
            pred_df[f"proba_{cname}"] = probs[:, ci].astype(float)

    pred_df.to_csv(predictions_csv, index=False)

    # 5) Summary
    summary = {
        "run_id": run_id,
        "video": str(video_path),
        "model_version": cfg.model_version,
        "fps_target": cfg.fps,
        "frame_count": int(meta.get("frame_count", len(pred_df))),
        "native_fps": float(meta.get("native_fps", 0.0)),
        "stage_hint": stage_hint,
        "prediction_summary": _summarize_predictions(pred_df["pred_stage"]),
        "paths": {
            "run_dir": str(run_dir),
            "frames_dir": str(frames_dir),
            "pose_csv": str(pose_csv),
            "features_csv": str(features_csv),
            "predictions_csv": str(predictions_csv),
            "summary_json": str(summary_json),
        },
    }

    summary_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
