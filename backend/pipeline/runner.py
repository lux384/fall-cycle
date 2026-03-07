from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .features import extract_features_from_pose_df
from .inference import StageModel, compute_instability
from .pose import extract_pose_dataframe
from .postprocess import build_api_payload


def _landmark_validity_pct(pose_df: pd.DataFrame) -> float:
    if pose_df.empty:
        return 0.0
    landmark_cols = [c for c in pose_df.columns if c.endswith("_x") or c.endswith("_y")]
    if not landmark_cols:
        return 0.0
    valid_rows = pose_df[landmark_cols].notna().any(axis=1).sum()
    return float(valid_rows) / float(len(pose_df)) * 100.0


def _feature_non_zero_pct(features_df: pd.DataFrame, col: str) -> float:
    if features_df.empty or col not in features_df.columns:
        return 0.0
    arr = features_df[col].to_numpy(dtype=float)
    non_zero = np.count_nonzero(np.abs(arr) > 1e-9)
    return float(non_zero) / float(max(len(arr), 1)) * 100.0


def run_inference(video_path: Path, stage_model: StageModel, progress_cb=None) -> dict:
    if progress_cb:
        progress_cb(0.15)
    pose_df, fps = extract_pose_dataframe(video_path)

    if progress_cb:
        progress_cb(0.50)
    features_df = extract_features_from_pose_df(pose_df, fps)

    valid_landmark_pct = _landmark_validity_pct(pose_df)
    theta_nz = _feature_non_zero_pct(features_df, "theta_deg")
    whr_nz = _feature_non_zero_pct(features_df, "whr")
    vc_nz = _feature_non_zero_pct(features_df, "vc")
    mean_g_nz = _feature_non_zero_pct(features_df, "mean_G")
    sigma2g_nz = _feature_non_zero_pct(features_df, "sigma2G")
    print(
        "[VALIDATION] "
        f"valid_landmark_pct={valid_landmark_pct:.2f}% "
        f"theta_deg_non_zero_pct={theta_nz:.2f}% "
        f"whr_non_zero_pct={whr_nz:.2f}% "
        f"vc_non_zero_pct={vc_nz:.2f}% "
        f"mean_G_non_zero_pct={mean_g_nz:.2f}% "
        f"sigma2G_non_zero_pct={sigma2g_nz:.2f}%"
    )
    if valid_landmark_pct <= 0.0 or max(theta_nz, whr_nz, vc_nz, mean_g_nz, sigma2g_nz) <= 0.0:
        print(
            "[VALIDATION WARNING] Pose/features are effectively empty. "
            "Timeline collapse to 'Normal' is expected until pose extraction is fixed."
        )

    if progress_cb:
        progress_cb(0.75)

    # New: frame-level probabilities from sliding windows
    frame_probs = stage_model.predict_frame_probs(features_df)

    # Keep clip-level probability for backward compatibility / overall stage
    if len(frame_probs) > 0:
        clip_probs = frame_probs.mean(axis=0).astype(np.float32)
        idx = np.argmax(frame_probs, axis=1)
        frame_labels = [stage_model.class_order[int(i)] for i in idx.tolist()]
    else:
        clip_probs = stage_model.predict_clip_probs(features_df)
        frame_labels = []

    instability = compute_instability(features_df)

    if progress_cb:
        progress_cb(0.95)
    payload = build_api_payload(
        features_df=features_df,
        instability=instability,
        clip_probs=clip_probs,
        frame_probs=frame_probs,
        frame_labels=frame_labels,
        class_order=stage_model.class_order,
        pose_df=pose_df,
    )
    return payload
