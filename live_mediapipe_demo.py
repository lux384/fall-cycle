import cv2
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from collections import deque
from pathlib import Path

import mediapipe as mp

# ---------------------------
# CONFIG
# ---------------------------
VIDEO_PATH = "FWFFM1.mp4"          # change if needed
OUT_DIR = Path("live_outputs")
OUT_DIR.mkdir(exist_ok=True)

SAVE_ANNOTATED_VIDEO = True
SHOW_LIVE_WINDOW = True            # set False if you only want saved outputs

VIS_THR = 0.50                     # visibility threshold for landmark validity
VAR_WINDOW = 10                    # rolling window size for sigmaG2
FRAME_STRIDE = 1                   # 1 = every frame, 2 = every 2nd frame, etc.

# MediaPipe landmark indices
L_SHOULDER = 11
R_SHOULDER = 12
L_HIP = 23
R_HIP = 24

mp_pose = mp.solutions.pose
mp_draw = mp.solutions.drawing_utils


class RollingVariance:
    def __init__(self, window=10):
        self.buf = deque(maxlen=window)

    def update(self, x: float) -> float:
        self.buf.append(x)
        if len(self.buf) < 2:
            return 0.0
        return float(np.var(np.array(self.buf), ddof=0))


def trunk_angle_deg(shoulder_mid, hip_mid) -> float:
    # angle from vertical axis using normalized coords
    dx = float(shoulder_mid[0] - hip_mid[0])
    dy = float(shoulder_mid[1] - hip_mid[1])
    # atan2(dx, dy): 0 = perfectly vertical, ~90 = horizontal
    ang = np.degrees(np.arctan2(dx, dy))
    return float(abs(ang))


def compute_whr(points_xy: np.ndarray) -> float:
    # points_xy: (N,2) normalized
    w = float(points_xy[:, 0].max() - points_xy[:, 0].min())
    h = float(points_xy[:, 1].max() - points_xy[:, 1].min())
    return (w / h) if h > 1e-9 else 0.0


def infer_stage(theta_deg, Gt, sigmaG2, hip_y, bbox_h):
    """
    Demo rule-based staging (more stable than the placeholder).
    Uses motion + posture collapse cues so "fallen" won't stay NORMAL.

    hip_y and bbox_h are normalized (0..1).
    """
    # On-ground / collapsed posture cues
    on_ground = (hip_y > 0.85) or (bbox_h < 0.18)

    # Sudden motion spike cue (impact)
    impact = (Gt > 0.015)

    # Tilt cue (supporting signal)
    heavy_tilt = (theta_deg > 45)

    if on_ground or impact:
        return "FALL"
    if sigmaG2 > 5e-5 or Gt > 0.006 or heavy_tilt:
        return "ABNORMAL"
    return "NORMAL"


def main():
    cap = cv2.VideoCapture(VIDEO_PATH)
    if not cap.isOpened():
        raise FileNotFoundError(f"Cannot open video: {VIDEO_PATH}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    out_video = None
    if SAVE_ANNOTATED_VIDEO:
        out_path = str(OUT_DIR / "annotated.mp4")
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        out_video = cv2.VideoWriter(out_path, fourcc, fps, (width, height))

    rv = RollingVariance(window=VAR_WINDOW)
    prev_centroid = None

    rows = []
    frame_idx = -1
    kept_idx = -1

    # Use torso+legs only (ignore face landmarks)
    KEEP = [
        11, 12, 13, 14, 15, 16,   # shoulders/arms
        23, 24, 25, 26, 27, 28,   # hips/knees/ankles
        29, 30, 31, 32            # heels/foot index
    ]

    with mp_pose.Pose(
        static_image_mode=False,
        model_complexity=2,               # more accurate (slower)
        enable_segmentation=False,
        min_detection_confidence=0.3,     # detect earlier (farther person)
        min_tracking_confidence=0.3
    ) as pose:

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            frame_idx += 1
            if frame_idx % FRAME_STRIDE != 0:
                continue
            kept_idx += 1

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = pose.process(rgb)

            theta = 0.0
            whr = 0.0
            Gt = 0.0
            sigmaG2 = 0.0
            stage = "NO_POSE"
            hip_y = 0.0
            bbox_h = 0.0

            if result.pose_landmarks:
                lms = result.pose_landmarks.landmark

                # Collect landmarks
                pts = np.array([[lm.x, lm.y] for lm in lms], dtype=float)     # (33,2) normalized
                vis = np.array([lm.visibility for lm in lms], dtype=float)   # (33,)

                pts_used = pts[KEEP]
                vis_used = vis[KEEP]
                valid = vis_used >= VIS_THR

                # centroid (use torso+legs only)
                if np.any(valid):
                    centroid = np.mean(pts_used[valid], axis=0)
                else:
                    centroid = np.mean(pts_used, axis=0)

                # shoulder/hip midpoints
                shoulder_mid = (pts[L_SHOULDER] + pts[R_SHOULDER]) / 2.0
                hip_mid = (pts[L_HIP] + pts[R_HIP]) / 2.0

                theta = trunk_angle_deg(shoulder_mid, hip_mid)

                # WHR using torso+legs
                whr = compute_whr(pts_used[valid] if np.any(valid) else pts_used)

                # hip y + bbox height (collapse cues)
                hip_y = float(hip_mid[1])
                bbox_h = float(pts_used[:, 1].max() - pts_used[:, 1].min())

                # centroid displacement
                if prev_centroid is None:
                    Gt = 0.0
                else:
                    Gt = float(np.linalg.norm(centroid - prev_centroid))
                prev_centroid = centroid

                sigmaG2 = rv.update(Gt)

                # improved stage label
                stage = infer_stage(theta, Gt, sigmaG2, hip_y, bbox_h)

                # draw skeleton (still shows full pose; computation ignores face)
                mp_draw.draw_landmarks(frame, result.pose_landmarks, mp_pose.POSE_CONNECTIONS)

            # Overlay text
            text1 = f"Stage: {stage}"
            text2 = f"theta={theta:.1f}  Gt={Gt:.4f}  sigmaG2={sigmaG2:.6f}"
            cv2.putText(frame, text1, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
            cv2.putText(frame, text2, (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

            # Save row
            rows.append({
                "frame_idx": frame_idx,
                "kept_idx": kept_idx,
                "time_s": kept_idx / fps,
                "theta_deg": theta,
                "WHR": whr,
                "Gt": Gt,
                "sigmaG2_w10": sigmaG2,
                "hip_y": hip_y,
                "bbox_h": bbox_h,
                "stage_pred": stage,
            })

            # Output video + window
            if out_video is not None:
                out_video.write(frame)

            if SHOW_LIVE_WINDOW:
                cv2.imshow("Live Pose + Features", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

    cap.release()
    if out_video is not None:
        out_video.release()
    cv2.destroyAllWindows()

    # Save CSV
    df = pd.DataFrame(rows)
    csv_path = OUT_DIR / "features.csv"
    df.to_csv(csv_path, index=False)
    print(f"[OK] Saved CSV: {csv_path}")

    # Plots
    def save_plot(y, title, fname):
        plt.figure()
        plt.plot(df["kept_idx"], df[y])
        plt.title(title)
        plt.xlabel("frame (processed)")
        plt.ylabel(y)
        plt.tight_layout()
        plt.savefig(OUT_DIR / fname)
        plt.close()

    save_plot("theta_deg", "Trunk Deflection Angle vs Frame", "theta.png")
    save_plot("Gt", "Gradient Magnitude vs Frame", "Gt.png")
    save_plot("sigmaG2_w10", "Gradient Variance (w=10) vs Frame", "sigmaG2.png")
    print(f"[OK] Saved plots in: {OUT_DIR}")

    if SAVE_ANNOTATED_VIDEO:
        print(f"[OK] Saved annotated video: {OUT_DIR / 'annotated.mp4'}")


if __name__ == "__main__":
    main()
