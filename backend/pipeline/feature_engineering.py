from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

FEATURE_SCHEMA_VERSION = "features.v1"
FEATURE_COLUMNS = ["theta_deg", "whr", "vc", "mean_G", "sigma2G"]
OUTPUT_COLUMNS = ["frame_id", "t", *FEATURE_COLUMNS]

VISIBILITY_THRESHOLD = 0.5
SMOOTHING_WINDOW = 5
SIGMA2G_WINDOW = 30
MEAN_G_JOINTS = [11, 12, 15, 16, 23, 24]

POSE_LANDMARK_COUNT = 33


def _coord_columns() -> list[str]:
    cols: list[str] = []
    for idx in range(POSE_LANDMARK_COUNT):
        cols.extend([f"L{idx:02d}_x", f"L{idx:02d}_y", f"L{idx:02d}_z"])
    return cols


def pose_dataframe_columns() -> list[str]:
    cols = ["frame_id"]
    for idx in range(POSE_LANDMARK_COUNT):
        cols.extend([f"L{idx:02d}_x", f"L{idx:02d}_y", f"L{idx:02d}_z", f"L{idx:02d}_vis"])
    return cols


def get_feature_columns() -> list[str]:
    return FEATURE_COLUMNS.copy()


def get_feature_schema() -> dict[str, Any]:
    return {
        "schema_version": FEATURE_SCHEMA_VERSION,
        "output_columns": OUTPUT_COLUMNS.copy(),
        "feature_columns": FEATURE_COLUMNS.copy(),
        "pose_input": {
            "landmarks": POSE_LANDMARK_COUNT,
            "coordinate_columns": ["x", "y", "z"],
            "visibility_suffix": "vis",
        },
        "preprocessing": {
            "visibility_threshold": VISIBILITY_THRESHOLD,
            "interpolation": "linear_both",
            "smoothing_window": SMOOTHING_WINDOW,
            "sigma2g_window": SIGMA2G_WINDOW,
        },
        "definitions": {
            "theta_deg": "degrees(arctan2(abs(shoulder_center_x-hip_center_x), abs(shoulder_center_y-hip_center_y)+1e-8))",
            "whr": "full_body_width_over_height",
            "vc": "centroid_displacement_magnitude",
            "mean_G": "mean_motion_gradient_over_selected_joints",
            "sigma2G": "rolling_variance_of_mean_G_window_30",
        },
    }


def validate_pose_dataframe_schema(pose_df: pd.DataFrame) -> None:
    missing = [col for col in pose_dataframe_columns() if col not in pose_df.columns]
    if missing:
        raise ValueError(f"Missing pose dataframe columns: {missing}")


def preprocess_pose_dataframe(
    pose_df: pd.DataFrame,
    *,
    visibility_threshold: float = VISIBILITY_THRESHOLD,
    smoothing_window: int = SMOOTHING_WINDOW,
) -> pd.DataFrame:
    if pose_df.empty:
        return pd.DataFrame(columns=pose_dataframe_columns())

    validate_pose_dataframe_schema(pose_df)

    processed = pose_df.sort_values("frame_id").reset_index(drop=True).copy()
    coord_cols = _coord_columns()

    for idx in range(POSE_LANDMARK_COUNT):
        vis = pd.to_numeric(processed[f"L{idx:02d}_vis"], errors="coerce")
        low_visibility = vis < visibility_threshold
        for suffix in ("x", "y", "z"):
            processed.loc[low_visibility, f"L{idx:02d}_{suffix}"] = np.nan

    processed[coord_cols] = (
        processed[coord_cols]
        .interpolate(method="linear", axis=0, limit_direction="both")
        .rolling(window=smoothing_window, center=True, min_periods=1)
        .mean()
    )
    return processed


def _compute_theta_deg(processed: pd.DataFrame) -> pd.Series:
    shoulder_x = (processed["L11_x"] + processed["L12_x"]) / 2.0
    shoulder_y = (processed["L11_y"] + processed["L12_y"]) / 2.0
    hip_x = (processed["L23_x"] + processed["L24_x"]) / 2.0
    hip_y = (processed["L23_y"] + processed["L24_y"]) / 2.0

    dx = shoulder_x - hip_x
    dy = shoulder_y - hip_y
    return np.degrees(np.arctan2(np.abs(dx), np.abs(dy) + 1e-8))


def _compute_whr(processed: pd.DataFrame) -> pd.Series:
    x_cols = [f"L{i:02d}_x" for i in range(POSE_LANDMARK_COUNT)]
    y_cols = [f"L{i:02d}_y" for i in range(POSE_LANDMARK_COUNT)]
    width = processed[x_cols].max(axis=1) - processed[x_cols].min(axis=1)
    height = processed[y_cols].max(axis=1) - processed[y_cols].min(axis=1)
    return width / height.clip(lower=1e-8)


def _compute_vc(processed: pd.DataFrame) -> pd.Series:
    x_cols = [f"L{i:02d}_x" for i in range(POSE_LANDMARK_COUNT)]
    y_cols = [f"L{i:02d}_y" for i in range(POSE_LANDMARK_COUNT)]
    centroid_x = processed[x_cols].mean(axis=1)
    centroid_y = processed[y_cols].mean(axis=1)
    vc = np.sqrt(centroid_x.diff() ** 2 + centroid_y.diff() ** 2)
    vc.iloc[0] = 0.0
    return vc


def _compute_mean_g(processed: pd.DataFrame) -> pd.Series:
    gradients = []
    for joint_idx in MEAN_G_JOINTS:
        x = processed[f"L{joint_idx:02d}_x"]
        y = processed[f"L{joint_idx:02d}_y"]
        gradients.append(np.sqrt(x.diff() ** 2 + y.diff() ** 2))

    mean_g = pd.concat(gradients, axis=1).mean(axis=1)
    mean_g.iloc[0] = 0.0
    return mean_g


def extract_features_from_pose_dataframe(
    pose_df: pd.DataFrame,
    *,
    fps: float,
    visibility_threshold: float = VISIBILITY_THRESHOLD,
    smoothing_window: int = SMOOTHING_WINDOW,
    sigma2g_window: int = SIGMA2G_WINDOW,
) -> pd.DataFrame:
    if pose_df.empty:
        return pd.DataFrame(columns=OUTPUT_COLUMNS)

    processed = preprocess_pose_dataframe(
        pose_df,
        visibility_threshold=visibility_threshold,
        smoothing_window=smoothing_window,
    )
    mean_g = _compute_mean_g(processed)

    features = pd.DataFrame(
        {
            "frame_id": processed["frame_id"].astype(int),
            "t": processed["frame_id"].astype(float) / max(float(fps), 1e-6),
            "theta_deg": _compute_theta_deg(processed),
            "whr": _compute_whr(processed),
            "vc": _compute_vc(processed),
            "mean_G": mean_g,
            "sigma2G": mean_g.rolling(window=sigma2g_window, min_periods=1).var(),
        }
    )

    return (
        features.replace([np.inf, -np.inf], np.nan)
        .fillna(0.0)
        .loc[:, OUTPUT_COLUMNS]
    )
