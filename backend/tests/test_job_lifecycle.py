from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from backend.api.job_service import cleanup_expired_jobs, get_job, mark_processing, store_error, store_success, update_progress
from backend.api.job_store import JOB_STORE
from backend.pipeline.schemas import JobState, RUNS


def _success_result() -> dict:
    return {
        "stage": "Normal",
        "instability": 0.2,
        "timeline": [{"key": "N", "label": "Normal", "start": 0.0, "end": 1.0}],
        "instability_series": [{"t": 0.0, "value": 0.2}],
        "features": {
            "theta_deg": [1.0],
            "whr": [1.1],
            "vc": [0.2],
            "mean_G": [0.3],
            "sigma2G": [0.4],
        },
        "time_index": [0.0],
        "units": {
            "theta_deg": "deg",
            "whr": "ratio",
            "vc": "normalized",
            "mean_G": "normalized",
            "sigma2G": "normalized",
            "instability": "0-1",
        },
        "meta": {
            "degraded": False,
            "degraded_reasons": [],
            "model_ready": True,
            "feature_schema_version": "features.v1",
        },
        "debug": {
            "pose_landmarks": [{"t": 0.0, "landmarks": [{"x": 0.1, "y": 0.2, "vis": 0.9}]}],
        },
    }


def test_job_lifecycle_transitions_from_queued_to_processing_to_success(workspace_tmp_path):
    stored_path = workspace_tmp_path / "queued.mp4"
    stored_path.write_bytes(b"video")
    JOB_STORE.create_job(
        run_id="lifecycle-success",
        filename="clip.mp4",
        stored_path=str(stored_path),
        status="queued",
    )

    queued = get_job("lifecycle-success", cleanup_expired=False)
    processing = mark_processing("lifecycle-success", progress=0.25)
    progressing = update_progress("lifecycle-success", 0.6)
    success = store_success(
        "lifecycle-success",
        result=_success_result(),
        degraded=False,
        degraded_reasons=[],
    )

    assert queued is not None and queued.status == "queued"
    assert processing is not None and processing.status == "processing"
    assert progressing is not None and progressing.progress == 0.6
    assert success is not None and success.status == "success"
    assert success.progress == 1.0
    assert success.result is not None


def test_job_lifecycle_can_transition_to_error_and_routes_return_contract(client, workspace_tmp_path):
    stored_path = workspace_tmp_path / "error.mp4"
    stored_path.write_bytes(b"video")
    JOB_STORE.create_job(
        run_id="lifecycle-error",
        filename="clip.mp4",
        stored_path=str(stored_path),
        status="queued",
    )

    mark_processing("lifecycle-error", progress=0.2)
    errored = store_error(
        "lifecycle-error",
        error_code="inference_failed",
        error_message="Model inference failed.",
        degraded=True,
        degraded_reasons=["uniform_probability_fallback"],
    )
    response = client.get("/api/v1/inference/lifecycle-error")

    assert errored is not None
    assert errored.status == "error"
    assert response.status_code == 500
    assert response.json() == {
        "status": "error",
        "data": None,
        "error": {
            "code": "inference_failed",
            "message": "Model inference failed.",
        },
    }


def test_cleanup_expires_stale_jobs_and_removes_stale_files(workspace_tmp_path):
    stale_file = workspace_tmp_path / "stale.mp4"
    stale_file.write_bytes(b"old-video")
    stale_job = JobState(
        run_id="expired-job",
        status="processing",
        progress=0.4,
        stored_path=str(stale_file),
        filename="stale.mp4",
        created_at=datetime.now(UTC).isoformat(),
        updated_at=datetime.now(UTC).isoformat(),
        expires_at=(datetime.now(UTC) - timedelta(minutes=5)).isoformat(),
    )
    RUNS["expired-job"] = stale_job

    expired_count = cleanup_expired_jobs()
    expired_job = JOB_STORE.get_job("expired-job")

    assert expired_count == 1
    assert expired_job is not None
    assert expired_job.status == "expired"
    assert expired_job.stored_path == ""
    assert expired_job.result is None
    assert not stale_file.exists()
    assert get_job("expired-job") is None


def test_route_level_polling_contract_for_processing_success_missing_and_expired(client, workspace_tmp_path):
    processing_path = workspace_tmp_path / "processing.mp4"
    processing_path.write_bytes(b"video")
    JOB_STORE.create_job(
        run_id="processing-route",
        filename="clip.mp4",
        stored_path=str(processing_path),
        status="queued",
        progress=0.0,
    )
    mark_processing("processing-route", progress=0.45)

    success_path = workspace_tmp_path / "success.mp4"
    success_path.write_bytes(b"video")
    JOB_STORE.create_job(
        run_id="success-route",
        filename="clip.mp4",
        stored_path=str(success_path),
        status="queued",
    )
    store_success(
        "success-route",
        result=_success_result(),
        degraded=False,
        degraded_reasons=[],
    )

    expired_path = workspace_tmp_path / "expired.mp4"
    expired_path.write_bytes(b"video")
    RUNS["expired-route"] = JobState(
        run_id="expired-route",
        status="queued",
        stored_path=str(expired_path),
        filename="expired.mp4",
        created_at=datetime.now(UTC).isoformat(),
        updated_at=datetime.now(UTC).isoformat(),
        expires_at=(datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
    )

    processing_response = client.get("/api/v1/inference/processing-route")
    success_response = client.get("/api/v1/inference/success-route")
    expired_response = client.get("/api/v1/inference/expired-route")
    missing_response = client.get("/api/v1/inference/missing-route")

    assert processing_response.status_code == 200
    assert processing_response.json() == {
        "status": "processing",
        "data": {"run_id": "processing-route", "progress": 0.45},
        "error": None,
    }

    assert success_response.status_code == 200
    assert success_response.json()["status"] == "success"
    assert success_response.json()["data"]["run_id"] == "success-route"

    assert expired_response.status_code == 404
    assert expired_response.json()["error"]["code"] == "unknown_run_id"
    assert not expired_path.exists()

    assert missing_response.status_code == 404
    assert missing_response.json()["error"]["code"] == "unknown_run_id"
