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
import sys

import pandas as pd
from tqdm import tqdm

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.pipeline.feature_engineering import extract_features_from_pose_dataframe, validate_pose_dataframe_schema


CATEGORIES = ["Normal", "Pre-Fall", "Fall", "Post-Fall"]


def extract_training_features_from_pose_df(pose_df: pd.DataFrame, *, fps: float = 30.0) -> pd.DataFrame:
    validate_pose_dataframe_schema(pose_df)
    return extract_features_from_pose_dataframe(pose_df, fps=fps)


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
            df = df.rename(columns={"Frame_ID": "frame_id"})
            features_df = extract_training_features_from_pose_df(df, fps=30.0)

            out = pd.DataFrame(
                {
                    "Frame_ID": features_df["frame_id"].astype(int),
                    "label": label,
                    "theta": features_df["theta_deg"],
                    "WHR": features_df["whr"],
                    "vc": features_df["vc"],
                    "mean_G": features_df["mean_G"],
                    "sigma2G": features_df["sigma2G"],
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
