import os
from pathlib import Path

import pandas as pd
import numpy as np
import cv2
import matplotlib.pyplot as plt

# ----------------------------
# CONFIG
# ----------------------------
SEQ = "FWFFM1"
CSV_PATH = Path(f"{SEQ}_features.csv")
OUT_DIR = Path("outputs_vis")
OUT_DIR.mkdir(exist_ok=True)

# OpenPose BODY_25 (minimal edges for a readable skeleton)
EDGES = [
    (1, 2), (1, 5),     # neck to shoulders
    (2, 3), (3, 4),     # right arm
    (5, 6), (6, 7),     # left arm
    (1, 8), (8, 9), (9, 10),     # right leg
    (1, 11), (11, 12), (12, 13), # left leg
    (8, 11),            # hip line
]

CONF_THR = 0.10  # draw joints only if confidence >= this


def load_openpose_keypoints(json_path: str):
    """Loads pose_keypoints_2d and returns (25,2) xy and (25,) conf."""
    import json
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    people = data.get("people", [])
    if not people:
        return np.zeros((25, 2), dtype=float), np.zeros((25,), dtype=float)

    kp = people[0].get("pose_keypoints_2d", [])
    if not kp:
        return np.zeros((25, 2), dtype=float), np.zeros((25,), dtype=float)

    arr = np.array(kp, dtype=float).reshape(-1, 3)
    return arr[:, :2], arr[:, 2]


def draw_skeleton(img, kpts_xy, conf):
    """Draws joints + edges on an image."""
    # joints
    for i, (x, y) in enumerate(kpts_xy):
        if conf[i] >= CONF_THR:
            cv2.circle(img, (int(x), int(y)), 3, (0, 255, 0), -1)

    # edges
    for a, b in EDGES:
        if a < len(kpts_xy) and b < len(kpts_xy) and conf[a] >= CONF_THR and conf[b] >= CONF_THR:
            xa, ya = kpts_xy[a]
            xb, yb = kpts_xy[b]
            cv2.line(img, (int(xa), int(ya)), (int(xb), int(yb)), (0, 255, 0), 2)


def make_overlays(df: pd.DataFrame, samples_per_stage: int = 6):
    """Saves skeleton overlay images for a few frames per stage."""
    for stage in df["stage"].unique():
        sub = df[df["stage"] == stage].sort_values("frame_id").head(samples_per_stage)

        stage_dir = OUT_DIR / f"overlay_{stage}"
        stage_dir.mkdir(exist_ok=True)

        for _, r in sub.iterrows():
            img = cv2.imread(r["img_path"])
            if img is None:
                continue

            kpts_xy, conf = load_openpose_keypoints(r["json_path"])
            draw_skeleton(img, kpts_xy, conf)

            label = f"{stage} | frame={int(r['frame_id'])} | theta={r['theta_deg']:.1f} | Gt={r['Gt']:.4f}"
            cv2.putText(img, label, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)

            out_path = stage_dir / f"{stage}_{int(r['frame_id'])}.jpg"
            cv2.imwrite(str(out_path), img)

    print(f"[OK] Saved overlay images in: {OUT_DIR}")


def plot_feature(df: pd.DataFrame, feature: str, title: str, out_name: str):
    """Creates separate plot per stage for readability."""
    for stage in sorted(df["stage"].unique()):
        sub = df[df["stage"] == stage].sort_values("frame_id")
        if sub.empty:
            continue

        plt.figure()
        plt.plot(sub["frame_id"], sub[feature])
        plt.title(f"{title} — {stage}")
        plt.xlabel("frame_id")
        plt.ylabel(feature)
        plt.tight_layout()
        plt.savefig(OUT_DIR / f"{out_name}_{stage}.png")
        plt.close()

    print(f"[OK] Saved plots for {feature} in: {OUT_DIR}")


def main():
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"CSV not found: {CSV_PATH}. Run fall_pipeline.py first.")

    df = pd.read_csv(CSV_PATH)

    # Step 11: skeleton overlays
    make_overlays(df, samples_per_stage=8)

    # Step 12: feature plots
    plot_feature(df, "theta_deg", "Trunk Deflection Angle (deg) vs Frame", "theta")
    plot_feature(df, "Gt", "Gradient Magnitude (centroid displacement) vs Frame", "Gt")
    plot_feature(df, "sigmaG2_w10", "Gradient Variance (window=10) vs Frame", "sigmaG2")

    print("[DONE] Visualization complete.")


if __name__ == "__main__":
    main()
