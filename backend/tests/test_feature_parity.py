from __future__ import annotations

import numpy as np
import pandas as pd
import pandas.testing as pdt

from backend.pipeline.feature_engineering import OUTPUT_COLUMNS, pose_dataframe_columns
from backend.pipeline.features import extract_features_from_pose_df
from training.script.phase2_compute_features import extract_training_features_from_pose_df


def _build_pose_dataframe(*, frames: int = 6, low_visibility: bool = False) -> pd.DataFrame:
    rows: list[dict[str, float]] = []
    for frame_id in range(frames):
        row: dict[str, float] = {"frame_id": frame_id}
        for idx in range(33):
            row[f"L{idx:02d}_x"] = 0.20 + (idx * 0.002) + (frame_id * 0.01)
            row[f"L{idx:02d}_y"] = 0.35 + (idx * 0.003) + (frame_id * 0.006)
            row[f"L{idx:02d}_z"] = 0.01 * idx
            row[f"L{idx:02d}_vis"] = 0.95

        # Make the trunk landmarks meaningfully distinct.
        row["L11_x"] = 0.42 + frame_id * 0.01
        row["L12_x"] = 0.58 + frame_id * 0.01
        row["L11_y"] = 0.22 + frame_id * 0.004
        row["L12_y"] = 0.23 + frame_id * 0.004
        row["L23_x"] = 0.46 + frame_id * 0.008
        row["L24_x"] = 0.54 + frame_id * 0.008
        row["L23_y"] = 0.58 + frame_id * 0.005
        row["L24_y"] = 0.59 + frame_id * 0.005

        if low_visibility and frame_id in {1, 3}:
            for idx in (11, 12, 15, 16, 23, 24):
                row[f"L{idx:02d}_vis"] = 0.2

        rows.append(row)

    return pd.DataFrame(rows, columns=pose_dataframe_columns())


def test_runtime_and_training_feature_parity_on_valid_pose_input():
    pose_df = _build_pose_dataframe()

    runtime_features = extract_features_from_pose_df(pose_df, fps=30.0)
    training_features = extract_training_features_from_pose_df(pose_df, fps=30.0)

    assert list(runtime_features.columns) == OUTPUT_COLUMNS
    assert list(training_features.columns) == OUTPUT_COLUMNS
    assert len(runtime_features) == len(training_features) == len(pose_df)
    pdt.assert_frame_equal(runtime_features, training_features, check_dtype=False, atol=1e-9, rtol=1e-9)


def test_runtime_and_training_feature_parity_with_visibility_masking():
    pose_df = _build_pose_dataframe(low_visibility=True)

    runtime_features = extract_features_from_pose_df(pose_df, fps=30.0)
    training_features = extract_training_features_from_pose_df(pose_df, fps=30.0)

    assert list(runtime_features.columns) == OUTPUT_COLUMNS
    assert list(training_features.columns) == OUTPUT_COLUMNS
    pdt.assert_frame_equal(runtime_features, training_features, check_dtype=False, atol=1e-9, rtol=1e-9)


def test_runtime_and_training_feature_parity_on_empty_input():
    empty_pose_df = pd.DataFrame(columns=pose_dataframe_columns())

    runtime_features = extract_features_from_pose_df(empty_pose_df, fps=30.0)
    training_features = extract_training_features_from_pose_df(empty_pose_df, fps=30.0)

    assert list(runtime_features.columns) == OUTPUT_COLUMNS
    assert list(training_features.columns) == OUTPUT_COLUMNS
    assert runtime_features.empty
    assert training_features.empty
    pdt.assert_frame_equal(runtime_features, training_features, check_dtype=False)
