from __future__ import annotations

import argparse
from pathlib import Path
import sys

import cv2
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.pipeline.pose import extract_pose_dataframe

CONNECTIONS = [
    (11, 12),
    (11, 13),
    (13, 15),
    (12, 14),
    (14, 16),
    (11, 23),
    (12, 24),
    (23, 24),
    (23, 25),
    (25, 27),
    (24, 26),
    (26, 28),
    (27, 31),
    (28, 32),
]

LINE_COLOR = (142, 204, 110)
POINT_COLOR = (78, 185, 249)
BACKGROUND_COLOR = (0, 0, 0)
VIS_THRESHOLD = 0.0


def _iter_video_files(root: Path) -> list[Path]:
    return sorted(
        p
        for p in root.rglob("*.mp4")
        if p.is_file() and not p.stem.endswith("-skeletal")
    )


def _draw_pose_frame(frame: np.ndarray, pose_row) -> np.ndarray:
    height, width = frame.shape[:2]
    canvas = np.full((height, width, 3), BACKGROUND_COLOR, dtype=np.uint8)

    points: list[tuple[float, float] | None] = []
    for idx in range(33):
        x = pose_row.get(f"L{idx:02d}_x", np.nan)
        y = pose_row.get(f"L{idx:02d}_y", np.nan)
        vis = pose_row.get(f"L{idx:02d}_vis", np.nan)
        if not np.isfinite(x) or not np.isfinite(y):
            points.append(None)
            continue
        if np.isfinite(vis) and vis < VIS_THRESHOLD:
            points.append(None)
            continue
        points.append((float(x) * width, float(y) * height))

    for start_idx, end_idx in CONNECTIONS:
        start = points[start_idx]
        end = points[end_idx]
        if start is None or end is None:
            continue
        cv2.line(
            canvas,
            (int(round(start[0])), int(round(start[1]))),
            (int(round(end[0])), int(round(end[1]))),
            LINE_COLOR,
            2,
            lineType=cv2.LINE_AA,
        )

    for point in points:
        if point is None:
            continue
        cv2.circle(
            canvas,
            (int(round(point[0])), int(round(point[1]))),
            3,
            POINT_COLOR,
            thickness=-1,
            lineType=cv2.LINE_AA,
        )

    return canvas


def export_skeletal_video(video_path: Path, overwrite: bool = False) -> Path:
    output_path = video_path.with_name(f"{video_path.stem}-skeletal.mp4")
    if output_path.exists() and not overwrite:
        print(f"[SKIP] {output_path} already exists")
        return output_path

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    cap.release()
    if width <= 0 or height <= 0:
        raise RuntimeError(f"Unable to read frame size from: {video_path}")

    pose_df, fps = extract_pose_dataframe(video_path)
    if fps <= 0:
        fps = 30.0

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError(f"Cannot create output video: {output_path}")

    try:
        for _, row in pose_df.iterrows():
            writer.write(_draw_pose_frame(np.empty((height, width, 3), dtype=np.uint8), row))
    finally:
        writer.release()

    print(f"[OK] {output_path}")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Export skeletal MP4s for all clips in a directory.")
    parser.add_argument(
        "input_dir",
        nargs="?",
        default="sample-clips",
        help="Directory containing source MP4 clips. Defaults to sample-clips.",
    )
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing -skeletal outputs.")
    args = parser.parse_args()

    root = Path(args.input_dir).resolve()
    if not root.exists():
        raise SystemExit(f"Input directory not found: {root}")

    videos = _iter_video_files(root)
    if not videos:
        raise SystemExit(f"No MP4 files found under: {root}")

    for video_path in videos:
        export_skeletal_video(video_path, overwrite=args.overwrite)


if __name__ == "__main__":
    main()
