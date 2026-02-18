from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

# MediaPipe Pose landmark indices we need (stable torso landmarks)
LS, RS = 11, 12  # left/right shoulder
LH, RH = 23, 24  # left/right hip
LA, RA = 27, 28  # left/right ankle (optional for height)

@dataclass(frozen=True)
class FeatureConfig:
    rolling_window: int = 10
    min_visibility: float = 0.30  # frames below this pose_conf are considered low quality


def _col(idx: int, axis: str) -> str:
    return f"lm{idx}_{axis}"


def _midpoint(df: pd.DataFrame, a: int, b: int) -> Tuple[pd.Series, pd.Series]:
    """Midpoint of two landmarks (x,y)."""
    x = (df[_col(a, "x")] + df[_col(b, "x")]) / 2.0
    y = (df[_col(a, "y")] + df[_col(b, "y")]) / 2.0
    return x, y


def _euclidean(ax: pd.Series, ay: pd.Series, bx: pd.Series, by: pd.Series) -> pd.Series:
    return np.sqrt((ax - bx) ** 2 + (ay - by) ** 2)


def compute_centroid(df: pd.DataFrame) -> Tuple[pd.Series, pd.Series]:
    """
    Torso centroid: midpoint between shoulder-midpoint and hip-midpoint.
    Uses normalized coords (MediaPipe gives x,y normalized 0..1).
    """
    sh_x, sh_y = _midpoint(df, LS, RS)
    hip_x, hip_y = _midpoint(df, LH, RH)
    cx = (sh_x + hip_x) / 2.0
    cy = (sh_y + hip_y) / 2.0
    return cx, cy


def compute_trunk_angle_deg(df: pd.DataFrame) -> pd.Series:
    """
    Trunk angle (theta) based on vector hip_mid -> shoulder_mid.
    Returns degrees relative to +x axis (arctan2).
    """
    sh_x, sh_y = _midpoint(df, LS, RS)
    hip_x, hip_y = _midpoint(df, LH, RH)

    vx = sh_x - hip_x
    vy = sh_y - hip_y

    theta = np.degrees(np.arctan2(vy, vx))
    return theta


def compute_whr(df: pd.DataFrame) -> pd.Series:
    """
    Width-Height Ratio (WHR):
      width  = shoulder distance
      height = torso height (distance between shoulder-mid and hip-mid)

    This is robust and matches your previous feature spirit.
    """
    width = _euclidean(df[_col(LS, "x")], df[_col(LS, "y")], df[_col(RS, "x")], df[_col(RS, "y")])

    sh_x, sh_y = _midpoint(df, LS, RS)
    hip_x, hip_y = _midpoint(df, LH, RH)
    height = _euclidean(sh_x, sh_y, hip_x, hip_y)

    # avoid divide-by-zero
    height = height.replace(0, np.nan)
    return width / height


def compute_gradient_magnitude(cx: pd.Series, cy: pd.Series) -> pd.Series:
    """
    Gt: centroid displacement magnitude per frame (frame-to-frame).
    """
    dx = cx.diff()
    dy = cy.diff()
    Gt = np.sqrt(dx**2 + dy**2).fillna(0.0)
    return Gt


def rolling_variance(x: pd.Series, window: int) -> pd.Series:
    """
    Rolling variance (sigma^2) for a signal.
    """
    return x.rolling(window=window, min_periods=1).var().fillna(0.0)


def compute_pose_conf(df: pd.DataFrame) -> pd.Series:
    """
    If pose_conf already exists, use it; else compute mean visibility across 33 landmarks.
    """
    if "pose_conf" in df.columns:
        return df["pose_conf"].astype(float)

    vis_cols = [c for c in df.columns if c.endswith("_vis")]
    if not vis_cols:
        return pd.Series([0.0] * len(df), index=df.index, dtype=float)

    return df[vis_cols].mean(axis=1).astype(float)


def extract_features_from_pose_df(
    pose_df: pd.DataFrame,
    cfg: FeatureConfig = FeatureConfig(),
) -> pd.DataFrame:
    """
    Core feature extractor. Input: pose dataframe for a single clip.
    Output: feature dataframe per frame.
    """
    # required fields
    required = {"clip_id", "stage", "frame_idx", _col(LS, "x"), _col(RS, "x"), _col(LH, "x"), _col(RH, "x")}
    missing = [c for c in required if c not in pose_df.columns]
    if missing:
        raise ValueError(f"Pose DF missing required columns: {missing}")

    df = pose_df.copy()
    df["pose_conf"] = compute_pose_conf(df)

    cx, cy = compute_centroid(df)
    theta = compute_trunk_angle_deg(df)
    whr = compute_whr(df)

    Gt = compute_gradient_magnitude(cx, cy)
    sigmaG2 = rolling_variance(Gt, window=cfg.rolling_window)

    out = pd.DataFrame({
        "clip_id": df["clip_id"],
        "stage": df["stage"],
        "frame_idx": df["frame_idx"].astype(int),
        "pose_conf": df["pose_conf"].astype(float),

        "centroid_x": cx.astype(float),
        "centroid_y": cy.astype(float),

        "theta_deg": theta.astype(float),
        "whr": whr.astype(float),

        "Gt": Gt.astype(float),
        f"sigmaG2_w{cfg.rolling_window}": sigmaG2.astype(float),
    })

    # Optional: a simple “quality” flag you can use to ignore frames
    out["is_low_conf"] = (out["pose_conf"] < cfg.min_visibility).astype(int)

    return out


def extract_features_from_pose_csv(
    pose_csv: Path,
    out_csv: Optional[Path] = None,
    cfg: FeatureConfig = FeatureConfig(),
) -> pd.DataFrame:
    """
    Convenience wrapper: read pose CSV -> compute features -> optionally write to CSV.
    """
    pose_df = pd.read_csv(pose_csv)
    feat_df = extract_features_from_pose_df(pose_df, cfg=cfg)

    if out_csv is not None:
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        feat_df.to_csv(out_csv, index=False)

    return feat_df
