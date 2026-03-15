from __future__ import annotations

import shutil
import time
import uuid
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from backend.pipeline.inference import StageModel
from backend.pipeline.runner import run_inference
from backend.pipeline.schemas import JobState, RUNS

APP_ROOT = Path(__file__).resolve().parents[2]
UPLOAD_DIR = APP_ROOT / "backend" / "tmp" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Fall-Cycle API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STAGE_MODEL = StageModel()


def _process_video_job(run_id: str, video_path: Path) -> None:
    job = RUNS[run_id]
    processing_start = time.perf_counter()
    queue_wait_ms = 0.0
    if "upload_started_at" in job.meta:
        queue_wait_ms = (processing_start - float(job.meta["upload_started_at"])) * 1000.0
    try:
        payload = run_inference(video_path, STAGE_MODEL, progress_cb=lambda p: _set_progress(run_id, p))
        debug = payload.setdefault("debug", {})
        api_timing = {
            "upload_copy_ms": float(job.meta.get("upload_copy_ms", 0.0)),
            "background_processing_ms": (time.perf_counter() - processing_start) * 1000.0,
            "time_to_processing_start_ms": queue_wait_ms,
            "video_size_bytes": int(job.meta.get("video_size_bytes", 0)),
            "filename": str(job.meta.get("filename", video_path.name)),
        }
        if "upload_started_at" in job.meta:
            api_timing["total_from_upload_start_ms"] = (time.perf_counter() - float(job.meta["upload_started_at"])) * 1000.0
        debug["api_timing"] = api_timing
        print(
            "[API TIMING] "
            f"run_id={run_id} "
            f"upload_copy_ms={api_timing['upload_copy_ms']:.2f} "
            f"queue_wait_ms={api_timing['time_to_processing_start_ms']:.2f} "
            f"processing_ms={api_timing['background_processing_ms']:.2f} "
            f"video_size_bytes={api_timing['video_size_bytes']}"
        )
        job.result = payload
        job.status = "success"
        job.progress = 1.0
    except Exception as exc:  # noqa: BLE001
        job.status = "error"
        job.message = str(exc)


def _set_progress(run_id: str, progress: float) -> None:
    job = RUNS.get(run_id)
    if not job or job.status != "processing":
        return
    job.progress = float(max(0.0, min(1.0, progress)))


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model_ready": STAGE_MODEL.ready}


@app.post("/api/v1/upload")
async def upload_video(background_tasks: BackgroundTasks, video: UploadFile = File(...)) -> dict:
    if not video.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")

    suffix = Path(video.filename).suffix.lower()
    if suffix not in {".mp4", ".avi", ".mov", ".webm"}:
        return {"status": "error", "message": "Unsupported video format."}

    upload_started_at = time.perf_counter()
    run_id = uuid.uuid4().hex
    target_path = UPLOAD_DIR / f"{run_id}{suffix}"

    copy_start = time.perf_counter()
    with target_path.open("wb") as f:
        shutil.copyfileobj(video.file, f)
    upload_copy_ms = (time.perf_counter() - copy_start) * 1000.0
    video_size_bytes = target_path.stat().st_size if target_path.exists() else 0

    RUNS[run_id] = JobState(
        run_id=run_id,
        status="processing",
        progress=0.05,
        meta={
            "upload_started_at": upload_started_at,
            "upload_copy_ms": upload_copy_ms,
            "video_size_bytes": video_size_bytes,
            "filename": video.filename,
        },
    )
    background_tasks.add_task(_process_video_job, run_id, target_path)
    print(
        "[UPLOAD TIMING] "
        f"run_id={run_id} "
        f"filename={video.filename} "
        f"size_bytes={video_size_bytes} "
        f"upload_copy_ms={upload_copy_ms:.2f}"
    )

    return {"status": "success", "run_id": run_id}


@app.get("/api/v1/inference/{run_id}")
def get_inference(run_id: str) -> dict:
    job = RUNS.get(run_id)
    if not job:
        return {"status": "error", "message": "Unknown run_id."}

    if job.status == "processing":
        return {
            "status": "processing",
            "run_id": run_id,
            "progress": job.progress,
        }

    if job.status == "error":
        return {
            "status": "error",
            "run_id": run_id,
            "message": job.message or "Model inference failed",
        }

    payload = job.result or {}
    return {"status": "success", "run_id": run_id, **payload}
