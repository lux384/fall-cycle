from __future__ import annotations

from pathlib import Path

# This file is at: fall-cycle/backend/pipeline/config.py
# parents:
# 0 = pipeline/
# 1 = backend/
# 2 = fall-cycle/   <-- project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Data roots
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

# Model roots
MODELS_DIR = PROJECT_ROOT / "models"
CHECKPOINTS_DIR = MODELS_DIR / "checkpoints"
EVAL_DIR = MODELS_DIR / "evaluations"

# Backend runtime storage (uploads + per-run outputs)
BACKEND_DIR = PROJECT_ROOT / "backend"
STORAGE_DIR = BACKEND_DIR / "storage"
UPLOADS_DIR = STORAGE_DIR / "uploads"
RUNS_DIR = STORAGE_DIR / "runs"

# Canonical stage labels (must match folder names)
STAGES = ["normal", "prefall", "fall", "postfall"]

# Frame extraction defaults
DEFAULT_FPS = 30
DEFAULT_IMG_EXT = "jpg"
