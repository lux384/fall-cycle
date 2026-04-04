from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "training" / "model"


def main() -> int:
    legacy_scaler = MODEL_DIR / "lstm_bilstm_scaler.pkl"
    legacy_model = MODEL_DIR / "lstm_bilstm_model.keras"
    sw_scaler = MODEL_DIR / "bilstm_sw_scaler.pkl"
    sw_model = MODEL_DIR / "bilstm_sw_model.keras"
    sw_class_map = MODEL_DIR / "bilstm_sw_class_map.json"
    sw_infer_cfg = MODEL_DIR / "bilstm_sw_inference_config.json"
    manifest = MODEL_DIR / "manifest.json"

    print(f"Repo root: {ROOT}")
    print(f"Sliding scaler exists: {sw_scaler.exists()} ({sw_scaler})")
    print(f"Sliding model exists: {sw_model.exists()} ({sw_model})")
    print(f"Sliding class map exists: {sw_class_map.exists()} ({sw_class_map})")
    print(f"Sliding infer config exists: {sw_infer_cfg.exists()} ({sw_infer_cfg})")
    print(f"Manifest exists: {manifest.exists()} ({manifest})")
    print(f"Legacy scaler exists: {legacy_scaler.exists()} ({legacy_scaler})")
    print(f"Legacy model exists: {legacy_model.exists()} ({legacy_model})")

    has_sliding = all([sw_scaler.exists(), sw_model.exists(), sw_class_map.exists(), sw_infer_cfg.exists(), manifest.exists()])
    has_legacy = legacy_scaler.exists() and legacy_model.exists()

    if has_sliding:
        print("OK: Sliding BiLSTM artifacts and manifest are present.")
        return 0

    if has_legacy:
        print("WARNING: Only legacy artifacts are present. The backend can detect them, but the healthy manifest-validated path is unavailable.")
        return 0

    print("ERROR: Missing required model artifacts. The healthy sliding-window path is unavailable, and no complete legacy fallback set was found.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
