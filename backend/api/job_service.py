from __future__ import annotations

import uuid

from fastapi import UploadFile

from backend.api.job_store import JOB_STORE
from backend.api.storage import StoredUpload, cleanup_files, persist_upload
from backend.pipeline.schemas import JobState


def cleanup_expired_jobs() -> int:
    expired_jobs = JOB_STORE.expire_jobs()
    cleanup_files(job.stored_path for job in expired_jobs if job.stored_path)
    return len(expired_jobs)


def create_upload_job(*, video: UploadFile, suffix: str, upload_started_at: float) -> tuple[JobState, StoredUpload]:
    run_id = uuid.uuid4().hex
    stored_upload = persist_upload(video, run_id=run_id, suffix=suffix)
    job = JOB_STORE.create_job(
        run_id=run_id,
        filename=stored_upload.filename,
        stored_path=str(stored_upload.path),
        status="queued",
        progress=0.0,
        upload_started_at=upload_started_at,
        upload_copy_ms=stored_upload.copy_ms,
        video_size_bytes=stored_upload.size_bytes,
    )
    return job, stored_upload


def get_job(run_id: str, *, cleanup_expired: bool = True) -> JobState | None:
    if cleanup_expired:
        cleanup_expired_jobs()
    job = JOB_STORE.get_job(run_id)
    if job is None or job.status == "expired":
        return None
    return job


def mark_processing(run_id: str, *, progress: float = 0.05) -> JobState | None:
    return JOB_STORE.mark_processing(run_id, progress=progress)


def update_progress(run_id: str, progress: float) -> JobState | None:
    return JOB_STORE.update_progress(run_id, progress)


def store_success(
    run_id: str,
    *,
    result: dict,
    degraded: bool,
    degraded_reasons: list[str],
) -> JobState | None:
    return JOB_STORE.mark_success(
        run_id,
        result=result,
        degraded=degraded,
        degraded_reasons=degraded_reasons,
    )


def store_error(
    run_id: str,
    *,
    error_code: str,
    error_message: str,
    degraded: bool = False,
    degraded_reasons: list[str] | None = None,
) -> JobState | None:
    return JOB_STORE.mark_error(
        run_id,
        error_code=error_code,
        error_message=error_message,
        degraded=degraded,
        degraded_reasons=degraded_reasons,
    )
