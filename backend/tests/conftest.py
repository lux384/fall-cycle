from __future__ import annotations

import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.api.main import STAGE_MODEL, app
from backend.pipeline.schemas import RUNS


@pytest.fixture(autouse=True)
def reset_runtime_state():
    RUNS.clear()
    original_model = STAGE_MODEL.model
    original_scaler = STAGE_MODEL.scaler
    original_degraded_reasons = list(STAGE_MODEL.degraded_reasons)
    original_last_predict = dict(STAGE_MODEL.last_predict_diagnostics)
    original_schema_version = STAGE_MODEL.feature_schema_version
    try:
        yield
    finally:
        RUNS.clear()
        STAGE_MODEL.model = original_model
        STAGE_MODEL.scaler = original_scaler
        STAGE_MODEL.degraded_reasons = original_degraded_reasons
        STAGE_MODEL.last_predict_diagnostics = original_last_predict
        STAGE_MODEL.feature_schema_version = original_schema_version


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def workspace_tmp_path():
    base_dir = REPO_ROOT / "backend" / "tmp" / "test-workspace"
    base_dir.mkdir(parents=True, exist_ok=True)
    path = base_dir / uuid.uuid4().hex
    path.mkdir(parents=True, exist_ok=True)
    try:
        yield path
    finally:
        for child in sorted(path.rglob("*"), reverse=True):
            if child.is_file():
                child.unlink(missing_ok=True)
            elif child.is_dir():
                child.rmdir()
        path.rmdir()
