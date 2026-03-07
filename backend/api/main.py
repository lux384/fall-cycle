from __future__ import annotations

import shutil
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
    try:
        payload = run_inference(video_path, STAGE_MODEL, progress_cb=lambda p: _set_progress(run_id, p))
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

    run_id = uuid.uuid4().hex
    target_path = UPLOAD_DIR / f"{run_id}{suffix}"

    with target_path.open("wb") as f:
        shutil.copyfileobj(video.file, f)

    RUNS[run_id] = JobState(run_id=run_id, status="processing", progress=0.05)
    background_tasks.add_task(_process_video_job, run_id, target_path)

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
