from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

STAGES = ["Normal", "Pre-Fall", "Fall", "Post-Fall"]
FEATURE_COLS = ["theta_deg", "whr", "vc", "mean_G", "sigma2G"]

# Backward-compatible defaults
DEFAULT_MODEL_PATH = Path("training/model/lstm_bilstm_model.keras")
DEFAULT_SCALER_PATH = Path("training/model/lstm_bilstm_scaler.pkl")
DEFAULT_CLASS_MAP_PATH = Path("training/model/bilstm_sw_class_map.json")
DEFAULT_INFER_CONFIG_PATH = Path("training/model/bilstm_sw_inference_config.json")

DEFAULT_WINDOW_SIZE = 30
DEFAULT_STRIDE = 5
DEFAULT_MASK_VALUE = 0.0
DEFAULT_EMA_ALPHA = 0.25
FEATURE_ALIASES = {
    "theta": "theta_deg",
    "WHR": "whr",
    "whr": "whr",
    "theta_deg": "theta_deg",
}


class StageModel:
    def __init__(self) -> None:
        self.scaler = None
        self.model = None
        self.class_order = STAGES.copy()
        self.feature_cols = FEATURE_COLS.copy()
        self.window_size = DEFAULT_WINDOW_SIZE
        self.stride = DEFAULT_STRIDE
        self.mask_value = DEFAULT_MASK_VALUE
        self.ema_alpha = DEFAULT_EMA_ALPHA
        self._load()

    def _resolve_paths(self) -> Tuple[Path, Path, Path, Path]:
        # Prefer new sliding artifacts if present
        model_sw = Path("training/model/bilstm_sw_model.keras")
        scaler_sw = Path("training/model/bilstm_sw_scaler.pkl")
        if model_sw.exists() and scaler_sw.exists():
            return (
                model_sw,
                scaler_sw,
                DEFAULT_CLASS_MAP_PATH,
                DEFAULT_INFER_CONFIG_PATH,
            )

        # Fallback to existing legacy names
        return (
            DEFAULT_MODEL_PATH,
            DEFAULT_SCALER_PATH,
            DEFAULT_CLASS_MAP_PATH,
            DEFAULT_INFER_CONFIG_PATH,
        )

    def _load(self) -> None:
        model_path, scaler_path, class_map_path, infer_cfg_path = self._resolve_paths()

        if scaler_path.exists():
            with scaler_path.open("rb") as f:
                self.scaler = pickle.load(f)

        if infer_cfg_path.exists():
            with infer_cfg_path.open("r", encoding="utf-8") as f:
                cfg = json.load(f)
            self.window_size = int(cfg.get("window_size", self.window_size))
            self.stride = int(cfg.get("step_size", cfg.get("stride", self.stride)))
            self.mask_value = float(cfg.get("mask_value", self.mask_value))
            raw_cols = list(cfg.get("features", self.feature_cols))
            self.feature_cols = [FEATURE_ALIASES.get(col, col) for col in raw_cols]
            smoothing = cfg.get("smoothing", {})
            self.ema_alpha = float(smoothing.get("alpha", self.ema_alpha))

        if class_map_path.exists():
            with class_map_path.open("r", encoding="utf-8") as f:
                cmap = json.load(f)
            self.class_order = list(cmap.get("class_order", self.class_order))

        if model_path.exists():
            try:
                import tensorflow as tf  # pylint: disable=import-outside-toplevel
            except Exception:
                self.model = None
                return
            self.model = tf.keras.models.load_model(model_path)

    @property
    def ready(self) -> bool:
        return self.model is not None and self.scaler is not None

    def _to_feature_array(self, features_df: pd.DataFrame) -> np.ndarray:
        return features_df[self.feature_cols].to_numpy(dtype=np.float32)

    def _build_windows(self, arr: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        n, f = arr.shape
        ws = self.window_size
        st = self.stride

        starts = []
        if n <= ws:
            starts = [0]
        else:
            starts = list(range(0, n - ws + 1, st))
            last = n - ws
            if starts[-1] != last:
                starts.append(last)

        windows = []
        valid_lens = []
        for s in starts:
            end = min(s + ws, n)
            chunk = arr[s:end]
            valid_len = end - s
            if valid_len < ws:
                pad = np.zeros((ws - valid_len, f), dtype=np.float32)
                chunk = np.vstack([chunk, pad])
            windows.append(chunk)
            valid_lens.append(valid_len)

        return (
            np.asarray(windows, dtype=np.float32),
            np.asarray(starts, dtype=np.int32),
            np.asarray(valid_lens, dtype=np.int32),
        )

    def _scale_windows(self, windows: np.ndarray, valid_lens: np.ndarray) -> np.ndarray:
        n_win, ws, f = windows.shape
        flat = windows.reshape(-1, f)
        flat = self.scaler.transform(flat).astype(np.float32)
        scaled = flat.reshape(n_win, ws, f)

        # Re-apply masking to padded rows
        for i, vlen in enumerate(valid_lens.tolist()):
            if vlen < ws:
                scaled[i, vlen:, :] = self.mask_value
        return scaled

    @staticmethod
    def _triangular_weights(length: int) -> np.ndarray:
        if length <= 1:
            return np.ones((length,), dtype=np.float32)
        x = np.linspace(0.0, 1.0, num=length, dtype=np.float32)
        w = 1.0 - np.abs(2.0 * x - 1.0)
        w = np.clip(w, 0.05, None)
        return w.astype(np.float32)

    @staticmethod
    def _ema(frame_probs: np.ndarray, alpha: float) -> np.ndarray:
        if len(frame_probs) == 0:
            return frame_probs
        sm = frame_probs.copy()
        for i in range(1, len(sm)):
            sm[i] = alpha * sm[i] + (1.0 - alpha) * sm[i - 1]
        denom = np.clip(sm.sum(axis=1, keepdims=True), 1e-8, None)
        return sm / denom

    def predict_frame_probs(self, features_df: pd.DataFrame) -> np.ndarray:
        if not self.ready or features_df.empty:
            n = len(features_df)
            return np.full((n, len(self.class_order)), 1.0 / len(self.class_order), dtype=np.float32)

        arr = self._to_feature_array(features_df)
        n_frames = len(arr)

        windows, starts, valid_lens = self._build_windows(arr)
        windows = self._scale_windows(windows, valid_lens)

        win_probs = self.model.predict(windows, verbose=0)  # type: ignore[union-attr]
        win_probs = np.asarray(win_probs, dtype=np.float32)

        c = win_probs.shape[1]
        acc = np.zeros((n_frames, c), dtype=np.float32)
        wsum = np.zeros((n_frames,), dtype=np.float32)

        for i in range(len(starts)):
            s = int(starts[i])
            vlen = int(valid_lens[i])
            if vlen <= 0:
                continue
            e = s + vlen
            w = self._triangular_weights(vlen)
            acc[s:e] += w[:, None] * win_probs[i][None, :]
            wsum[s:e] += w

        wsum = np.clip(wsum, 1e-8, None)
        frame_probs = acc / wsum[:, None]
        frame_probs = self._ema(frame_probs, self.ema_alpha)
        return frame_probs.astype(np.float32)

    def predict_frame_labels(self, features_df: pd.DataFrame) -> list[str]:
        probs = self.predict_frame_probs(features_df)
        idx = np.argmax(probs, axis=1)
        return [self.class_order[int(i)] for i in idx.tolist()]

    def predict_clip_probs(self, features_df: pd.DataFrame) -> np.ndarray:
        # Backward-compatible method for existing caller code
        frame_probs = self.predict_frame_probs(features_df)
        if len(frame_probs) == 0:
            return np.array([0.25, 0.25, 0.25, 0.25], dtype=np.float32)
        return frame_probs.mean(axis=0).astype(np.float32)


def compute_instability(features_df: pd.DataFrame) -> pd.Series:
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
