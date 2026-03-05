from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
import pandas as pd

STAGES = ["Normal", "Pre-Fall", "Fall", "Post-Fall"]
TARGET_LEN = 90
MASK_VALUE = 0.0

MODEL_PATH = Path("training/model/lstm_bilstm_model.keras")
SCALER_PATH = Path("training/model/lstm_bilstm_scaler.pkl")


class StageModel:
    def __init__(self) -> None:
        self.scaler = None
        self.model = None
        self._load()

    def _load(self) -> None:
        if SCALER_PATH.exists():
            with SCALER_PATH.open("rb") as f:
                self.scaler = pickle.load(f)

        if MODEL_PATH.exists():
            try:
                import tensorflow as tf  # pylint: disable=import-outside-toplevel
            except Exception:
                self.model = None
                return
            self.model = tf.keras.models.load_model(MODEL_PATH)

    @property
    def ready(self) -> bool:
        return self.model is not None and self.scaler is not None

    def _prepare_sequence(self, features_df: pd.DataFrame) -> np.ndarray:
        arr = features_df[["theta_deg", "whr", "vc", "mean_G", "sigma2G"]].to_numpy(dtype=np.float32)
        n = len(arr)

        if n >= TARGET_LEN:
            seq = arr[:TARGET_LEN]
            mask = np.ones(TARGET_LEN, dtype=bool)
        else:
            pad_len = TARGET_LEN - n
            seq = np.vstack([arr, np.zeros((pad_len, arr.shape[1]), dtype=np.float32)])
            mask = np.array([True] * n + [False] * pad_len, dtype=bool)

        if self.scaler is not None:
            seq = self.scaler.transform(seq).astype(np.float32)
            seq[~mask] = MASK_VALUE
        return seq[np.newaxis, :, :]

    def predict_clip_probs(self, features_df: pd.DataFrame) -> np.ndarray:
        if not self.ready:
            return np.array([0.25, 0.25, 0.25, 0.25], dtype=np.float32)
        x = self._prepare_sequence(features_df)
        probs = self.model.predict(x, verbose=0)[0]  # type: ignore[union-attr]
        return np.asarray(probs, dtype=np.float32)


def compute_instability(features_df: pd.DataFrame) -> pd.Series:
    # Normalize each feature then aggregate to 0..1 instability.
    cols = ["theta_deg", "vc", "mean_G", "sigma2G"]
    scaled_parts = []
    for col in cols:
        series = features_df[col].astype(float)
        lo = float(series.quantile(0.05))
        hi = float(series.quantile(0.95))
        denom = max(hi - lo, 1e-8)
        scaled = (series - lo) / denom
        scaled_parts.append(np.clip(scaled.to_numpy(), 0.0, 1.0))

    instability = np.mean(np.vstack(scaled_parts), axis=0)
    return pd.Series(np.clip(instability, 0.0, 1.0))
