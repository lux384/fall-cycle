from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from backend.api.job_service import get_job, mark_processing, store_error, store_success, update_progress
from backend.pipeline.inference import StageModel
from backend.pipeline.runner import run_inference


def build_degraded_metadata(stage_model: StageModel, payload: dict | None = None) -> dict[str, object]:
    degraded_reasons = list(stage_model.degraded_reasons)
    debug = payload.get("debug", {}) if isinstance(payload, dict) else {}
    if isinstance(debug, dict) and debug.get("used_peak_fallback"):
        degraded_reasons.append("peak_timeline_fallback")

    diagnostics = stage_model.last_predict_diagnostics if isinstance(stage_model.last_predict_diagnostics, dict) else {}
    if diagnostics.get("used_uniform_fallback"):
        degraded_reasons.append("uniform_probability_fallback")

    deduped_reasons = sorted(set(str(reason) for reason in degraded_reasons if reason))
    return {
        "degraded": bool(deduped_reasons),
        "degraded_reasons": deduped_reasons,
        "model_ready": stage_model.ready,
        "feature_schema_version": stage_model.feature_schema_version,
    }


def execute_inference_job(
    run_id: str,
    *,
    video_path: Path,
    stage_model: StageModel,
    degraded_metadata_builder: Callable[[StageModel, dict | None], dict[str, object]] = build_degraded_metadata,
) -> None:
    mark_processing(run_id, progress=0.05)
    job = get_job(run_id, cleanup_expired=False)
    if job is None:
        return

    processing_start = time.perf_counter()
    queue_wait_ms = 0.0
    if job.upload_started_at > 0.0:
        queue_wait_ms = (processing_start - float(job.upload_started_at)) * 1000.0

    try:
        payload = run_inference(video_path, stage_model, progress_cb=lambda p: update_progress(run_id, p))
        debug = payload.setdefault("debug", {})
        api_timing = {
            "upload_copy_ms": float(job.upload_copy_ms),
            "background_processing_ms": (time.perf_counter() - processing_start) * 1000.0,
            "time_to_processing_start_ms": queue_wait_ms,
            "video_size_bytes": int(job.video_size_bytes),
            "filename": str(job.filename or video_path.name),
        }
        if job.upload_started_at > 0.0:
            api_timing["total_from_upload_start_ms"] = (time.perf_counter() - float(job.upload_started_at)) * 1000.0
        debug["api_timing"] = api_timing

        degraded_meta = degraded_metadata_builder(stage_model, payload)
        payload["meta"] = degraded_meta
        print(
            "[API TIMING] "
            f"run_id={run_id} "
            f"upload_copy_ms={api_timing['upload_copy_ms']:.2f} "
            f"queue_wait_ms={api_timing['time_to_processing_start_ms']:.2f} "
            f"processing_ms={api_timing['background_processing_ms']:.2f} "
            f"video_size_bytes={api_timing['video_size_bytes']}"
        )
        store_success(
            run_id,
            result=payload,
            degraded=bool(degraded_meta["degraded"]),
            degraded_reasons=[str(reason) for reason in degraded_meta["degraded_reasons"]],
        )
    except Exception as exc:  # noqa: BLE001
        store_error(
            run_id,
            error_code="inference_failed",
            error_message=str(exc) or "Model inference failed.",
            degraded=bool(stage_model.degraded_reasons),
            degraded_reasons=list(stage_model.degraded_reasons),
        )
