from __future__ import annotations

import sqlite3
from pathlib import Path

from backend.api.job_store import DB_PATH, JOB_STORE


def test_sqlite_job_store_bootstrap_creates_jobs_table():
    assert DB_PATH.exists()

    with sqlite3.connect(DB_PATH) as conn:
        table_row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'jobs'"
        ).fetchone()
        status_index = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index' AND name = 'idx_jobs_status'"
        ).fetchone()
        expiry_index = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index' AND name = 'idx_jobs_expires_at'"
        ).fetchone()
        user_version = conn.execute("PRAGMA user_version").fetchone()

    assert table_row == ("jobs",)
    assert status_index == ("idx_jobs_status",)
    assert expiry_index == ("idx_jobs_expires_at",)
    assert user_version == (1,)


def test_create_job_and_get_job_persist_expected_fields(workspace_tmp_path):
    stored_path = workspace_tmp_path / "persisted.mp4"
    stored_path.write_bytes(b"video")

    created = JOB_STORE.create_job(
        run_id="persisted-job",
        filename="clip.mp4",
        stored_path=str(stored_path),
        status="queued",
        progress=0.15,
        video_size_bytes=1234,
        upload_copy_ms=8.75,
        upload_started_at=42.0,
    )
    fetched = JOB_STORE.get_job("persisted-job")

    assert created.run_id == "persisted-job"
    assert fetched is not None
    assert fetched.run_id == "persisted-job"
    assert fetched.status == "queued"
    assert fetched.progress == 0.15
    assert fetched.filename == "clip.mp4"
    assert fetched.stored_path == str(stored_path)
    assert fetched.video_size_bytes == 1234
    assert fetched.upload_copy_ms == 8.75
    assert fetched.upload_started_at == 42.0
    assert fetched.created_at
    assert fetched.updated_at
    assert fetched.expires_at


def test_lifecycle_field_updates_and_degraded_flags_persist(workspace_tmp_path):
    stored_path = workspace_tmp_path / "lifecycle.mp4"
    stored_path.write_bytes(b"video")

    JOB_STORE.create_job(
        run_id="lifecycle-job",
        filename="clip.mp4",
        stored_path=str(stored_path),
    )

    processing_job = JOB_STORE.mark_processing("lifecycle-job", progress=0.35)
    success_job = JOB_STORE.mark_success(
        "lifecycle-job",
        result={"stage": "Fall", "meta": {"degraded": True}},
        degraded=True,
        degraded_reasons=["uniform_probability_fallback"],
    )
    fetched = JOB_STORE.get_job("lifecycle-job")

    assert processing_job is not None
    assert processing_job.status == "processing"
    assert processing_job.progress == 0.35
    assert processing_job.started_at

    assert success_job is not None
    assert success_job.status == "success"
    assert success_job.progress == 1.0
    assert success_job.finished_at

    assert fetched is not None
    assert fetched.status == "success"
    assert fetched.result == {"stage": "Fall", "meta": {"degraded": True}}
    assert fetched.degraded is True
    assert fetched.degraded_reasons == ["uniform_probability_fallback"]


def test_error_state_persists_error_fields_and_degraded_reasons(workspace_tmp_path):
    stored_path = workspace_tmp_path / "error.mp4"
    stored_path.write_bytes(b"video")

    JOB_STORE.create_job(
        run_id="error-job",
        filename="clip.mp4",
        stored_path=str(stored_path),
    )

    JOB_STORE.mark_error(
        "error-job",
        error_code="inference_failed",
        error_message="Pipeline crashed",
        degraded=True,
        degraded_reasons=["feature_schema_version_mismatch:test"],
    )
    fetched = JOB_STORE.get_job("error-job")

    assert fetched is not None
    assert fetched.status == "error"
    assert fetched.error_code == "inference_failed"
    assert fetched.error_message == "Pipeline crashed"
    assert fetched.degraded is True
    assert fetched.degraded_reasons == ["feature_schema_version_mismatch:test"]
    assert fetched.finished_at
