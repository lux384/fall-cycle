from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

import shutil

from backend.pipeline.config import UPLOADS_DIR
from backend.pipeline.inference import run_inference, InferenceConfig
from backend.pipeline.visualize import visualize_run_folder

app = FastAPI(title="Fall-Cycle API")

# Allow frontend (if served separately)
app.add_middleware(
    CORSMiddleware,
    app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads"),
    allow_origins=["*"],  # restrict later if needed
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -------------------------
# Health check
# -------------------------

@app.get("/health")
def health():
    return {"status": "ok"}


# -------------------------
# Analyze Endpoint
# -------------------------

@app.post("/analyze")
async def analyze_video(file: UploadFile = File(...)):
    """
    Upload MP4 -> run inference -> generate plots + overlay -> return summary + paths
    """
    if not file.filename.lower().endswith(".mp4"):
        raise HTTPException(status_code=400, detail="Only MP4 files are supported.")

    # Save uploaded file
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    upload_path = UPLOADS_DIR / file.filename

    with upload_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        # 1) Run inference
        summary = run_inference(
            video_path=upload_path,
            stage_hint="unknown",
            cfg=InferenceConfig(model_version="rf_v1"),
        )

        run_dir = Path(summary["paths"]["run_dir"])

        # 2) Generate visual outputs
        viz_outputs = visualize_run_folder(
            run_dir=run_dir,
            class_order=["normal", "prefall", "fall", "postfall"],
            make_overlay=True,
            make_payload_json=True,
        )

        # 3) Return combined response
        response = {
            "status": "success",
            "run_id": summary["run_id"],
            "summary": summary,
            "visualization": viz_outputs,
        }

        return JSONResponse(content=response)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
