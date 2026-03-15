from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from statistics import mean
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.pipeline.inference import StageModel
from backend.pipeline.runner import run_inference


FEATURE_KEYS = ["theta_deg", "whr", "vc", "mean_G", "sigma2G"]
STAGES = ["Normal", "Pre-Fall", "Fall", "Post-Fall"]


def _extract_viewing_angle(video_name: str) -> str:
    lower = video_name.lower()

    deg_match = re.search(r"(\d{2,3})\s*deg", lower)
    if deg_match:
        return f"{deg_match.group(1)}deg"

    for tag in ("front", "side", "left", "right", "rear", "back", "top", "oblique"):
        if tag in lower:
            return tag
    return "unknown"


def _safe_float_list(values: list[Any]) -> np.ndarray:
    if not values:
        return np.array([], dtype=float)
    return np.asarray(values, dtype=float)


def _feature_stats(values: np.ndarray) -> dict[str, float]:
    if values.size == 0:
        return {
            "mean": 0.0,
            "max": 0.0,
            "p50": 0.0,
            "p75": 0.0,
            "p90": 0.0,
            "p95": 0.0,
            "std": 0.0,
        }

    return {
        "mean": float(np.mean(values)),
        "max": float(np.max(values)),
        "p50": float(np.percentile(values, 50)),
        "p75": float(np.percentile(values, 75)),
        "p90": float(np.percentile(values, 90)),
        "p95": float(np.percentile(values, 95)),
        "std": float(np.std(values)),
    }


def _timeline_stage_seconds(timeline: list[dict[str, Any]]) -> dict[str, float]:
    out = {stage: 0.0 for stage in STAGES}
    for seg in timeline:
        label = str(seg.get("label", "")).strip()
        if label not in out:
            continue
        start = float(seg.get("start", 0.0))
        end = float(seg.get("end", start))
        out[label] += max(0.0, end - start)
    return out


def _clip_duration(payload: dict[str, Any]) -> float:
    time_index = payload.get("time_index", [])
    if not time_index:
        return 0.0
    t = _safe_float_list(time_index)
    if t.size <= 1:
        return 0.0
    return float(np.max(t) - np.min(t))


def _build_video_row(video_path: Path, payload: dict[str, Any]) -> dict[str, Any]:
    features = payload.get("features", {})
    debug = payload.get("debug", {})
    timeline = payload.get("timeline", [])

    row: dict[str, Any] = {
        "video": video_path.name,
        "viewing_angle": _extract_viewing_angle(video_path.stem),
        "predicted_stage": payload.get("stage", "Unknown"),
        "instability_max": float(payload.get("instability", 0.0)),
        "instability_mean": float(mean([p.get("value", 0.0) for p in payload.get("instability_series", [])]))
        if payload.get("instability_series")
        else 0.0,
        "clip_duration_sec": _clip_duration(payload),
        "timeline_used_peak_fallback": bool(debug.get("used_peak_fallback", False)),
    }

    stage_seconds = _timeline_stage_seconds(timeline)
    for stage in STAGES:
        row[f"duration_{stage.lower().replace('-', '_')}_sec"] = stage_seconds[stage]

    for key in FEATURE_KEYS:
        stats = _feature_stats(_safe_float_list(features.get(key, [])))
        for stat_name, val in stats.items():
            row[f"{key}_{stat_name}"] = val

    stage_probs = debug.get("stage_probs", {})
    for stage in STAGES:
        probs = _safe_float_list(stage_probs.get(stage, []))
        row[f"prob_{stage.lower().replace('-', '_')}_mean"] = float(np.mean(probs)) if probs.size else 0.0
        row[f"prob_{stage.lower().replace('-', '_')}_max"] = float(np.max(probs)) if probs.size else 0.0

    return row


def _derive_threshold_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not rows:
        return []

    threshold_rows: list[dict[str, Any]] = []
    for feature in FEATURE_KEYS:
        source_col = f"{feature}_max"
        values = np.asarray([float(r[source_col]) for r in rows], dtype=float)
        threshold_rows.append(
            {
                "metric": source_col,
                "n_clips": len(values),
                "candidate_threshold_p50": float(np.percentile(values, 50)),
                "candidate_threshold_p75": float(np.percentile(values, 75)),
                "candidate_threshold_p90": float(np.percentile(values, 90)),
                "candidate_threshold_p95": float(np.percentile(values, 95)),
                "iqr_low": float(np.percentile(values, 25)),
                "iqr_high": float(np.percentile(values, 75)),
                "mean": float(np.mean(values)),
                "std": float(np.std(values)),
            }
        )
    return threshold_rows


def _derive_angle_consistency_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not rows:
        return []

    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(str(row["viewing_angle"]), []).append(row)

    out: list[dict[str, Any]] = []
    for angle, samples in sorted(grouped.items()):
        metrics: dict[str, Any] = {
            "viewing_angle": angle,
            "n_clips": len(samples),
            "instability_max_mean": float(np.mean([float(s["instability_max"]) for s in samples])),
            "instability_max_std": float(np.std([float(s["instability_max"]) for s in samples])),
        }
        for feature in FEATURE_KEYS:
            max_col = f"{feature}_max"
            vals = np.asarray([float(s[max_col]) for s in samples], dtype=float)
            metrics[f"{max_col}_mean"] = float(np.mean(vals))
            metrics[f"{max_col}_std"] = float(np.std(vals))
            metrics[f"{max_col}_cv"] = float(np.std(vals) / np.mean(vals)) if float(np.mean(vals)) != 0.0 else 0.0
        out.append(metrics)
    return out


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return

    fieldnames = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def run_batch(validation_dir: Path, output_dir: Path) -> dict[str, Path]:
    videos = sorted(validation_dir.glob("*.mp4"))
    if not videos:
        raise RuntimeError(f"No .mp4 videos found in {validation_dir}")

    model = StageModel()
    rows: list[dict[str, Any]] = []
    failed_rows: list[dict[str, Any]] = []

    for idx, video in enumerate(videos, start=1):
        print(f"[{idx}/{len(videos)}] Processing {video.name}")
        try:
            payload = run_inference(video, model)
            rows.append(_build_video_row(video, payload))
        except Exception as exc:  # noqa: BLE001
            print(f"[FAIL] {video.name}: {exc}")
            failed_rows.append({"video": video.name, "error": str(exc)})

    summary_path = output_dir / "validation_summary.csv"
    threshold_path = output_dir / "candidate_thresholds.csv"
    angle_path = output_dir / "angle_consistency.csv"
    failure_path = output_dir / "validation_failures.csv"
    metadata_path = output_dir / "validation_metadata.json"

    _write_csv(summary_path, rows)
    _write_csv(threshold_path, _derive_threshold_rows(rows))
    _write_csv(angle_path, _derive_angle_consistency_rows(rows))
    _write_csv(failure_path, failed_rows)

    metadata = {
        "input_dir": str(validation_dir),
        "output_dir": str(output_dir),
        "processed_clips": len(rows),
        "failed_clips": len(failed_rows),
        "model_ready": model.ready,
        "stage_labels": STAGES,
        "feature_keys": FEATURE_KEYS,
        "notes": (
            "Thresholds are exported as percentile-based candidate values from this validation set. "
            "Use these with literature benchmarks for final study decisions."
        ),
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    return {
        "summary": summary_path,
        "thresholds": threshold_path,
        "angles": angle_path,
        "failures": failure_path,
        "metadata": metadata_path,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        default="validation",
        help="Folder containing validation videos (.mp4).",
    )
    parser.add_argument(
        "--output",
        default="validation/results",
        help="Output folder for CSV exports.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_dir = Path(args.input).resolve()
    output_dir = Path(args.output).resolve()

    outputs = run_batch(input_dir, output_dir)
    for key, value in outputs.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
