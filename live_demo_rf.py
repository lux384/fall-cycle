import cv2
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from collections import deque
from pathlib import Path
from datetime import datetime
import joblib
import mediapipe as mp

# ---------------------------
# CONFIG
# ---------------------------
VIDEO_PATH = "FWFFM1.mp4"
MODEL_PATH = "rf_model.joblib"   # from rf_train_eval.py

SHOW_LIVE_WINDOW = True
SAVE_ANNOTATED_VIDEO = True

VIS_THR = 0.50
VAR_WINDOW = 10
FRAME_STRIDE = 1

# indices
L_SHOULDER = 11
R_SHOULDER = 12
L_HIP = 23
R_HIP = 24

# Use torso+legs only (ignore face)
KEEP = [
    11, 12, 13, 14, 15, 16,
    23, 24, 25, 26, 27, 28,
    29, 30, 31, 32
]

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
    dx = float(shoulder_mid[0] - hip_mid[0])
    dy = float(shoulder_mid[1] - hip_mid[1])
    ang = np.degrees(np.arctan2(dx, dy))
    return float(abs(ang))


def compute_whr(points_xy: np.ndarray) -> float:
    w = float(points_xy[:, 0].max() - points_xy[:, 0].min())
    h = float(points_xy[:, 1].max() - points_xy[:, 1].min())
    return (w / h) if h > 1e-9 else 0.0


def save_line_plot(df: pd.DataFrame, xcol: str, ycol: str, title: str, outpath: Path):
    plt.figure()
    plt.plot(df[xcol], df[ycol])
    plt.title(title)
    plt.xlabel(xcol)
    plt.ylabel(ycol)
    plt.tight_layout()
    plt.savefig(outpath)
    plt.close()


def save_stage_timeline(df: pd.DataFrame, xcol: str, stage_col: str, outpath: Path):
    """
    FIXED:
    - normalize labels (strip + upper) so mapping matches even if model outputs "Normal", "Fall ", etc.
    - use step plot for clearer stage transitions
    """
    stage_order = ["NO_POSE", "NORMAL", "ABNORMAL", "FALL"]
    mapping = {s: i for i, s in enumerate(stage_order)}

    stage_clean = df[stage_col].astype(str).str.strip().str.upper()
    y = stage_clean.map(lambda s: mapping.get(s, 0)).astype(int)

    plt.figure()
    plt.step(df[xcol], y, where="post")
    plt.yticks(list(mapping.values()), list(mapping.keys()))
    plt.title("Stage Timeline")
    plt.xlabel(xcol)
    plt.ylabel("stage")
    plt.tight_layout()
    plt.savefig(outpath)
    plt.close()


def main():
    # Timestamped run folder
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    OUT_DIR = Path("live_rf_runs") / run_id
    PLOTS_DIR = OUT_DIR / "plots"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)

    # Load model bundle
    bundle = joblib.load(MODEL_PATH)
    clf = bundle["model"]
    le = bundle["label_encoder"]
    feature_cols = bundle["feature_cols"]

    cap = cv2.VideoCapture(VIDEO_PATH)
    if not cap.isOpened():
        raise FileNotFoundError(f"Cannot open video: {VIDEO_PATH}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    out_video = None
    if SAVE_ANNOTATED_VIDEO:
        out_path = str(OUT_DIR / "annotated_rf.mp4")
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        out_video = cv2.VideoWriter(out_path, fourcc, fps, (width, height))

    rv = RollingVariance(window=VAR_WINDOW)
    prev_centroid = None

    rows = []
    frame_idx = -1
    kept_idx = -1

    with mp_pose.Pose(
        static_image_mode=False,
        model_complexity=2,
        enable_segmentation=False,
        min_detection_confidence=0.3,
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

            # defaults
            theta = 0.0
            whr = 0.0
            Gt = 0.0
            sigmaG2 = 0.0
            stage = "NO_POSE"
            mean_conf = 0.0

            if result.pose_landmarks:
                lms = result.pose_landmarks.landmark
                pts = np.array([[lm.x, lm.y] for lm in lms], dtype=float)
                vis = np.array([lm.visibility for lm in lms], dtype=float)

                pts_used = pts[KEEP]
                vis_used = vis[KEEP]
                valid = vis_used >= VIS_THR

                mean_conf = float(np.mean(vis_used))

                # centroid
                if np.any(valid):
                    centroid = np.mean(pts_used[valid], axis=0)
                else:
                    centroid = np.mean(pts_used, axis=0)

                # trunk
                shoulder_mid = (pts[L_SHOULDER] + pts[R_SHOULDER]) / 2.0
                hip_mid = (pts[L_HIP] + pts[R_HIP]) / 2.0
                theta = trunk_angle_deg(shoulder_mid, hip_mid)

                # WHR
                whr = compute_whr(pts_used[valid] if np.any(valid) else pts_used)

                # motion
                if prev_centroid is None:
                    Gt = 0.0
                else:
                    Gt = float(np.linalg.norm(centroid - prev_centroid))
                prev_centroid = centroid

                sigmaG2 = rv.update(Gt)

                # Predict stage with RF
                feats = {
                    "theta_deg": theta,
                    "WHR": whr,
                    "Gt": Gt,
                    "sigmaG2_w10": sigmaG2,
                    "mean_conf": mean_conf,
                }
                X = pd.DataFrame([feats])[feature_cols]
                pred = clf.predict(X)[0]
                stage = le.inverse_transform([pred])[0]

            # normalize stage for saving + plotting
            stage = str(stage).strip().upper()

            # overlay
            cv2.putText(frame, f"Stage: {stage}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
            cv2.putText(frame, f"theta={theta:.1f}  Gt={Gt:.4f}  sigmaG2={sigmaG2:.6f}",
                        (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

            # draw skeleton last (optional) - keep inside overlay, your choice
            if result.pose_landmarks:
                mp_draw.draw_landmarks(frame, result.pose_landmarks, mp_pose.POSE_CONNECTIONS)

            rows.append({
                "frame_idx": frame_idx,
                "kept_idx": kept_idx,
                "time_s": kept_idx / fps,
                "theta_deg": theta,
                "WHR": whr,
                "Gt": Gt,
                "sigmaG2_w10": sigmaG2,
                "mean_conf": mean_conf,
                "stage_pred": stage,
            })

            if out_video is not None:
                out_video.write(frame)

            if SHOW_LIVE_WINDOW:
                cv2.imshow("Live Pose + RF Stage", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

    cap.release()
    if out_video is not None:
        out_video.release()
    cv2.destroyAllWindows()

    # Save CSV
    df = pd.DataFrame(rows)
    csv_path = OUT_DIR / "features_rf.csv"
    df.to_csv(csv_path, index=False)
    print(f"[OK] Saved CSV: {csv_path}")

    # Save plots
    save_line_plot(df, "kept_idx", "Gt", "Gradient Magnitude (Gt) vs Frame", PLOTS_DIR / "Gt.png")
    save_line_plot(df, "kept_idx", "sigmaG2_w10", "Gradient Variance (w=10) vs Frame", PLOTS_DIR / "sigmaG2.png")
    save_line_plot(df, "kept_idx", "theta_deg", "Trunk Deflection Angle (deg) vs Frame", PLOTS_DIR / "theta.png")
    save_line_plot(df, "kept_idx", "WHR", "Width–Height Ratio (WHR) vs Frame", PLOTS_DIR / "WHR.png")
    save_stage_timeline(df, "kept_idx", "stage_pred", PLOTS_DIR / "stage_timeline.png")

    print(f"[OK] Saved plots in: {PLOTS_DIR}")

    if SAVE_ANNOTATED_VIDEO:
        print(f"[OK] Saved annotated video: {OUT_DIR / 'annotated_rf.mp4'}")

    print(f"[DONE] Run folder: {OUT_DIR}")


if __name__ == "__main__":
    main()
