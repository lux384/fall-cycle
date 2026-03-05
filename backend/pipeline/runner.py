from __future__ import annotations

from pathlib import Path

from .features import extract_features_from_pose_df
from .inference import StageModel, compute_instability
from .pose import extract_pose_dataframe
from .postprocess import build_api_payload


def run_inference(video_path: Path, stage_model: StageModel, progress_cb=None) -> dict:
    if progress_cb:
        progress_cb(0.15)
    pose_df, fps = extract_pose_dataframe(video_path)

    if progress_cb:
        progress_cb(0.50)
    features_df = extract_features_from_pose_df(pose_df, fps)

    if progress_cb:
        progress_cb(0.75)
    clip_probs = stage_model.predict_clip_probs(features_df)
    instability = compute_instability(features_df)

    if progress_cb:
        progress_cb(0.95)
    payload = build_api_payload(features_df, instability, clip_probs)
    return payload
