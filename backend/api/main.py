from __future__ import annotations

import time
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.contracts import error_response, success_response
from backend.api.executor import build_degraded_metadata, execute_inference_job
from backend.api.job_service import cleanup_expired_jobs, create_upload_job, get_job
from backend.api.storage import validate_upload_suffix
from backend.pipeline.inference import StageModel
from backend.pipeline.postprocess import filter_api_payload

app = FastAPI(title="Fall-Cycle API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STAGE_MODEL = StageModel()


def _degraded_metadata(payload: dict | None = None) -> dict[str, object]:
    return build_degraded_metadata(STAGE_MODEL, payload)


def _cleanup_expired_jobs() -> None:
    cleanup_expired_jobs()


@app.exception_handler(HTTPException)
async def http_exception_handler(_request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, dict) else {}
    code = str(detail.get("code", "http_error"))
    message = str(detail.get("message", detail or "Request failed."))
    return JSONResponse(status_code=exc.status_code, content=error_response(code=code, message=message))


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(_request, _exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content=error_response(code="validation_error", message="Request validation failed."),
    )


def _process_video_job(run_id: str, video_path: Path) -> None:
    execute_inference_job(
        run_id,
        video_path=video_path,
        stage_model=STAGE_MODEL,
        degraded_metadata_builder=build_degraded_metadata,
    )


@app.get("/health")
def health() -> dict:
    _cleanup_expired_jobs()
    degraded_meta = _degraded_metadata()
    return {
        "status": "degraded" if degraded_meta["degraded"] else "ok",
        **degraded_meta,
    }


@app.post("/api/v1/upload")
async def upload_video(background_tasks: BackgroundTasks, video: UploadFile = File(...)) -> dict:
    _cleanup_expired_jobs()
    if not video.filename:
        raise HTTPException(status_code=400, detail={"code": "missing_filename", "message": "Missing filename."})

    try:
        suffix = validate_upload_suffix(video.filename)
    except ValueError:
        raise HTTPException(
            status_code=415,
            detail={
                "code": "unsupported_media_type",
                "message": "Unsupported video format. Accepted formats: .mp4, .webm.",
            },
        )

    upload_started_at = time.perf_counter()
    job, stored_upload = create_upload_job(video=video, suffix=suffix, upload_started_at=upload_started_at)
    background_tasks.add_task(_process_video_job, job.run_id, Path(job.stored_path))
    print(
        "[UPLOAD TIMING] "
        f"run_id={job.run_id} "
        f"filename={video.filename} "
        f"size_bytes={stored_upload.size_bytes} "
        f"upload_copy_ms={stored_upload.copy_ms:.2f}"
    )

    return success_response(
        status="success",
        data={
            "run_id": job.run_id,
            "accepted_format": suffix,
        },
    )


@app.get("/api/v1/inference/{run_id}")
def get_inference(run_id: str, include_debug: bool = Query(False)) -> dict:
    job = get_job(run_id)
    if not job:
        raise HTTPException(
            status_code=404,
            detail={"code": "unknown_run_id", "message": "Unknown run_id."},
        )

    if job.status in {"queued", "processing"}:
        return success_response(
            status="processing",
            data={
                "run_id": run_id,
                "progress": job.progress,
            },
        )

    if job.status == "error":
        raise HTTPException(
            status_code=500,
            detail={
                "code": job.error_code or "inference_failed",
                "message": job.error_message or "Model inference failed.",
            },
        )

    payload = filter_api_payload(job.result or {}, include_debug=include_debug)
    return success_response(
        status="success",
        data={
            "run_id": run_id,
            "result": payload,
        },
    )
