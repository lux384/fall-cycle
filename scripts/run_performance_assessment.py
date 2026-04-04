from __future__ import annotations

import argparse
import csv
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.pipeline.inference import StageModel
from backend.pipeline.runner import extract_performance_metrics, run_inference

SUPPORTED_VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".webm"}
RAW_HEADERS = [
    "video_name",
    "run_index",
    "is_warmup",
    "included_in_summary",
    "total_frames",
    "pose_extraction_ms",
    "feature_computation_ms",
    "bilstm_inference_ms",
    "post_processing_ms",
    "end_to_end_ms",
    "fps",
    "status",
    "error",
]
SUMMARY_HEADERS = ["metric", "mean_value", "unit"]
SUMMARY_METRICS = [
    ("pose_extraction_ms", "pose_extraction", "ms"),
    ("feature_computation_ms", "feature_computation", "ms"),
    ("bilstm_inference_ms", "bilstm_inference", "ms"),
    ("post_processing_ms", "post_processing", "ms"),
    ("end_to_end_ms", "end_to_end_latency", "ms"),
    ("fps", "effective_processing_rate", "frames/sec"),
]
COMPARISON_HEADERS = [
    "video_name",
    "run_index",
    "is_warmup",
    "included_in_summary",
    "status",
    "labeled_frames",
    "matched_frames",
    "frame_accuracy",
    "unknown_ground_truth_frames",
    "ground_truth_normal_frames",
    "ground_truth_prefall_frames",
    "ground_truth_fall_frames",
    "ground_truth_post_fall_frames",
    "predicted_normal_frames",
    "predicted_pre_fall_frames",
    "predicted_fall_frames",
    "predicted_post_fall_frames",
]
COMPARISON_SUMMARY_HEADERS = ["metric", "mean_value", "unit"]

PHASE_TO_MODEL_LABEL = {
    "normal": "Normal",
    "prefall": "Pre-Fall",
    "pre-fall": "Pre-Fall",
    "fall": "Fall",
    "postfall": "Post-Fall",
    "post-fall": "Post-Fall",
}
LABEL_KEYS = ["Normal", "Pre-Fall", "Fall", "Post-Fall"]


def _iter_video_files(root: Path) -> list[Path]:
    return sorted(
        path for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_VIDEO_SUFFIXES
    )


def _mean(rows: list[dict[str, object]], key: str) -> float:
    values = [float(row[key]) for row in rows if row.get("status") == "success"]
    if not values:
        return 0.0
    return sum(values) / float(len(values))


def _write_csv(path: Path, headers: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


def _parse_frame_range(raw: str) -> tuple[int, int]:
    start_raw, end_raw = raw.split("-", maxsplit=1)
    start = int(start_raw.strip())
    end = int(end_raw.strip())
    if end < start:
        raise ValueError(f"Invalid frame range: {raw}")
    return start, end


def _load_ground_truth(path: Path) -> dict[str, dict[str, object]]:
    by_clip: dict[str, dict[str, object]] = {}
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            clip_name = (row.get("clip_name") or "").strip()
            if not clip_name:
                continue
            total_frames = int((row.get("total_extracted_frames") or "0").strip() or 0)
            clip_entry = by_clip.setdefault(
                clip_name,
                {
                    "total_frames": total_frames,
                    "labels": ["Unknown"] * max(total_frames, 0),
                },
            )
            if total_frames > int(clip_entry["total_frames"]):
                existing = list(clip_entry["labels"])
                existing.extend(["Unknown"] * (total_frames - len(existing)))
                clip_entry["labels"] = existing
                clip_entry["total_frames"] = total_frames

            phase_name = PHASE_TO_MODEL_LABEL.get((row.get("phase") or "").strip().lower())
            frame_range = (row.get("frame_range") or "").strip()
            if phase_name is None or not frame_range:
                continue
            start_frame, end_frame = _parse_frame_range(frame_range)
            labels = list(clip_entry["labels"])
            if end_frame > len(labels):
                labels.extend(["Unknown"] * (end_frame - len(labels)))
                clip_entry["total_frames"] = len(labels)
            for frame_idx in range(max(1, start_frame), end_frame + 1):
                labels[frame_idx - 1] = phase_name
            clip_entry["labels"] = labels
    return by_clip


def _timeline_to_frame_labels(payload: dict, total_frames: int, *, target_fps: float = 30.0) -> list[str]:
    if total_frames <= 0:
        return []
    timeline = payload.get("timeline", [])
    time_index = payload.get("time_index", [])
    if not isinstance(timeline, list) or not isinstance(time_index, list):
        return ["Unknown"] * total_frames
    if len(time_index) == 0:
        stage = payload.get("stage")
        fallback_label = stage if isinstance(stage, str) else "Unknown"
        return [fallback_label] * total_frames

    labels: list[str] = []
    seg_idx = 0
    for frame_idx in range(total_frames):
        t = float(frame_idx) / max(target_fps, 1e-6)
        while seg_idx + 1 < len(timeline) and t >= float(timeline[seg_idx].get("end", float("inf"))):
            seg_idx += 1
        current = timeline[seg_idx] if seg_idx < len(timeline) else {}
        labels.append(str(current.get("label", "Unknown")))
    return labels


def _count_labels(labels: Iterable[str], *, prefix: str) -> dict[str, int]:
    counts = {label: 0 for label in LABEL_KEYS}
    for label in labels:
        if label in counts:
            counts[label] += 1

    return {
        f"{prefix}_normal_frames": counts["Normal"],
        f"{prefix}_pre_fall_frames": counts["Pre-Fall"],
        f"{prefix}_fall_frames": counts["Fall"],
        f"{prefix}_post_fall_frames": counts["Post-Fall"],
    }


def _compare_predictions(
    *,
    clip_name: str,
    payload: dict,
    run_index: int,
    is_warmup: bool,
    status: str,
    ground_truth: dict[str, dict[str, object]] | None,
) -> dict[str, object]:
    comparison_row: dict[str, object] = {
        "video_name": clip_name,
        "run_index": run_index,
        "is_warmup": int(is_warmup),
        "included_in_summary": int(not is_warmup and status == "success"),
        "status": status,
        "labeled_frames": 0,
        "matched_frames": 0,
        "frame_accuracy": 0.0,
        "unknown_ground_truth_frames": 0,
        "ground_truth_normal_frames": 0,
        "ground_truth_prefall_frames": 0,
        "ground_truth_fall_frames": 0,
        "ground_truth_post_fall_frames": 0,
        "predicted_normal_frames": 0,
        "predicted_pre_fall_frames": 0,
        "predicted_fall_frames": 0,
        "predicted_post_fall_frames": 0,
    }
    if status != "success" or ground_truth is None or clip_name not in ground_truth:
        return comparison_row

    clip_truth = ground_truth[clip_name]
    gt_labels = list(clip_truth.get("labels", []))
    total_frames = len(gt_labels)
    pred_labels = _timeline_to_frame_labels(payload, total_frames)

    labeled_frames = 0
    matched_frames = 0
    unknown_ground_truth_frames = 0
    for gt_label, pred_label in zip(gt_labels, pred_labels):
        if gt_label == "Unknown":
            unknown_ground_truth_frames += 1
            continue
        labeled_frames += 1
        if gt_label == pred_label:
            matched_frames += 1

    gt_counts = _count_labels(gt_labels, prefix="ground_truth")
    pred_counts = _count_labels(pred_labels, prefix="predicted")
    comparison_row.update(gt_counts)
    comparison_row.update(pred_counts)
    comparison_row["unknown_ground_truth_frames"] = unknown_ground_truth_frames
    comparison_row["labeled_frames"] = labeled_frames
    comparison_row["matched_frames"] = matched_frames
    comparison_row["frame_accuracy"] = (matched_frames / labeled_frames) if labeled_frames > 0 else 0.0
    comparison_row["ground_truth_prefall_frames"] = comparison_row.pop("ground_truth_pre_fall_frames")
    return comparison_row


def _build_readme(
    *,
    input_dir: Path,
    output_dir: Path,
    total_videos: int,
    runs_per_video: int,
    warmup_excluded: bool,
    successful_rows: int,
    failed_rows: int,
    summary_rows: list[dict[str, object]],
    comparison_summary_rows: list[dict[str, object]],
    phase_labels_path: Path | None,
) -> str:
    utc_now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    machine_lines = [
        f"- Generated at: {utc_now}",
        f"- Platform: {platform.platform()}",
        f"- Python: {platform.python_version()}",
        f"- Processor: {platform.processor() or 'unknown'}",
        f"- Machine: {platform.machine() or 'unknown'}",
    ]
    summary_lines = [
        f"- `{row['metric']}`: {float(row['mean_value']):.4f} {row['unit']}"
        for row in summary_rows
    ]
    comparison_lines = [
        f"- `{row['metric']}`: {float(row['mean_value']):.4f} {row['unit']}"
        for row in comparison_summary_rows
    ]

    return "\n".join([
        "# FallSight Performance Assessment",
        "",
        "## What was measured",
        "",
        "- Pose extraction time",
        "- Feature computation time",
        "- BiLSTM inference time",
        "- Post-processing time",
        "- End-to-end latency",
        "- Effective processing rate (FPS)",
        "",
        "## Method",
        "",
        f"- Input directory: `{input_dir}`",
        f"- Output directory: `{output_dir}`",
        f"- Videos processed: {total_videos}",
        f"- Runs per video: {runs_per_video}",
        f"- Warm-up runs excluded from summary: {'yes' if warmup_excluded else 'no'}",
        f"- Successful measured runs: {successful_rows}",
        f"- Failed runs: {failed_rows}",
        "- FPS formula: `total_frames / (end_to_end_ms / 1000)`",
        "- Total frames come from the backend video metadata when available.",
        f"- Ground-truth phase labels: `{phase_labels_path}`" if phase_labels_path is not None else "- Ground-truth phase labels: not used",
        "",
        "## Summary Means",
        "",
        *summary_lines,
        "",
        "## Label Comparison",
        "",
        "- Ground truth is expanded from the frame ranges in `clip_phase_labels.csv`.",
        "- Predicted labels are reconstructed per frame from the model timeline output.",
        "- Frames without ground-truth labels are excluded from accuracy.",
        *comparison_lines,
        "",
        "## Environment",
        "",
        *machine_lines,
        "",
        "## Files",
        "",
        "- `timing_results.csv`: raw per-run timing rows",
        "- `timing_summary.csv`: mean timing metrics across included runs",
        "- `label_comparison.csv`: per-run predicted vs. ground-truth label agreement",
        "- `label_comparison_summary.csv`: mean label comparison metrics across included runs",
    ]) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run backend timing benchmarks and export performance assessment artifacts.")
    parser.add_argument(
        "input_dir",
        nargs="?",
        default="sample-clips",
        help="Directory containing benchmark videos. Defaults to sample-clips.",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=5,
        help="Number of runs per video. Defaults to 5.",
    )
    parser.add_argument(
        "--discard-warmup",
        action="store_true",
        help="Exclude the first run for each video from summary statistics.",
    )
    parser.add_argument(
        "--output-dir",
        default="performance_assessment",
        help="Output directory for CSV and README exports. Defaults to performance_assessment.",
    )
    parser.add_argument(
        "--phase-labels",
        default="full-cctv/clip_phase_labels.csv",
        help="Ground-truth phase label CSV for frame-level comparison.",
    )
    args = parser.parse_args()

    input_dir = Path(args.input_dir).resolve()
    output_dir = (REPO_ROOT / args.output_dir).resolve() if not Path(args.output_dir).is_absolute() else Path(args.output_dir).resolve()
    runs = max(1, int(args.runs))
    phase_labels_path = (REPO_ROOT / args.phase_labels).resolve() if not Path(args.phase_labels).is_absolute() else Path(args.phase_labels).resolve()

    if not input_dir.exists():
        raise SystemExit(f"Input directory not found: {input_dir}")

    videos = _iter_video_files(input_dir)
    if not videos:
        raise SystemExit(f"No supported video files found under: {input_dir}")

    output_dir.mkdir(parents=True, exist_ok=True)

    model = StageModel()
    raw_rows: list[dict[str, object]] = []
    comparison_rows: list[dict[str, object]] = []
    ground_truth = _load_ground_truth(phase_labels_path) if phase_labels_path.exists() else None

    for video_path in videos:
        for run_index in range(1, runs + 1):
            is_warmup = bool(args.discard_warmup and run_index == 1)
            print(
                "[ASSESSMENT] "
                f"video={video_path.name} "
                f"run={run_index}/{runs} "
                f"warmup={'yes' if is_warmup else 'no'}"
            )
            try:
                payload = run_inference(video_path, model)
                metrics = extract_performance_metrics(payload)
                row: dict[str, object] = {
                    "video_name": video_path.name,
                    "run_index": run_index,
                    "is_warmup": int(is_warmup),
                    "included_in_summary": int(not is_warmup),
                    "status": "success",
                    "error": "",
                    **metrics,
                }
                raw_rows.append(row)
                comparison_rows.append(
                    _compare_predictions(
                        clip_name=video_path.name,
                        payload=payload,
                        run_index=run_index,
                        is_warmup=is_warmup,
                        status="success",
                        ground_truth=ground_truth,
                    )
                )
            except Exception as exc:  # noqa: BLE001
                print(f"[ASSESSMENT ERROR] video={video_path.name} run={run_index} error={exc}")
                raw_rows.append(
                    {
                        "video_name": video_path.name,
                        "run_index": run_index,
                        "is_warmup": int(is_warmup),
                        "included_in_summary": 0,
                        "total_frames": 0,
                        "pose_extraction_ms": 0.0,
                        "feature_computation_ms": 0.0,
                        "bilstm_inference_ms": 0.0,
                        "post_processing_ms": 0.0,
                        "end_to_end_ms": 0.0,
                        "fps": 0.0,
                        "status": "error",
                        "error": str(exc),
                    }
                )
                comparison_rows.append(
                    _compare_predictions(
                        clip_name=video_path.name,
                        payload={},
                        run_index=run_index,
                        is_warmup=is_warmup,
                        status="error",
                        ground_truth=ground_truth,
                    )
                )

    summary_input = [
        row for row in raw_rows
        if row.get("status") == "success" and int(row.get("included_in_summary", 0)) == 1
    ]
    summary_rows = [
        {
            "metric": metric_name,
            "mean_value": _mean(summary_input, raw_key),
            "unit": unit,
        }
        for raw_key, metric_name, unit in SUMMARY_METRICS
    ]
    comparison_summary_input = [
        row for row in comparison_rows
        if row.get("status") == "success" and int(row.get("included_in_summary", 0)) == 1
    ]
    comparison_summary_rows = [
        {
            "metric": "frame_accuracy",
            "mean_value": _mean(comparison_summary_input, "frame_accuracy"),
            "unit": "ratio",
        },
        {
            "metric": "labeled_frames",
            "mean_value": _mean(comparison_summary_input, "labeled_frames"),
            "unit": "frames",
        },
        {
            "metric": "matched_frames",
            "mean_value": _mean(comparison_summary_input, "matched_frames"),
            "unit": "frames",
        },
    ]

    _write_csv(output_dir / "timing_results.csv", RAW_HEADERS, raw_rows)
    _write_csv(output_dir / "timing_summary.csv", SUMMARY_HEADERS, summary_rows)
    _write_csv(output_dir / "label_comparison.csv", COMPARISON_HEADERS, comparison_rows)
    _write_csv(output_dir / "label_comparison_summary.csv", COMPARISON_SUMMARY_HEADERS, comparison_summary_rows)
    readme = _build_readme(
        input_dir=input_dir,
        output_dir=output_dir,
        total_videos=len(videos),
        runs_per_video=runs,
        warmup_excluded=bool(args.discard_warmup),
        successful_rows=sum(1 for row in summary_input),
        failed_rows=sum(1 for row in raw_rows if row.get("status") != "success"),
        summary_rows=summary_rows,
        comparison_summary_rows=comparison_summary_rows,
        phase_labels_path=phase_labels_path if ground_truth is not None else None,
    )
    (output_dir / "README.md").write_text(readme, encoding="utf-8")

    print(f"[ASSESSMENT DONE] results={output_dir / 'timing_results.csv'}")
    print(f"[ASSESSMENT DONE] summary={output_dir / 'timing_summary.csv'}")
    print(f"[ASSESSMENT DONE] comparison={output_dir / 'label_comparison.csv'}")
    print(f"[ASSESSMENT DONE] comparison_summary={output_dir / 'label_comparison_summary.csv'}")
    print(f"[ASSESSMENT DONE] readme={output_dir / 'README.md'}")


if __name__ == "__main__":
    main()
