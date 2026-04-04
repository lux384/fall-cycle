from __future__ import annotations

from io import BytesIO

from backend.api.main import STAGE_MODEL, _degraded_metadata
from backend.pipeline.schemas import JobState, RUNS


def test_health_contract_fields(client):
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert set(payload.keys()) == {"status", "model_ready", "degraded", "degraded_reasons", "feature_schema_version"}
    assert isinstance(payload["model_ready"], bool)
    assert isinstance(payload["degraded"], bool)
    assert isinstance(payload["degraded_reasons"], list)
    assert isinstance(payload["feature_schema_version"], str)


def test_valid_upload_returns_success_contract(client, monkeypatch):
    monkeypatch.setattr("backend.api.main._process_video_job", lambda run_id, video_path: None)

    response = client.post(
        "/api/v1/upload",
        files={"video": ("clip.mp4", BytesIO(b"fake-mp4"), "video/mp4")},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["error"] is None
    assert isinstance(payload["data"]["run_id"], str)
    assert payload["data"]["accepted_format"] == ".mp4"


def test_invalid_upload_returns_standard_error_contract(client):
    response = client.post(
        "/api/v1/upload",
        files={"video": ("clip.avi", BytesIO(b"fake-avi"), "video/x-msvideo")},
    )

    assert response.status_code == 415
    payload = response.json()
    assert payload == {
        "status": "error",
        "data": None,
        "error": {
            "code": "unsupported_media_type",
            "message": "Unsupported video format. Accepted formats: .mp4, .webm.",
        },
    }


def test_unknown_run_id_returns_standard_error_contract(client):
    response = client.get("/api/v1/inference/missing-run")

    assert response.status_code == 404
    payload = response.json()
    assert payload["status"] == "error"
    assert payload["data"] is None
    assert payload["error"]["code"] == "unknown_run_id"
    assert payload["error"]["message"] == "Unknown run_id."


def test_processing_poll_returns_processing_contract(client):
    RUNS["processing-run"] = JobState(run_id="processing-run", status="processing", progress=0.4)

    response = client.get("/api/v1/inference/processing-run")

    assert response.status_code == 200
    payload = response.json()
    assert payload == {
        "status": "processing",
        "data": {
            "run_id": "processing-run",
            "progress": 0.4,
        },
        "error": None,
    }


def test_success_poll_includes_result_meta_contract(client):
    RUNS["success-run"] = JobState(
        run_id="success-run",
        status="success",
        result={
            "stage": "Normal",
            "timeline": [],
            "instability_series": [],
            "features": {
                "theta_deg": [],
                "whr": [],
                "vc": [],
                "mean_G": [],
                "sigma2G": [],
            },
            "time_index": [],
            "meta": {
                "degraded": False,
                "degraded_reasons": [],
                "model_ready": True,
                "feature_schema_version": "features.v1",
            },
        },
    )

    response = client.get("/api/v1/inference/success-run")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    assert payload["error"] is None
    result = payload["data"]["result"]
    assert set(result["meta"].keys()) == {"degraded", "degraded_reasons", "model_ready", "feature_schema_version"}


def test_degraded_schema_mismatch_is_visible_in_health_and_inference(client):
    STAGE_MODEL.degraded_reasons = ["feature_schema_version_mismatch:test"]
    STAGE_MODEL.model = None
    STAGE_MODEL.feature_schema_version = "features.v1"

    health = client.get("/health")
    assert health.status_code == 200
    health_payload = health.json()
    assert health_payload["status"] == "degraded"
    assert health_payload["degraded"] is True
    assert "feature_schema_version_mismatch:test" in health_payload["degraded_reasons"]
    assert health_payload["model_ready"] is False

    RUNS["degraded-run"] = JobState(
        run_id="degraded-run",
        status="success",
        result={
            "stage": "Normal",
            "timeline": [],
            "instability_series": [],
            "features": {
                "theta_deg": [],
                "whr": [],
                "vc": [],
                "mean_G": [],
                "sigma2G": [],
            },
            "time_index": [],
            "meta": _degraded_metadata({}),
        },
    )

    response = client.get("/api/v1/inference/degraded-run")
    assert response.status_code == 200
    payload = response.json()
    result_meta = payload["data"]["result"]["meta"]
    assert result_meta["degraded"] is True
    assert "feature_schema_version_mismatch:test" in result_meta["degraded_reasons"]
    assert result_meta["model_ready"] is False
    assert result_meta["feature_schema_version"] == "features.v1"
