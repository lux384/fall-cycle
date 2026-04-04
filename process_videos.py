#!/usr/bin/env python
"""Video processing workflow for anonymized face blur copies and presentation skeleton overlays.

README
Required dependencies:
- Python 3.10+
- opencv-python
- mediapipe
- numpy
- pandas

Installation:
```bash
pip install opencv-python mediapipe numpy pandas
```

Example commands:
```bash
python process_videos.py --blur
python process_videos.py --skeleton
python process_videos.py --all
python process_videos.py --all --input-dir sample-clips
```

Notes and limitations:
- Face detections can still be missed in fast motion, heavy occlusion, or extreme angles, so blurred outputs should be reviewed.
- The face stage uses short persistence from the last valid detection to reduce flicker, but it is not a full tracker.
- Pose quality depends on occlusion, lighting, clothing contrast, and camera angle.
- Outputs are re-encoded with OpenCV and do not preserve the original audio track.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.pipeline.pose import extract_pose_dataframe

SUPPORTED_VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv"}
FACE_BOX_EXPANSION = 0.25
FACE_PERSISTENCE_FRAMES = 4
FACE_DETECTION_CONFIDENCE = 0.5
POSE_VISIBILITY_THRESHOLD = 0.35

POSE_CONNECTIONS = [
    (11, 12, (255, 225, 70)),
    (11, 13, (0, 200, 255)),
    (13, 15, (0, 255, 255)),
    (12, 14, (255, 120, 0)),
    (14, 16, (255, 180, 0)),
    (11, 23, (70, 255, 120)),
    (12, 24, (70, 255, 120)),
    (23, 24, (120, 255, 0)),
    (23, 25, (0, 255, 120)),
    (25, 27, (0, 255, 200)),
    (27, 31, (0, 180, 255)),
    (24, 26, (255, 0, 120)),
    (26, 28, (255, 0, 200)),
    (28, 32, (255, 80, 255)),
]

POSE_JOINT_COLORS = [
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (0, 220, 255),
    (255, 180, 0),
    (0, 255, 255),
    (255, 120, 0),
    (120, 255, 255),
    (255, 180, 120),
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (255, 255, 255),
    (0, 255, 120),
    (255, 0, 160),
    (0, 255, 180),
    (255, 0, 220),
    (0, 255, 220),
    (255, 100, 255),
    (255, 255, 255),
    (255, 255, 255),
    (0, 200, 255),
    (255, 80, 255),
]


@dataclass
class StageSummary:
    stage_name: str
    total_found: int = 0
    processed: int = 0
    failed: int = 0

    def print(self) -> None:
        print(f"\n[{self.stage_name.upper()} SUMMARY]")
        print(f"Total videos found: {self.total_found}")
        print(f"Processed: {self.processed}")
        print(f"Failed: {self.failed}")


class FaceDetector(Protocol):
    def detect(self, frame: np.ndarray) -> list[tuple[int, int, int, int]]:
        """Return face boxes as (x1, y1, x2, y2)."""


class OpenCVHaarFaceDetector:
    def __init__(self) -> None:
        import cv2

        cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        self.classifier = cv2.CascadeClassifier(str(cascade_path))
        if self.classifier.empty():
            raise RuntimeError(f"Unable to load OpenCV Haar cascade: {cascade_path}")

    def detect(self, frame: np.ndarray) -> list[tuple[int, int, int, int]]:
        import cv2

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        equalized = cv2.equalizeHist(gray)
        detections = self.classifier.detectMultiScale(
            equalized,
            scaleFactor=1.08,
            minNeighbors=5,
            minSize=(24, 24),
        )
        height, width = frame.shape[:2]
        return [
            expand_box((int(x), int(y), int(x + w), int(y + h)), width, height)
            for x, y, w, h in detections
            if w > 0 and h > 0
        ]


class MediaPipeLegacyFaceDetector:
    def __init__(self, min_detection_confidence: float) -> None:
        import mediapipe as mp

        if not hasattr(mp, "solutions") or not hasattr(mp.solutions, "face_detection"):
            raise RuntimeError("Legacy MediaPipe face detection API is unavailable.")
        self._mp = mp
        self._detector = mp.solutions.face_detection.FaceDetection(
            model_selection=0,
            min_detection_confidence=min_detection_confidence,
        )

    def detect(self, frame: np.ndarray) -> list[tuple[int, int, int, int]]:
        import cv2

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = self._detector.process(rgb_frame)
        return normalize_face_boxes(result.detections or [], frame.shape)

    def close(self) -> None:
        self._detector.close()


def create_face_detector() -> tuple[FaceDetector, str]:
    try:
        detector = MediaPipeLegacyFaceDetector(FACE_DETECTION_CONFIDENCE)
        return detector, "mediapipe-legacy"
    except Exception:
        detector = OpenCVHaarFaceDetector()
        return detector, "opencv-haar"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run face blurring and/or skeleton extraction on clips under sample-clips."
    )
    parser.add_argument("--blur", action="store_true", help="Run only the face blur stage.")
    parser.add_argument("--skeleton", action="store_true", help="Run only the skeleton extraction stage.")
    parser.add_argument("--all", action="store_true", help="Run both stages.")
    parser.add_argument(
        "--input-dir",
        default="sample-clips",
        help="Directory containing original clips. Defaults to sample-clips.",
    )
    parser.add_argument(
        "--blur-output-dir",
        default="blurred-clips",
        help="Output directory for blurred clips. Defaults to blurred-clips.",
    )
    parser.add_argument(
        "--skeleton-output-dir",
        default="skeleton-clips",
        help="Output directory for skeleton clips. Defaults to skeleton-clips.",
    )
    args = parser.parse_args()

    if args.all:
        args.blur = True
        args.skeleton = True

    if not args.blur and not args.skeleton:
        parser.error("Specify at least one stage: --blur, --skeleton, or --all.")

    return args


def iter_video_files(root: Path) -> list[Path]:
    return sorted(
        path
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_VIDEO_SUFFIXES
    )


def build_output_path(input_path: Path, input_root: Path, output_root: Path, suffix: str) -> Path:
    relative_parent = input_path.relative_to(input_root).parent
    destination_dir = output_root / relative_parent
    destination_dir.mkdir(parents=True, exist_ok=True)
    return destination_dir / f"{input_path.stem}{suffix}{input_path.suffix}"


def create_video_writer(output_path: Path, fps: float, frame_size: tuple[int, int]):
    import cv2

    ext = output_path.suffix.lower()
    codec_candidates = {
        ".avi": ["XVID", "MJPG", "mp4v"],
        ".mp4": ["mp4v", "avc1", "XVID"],
        ".mov": ["mp4v", "avc1"],
        ".mkv": ["mp4v", "XVID"],
    }.get(ext, ["mp4v", "XVID"])

    for codec in codec_candidates:
        writer = cv2.VideoWriter(str(output_path), cv2.VideoWriter_fourcc(*codec), fps, frame_size)
        if writer.isOpened():
            return writer
        writer.release()

    raise RuntimeError(f"Unable to create video writer for {output_path}")


def expand_box(
    box: tuple[int, int, int, int],
    width: int,
    height: int,
    expansion_ratio: float = FACE_BOX_EXPANSION,
) -> tuple[int, int, int, int]:
    x1, y1, x2, y2 = box
    box_width = x2 - x1
    box_height = y2 - y1
    pad_x = int(round(box_width * expansion_ratio))
    pad_y = int(round(box_height * expansion_ratio))
    return (
        max(0, x1 - pad_x),
        max(0, y1 - pad_y),
        min(width, x2 + pad_x),
        min(height, y2 + pad_y),
    )


def normalize_face_boxes(detections, frame_shape: tuple[int, int, int]) -> list[tuple[int, int, int, int]]:
    height, width = frame_shape[:2]
    boxes: list[tuple[int, int, int, int]] = []
    for detection in detections:
        relative_box = detection.location_data.relative_bounding_box
        x = int(round(relative_box.xmin * width))
        y = int(round(relative_box.ymin * height))
        w = int(round(relative_box.width * width))
        h = int(round(relative_box.height * height))
        x1 = max(0, x)
        y1 = max(0, y)
        x2 = min(width, x + max(0, w))
        y2 = min(height, y + max(0, h))
        if x2 <= x1 or y2 <= y1:
            continue
        boxes.append(expand_box((x1, y1, x2, y2), width, height))
    return boxes


def blur_face_regions(frame: np.ndarray, boxes: list[tuple[int, int, int, int]]) -> np.ndarray:
    import cv2

    output = frame.copy()
    for x1, y1, x2, y2 in boxes:
        region = output[y1:y2, x1:x2]
        if region.size == 0:
            continue
        kernel_width = max(31, ((x2 - x1) // 3) | 1)
        kernel_height = max(31, ((y2 - y1) // 3) | 1)
        blurred = cv2.GaussianBlur(region, (kernel_width, kernel_height), sigmaX=0, sigmaY=0)
        output[y1:y2, x1:x2] = blurred
    return output


def process_face_blur(video_path: Path, input_root: Path, output_root: Path) -> Path:
    import cv2

    output_path = build_output_path(video_path, input_root, output_root, "_blurred")
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    if width <= 0 or height <= 0:
        cap.release()
        raise RuntimeError(f"Invalid video dimensions: {video_path}")

    writer = create_video_writer(output_path, fps, (width, height))
    last_valid_boxes: list[tuple[int, int, int, int]] = []
    missed_frames = FACE_PERSISTENCE_FRAMES + 1
    detector, detector_name = create_face_detector()
    print(f"[BLUR DETECTOR] {video_path.name}: {detector_name}")

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            detected_boxes = detector.detect(frame)
            if detected_boxes:
                active_boxes = detected_boxes
                last_valid_boxes = detected_boxes
                missed_frames = 0
            elif missed_frames < FACE_PERSISTENCE_FRAMES and last_valid_boxes:
                active_boxes = last_valid_boxes
                missed_frames += 1
            else:
                active_boxes = []
                last_valid_boxes = []
                missed_frames = FACE_PERSISTENCE_FRAMES + 1

            writer.write(blur_face_regions(frame, active_boxes))
    finally:
        cap.release()
        writer.release()
        close_fn = getattr(detector, "close", None)
        if callable(close_fn):
            close_fn()

    return output_path


def landmark_point(pose_row, index: int, width: int, height: int) -> tuple[int, int] | None:
    x = pose_row.get(f"L{index:02d}_x", np.nan)
    y = pose_row.get(f"L{index:02d}_y", np.nan)
    vis = pose_row.get(f"L{index:02d}_vis", np.nan)
    if not np.isfinite(x) or not np.isfinite(y):
        return None
    if np.isfinite(vis) and vis < POSE_VISIBILITY_THRESHOLD:
        return None
    return int(round(float(x) * width)), int(round(float(y) * height))


def draw_pose_overlay(frame: np.ndarray, pose_row) -> np.ndarray:
    import cv2

    height, width = frame.shape[:2]
    overlay = frame.copy()
    line_thickness = max(4, int(round(max(width, height) / 220)))
    joint_radius = max(5, int(round(max(width, height) / 160)))

    points = [landmark_point(pose_row, idx, width, height) for idx in range(33)]

    for start_idx, end_idx, color in POSE_CONNECTIONS:
        start = points[start_idx]
        end = points[end_idx]
        if start is None or end is None:
            continue
        cv2.line(overlay, start, end, color, thickness=line_thickness, lineType=cv2.LINE_AA)

    for idx, point in enumerate(points):
        if point is None:
            continue
        color = POSE_JOINT_COLORS[idx]
        cv2.circle(overlay, point, joint_radius, color, thickness=-1, lineType=cv2.LINE_AA)
        cv2.circle(
            overlay,
            point,
            max(2, joint_radius // 2),
            (255, 255, 255),
            thickness=-1,
            lineType=cv2.LINE_AA,
        )

    return cv2.addWeighted(overlay, 0.9, frame, 0.1, 0.0)


def process_skeleton(video_path: Path, input_root: Path, output_root: Path) -> Path:
    import cv2

    output_path = build_output_path(video_path, input_root, output_root, "_skeleton")
    pose_df, fps, metadata = extract_pose_dataframe(video_path)

    width = int(metadata.get("width", 0) or 0)
    height = int(metadata.get("height", 0) or 0)
    if width <= 0 or height <= 0:
        raise RuntimeError(f"Invalid video dimensions from pose metadata: {video_path}")

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot reopen video for skeleton overlay: {video_path}")

    writer = create_video_writer(output_path, fps if fps > 0 else 30.0, (width, height))

    frame_index = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            if frame_index < len(pose_df.index):
                row = pose_df.iloc[frame_index]
                output_frame = draw_pose_overlay(frame, row)
            else:
                output_frame = frame

            writer.write(output_frame)
            frame_index += 1
    finally:
        cap.release()
        writer.release()

    return output_path


def run_blur_stage(input_root: Path, output_root: Path) -> StageSummary:
    summary = StageSummary(stage_name="face blur")
    videos = iter_video_files(input_root)
    summary.total_found = len(videos)
    output_root.mkdir(parents=True, exist_ok=True)

    for video_path in videos:
        print(f"[BLUR] Processing {video_path}")
        try:
            output_path = process_face_blur(video_path, input_root, output_root)
            print(f"[BLUR OK] {output_path}")
            summary.processed += 1
        except Exception as exc:  # noqa: BLE001
            print(f"[BLUR ERROR] {video_path} -> {exc}")
            summary.failed += 1

    return summary


def run_skeleton_stage(input_root: Path, output_root: Path) -> StageSummary:
    summary = StageSummary(stage_name="skeleton extraction")
    videos = iter_video_files(input_root)
    summary.total_found = len(videos)
    output_root.mkdir(parents=True, exist_ok=True)

    for video_path in videos:
        print(f"[SKELETON] Processing {video_path}")
        try:
            output_path = process_skeleton(video_path, input_root, output_root)
            print(f"[SKELETON OK] {output_path}")
            summary.processed += 1
        except Exception as exc:  # noqa: BLE001
            print(f"[SKELETON ERROR] {video_path} -> {exc}")
            summary.failed += 1

    return summary


def main() -> None:
    args = parse_args()
    input_root = (REPO_ROOT / args.input_dir).resolve() if not Path(args.input_dir).is_absolute() else Path(args.input_dir).resolve()
    blur_output_root = (
        (REPO_ROOT / args.blur_output_dir).resolve()
        if not Path(args.blur_output_dir).is_absolute()
        else Path(args.blur_output_dir).resolve()
    )
    skeleton_output_root = (
        (REPO_ROOT / args.skeleton_output_dir).resolve()
        if not Path(args.skeleton_output_dir).is_absolute()
        else Path(args.skeleton_output_dir).resolve()
    )

    if not input_root.exists():
        raise SystemExit(f"Input directory not found: {input_root}")

    if not iter_video_files(input_root):
        raise SystemExit(f"No supported video files found under: {input_root}")

    blur_summary = None
    skeleton_summary = None

    if args.blur:
        blur_summary = run_blur_stage(input_root, blur_output_root)
        blur_summary.print()

    if args.skeleton:
        skeleton_summary = run_skeleton_stage(input_root, skeleton_output_root)
        skeleton_summary.print()

    if blur_summary is None and skeleton_summary is None:
        raise SystemExit("No processing stage was selected.")


if __name__ == "__main__":
    main()
