"""
scripts/phase3_aggregate_dataset.py

PHASE 3 — Clip-level aggregation (class-agnostic)

Input:
  features/{Normal,Pre-Fall,Fall,Post-Fall}/*_features.csv

Output:
  features/dataset_tabular.csv

For each clip and each feature (theta, WHR, vc, mean_G, sigma2G):
  - mean
  - std
  - IQR
  - P95 (replaces max)
Plus:
  - n_frames
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd
from scipy.stats import iqr
from tqdm import tqdm


CATEGORIES = ["Normal", "Pre-Fall", "Fall", "Post-Fall"]
FEATURES = ["theta", "WHR", "vc", "mean_G", "sigma2G"]


def clean_clip_stem(feature_csv: Path) -> str:
    stem = feature_csv.stem
    if stem.endswith("_features"):
        stem = stem[: -len("_features")]
    return stem


def summarize(arr: np.ndarray) -> Dict[str, float]:
    return {
        "mean": float(np.nanmean(arr)),
        "std": float(np.nanstd(arr, ddof=1)),
        "IQR": float(iqr(arr, nan_policy="omit")),
        "P95": float(np.nanpercentile(arr, 95)),
    }


def process_folder(folder: Path, label: str, rows: List[Dict[str, object]]) -> None:
    files = sorted(folder.glob("*_features.csv"))
    if not files:
        print(f"[SKIP] {label}: no *_features.csv in {folder}")
        return

    for f in tqdm(files, desc=f"Phase 3: {label}", unit="clip"):
        try:
            df = pd.read_csv(f)
            missing = set(FEATURES) - set(df.columns)
            if missing:
                raise ValueError(f"Missing columns: {sorted(missing)}")

            row: Dict[str, object] = {
                "clip": clean_clip_stem(f),
                "label": label,
                "n_frames": int(len(df)),
            }

            for feat in FEATURES:
                arr = pd.to_numeric(df[feat], errors="coerce").to_numpy()
                stats = summarize(arr)

                if feat == "mean_G":
                    row["mean_G"] = stats["mean"]
                    row["std_G"] = stats["std"]
                    row["IQR_G"] = stats["IQR"]
                    row["P95_G"] = stats["P95"]
                else:
                    row[f"mean_{feat}"] = stats["mean"]
                    row[f"std_{feat}"] = stats["std"]
                    row[f"IQR_{feat}"] = stats["IQR"]
                    row[f"P95_{feat}"] = stats["P95"]

            rows.append(row)

        except Exception as e:
            print(f"[VIDEO_FAIL] {label}/{f.name} | {e}")
            continue


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--features_root", default="features")
    ap.add_argument("--output_csv", default="features/dataset_tabular.csv")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()

    root = Path.cwd()
    features_root = (root / args.features_root).resolve()
    output_csv = (root / args.output_csv).resolve()
    output_csv.parent.mkdir(parents=True, exist_ok=True)

    if output_csv.exists() and not args.overwrite:
        print(f"[OUTPUT_EXISTS] Use --overwrite to replace: {output_csv}")
        return 0

    rows: List[Dict[str, object]] = []

    for label in CATEGORIES:
        try:
            folder = features_root / label
            if not folder.exists():
                print(f"[FOLDER_MISSING] {folder}")
                continue
            process_folder(folder, label, rows)
        except Exception as e:
            print(f"[FOLDER_FAIL] {label} | {e}")
            continue

    master = pd.DataFrame(rows)

    ordered_cols = [
        "clip", "label",
        "mean_theta", "std_theta", "IQR_theta", "P95_theta",
        "mean_WHR",   "std_WHR",   "IQR_WHR",   "P95_WHR",
        "mean_vc",    "std_vc",    "IQR_vc",    "P95_vc",
        "mean_G",     "std_G",     "IQR_G",     "P95_G",
        "mean_sigma2G", "std_sigma2G", "IQR_sigma2G", "P95_sigma2G",
        "n_frames",
    ]

    # Keep safe (should match exactly if all files processed)
    master = master[[c for c in ordered_cols if c in master.columns]]
    master = master.sort_values(["label", "clip"]).reset_index(drop=True)

    master.to_csv(output_csv, index=False)

    print(f"Saved: {output_csv}")
    print(f"Rows: {len(master)} (target: 400)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())