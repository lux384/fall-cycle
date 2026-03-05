from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "training" / "model"


def main() -> int:
    scaler = MODEL_DIR / "lstm_bilstm_scaler.pkl"
    model = MODEL_DIR / "lstm_bilstm_model.keras"

    print(f"Repo root: {ROOT}")
    print(f"Scaler exists: {scaler.exists()} ({scaler})")
    print(f"Model exists: {model.exists()} ({model})")

    if not scaler.exists():
        print("ERROR: Missing scaler file.")
        return 1

    if not model.exists():
        print("WARNING: Missing .keras model file. API will run in fallback mode.")
        return 0

    print("OK: Required model artifacts present.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
