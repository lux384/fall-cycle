from __future__ import annotations

import numpy as np
import pandas as pd

KEY_TO_LABEL = {
    "N": "Normal",
    "PF": "Pre-Fall",
    "F": "Fall",
    "PO": "Post-Fall",
}


def _segment_keys(n: int, peak_idx: int) -> list[str]:
    if n <= 0:
        return []
    if n == 1:
        return ["F"]
    if n == 2:
        return ["PF", "F"]
    if n == 3:
        return ["N", "F", "PO"]

    keys = ["N"] * n

    peak_idx = max(2, min(n - 2, peak_idx))
    fall_radius = max(1, int(0.1 * n))
    fall_start = max(2, peak_idx - fall_radius)
    fall_end = min(n - 2, peak_idx + fall_radius)
    if fall_end <= fall_start:
        fall_end = min(n - 2, fall_start + 1)

    pre_start = max(1, fall_start - max(1, int(0.2 * n)))
    if pre_start >= fall_start:
        pre_start = fall_start - 1

    for idx in range(pre_start, fall_start):
        keys[idx] = "PF"
    for idx in range(fall_start, fall_end + 1):
        keys[idx] = "F"
    for idx in range(fall_end + 1, n):
        keys[idx] = "PO"
    return keys


def build_timeline(times: np.ndarray, stage_keys: list[str]) -> list[dict[str, float | str]]:
    if len(times) == 0 or not stage_keys:
        return []

    timeline: list[dict[str, float | str]] = []
    start_idx = 0
    for idx in range(1, len(stage_keys) + 1):
        boundary = idx == len(stage_keys) or stage_keys[idx] != stage_keys[start_idx]
        if not boundary:
            continue
        key = stage_keys[start_idx]
        start_t = float(times[start_idx])
        end_t = float(times[idx - 1]) if idx - 1 < len(times) else start_t
        timeline.append({"key": key, "label": KEY_TO_LABEL[key], "start": start_t, "end": max(start_t, end_t)})
        start_idx = idx

    return timeline


def build_api_payload(features_df: pd.DataFrame, instability: pd.Series, clip_probs: np.ndarray) -> dict:
    if features_df.empty:
        raise RuntimeError("No features were extracted from the video.")

    times = features_df["t"].to_numpy(dtype=float)
    peak_idx = int(np.argmax(instability.to_numpy()))
    stage_keys = _segment_keys(len(features_df), peak_idx)
    timeline = build_timeline(times, stage_keys)

    overall_idx = int(np.argmax(clip_probs))
    return {
        "stage": ["Normal", "Pre-Fall", "Fall", "Post-Fall"][overall_idx],
        "instability": float(np.clip(instability.max(), 0.0, 1.0)),
        "timeline": timeline,
        "instability_series": [
            {"t": float(t), "value": float(v)}
            for t, v in zip(times.tolist(), instability.to_numpy(dtype=float).tolist())
        ],
        "features": {
            "gradient_magnitude": features_df["mean_G"].astype(float).tolist(),
            "gradient_variance": features_df["sigma2G"].astype(float).tolist(),
            "trunk_deflection": features_df["theta_deg"].astype(float).tolist(),
        },
        "time_index": times.astype(float).tolist(),
        "units": {
            "gradient_magnitude": "normalized",
            "gradient_variance": "normalized",
            "trunk_deflection": "deg",
            "instability": "0-1",
        },
    }
