from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

import mediapipe as mp


mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils


@dataclass(frozen=True)
class PlotConfig:
    dpi: int = 150
    rolling_window: int = 10  # for labeling sigma column if needed


@dataclass(frozen=True)
class OverlayConfig:
    fps: int = 30
    thickness: int = 2
    circle_radius: int = 2
    # Only draw if pose_conf >= this
    min_pose_conf: float = 0.10


# ---------------------------
# Utility helpers
# ---------------------------

def _ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")
    return pd.read_csv(path)


def _save_plot(fig: plt.Figure, out_path: Path, dpi: int = 150) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=dpi)
    plt.close(fig)


def _series_safe(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df.columns:
        return pd.Series([np.nan] * len(df))
    return pd.to_numeric(df[col], errors="coerce")


# ---------------------------
# Plotting (Graphs)
# ---------------------------

def plot_features(
    features_csv: Path,
    out_dir: Path,
    cfg: PlotConfig = PlotConfig(),
) -> Dict[str, str]:
    """
    Saves core feature plots as PNGs.
    Returns dict of plot_name -> file path (string).
    """
    df = _read_csv(features_csv)
    _ensure_dir(out_dir)

    x = _series_safe(df, "frame_idx")

    outputs: Dict[str, str] = {}

    # 1) theta_deg
    if "theta_deg" in df.columns:
        fig = plt.figure()
        plt.plot(x, _series_safe(df, "theta_deg"))
        plt.xlabel("Frame")
        plt.ylabel("Theta (deg)")
        plt.title("Trunk Angle (theta_deg)")
        path = out_dir / "theta_deg.png"
        _save_plot(fig, path, dpi=cfg.dpi)
        outputs["theta_deg"] = str(path)

    # 2) WHR
    if "whr" in df.columns:
        fig = plt.figure()
        plt.plot(x, _series_safe(df, "whr"))
        plt.xlabel("Frame")
        plt.ylabel("WHR")
        plt.title("Width-Height Ratio (whr)")
        path = out_dir / "whr.png"
        _save_plot(fig, path, dpi=cfg.dpi)
        outputs["whr"] = str(path)

    # 3) Gt
    if "Gt" in df.columns:
        fig = plt.figure()
        plt.plot(x, _series_safe(df, "Gt"))
        plt.xlabel("Frame")
        plt.ylabel("Gt")
        plt.title("Gradient Magnitude (Gt)")
        path = out_dir / "Gt.png"
        _save_plot(fig, path, dpi=cfg.dpi)
        outputs["Gt"] = str(path)

    # 4) sigmaG2 (rolling variance)
    sigma_col = None
    for c in df.columns:
        if c.startswith("sigmaG2_w"):
            sigma_col = c
            break
    if sigma_col:
        fig = plt.figure()
        plt.plot(x, _series_safe(df, sigma_col))
        plt.xlabel("Frame")
        plt.ylabel(sigma_col)
        plt.title(f"Gradient Variance ({sigma_col})")
        path = out_dir / f"{sigma_col}.png"
        _save_plot(fig, path, dpi=cfg.dpi)
        outputs[sigma_col] = str(path)

    # 5) pose confidence
    if "pose_conf" in df.columns:
        fig = plt.figure()
        plt.plot(x, _series_safe(df, "pose_conf"))
        plt.xlabel("Frame")
        plt.ylabel("pose_conf")
        plt.title("Pose Confidence (mean visibility)")
        path = out_dir / "pose_conf.png"
        _save_plot(fig, path, dpi=cfg.dpi)
        outputs["pose_conf"] = str(path)

    return outputs


def plot_stage_timeline(
    predictions_csv: Path,
    out_path: Path,
    class_order: Optional[List[str]] = None,
    cfg: PlotConfig = PlotConfig(),
) -> str:
    """
    Creates a simple stage timeline plot (frame vs predicted stage index).
    Saves PNG to out_path.
    """
    df = _read_csv(predictions_csv)

    if "frame_idx" not in df.columns or "pred_stage" not in df.columns:
        raise ValueError("predictions.csv must include frame_idx and pred_stage")

    x = pd.to_numeric(df["frame_idx"], errors="coerce")
    stages = df["pred_stage"].astype(str)

    if class_order is None:
        # default 4-class order (matches training)
        class_order = ["normal", "prefall", "fall", "postfall"]

    stage_to_idx = {s: i for i, s in enumerate(class_order)}
    y = stages.map(stage_to_idx).fillna(-1)

    fig = plt.figure()
    plt.plot(x, y)
    plt.yticks(list(stage_to_idx.values()), list(stage_to_idx.keys()))
    plt.xlabel("Frame")
    plt.ylabel("Predicted Stage")
    plt.title("Predicted Stage Timeline")

    _save_plot(fig, out_path, dpi=cfg.dpi)
    return str(out_path)


def build_chart_payload_json(
    features_csv: Path,
    predictions_csv: Optional[Path],
    out_json: Path,
) -> str:
    """
    Optional helper: saves a JSON payload your frontend can easily read
    without parsing CSV on the client.

    Output keys:
      frames: [0..]
      features: { theta_deg: [...], whr: [...], Gt: [...], sigmaG2_w10: [...] ... }
      pred_stage: [...] (if predictions_csv given)
      pose_conf: [...]
    """
    fdf = _read_csv(features_csv)
    payload: Dict[str, object] = {}

    frames = pd.to_numeric(fdf.get("frame_idx", pd.Series(range(len(fdf)))), errors="coerce").fillna(0).astype(int)
    payload["frames"] = frames.tolist()

    feats: Dict[str, List[float]] = {}

    for col in ["theta_deg", "whr", "Gt", "pose_conf", "centroid_x", "centroid_y"]:
        if col in fdf.columns:
            feats[col] = pd.to_numeric(fdf[col], errors="coerce").fillna(0.0).astype(float).tolist()

    # sigma col
    for c in fdf.columns:
        if c.startswith("sigmaG2_w"):
            feats[c] = pd.to_numeric(fdf[c], errors="coerce").fillna(0.0).astype(float).tolist()
            break

    payload["features"] = feats

    if predictions_csv is not None and predictions_csv.exists():
        pdf = _read_csv(predictions_csv)
        if "pred_stage" in pdf.columns:
            payload["pred_stage"] = pdf["pred_stage"].astype(str).tolist()
        # optionally include probs if present
        prob_cols = [c for c in pdf.columns if c.startswith("proba_")]
        if prob_cols:
            payload["probs"] = {c: pd.to_numeric(pdf[c], errors="coerce").fillna(0.0).astype(float).tolist() for c in prob_cols}

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return str(out_json)


# ---------------------------
# Skeleton overlay video
# ---------------------------

def _row_to_landmarks(row: pd.Series) -> Optional[mp.framework.formats.landmark_pb2.NormalizedLandmarkList]:
    """
    Convert one CSV row with lm{i}_x/y/z/vis into MediaPipe NormalizedLandmarkList.
    Returns None if key landmarks are missing.
    """
    # If landmark 0 is nan, assume no pose
    if pd.isna(row.get("lm0_x", np.nan)) or pd.isna(row.get("lm0_y", np.nan)):
        return None

    lms = []
    for i in range(33):
        x = row.get(f"lm{i}_x", np.nan)
        y = row.get(f"lm{i}_y", np.nan)
        z = row.get(f"lm{i}_z", 0.0)
        vis = row.get(f"lm{i}_vis", 0.0)

        if pd.isna(x) or pd.isna(y):
            # If any landmark missing, still add but set to 0; drawing will be imperfect
            x, y = 0.0, 0.0

        lm = mp.framework.formats.landmark_pb2.NormalizedLandmark(
            x=float(x),
            y=float(y),
            z=float(z) if not pd.isna(z) else 0.0,
            visibility=float(vis) if not pd.isna(vis) else 0.0,
        )
        lms.append(lm)

    return mp.framework.formats.landmark_pb2.NormalizedLandmarkList(landmark=lms)


def render_skeleton_overlay_video(
    frames_dir: Path,
    pose_csv: Path,
    out_video: Path,
    pred_csv: Optional[Path] = None,
    cfg: OverlayConfig = OverlayConfig(),
) -> str:
    """
    Creates an annotated MP4 by drawing skeleton on extracted frames.
    Optionally overlays predicted stage text per frame if pred_csv is provided.

    Expected frames naming: %06d.jpg or sorted order in frames_dir.
    """
    frames_dir = Path(frames_dir)
    out_video = Path(out_video)

    frame_files = sorted(list(frames_dir.glob("*.jpg")) + list(frames_dir.glob("*.png")))
    if not frame_files:
        raise FileNotFoundError(f"No frames found in: {frames_dir}")

    pose_df = _read_csv(pose_csv)
    # Align by frame_idx
    pose_df["frame_idx"] = pd.to_numeric(pose_df["frame_idx"], errors="coerce").fillna(0).astype(int)
    pose_df = pose_df.sort_values("frame_idx").reset_index(drop=True)

    pred_map: Dict[int, str] = {}
    if pred_csv is not None and Path(pred_csv).exists():
        pdf = _read_csv(Path(pred_csv))
        if "frame_idx" in pdf.columns and "pred_stage" in pdf.columns:
            pdf["frame_idx"] = pd.to_numeric(pdf["frame_idx"], errors="coerce").fillna(0).astype(int)
            for _, r in pdf.iterrows():
                pred_map[int(r["frame_idx"])] = str(r["pred_stage"])

    # Get size from first frame
    first = cv2.imread(str(frame_files[0]))
    if first is None:
        raise RuntimeError("Failed to read first frame for sizing.")
    h, w = first.shape[:2]

    out_video.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    vw = cv2.VideoWriter(str(out_video), fourcc, cfg.fps, (w, h))

    # Drawing spec
    landmark_style = mp_drawing.DrawingSpec(thickness=cfg.thickness, circle_radius=cfg.circle_radius)
    connection_style = mp_drawing.DrawingSpec(thickness=cfg.thickness, circle_radius=cfg.circle_radius)

    # Build a quick lookup for pose rows by frame_idx
    pose_rows = {int(r["frame_idx"]): r for _, r in pose_df.iterrows()}

    for i, fpath in enumerate(frame_files):
        img = cv2.imread(str(fpath))
        if img is None:
            continue

        row = pose_rows.get(i, None)
        pose_conf = 0.0 if row is None else float(row.get("pose_conf", 0.0))

        if row is not None and pose_conf >= cfg.min_pose_conf:
            lm_list = _row_to_landmarks(row)
            if lm_list is not None:
                mp_drawing.draw_landmarks(
                    img,
                    lm_list,
                    mp_pose.POSE_CONNECTIONS,
                    landmark_drawing_spec=landmark_style,
                    connection_drawing_spec=connection_style,
                )

        # Overlay predicted label if available
        if pred_map:
            label = pred_map.get(i, "unknown")
            cv2.putText(img, f"Pred: {label}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)

        vw.write(img)

    vw.release()
    return str(out_video)


# ---------------------------
# End-to-end helper for a run folder
# ---------------------------

def visualize_run_folder(
    run_dir: Path,
    class_order: Optional[List[str]] = None,
    plot_cfg: PlotConfig = PlotConfig(),
    overlay_cfg: OverlayConfig = OverlayConfig(),
    make_overlay: bool = True,
    make_payload_json: bool = True,
) -> Dict[str, object]:
    """
    Given backend/storage/runs/<run_id>/, generate:
      - plots/*.png
      - timeline.png
      - annotated.mp4 (optional)
      - chart_payload.json (optional)

    Expects:
      run_dir/features.csv
      run_dir/predictions.csv (optional but typical)
      run_dir/pose.csv
      run_dir/frames/
    """
    run_dir = Path(run_dir)
    features_csv = run_dir / "features.csv"
    predictions_csv = run_dir / "predictions.csv"
    pose_csv = run_dir / "pose.csv"
    frames_dir = run_dir / "frames"

    plots_dir = run_dir / "plots"
    _ensure_dir(plots_dir)

    outputs: Dict[str, object] = {"run_dir": str(run_dir), "plots": {}}

    # Feature plots
    outputs["plots"].update(plot_features(features_csv, plots_dir, cfg=plot_cfg))

    # Timeline plot (if predictions exist)
    if predictions_csv.exists():
        timeline_path = plots_dir / "stage_timeline.png"
        outputs["plots"]["stage_timeline"] = plot_stage_timeline(
            predictions_csv,
            timeline_path,
            class_order=class_order,
            cfg=plot_cfg,
        )

    # JSON payload for frontend
    if make_payload_json:
        payload_path = run_dir / "chart_payload.json"
        outputs["chart_payload_json"] = build_chart_payload_json(
            features_csv=features_csv,
            predictions_csv=predictions_csv if predictions_csv.exists() else None,
            out_json=payload_path,
        )

    # Overlay video
    if make_overlay:
        out_vid = run_dir / "annotated.mp4"
        outputs["annotated_video"] = render_skeleton_overlay_video(
            frames_dir=frames_dir,
            pose_csv=pose_csv,
            out_video=out_vid,
            pred_csv=predictions_csv if predictions_csv.exists() else None,
            cfg=overlay_cfg,
        )

    return outputs
