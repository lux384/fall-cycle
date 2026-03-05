"""
scripts/phase2_compute_features.py

PHASE 2 — Feature computation (class-agnostic)

Input:
  pose_keypoints/{Normal,Pre-Fall,Fall,Post-Fall}/*_raw_pose.csv

Output:
  features/{label}/{clip_stem}_features.csv

Preprocessing:
- vis < 0.5 -> set x/y/z to NaN for that landmark/frame
- linear interpolation (time-wise)
- moving average smoothing window=5 (coords only)

Features (unchanged logic):
- theta, WHR, vc, mean_G, sigma2G (window=30)
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import List

import numpy as np
import pandas as pd
from tqdm import tqdm


CATEGORIES = ["Normal", "Pre-Fall", "Fall", "Post-Fall"]

VIS_THRESH = 0.5
SMOOTH_WINDOW = 5
SIGMA2G_WINDOW = 30

MEAN_G_JOINTS = [11, 12, 15, 16, 23, 24]  # shoulders, wrists, hips


def all_coord_cols() -> List[str]:
    cols = []
    for i in range(33):
        cols += [f"L{i:02d}_x", f"L{i:02d}_y", f"L{i:02d}_z"]
    return cols


def ensure_schema(df: pd.DataFrame) -> None:
    req = {"Frame_ID", "label"}
    for i in range(33):
        req |= {f"L{i:02d}_x", f"L{i:02d}_y", f"L{i:02d}_z", f"L{i:02d}_vis"}
    missing = req - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")


def mask_low_vis(df: pd.DataFrame, thresh: float) -> pd.DataFrame:
    df = df.copy()
    for i in range(33):
        vis = pd.to_numeric(df[f"L{i:02d}_vis"], errors="coerce")
        low = vis < thresh
        for c in (f"L{i:02d}_x", f"L{i:02d}_y", f"L{i:02d}_z"):
            df.loc[low, c] = np.nan
    return df


def interpolate(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values("Frame_ID").reset_index(drop=True).copy()
    cols = all_coord_cols()
    df[cols] = df[cols].interpolate(method="linear", axis=0, limit_direction="both")
    return df


def smooth(df: pd.DataFrame, window: int) -> pd.DataFrame:
    df = df.copy()
    cols = all_coord_cols()
    df[cols] = df[cols].rolling(window=window, center=True, min_periods=1).mean()
    return df


def compute_theta(df: pd.DataFrame) -> pd.Series:
    sx = (df["L11_x"] + df["L12_x"]) / 2.0
    sy = (df["L11_y"] + df["L12_y"]) / 2.0
    hx = (df["L23_x"] + df["L24_x"]) / 2.0
    hy = (df["L23_y"] + df["L24_y"]) / 2.0
    dx = sx - hx
    dy = sy - hy
    return np.degrees(np.arctan2(np.abs(dx), np.abs(dy)))


def compute_whr(df: pd.DataFrame) -> pd.Series:
    x_cols = [f"L{i:02d}_x" for i in range(33)]
    y_cols = [f"L{i:02d}_y" for i in range(33)]
    width = df[x_cols].max(axis=1) - df[x_cols].min(axis=1)
    height = df[y_cols].max(axis=1) - df[y_cols].min(axis=1)
    return width / height.replace(0, np.nan)


def compute_vc(df: pd.DataFrame) -> pd.Series:
    x_cols = [f"L{i:02d}_x" for i in range(33)]
    y_cols = [f"L{i:02d}_y" for i in range(33)]
    cx = df[x_cols].mean(axis=1)
    cy = df[y_cols].mean(axis=1)
    v = np.sqrt(cx.diff() ** 2 + cy.diff() ** 2)
    v.iloc[0] = 0.0
    return v


def compute_mean_G(df: pd.DataFrame) -> pd.Series:
    grads = []
    for j in MEAN_G_JOINTS:
        x = df[f"L{j:02d}_x"]
        y = df[f"L{j:02d}_y"]
        g = np.sqrt(x.diff() ** 2 + y.diff() ** 2)
        grads.append(g)
    G = pd.concat(grads, axis=1).mean(axis=1)
    G.iloc[0] = 0.0
    return G


def compute_sigma2G(mean_G: pd.Series, window: int) -> pd.Series:
    return mean_G.rolling(window=window, min_periods=1).var()


def process_folder(in_dir: Path, out_dir: Path, label: str, overwrite: bool) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(in_dir.glob("*_raw_pose.csv"))
    if not files:
        print(f"[SKIP] {label}: no *_raw_pose.csv in {in_dir}")
        return

    for f in tqdm(files, desc=f"Phase 2: {label}", unit="clip"):
        stem = f.stem
        if stem.endswith("_raw_pose"):
            stem = stem[: -len("_raw_pose")]
        out_csv = out_dir / f"{stem}_features.csv"

        if out_csv.exists() and not overwrite:
            continue

        try:
            df = pd.read_csv(f)
            ensure_schema(df)
            df["label"] = label  # folder label wins

            df = mask_low_vis(df, VIS_THRESH)
            df = interpolate(df)
            df = smooth(df, SMOOTH_WINDOW)

            mean_G = compute_mean_G(df)
            out = pd.DataFrame(
                {
                    "Frame_ID": df["Frame_ID"].astype(int),
                    "label": label,
                    "theta": compute_theta(df),
                    "WHR": compute_whr(df),
                    "vc": compute_vc(df),
                    "mean_G": mean_G,
                    "sigma2G": compute_sigma2G(mean_G, SIGMA2G_WINDOW),
                }
            )
            out.to_csv(out_csv, index=False)

        except Exception as e:
            print(f"[VIDEO_FAIL] {label}/{f.name} | {e}")
            continue


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pose_root", default="pose_keypoints")
    ap.add_argument("--features_root", default="features")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()

    root = Path.cwd()
    pose_root = (root / args.pose_root).resolve()
    features_root = (root / args.features_root).resolve()

    for label in CATEGORIES:
        try:
            in_dir = pose_root / label
            out_dir = features_root / label
            if not in_dir.exists():
                print(f"[FOLDER_MISSING] {in_dir}")
                continue
            process_folder(in_dir, out_dir, label, args.overwrite)
        except Exception as e:
            print(f"[FOLDER_FAIL] {label} | {e}")
            continue

    print("Phase 2 complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())