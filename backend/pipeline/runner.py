from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

from .features import extract_features_from_pose_df
from .inference import StageModel, compute_instability_components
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
    total_start = time.perf_counter()
    diagnostics: dict[str, object] = {
        "video_path": str(video_path),
    }

    if progress_cb:
        progress_cb(0.15)
    pose_start = time.perf_counter()
    pose_df, fps, video_metadata = extract_pose_dataframe(video_path)
    diagnostics["pose_extraction_ms"] = (time.perf_counter() - pose_start) * 1000.0
    diagnostics["video_metadata"] = video_metadata

    if progress_cb:
        progress_cb(0.50)
    feature_start = time.perf_counter()
    features_df = extract_features_from_pose_df(pose_df, fps)
    diagnostics["feature_extraction_ms"] = (time.perf_counter() - feature_start) * 1000.0
    diagnostics["pose_rows"] = int(len(pose_df))
    diagnostics["feature_rows"] = int(len(features_df))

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
    inference_start = time.perf_counter()
    frame_probs = stage_model.predict_frame_probs(features_df)
    diagnostics["sequence_inference_ms"] = (time.perf_counter() - inference_start) * 1000.0
    diagnostics["sequence_diagnostics"] = dict(stage_model.last_predict_diagnostics)

    # Keep clip-level probability for backward compatibility / overall stage
    if len(frame_probs) > 0:
        clip_probs = frame_probs.mean(axis=0).astype(np.float32)
        idx = np.argmax(frame_probs, axis=1)
        frame_labels = [stage_model.class_order[int(i)] for i in idx.tolist()]
    else:
        clip_probs = stage_model.predict_clip_probs(features_df)
        frame_labels = []

    instability_start = time.perf_counter()
    instability, instability_components, instability_baseline = compute_instability_components(features_df)
    diagnostics["instability_ms"] = (time.perf_counter() - instability_start) * 1000.0
    diagnostics["instability_baseline"] = instability_baseline

    if progress_cb:
        progress_cb(0.95)
    postprocess_start = time.perf_counter()
    payload = build_api_payload(
        features_df=features_df,
        instability=instability,
        clip_probs=clip_probs,
        frame_probs=frame_probs,
        frame_labels=frame_labels,
        class_order=stage_model.class_order,
        pose_df=pose_df,
        diagnostics=diagnostics,
        instability_components=instability_components,
    )
    diagnostics["postprocess_ms"] = (time.perf_counter() - postprocess_start) * 1000.0
    diagnostics["total_backend_pipeline_ms"] = (time.perf_counter() - total_start) * 1000.0
    if payload.get("debug"):
        payload["debug"]["diagnostics"] = diagnostics

    print(
        "[PIPELINE TIMING] "
        f"total_ms={diagnostics['total_backend_pipeline_ms']:.2f} "
        f"pose_ms={diagnostics['pose_extraction_ms']:.2f} "
        f"feature_ms={diagnostics['feature_extraction_ms']:.2f} "
        f"inference_ms={diagnostics['sequence_inference_ms']:.2f} "
        f"instability_ms={diagnostics['instability_ms']:.2f} "
        f"postprocess_ms={diagnostics['postprocess_ms']:.2f}"
    )
    return payload
