from __future__ import annotations

import numpy as np
import pandas as pd

from .feature_engineering import extract_features_from_pose_dataframe


def extract_features_from_pose_df(pose_df: pd.DataFrame, fps: float) -> pd.DataFrame:
    feature_df = extract_features_from_pose_dataframe(pose_df, fps=fps)

    debug_cols = ["theta_deg", "whr", "vc", "mean_G", "sigma2G"]
    ratios = []
    for col in debug_cols:
        values = feature_df[col].to_numpy(dtype=float)
        non_zero = np.count_nonzero(np.abs(values) > 1e-9)
        total = max(len(values), 1)
        ratios.append(f"{col}_non_zero_pct={(non_zero / total) * 100.0:.2f}%")
    print(f"[FEATURE DEBUG] rows={len(feature_df)} " + " ".join(ratios))

    return feature_df
