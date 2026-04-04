from __future__ import annotations

import numpy as np
import pandas as pd

LABEL_TO_KEY = {
    "Normal": "N",
    "Pre-Fall": "PF",
    "Fall": "F",
    "Post-Fall": "PO",
}

KEY_TO_LABEL = {
    "N": "Normal",
    "PF": "Pre-Fall",
    "F": "Fall",
    "PO": "Post-Fall",
}

ORDERED_LABELS = ["Normal", "Pre-Fall", "Fall", "Post-Fall"]
DEFAULT_FEATURE_KEYS = ["theta_deg", "whr", "vc", "mean_G", "sigma2G"]
DEFAULT_UNIT_KEYS = {
    "theta_deg": "deg",
    "whr": "ratio",
    "vc": "normalized",
    "mean_G": "normalized",
    "sigma2G": "normalized",
    "instability": "0-1",
}
DEFAULT_DEBUG_KEYS = {"pose_landmarks"}
OPTIONAL_DEBUG_KEYS = {"stage_probs", "used_peak_fallback", "diagnostics", "api_timing", "instability_components"}

# Minimum duration constraints (seconds)
MIN_STAGE_SECONDS = {
    "Normal": 0.50,
    "Pre-Fall": 0.30,
    "Fall": 0.20,
    "Post-Fall": 0.70,
}
MIN_DURATION_DISABLE_SEC = 6.0


def _to_keys(frame_labels: list[str], n: int) -> list[str]:
    if not frame_labels:
        return ["N"] * n
    out = []
    for lbl in frame_labels[:n]:
        out.append(LABEL_TO_KEY.get(lbl, "N"))
    if len(out) < n:
        out.extend(["N"] * (n - len(out)))
    return out


def _segments_from_keys(stage_keys: list[str]) -> list[tuple[int, int, str]]:
    if not stage_keys:
        return []
    segs: list[tuple[int, int, str]] = []
    s = 0
    for i in range(1, len(stage_keys) + 1):
        if i == len(stage_keys) or stage_keys[i] != stage_keys[s]:
            segs.append((s, i - 1, stage_keys[s]))
            s = i
    return segs


def _median_dt(times: np.ndarray) -> float:
    if len(times) < 2:
        return 1.0 / 30.0
    d = np.diff(times)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return 1.0 / 30.0
    return float(max(np.median(d), 1e-3))


def _apply_min_duration(stage_keys: list[str], times: np.ndarray) -> list[str]:
    if not stage_keys:
        return stage_keys
    if len(times) >= 2:
        clip_duration = float(times[-1] - times[0])
        if clip_duration < MIN_DURATION_DISABLE_SEC:
            return stage_keys
    keys = stage_keys.copy()
    dt = _median_dt(times)

    changed = True
    while changed:
        changed = False
        segs = _segments_from_keys(keys)
        if len(segs) <= 1:
            break

        for idx, (s, e, key) in enumerate(segs):
            label = KEY_TO_LABEL.get(key, "Normal")
            min_sec = MIN_STAGE_SECONDS.get(label, 0.0)
            dur = (e - s + 1) * dt
            if dur >= min_sec:
                continue

            left_key = segs[idx - 1][2] if idx > 0 else None
            right_key = segs[idx + 1][2] if idx < len(segs) - 1 else None

            # Prefer merge to same neighbor key; else choose longer adjacent segment
            if left_key is not None and right_key is not None and left_key == right_key:
                fill = left_key
            elif left_key is None and right_key is not None:
                fill = right_key
            elif right_key is None and left_key is not None:
                fill = left_key
            else:
                left_len = (segs[idx - 1][1] - segs[idx - 1][0] + 1) if idx > 0 else -1
                right_len = (segs[idx + 1][1] - segs[idx + 1][0] + 1) if idx < len(segs) - 1 else -1
                fill = left_key if left_len >= right_len else right_key

            if fill is None:
                continue

            for j in range(s, e + 1):
                keys[j] = fill
            changed = True
            break

    return keys


def _forward_bias(stage_keys: list[str]) -> list[str]:
    # Enforce ordered progression: N -> PF -> F -> PO
    if not stage_keys:
        return stage_keys
    order = {"N": 0, "PF": 1, "F": 2, "PO": 3}
    inv = {v: k for k, v in order.items()}
    out = [stage_keys[0]]
    for i in range(1, len(stage_keys)):
        prev = out[-1]
        cur = stage_keys[i]
        prev_rank = order.get(prev, 0)
        cur_rank = order.get(cur, 0)
        if cur_rank < prev_rank:
            out.append(prev)
            continue
        if cur_rank > prev_rank + 1:
            # Limit large jumps to one stage step per frame.
            out.append(inv[prev_rank + 1])
            continue
        out.append(cur)
    return out


def _segment_keys_from_peak(n: int, peak_idx: int) -> list[str]:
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
    dt = _median_dt(times)
    segs = _segments_from_keys(stage_keys)
    for s, e, key in segs:
        start_t = float(times[s])
        end_t = (float(times[e]) + dt) if e < len(times) else (start_t + dt)
        timeline.append(
            {
                "key": key,
                "label": KEY_TO_LABEL.get(key, "Normal"),
                "start": start_t,
                "end": max(start_t + 1e-6, end_t),
            }
        )
    return timeline


def build_api_payload(
    features_df: pd.DataFrame,
    instability: pd.Series,
    clip_probs: np.ndarray,
    frame_probs: np.ndarray | None = None,
    frame_labels: list[str] | None = None,
    class_order: list[str] | None = None,
    pose_df: pd.DataFrame | None = None,
    diagnostics: dict | None = None,
    instability_components: dict[str, pd.Series] | None = None,
) -> dict:
    if features_df.empty:
        raise RuntimeError("No features were extracted from the video.")

    times = features_df["t"].to_numpy(dtype=float)
    n = len(features_df)

    # Stage sequence from model predictions (fallback to all-N if missing)
    raw_keys = _to_keys(frame_labels or [], n)
    stage_keys = _forward_bias(raw_keys)
    stage_keys = _apply_min_duration(stage_keys, times)
    used_peak_fallback = False
    if len(set(stage_keys)) <= 1 and n >= 4:
        peak_idx = int(np.argmax(instability.to_numpy(dtype=float)))
        stage_keys = _segment_keys_from_peak(n, peak_idx)
        used_peak_fallback = True
    timeline = build_timeline(times, stage_keys)

    # Overall stage from clip probs
    labels = class_order if class_order else ORDERED_LABELS
    if len(clip_probs) != len(labels):
        labels = ORDERED_LABELS
    overall_idx = int(np.argmax(clip_probs))
    overall_stage = labels[overall_idx]

    payload = {
        "stage": overall_stage,
        "instability": float(np.clip(instability.max(), 0.0, 1.0)),
        "timeline": timeline,
        "instability_series": [
            {"t": float(t), "value": float(v)}
            for t, v in zip(times.tolist(), instability.to_numpy(dtype=float).tolist())
        ],
        "features": {
            "theta_deg": features_df["theta_deg"].astype(float).tolist(),
            "whr": features_df["whr"].astype(float).tolist(),
            "vc": features_df["vc"].astype(float).tolist(),
            "mean_G": features_df["mean_G"].astype(float).tolist(),
            "sigma2G": features_df["sigma2G"].astype(float).tolist(),
        },
        "time_index": times.astype(float).tolist(),
        "units": DEFAULT_UNIT_KEYS.copy(),
    }

    # Optional debug channel (safe additive field)
    if frame_probs is not None and len(frame_probs) == n:
        payload["debug"] = {
            "stage_probs": {
                lbl: frame_probs[:, i].astype(float).tolist()
                for i, lbl in enumerate(labels)
                if i < frame_probs.shape[1]
            },
            "used_peak_fallback": used_peak_fallback,
        }
    else:
        payload["debug"] = {"used_peak_fallback": used_peak_fallback}

    if diagnostics:
        payload["debug"]["diagnostics"] = diagnostics
    if instability_components:
        payload["debug"]["instability_components"] = {
            key: series.astype(float).tolist()
            for key, series in instability_components.items()
        }

    if pose_df is not None and not pose_df.empty:
        pose_series = []
        expected_cols = [f"L{idx:02d}_{axis}" for idx in range(33) for axis in ("x", "y", "vis")]
        if all(col in pose_df.columns for col in expected_cols):
            for i, t in enumerate(times.tolist()):
                if i >= len(pose_df):
                    break
                row = pose_df.iloc[i]
                landmarks = []
                for idx in range(33):
                    landmarks.append(
                        {
                            "x": float(row.get(f"L{idx:02d}_x", np.nan)),
                            "y": float(row.get(f"L{idx:02d}_y", np.nan)),
                            "vis": float(row.get(f"L{idx:02d}_vis", np.nan)),
                        }
                    )
                pose_series.append({"t": float(t), "landmarks": landmarks})
            payload["debug"]["pose_landmarks"] = pose_series

    return payload


def filter_api_payload(payload: dict, *, include_debug: bool = False) -> dict:
    filtered = {
        "stage": payload.get("stage"),
        "instability": payload.get("instability"),
        "timeline": payload.get("timeline", []),
        "instability_series": payload.get("instability_series", []),
        "features": {},
        "time_index": payload.get("time_index", []),
        "units": {},
        "meta": payload.get("meta", {}),
    }

    raw_features = payload.get("features", {})
    if isinstance(raw_features, dict):
        filtered["features"] = {
            key: raw_features.get(key, [])
            for key in DEFAULT_FEATURE_KEYS
            if key in raw_features
        }

    raw_units = payload.get("units", {})
    if isinstance(raw_units, dict):
        filtered["units"] = {
            key: raw_units.get(key, DEFAULT_UNIT_KEYS[key])
            for key in DEFAULT_FEATURE_KEYS
            if key in filtered["features"]
        }
        filtered["units"]["instability"] = raw_units.get("instability", DEFAULT_UNIT_KEYS["instability"])

    raw_debug = payload.get("debug", {})
    if isinstance(raw_debug, dict):
        debug_payload = {key: raw_debug[key] for key in DEFAULT_DEBUG_KEYS if key in raw_debug}
        if include_debug:
            for key in OPTIONAL_DEBUG_KEYS:
                if key in raw_debug:
                    debug_payload[key] = raw_debug[key]
        if debug_payload:
            filtered["debug"] = debug_payload

    return filtered
