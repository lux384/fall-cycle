from __future__ import annotations

from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT_DIR / "training" / "model"

# Preferred new artifact names (sliding BiLSTM)
MODEL_PATH = MODEL_DIR / "bilstm_sw_model.keras"
SCALER_PATH = MODEL_DIR / "bilstm_sw_scaler.pkl"
CLASS_MAP_PATH = MODEL_DIR / "bilstm_sw_class_map.json"
INFER_CONFIG_PATH = MODEL_DIR / "bilstm_sw_inference_config.json"
MANIFEST_PATH = MODEL_DIR / "manifest.json"

# Legacy artifact names retained only for explicit degraded/unavailable detection.
DEFAULT_MODEL_PATH = MODEL_DIR / "lstm_bilstm_model.keras"
DEFAULT_SCALER_PATH = MODEL_DIR / "lstm_bilstm_scaler.pkl"

# Safe defaults (used if JSON config is missing fields)
DEFAULT_CLASSES = ["Normal", "Pre-Fall", "Fall", "Post-Fall"]
DEFAULT_WINDOW_SIZE = 30
DEFAULT_STRIDE = 5
DEFAULT_MASK_VALUE = 0.0
DEFAULT_EMA_ALPHA = 0.25

# Minimum duration constraints for timeline smoothing
MIN_STAGE_SECONDS = {
    "Normal": 0.50,
    "Pre-Fall": 0.30,
    "Fall": 0.20,
    "Post-Fall": 0.70,
}


def missing_artifacts() -> list[str]:
    required = [
        MODEL_PATH,
        SCALER_PATH,
        CLASS_MAP_PATH,
        INFER_CONFIG_PATH,
        MANIFEST_PATH,
    ]
    return [str(p) for p in required if not p.exists()]
