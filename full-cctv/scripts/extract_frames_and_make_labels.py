from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import cv2


TARGET_FPS = 30.0
PHASES = ("normal", "prefall", "fall", "post-fall")


@dataclass
class ClipSummary:
    clip_name: str
    source_fps: float
    source_frames: int
    extracted_frames: int
    output_dir: str


def load_frames(video_path: Path) -> tuple[list, float, int]:
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {video_path}")

    source_fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
    source_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    frames = []

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)

    cap.release()

    if not frames:
        raise RuntimeError(f"No frames were read from: {video_path}")

    if source_frames <= 0:
        source_frames = len(frames)
    else:
        source_frames = min(source_frames, len(frames))
        frames = frames[:source_frames]

    if source_fps <= 0:
        raise RuntimeError(f"Invalid FPS for: {video_path}")

    return frames, source_fps, source_frames


def extract_clip(video_path: Path, output_root: Path) -> ClipSummary:
    frames, source_fps, source_frames = load_frames(video_path)
    clip_stem = video_path.stem
    clip_output_dir = output_root / clip_stem
    clip_output_dir.mkdir(parents=True, exist_ok=True)

    target_frames = max(1, round(source_frames * TARGET_FPS / source_fps))

    for target_index in range(target_frames):
        source_index = round(target_index * source_fps / TARGET_FPS)
        source_index = min(source_index, source_frames - 1)
        frame = frames[source_index]
        frame_path = clip_output_dir / f"frame_{target_index + 1:06d}.jpg"
        ok = cv2.imwrite(str(frame_path), frame)
        if not ok:
            raise RuntimeError(f"Failed to write frame: {frame_path}")

    return ClipSummary(
        clip_name=video_path.name,
        source_fps=source_fps,
        source_frames=source_frames,
        extracted_frames=target_frames,
        output_dir=str(clip_output_dir.relative_to(output_root.parent)),
    )


def write_label_template(summaries: list[ClipSummary], csv_path: Path) -> None:
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "clip_name",
                "phase",
                "frame_range",
                "total_extracted_frames",
                "frames_dir",
            ],
        )
        writer.writeheader()
        for summary in summaries:
            for phase in PHASES:
                writer.writerow(
                    {
                        "clip_name": summary.clip_name,
                        "phase": phase,
                        "frame_range": "",
                        "total_extracted_frames": summary.extracted_frames,
                        "frames_dir": summary.output_dir,
                    }
                )


def write_summary(summaries: list[ClipSummary], csv_path: Path) -> None:
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "clip_name",
                "source_fps",
                "source_frames",
                "extracted_frames_30fps",
                "frames_dir",
            ],
        )
        writer.writeheader()
        for summary in summaries:
            writer.writerow(
                {
                    "clip_name": summary.clip_name,
                    "source_fps": f"{summary.source_fps:.3f}",
                    "source_frames": summary.source_frames,
                    "extracted_frames_30fps": summary.extracted_frames,
                    "frames_dir": summary.output_dir,
                }
            )


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    clips_dir = project_root / "clips"
    output_root = project_root / "frames_30fps"
    labels_csv = project_root / "clip_phase_labels.csv"
    summary_csv = project_root / "clip_frame_summary.csv"

    if not clips_dir.exists():
        raise RuntimeError(f"Missing clips directory: {clips_dir}")

    output_root.mkdir(parents=True, exist_ok=True)
    video_paths = sorted(clips_dir.glob("*.mp4"))
    if not video_paths:
        raise RuntimeError(f"No MP4 files found in: {clips_dir}")

    summaries = [extract_clip(video_path, output_root) for video_path in video_paths]
    write_label_template(summaries, labels_csv)
    write_summary(summaries, summary_csv)

    print(f"Extracted frames for {len(summaries)} clips into: {output_root}")
    print(f"Created label template: {labels_csv}")
    print(f"Created frame summary: {summary_csv}")


if __name__ == "__main__":
    main()
