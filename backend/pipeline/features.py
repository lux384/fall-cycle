from __future__ import annotations

import numpy as np
import pandas as pd


LEFT_SHOULDER = 11
RIGHT_SHOULDER = 12
LEFT_HIP = 23
RIGHT_HIP = 24


def _xy(df: pd.DataFrame, idx: int) -> tuple[pd.Series, pd.Series]:
    return df[f"L{idx:02d}_x"], df[f"L{idx:02d}_y"]


def _safe_norm(x: pd.Series, y: pd.Series) -> pd.Series:
    return np.sqrt(np.square(x) + np.square(y))


def extract_features_from_pose_df(pose_df: pd.DataFrame, fps: float) -> pd.DataFrame:
    """
    Frame-level features inspired by the training pipeline descriptors:
    theta, WHR, vc, mean_G, sigma2G.
    """
    if pose_df.empty:
        return pd.DataFrame(columns=["t", "theta_deg", "whr", "vc", "mean_G", "sigma2G"])

    lsh_x, lsh_y = _xy(pose_df, LEFT_SHOULDER)
    rsh_x, rsh_y = _xy(pose_df, RIGHT_SHOULDER)
    lhp_x, lhp_y = _xy(pose_df, LEFT_HIP)
    rhp_x, rhp_y = _xy(pose_df, RIGHT_HIP)

    shoulder_cx = (lsh_x + rsh_x) / 2.0
    shoulder_cy = (lsh_y + rsh_y) / 2.0
    hip_cx = (lhp_x + rhp_x) / 2.0
    hip_cy = (lhp_y + rhp_y) / 2.0

    # Trunk angle vs vertical axis (degrees).
    dx = shoulder_cx - hip_cx
    dy = shoulder_cy - hip_cy
    theta_deg = np.degrees(np.arctan2(np.abs(dx), np.abs(dy) + 1e-8))

    shoulder_width = _safe_norm(lsh_x - rsh_x, lsh_y - rsh_y)
    hip_width = _safe_norm(lhp_x - rhp_x, lhp_y - rhp_y)
    whr = shoulder_width / (hip_width + 1e-8)

    center_y = (shoulder_cy + hip_cy) / 2.0
    dt = 1.0 / max(float(fps), 1e-6)
    vc = center_y.diff().fillna(0.0) / dt
    vc = vc.abs()

    # Motion gradient magnitude using torso landmarks.
    torso_points = pd.DataFrame(
        {
            "lsh_x": lsh_x,
            "lsh_y": lsh_y,
            "rsh_x": rsh_x,
            "rsh_y": rsh_y,
            "lhp_x": lhp_x,
            "lhp_y": lhp_y,
            "rhp_x": rhp_x,
            "rhp_y": rhp_y,
        }
    )
    torso_delta = torso_points.diff().fillna(0.0)
    per_joint_mag = []
    for key in ["lsh", "rsh", "lhp", "rhp"]:
        per_joint_mag.append(_safe_norm(torso_delta[f"{key}_x"], torso_delta[f"{key}_y"]))
    Gt = np.mean(np.vstack([s.to_numpy() for s in per_joint_mag]), axis=0)
    Gt = pd.Series(Gt)

    mean_G = Gt.rolling(window=5, min_periods=1).mean()
    sigma2G = Gt.rolling(window=10, min_periods=1).var().fillna(0.0)

    feature_df = pd.DataFrame(
        {
            "t": pose_df["frame_id"].astype(float) / max(float(fps), 1e-6),
            "theta_deg": theta_deg,
            "whr": whr,
            "vc": vc,
            "mean_G": mean_G,
            "sigma2G": sigma2G,
        }
    )

    feature_df = (
        feature_df.replace([np.inf, -np.inf], np.nan)
        .interpolate(limit_direction="both")
        .fillna(0.0)
    )

    # Debug: quick health check for temporal signal quality.
    debug_cols = ["theta_deg", "whr", "vc", "mean_G", "sigma2G"]
    ratios = []
    for col in debug_cols:
        values = feature_df[col].to_numpy(dtype=float)
        non_zero = np.count_nonzero(np.abs(values) > 1e-9)
        total = max(len(values), 1)
        ratios.append(f"{col}_non_zero_pct={(non_zero / total) * 100.0:.2f}%")
    print(f"[FEATURE DEBUG] rows={len(feature_df)} " + " ".join(ratios))

    return feature_df
