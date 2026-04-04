from __future__ import annotations

import time
import json
import pickle
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd

from .config import (
    CLASS_MAP_PATH as CONFIG_CLASS_MAP_PATH,
    DEFAULT_CLASSES,
    DEFAULT_EMA_ALPHA,
    DEFAULT_MASK_VALUE,
    DEFAULT_MODEL_PATH as CONFIG_DEFAULT_MODEL_PATH,
    DEFAULT_SCALER_PATH as CONFIG_DEFAULT_SCALER_PATH,
    DEFAULT_STRIDE,
    DEFAULT_WINDOW_SIZE,
    INFER_CONFIG_PATH as CONFIG_INFER_CONFIG_PATH,
    MANIFEST_PATH,
    MODEL_PATH as CONFIG_MODEL_PATH,
    SCALER_PATH as CONFIG_SCALER_PATH,
)
from .feature_engineering import FEATURE_SCHEMA_VERSION, get_feature_columns, get_feature_schema

STAGES = DEFAULT_CLASSES.copy()
FEATURE_COLS = get_feature_columns()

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
        self.feature_schema_version = FEATURE_SCHEMA_VERSION
        self.degraded_reasons: list[str] = []
        self.last_predict_diagnostics: dict[str, float | int | str | bool] = {}
        self._load()

    def _resolve_paths(self) -> Tuple[Path, Path, Path, Path]:
        if CONFIG_MODEL_PATH.exists() and CONFIG_SCALER_PATH.exists():
            return (
                CONFIG_MODEL_PATH,
                CONFIG_SCALER_PATH,
                CONFIG_CLASS_MAP_PATH,
                CONFIG_INFER_CONFIG_PATH,
            )

        return (
            CONFIG_DEFAULT_MODEL_PATH,
            CONFIG_DEFAULT_SCALER_PATH,
            CONFIG_CLASS_MAP_PATH,
            CONFIG_INFER_CONFIG_PATH,
        )

    def _add_degraded_reason(self, reason: str) -> None:
        if reason not in self.degraded_reasons:
            self.degraded_reasons.append(reason)

    def _load_manifest(self) -> dict | None:
        if not MANIFEST_PATH.exists():
            self._add_degraded_reason(
                f"missing_manifest:{MANIFEST_PATH}"
            )
            return None

        try:
            with MANIFEST_PATH.open("r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as exc:  # noqa: BLE001
            self._add_degraded_reason(f"invalid_manifest:{exc}")
            return None

    def _validate_manifest(self, manifest: dict, *, model_path: Path, scaler_path: Path, infer_cfg: dict) -> None:
        expected_schema = get_feature_schema()
        manifest_schema = manifest.get("feature_schema", {})
        artifact_paths = manifest.get("model_artifacts", {})

        if manifest_schema.get("schema_version") != expected_schema["schema_version"]:
            self._add_degraded_reason(
                f"feature_schema_version_mismatch:expected={expected_schema['schema_version']}:actual={manifest_schema.get('schema_version')}"
            )

        if list(manifest_schema.get("feature_order", [])) != expected_schema["feature_columns"]:
            self._add_degraded_reason(
                f"feature_order_mismatch:expected={expected_schema['feature_columns']}:actual={manifest_schema.get('feature_order')}"
            )

        manifest_preprocessing = manifest_schema.get("preprocessing", {})
        expected_preprocessing = expected_schema["preprocessing"]
        for key in ("visibility_threshold", "smoothing_window", "sigma2g_window"):
            if manifest_preprocessing.get(key) != expected_preprocessing[key]:
                self._add_degraded_reason(
                    f"feature_preprocessing_mismatch:{key}:expected={expected_preprocessing[key]}:actual={manifest_preprocessing.get(key)}"
                )

        if artifact_paths.get("model_path") and Path(artifact_paths["model_path"]).name != model_path.name:
            self._add_degraded_reason(
                f"model_manifest_mismatch:expected={artifact_paths.get('model_path')}:actual={model_path.name}"
            )
        if artifact_paths.get("scaler_path") and Path(artifact_paths["scaler_path"]).name != scaler_path.name:
            self._add_degraded_reason(
                f"scaler_manifest_mismatch:expected={artifact_paths.get('scaler_path')}:actual={scaler_path.name}"
            )

        raw_cols = list(infer_cfg.get("features", self.feature_cols))
        normalized_cols = [FEATURE_ALIASES.get(col, col) for col in raw_cols]
        if normalized_cols != expected_schema["feature_columns"]:
            self._add_degraded_reason(
                f"inference_config_feature_mismatch:expected={expected_schema['feature_columns']}:actual={normalized_cols}"
            )

    def _load(self) -> None:
        model_path, scaler_path, class_map_path, infer_cfg_path = self._resolve_paths()
        is_sliding_artifact_set = model_path == CONFIG_MODEL_PATH and scaler_path == CONFIG_SCALER_PATH
        infer_cfg: dict = {}

        if not is_sliding_artifact_set:
            self._add_degraded_reason(
                f"legacy_artifacts_not_supported:{model_path.name}"
            )

        if scaler_path.exists():
            with scaler_path.open("rb") as f:
                self.scaler = pickle.load(f)
        else:
            self._add_degraded_reason(f"missing_scaler:{scaler_path}")

        if infer_cfg_path.exists():
            with infer_cfg_path.open("r", encoding="utf-8") as f:
                infer_cfg = json.load(f)
            self.window_size = int(infer_cfg.get("window_size", self.window_size))
            self.stride = int(infer_cfg.get("step_size", infer_cfg.get("stride", self.stride)))
            self.mask_value = float(infer_cfg.get("mask_value", self.mask_value))
            raw_cols = list(infer_cfg.get("features", self.feature_cols))
            self.feature_cols = [FEATURE_ALIASES.get(col, col) for col in raw_cols]
            smoothing = infer_cfg.get("smoothing", {})
            self.ema_alpha = float(smoothing.get("alpha", self.ema_alpha))
        else:
            self._add_degraded_reason(f"missing_inference_config:{infer_cfg_path}")

        if class_map_path.exists():
            with class_map_path.open("r", encoding="utf-8") as f:
                cmap = json.load(f)
            self.class_order = list(cmap.get("class_order", self.class_order))
        else:
            self._add_degraded_reason(f"missing_class_map:{class_map_path}")

        if is_sliding_artifact_set and infer_cfg:
            manifest = self._load_manifest()
            if manifest is not None:
                self._validate_manifest(
                    manifest,
                    model_path=model_path,
                    scaler_path=scaler_path,
                    infer_cfg=infer_cfg,
                )

        if model_path.exists():
            try:
                import tensorflow as tf  # pylint: disable=import-outside-toplevel
            except Exception as exc:
                self._add_degraded_reason(f"tensorflow_unavailable:{exc}")
                self.model = None
                return
            self.model = tf.keras.models.load_model(model_path)
        else:
            self._add_degraded_reason(f"missing_model:{model_path}")

    @property
    def ready(self) -> bool:
        return self.model is not None and self.scaler is not None and not self.degraded_reasons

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
        predict_start = time.perf_counter()
        if not self.ready or features_df.empty:
            n = len(features_df)
            self.last_predict_diagnostics = {
                "ready": bool(self.ready),
                "used_uniform_fallback": True,
                "degraded_reasons": ",".join(self.degraded_reasons),
                "n_frames": n,
                "n_windows": 0,
                "total_ms": (time.perf_counter() - predict_start) * 1000.0,
            }
            return np.full((n, len(self.class_order)), 1.0 / len(self.class_order), dtype=np.float32)

        arr = self._to_feature_array(features_df)
        n_frames = len(arr)

        build_start = time.perf_counter()
        windows, starts, valid_lens = self._build_windows(arr)
        build_windows_ms = (time.perf_counter() - build_start) * 1000.0

        scale_start = time.perf_counter()
        windows = self._scale_windows(windows, valid_lens)
        scale_windows_ms = (time.perf_counter() - scale_start) * 1000.0

        model_start = time.perf_counter()
        win_probs = self.model.predict(windows, verbose=0)  # type: ignore[union-attr]
        win_probs = np.asarray(win_probs, dtype=np.float32)
        model_predict_ms = (time.perf_counter() - model_start) * 1000.0

        c = win_probs.shape[1]
        acc = np.zeros((n_frames, c), dtype=np.float32)
        wsum = np.zeros((n_frames,), dtype=np.float32)

        merge_start = time.perf_counter()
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
        merge_windows_ms = (time.perf_counter() - merge_start) * 1000.0

        ema_start = time.perf_counter()
        frame_probs = self._ema(frame_probs, self.ema_alpha)
        ema_ms = (time.perf_counter() - ema_start) * 1000.0

        self.last_predict_diagnostics = {
            "ready": True,
            "used_uniform_fallback": False,
            "n_frames": n_frames,
            "n_windows": int(len(windows)),
            "window_size": int(self.window_size),
            "stride": int(self.stride),
            "build_windows_ms": build_windows_ms,
            "scale_windows_ms": scale_windows_ms,
            "model_predict_ms": model_predict_ms,
            "merge_windows_ms": merge_windows_ms,
            "ema_ms": ema_ms,
            "total_ms": (time.perf_counter() - predict_start) * 1000.0,
        }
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


def compute_instability_components(features_df: pd.DataFrame) -> tuple[pd.Series, dict[str, pd.Series], dict[str, float]]:
    if features_df.empty:
        return pd.Series(dtype=float), {}, {}

    required_cols = ["theta_deg", "whr", "vc", "mean_G", "sigma2G"]
    missing = [col for col in required_cols if col not in features_df.columns]
    if missing:
        raise KeyError(f"Missing instability feature columns: {missing}")

    n = len(features_df)
    baseline_count = min(max(int(round(n * 0.2)), 15), max(n, 1))
    baseline_df = features_df.iloc[:baseline_count].copy()
    if baseline_df.empty:
        baseline_df = features_df.copy()

    def robust_positive_deviation(series: pd.Series, baseline: pd.Series, *, gain: float = 2.5) -> np.ndarray:
        baseline_median = float(np.nanmedian(baseline.to_numpy(dtype=float)))
        mad = float(np.nanmedian(np.abs(baseline.to_numpy(dtype=float) - baseline_median)))
        robust_scale = max(mad * 1.4826, 1e-6)
        z = (series.to_numpy(dtype=float) - baseline_median) / robust_scale
        positive = np.clip(z, 0.0, None)
        return 1.0 - np.exp(-positive / gain)

    posture_component = pd.Series(
        robust_positive_deviation(features_df["theta_deg"].astype(float), baseline_df["theta_deg"].astype(float), gain=2.2)
    )
    shape_component = pd.Series(
        robust_positive_deviation(features_df["whr"].astype(float), baseline_df["whr"].astype(float), gain=2.0)
    )
    motion_component = pd.Series(
        robust_positive_deviation(features_df["vc"].astype(float), baseline_df["vc"].astype(float), gain=2.5)
    )
    intensity_component = pd.Series(
        robust_positive_deviation(features_df["mean_G"].astype(float), baseline_df["mean_G"].astype(float), gain=2.5)
    )
    variability_component = pd.Series(
        robust_positive_deviation(features_df["sigma2G"].astype(float), baseline_df["sigma2G"].astype(float), gain=2.5)
    )

    components = np.vstack([
        0.32 * posture_component.to_numpy(dtype=float),
        0.20 * shape_component.to_numpy(dtype=float),
        0.22 * motion_component.to_numpy(dtype=float),
        0.16 * intensity_component.to_numpy(dtype=float),
        0.10 * variability_component.to_numpy(dtype=float),
    ])
    instability = pd.Series(np.clip(np.sum(components, axis=0), 0.0, 1.0))

    component_series = {
        "posture_change": posture_component.clip(0.0, 1.0),
        "shape_change": shape_component.clip(0.0, 1.0),
        "motion_speed": motion_component.clip(0.0, 1.0),
        "motion_intensity": intensity_component.clip(0.0, 1.0),
        "motion_variability": variability_component.clip(0.0, 1.0),
    }
    baseline_stats = {
        "baseline_frame_count": float(baseline_count),
        "baseline_duration_sec": float(baseline_count / max(len(features_df), 1) * float(features_df["t"].iloc[-1] if len(features_df) > 1 else 0.0)),
    }
    return instability, component_series, baseline_stats


def compute_instability(features_df: pd.DataFrame) -> pd.Series:
    instability, _components, _baseline_stats = compute_instability_components(features_df)
    return instability
