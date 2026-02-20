from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import pandas as pd

from backend.pipeline.config import (
    RAW_DIR,
    PROCESSED_DIR,
    STAGES,
    DEFAULT_FPS,
)
from backend.pipeline.extract_frames import extract_frames
from backend.pipeline.pose_mediapipe import extract_pose_from_frames_dir, PoseConfig
from backend.pipeline.features import extract_features_from_pose_csv, FeatureConfig


@dataclass(frozen=True)
class BuildConfig:
    split: str = "train"               # "train" or "test"
    fps: int = DEFAULT_FPS             # frame extraction fps
    overwrite: bool = False            # overwrite existing per-clip outputs
    rolling_window: int = 10           # sigmaG2 window
    min_visibility: float = 0.30       # low conf flag threshold
    # If True: uses MP4 -> frames -> pose (recommended for dataset consistency)
    use_frames_pipeline: bool = True


def _iter_videos(folder: Path) -> List[Path]:
    # accept both mp4 and MP4
    return sorted(list(folder.glob("*.mp4")) + list(folder.glob("*.MP4")))


def _clip_id_from_path(p: Path) -> str:
    return p.stem


def build_dataset(cfg: BuildConfig) -> Path:
    """
    Builds per-clip features and a merged features CSV for the given split.
    Returns path to merged CSV.
    """
    split = cfg.split

    # Output bases
    frames_base = PROCESSED_DIR / split / "frames"
    poses_base = PROCESSED_DIR / split / "poses"
    feats_base = PROCESSED_DIR / split / "features"
    per_clip_dir = feats_base / "per_clip"
    merged_dir = feats_base / "merged"

    per_clip_dir.mkdir(parents=True, exist_ok=True)
    merged_dir.mkdir(parents=True, exist_ok=True)

    pose_cfg = PoseConfig()
    feat_cfg = FeatureConfig(rolling_window=cfg.rolling_window, min_visibility=cfg.min_visibility)

    all_feature_paths: List[Path] = []

    for stage in STAGES:
        in_dir = RAW_DIR / split / stage
        if not in_dir.exists():
            print(f"[SKIP] Missing folder: {in_dir}")
            continue

        videos = _iter_videos(in_dir)
        if not videos:
            print(f"[SKIP] No videos in: {in_dir}")
            continue

        print(f"\n=== Stage: {stage} | videos: {len(videos)} ===")

        for mp4 in videos:
            clip_id = _clip_id_from_path(mp4)

            # Stage-specific processed folders you listed in repo
            frames_dir = frames_base / stage / clip_id
            pose_csv = poses_base / stage / f"{clip_id}.csv"
            feat_csv = per_clip_dir / stage / f"{clip_id}.csv"

            feat_csv.parent.mkdir(parents=True, exist_ok=True)
            pose_csv.parent.mkdir(parents=True, exist_ok=True)

            if feat_csv.exists() and not cfg.overwrite:
                print(f"[OK] exists (skip): {stage}/{mp4.name}")
                all_feature_paths.append(feat_csv)
                continue

            # 1) MP4 -> frames
            if cfg.use_frames_pipeline:
                meta = extract_frames(mp4, frames_dir, fps=cfg.fps, img_ext="jpg")
                # 2) frames -> pose CSV
                extract_pose_from_frames_dir(frames_dir, pose_csv, clip_id=clip_id, stage=stage, cfg=pose_cfg)
            else:
                # If you ever want direct mp4 -> pose, you can call extract_pose_from_video here
                raise NotImplementedError("use_frames_pipeline=False not enabled in this builder.")

            # 3) pose CSV -> features CSV
            extract_features_from_pose_csv(pose_csv, out_csv=feat_csv, cfg=feat_cfg)

            all_feature_paths.append(feat_csv)
            print(f"[OK] built: {stage}/{mp4.name} -> frames:{meta['frame_count']}")

    if not all_feature_paths:
        raise RuntimeError(
            f"No features were generated. Check that videos exist in {RAW_DIR / split} "
            f"and folder names match STAGES={STAGES}."
        )

    # Merge all per-clip features
    dfs = []
    for p in all_feature_paths:
        try:
            dfs.append(pd.read_csv(p))
        except Exception as e:
            raise RuntimeError(f"Failed reading features CSV: {p} | {e}")

    merged = pd.concat(dfs, ignore_index=True)

    merged_path = merged_dir / "features_frames_v1.csv"
    merged.to_csv(merged_path, index=False)

    print(f"\n[DONE] Merged features saved: {merged_path}")
    print(f"       rows={len(merged)} | clips={merged['clip_id'].nunique()} | stages={merged['stage'].nunique()}")
    return merged_path


if __name__ == "__main__":
    # Default run: build TRAIN split
    build_dataset(BuildConfig(split="train"))
