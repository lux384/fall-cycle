from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
from sklearn.model_selection import train_test_split

from backend.pipeline.config import PROCESSED_DIR, CHECKPOINTS_DIR

# Canonical 4 classes (must match your folders + dataset builder stage strings)
CLASSES = ["normal", "prefall", "fall", "postfall"]


@dataclass(frozen=True)
class TrainConfig:
    split: str = "train"                   # reads data/processed/<split>/...
    merged_csv_name: str = "features_frames_v1.csv"
    model_version: str = "rf_v1"
    test_size: float = 0.20
    random_state: int = 42

    # RF params (safe defaults; tune later)
    n_estimators: int = 300
    max_depth: int | None = None
    min_samples_split: int = 2
    min_samples_leaf: int = 1
    class_weight: str | dict | None = "balanced_subsample"

    # Feature selection
    drop_cols: Tuple[str, ...] = ("clip_id", "stage", "frame_idx")
    allow_low_conf: bool = False          # if False, we drop frames marked is_low_conf=1


def _load_dataset(cfg: TrainConfig) -> pd.DataFrame:
    merged_path = (
        PROCESSED_DIR
        / cfg.split
        / "features"
        / "merged"
        / cfg.merged_csv_name
    )
    if not merged_path.exists():
        raise FileNotFoundError(
            f"Merged features file not found: {merged_path}\n"
            f"Run scripts/build_features_dataset.py first."
        )

    df = pd.read_csv(merged_path)

    # Basic sanity
    if "stage" not in df.columns or "clip_id" not in df.columns:
        raise ValueError("Merged CSV must contain 'clip_id' and 'stage' columns.")

    # Keep only canonical classes
    df["stage"] = df["stage"].astype(str).str.lower()
    df = df[df["stage"].isin(CLASSES)].copy()

    if not cfg.allow_low_conf and "is_low_conf" in df.columns:
        df = df[df["is_low_conf"] == 0].copy()

    # Drop rows with NaNs in core feature columns (RF can't handle NaN)
    df = df.replace([np.inf, -np.inf], np.nan)
    return df


def _split_by_clip(df: pd.DataFrame, test_size: float, random_state: int) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Split by clip_id to avoid leakage:
    If same clip appears in train & test, your accuracy will be fake-high.
    """
    clip_ids = df["clip_id"].unique()
    train_clips, test_clips = train_test_split(
        clip_ids,
        test_size=test_size,
        random_state=random_state,
        shuffle=True,
        stratify=None,  # could stratify by per-clip label later
    )
    train_df = df[df["clip_id"].isin(train_clips)].copy()
    test_df = df[df["clip_id"].isin(test_clips)].copy()
    return train_df, test_df


def _build_xy(df: pd.DataFrame, drop_cols: Tuple[str, ...]) -> Tuple[pd.DataFrame, pd.Series]:
    y = df["stage"].astype(str)
    X = df.drop(columns=[c for c in drop_cols if c in df.columns], errors="ignore")

    # If any non-numeric columns exist, drop them (keeps RF happy)
    non_num = [c for c in X.columns if not np.issubdtype(X[c].dtype, np.number)]
    if non_num:
        X = X.drop(columns=non_num)

    # Final NaN handling
    X = X.replace([np.inf, -np.inf], np.nan).dropna(axis=0)
    # Align y to X after dropping NaNs
    y = y.loc[X.index]

    return X, y


def main(cfg: TrainConfig = TrainConfig()) -> None:
    df = _load_dataset(cfg)
    if df.empty:
        raise RuntimeError("Dataset is empty after filtering. Check your stage labels and data pipeline outputs.")

    train_df, test_df = _split_by_clip(df, cfg.test_size, cfg.random_state)

    X_train, y_train = _build_xy(train_df, cfg.drop_cols)
    X_test, y_test = _build_xy(test_df, cfg.drop_cols)

    if X_train.empty or X_test.empty:
        raise RuntimeError("Train/Test feature matrices are empty. Check for NaNs or wrong columns.")

    feature_cols = list(X_train.columns)

    model = RandomForestClassifier(
        n_estimators=cfg.n_estimators,
        max_depth=cfg.max_depth,
        min_samples_split=cfg.min_samples_split,
        min_samples_leaf=cfg.min_samples_leaf,
        random_state=cfg.random_state,
        n_jobs=-1,
        class_weight=cfg.class_weight,
    )

    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)

    acc = accuracy_score(y_test, y_pred)
    report = classification_report(y_test, y_pred, labels=CLASSES, output_dict=True, zero_division=0)
    cm = confusion_matrix(y_test, y_pred, labels=CLASSES)

    # Save artifacts
    out_dir = CHECKPOINTS_DIR / cfg.model_version
    out_dir.mkdir(parents=True, exist_ok=True)

    model_path = out_dir / "model.joblib"
    cols_path = out_dir / "feature_columns.json"
    cfg_path = out_dir / "config.json"
    metrics_path = out_dir / "metrics.json"
    cm_path = out_dir / "confusion_matrix.json"

    joblib.dump(model, model_path)

    cols_path.write_text(json.dumps(feature_cols, indent=2), encoding="utf-8")
    cfg_path.write_text(json.dumps(cfg.__dict__, indent=2), encoding="utf-8")
    metrics_path.write_text(json.dumps({"accuracy": acc, "classification_report": report}, indent=2), encoding="utf-8")
    cm_path.write_text(json.dumps({"labels": CLASSES, "matrix": cm.tolist()}, indent=2), encoding="utf-8")

    print("\n=== TRAIN RESULT ===")
    print(f"Model saved: {model_path}")
    print(f"Accuracy (frame-level): {acc:.4f}")
    print("\nClassification report (frame-level):")
    print(classification_report(y_test, y_pred, labels=CLASSES, zero_division=0))
    print("\nConfusion matrix labels:", CLASSES)
    print(cm)


if __name__ == "__main__":
    main()
