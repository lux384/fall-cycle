# PART 2.4 — Data Parsing and Preprocessing
# Step 5: Load OpenPose Keypoints
# Step 6: Keypoint Normalization

import json
import numpy as np
import cv2

def load_openpose_keypoints_2d(json_path: str):
    """
    Step 5 — Load OpenPose Keypoints

    Reads an OpenPose JSON file and extracts pose_keypoints_2d.
    Output:
      - kpts_xy: (25, 2) NumPy array of (x, y) pixel coordinates
      - conf:    (25,)   NumPy array of confidence scores
    If no person is detected, returns zeros.
    """
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    people = data.get("people", [])
    if not people:
        # No detected person
        return np.zeros((25, 2), dtype=float), np.zeros((25,), dtype=float)

    kp = people[0].get("pose_keypoints_2d", [])
    if not kp:
        # Missing keypoints
        return np.zeros((25, 2), dtype=float), np.zeros((25,), dtype=float)

    # pose_keypoints_2d is [x1,y1,c1,x2,y2,c2,...] => reshape to (25, 3)
    arr = np.array(kp, dtype=float).reshape(-1, 3)  # (25,3)
    kpts_xy = arr[:, :2]  # (25,2) -> x,y
    conf = arr[:, 2]      # (25,)  -> confidence

    return kpts_xy, conf


def normalize_keypoints(kpts_xy: np.ndarray, frame_width: int, frame_height: int):
    """
    Step 6 — Keypoint Normalization

    Normalizes pixel coordinates into [0,1] space:
      x' = x / frame_width
      y' = y / frame_height

    Input:
      - kpts_xy: (25,2) array in pixel coords
      - frame_width, frame_height: image dimensions

    Output:
      - kpts_norm: (25,2) normalized coords
    """
    kpts_norm = kpts_xy.astype(float).copy()

    if frame_width <= 0 or frame_height <= 0:
        raise ValueError("Invalid frame dimensions for normalization.")

    kpts_norm[:, 0] = kpts_norm[:, 0] / frame_width
    kpts_norm[:, 1] = kpts_norm[:, 1] / frame_height

    return kpts_norm


# -------------------------
# QUICK TEST (optional)
# -------------------------
if __name__ == "__main__":
    # Example paths (edit these)
    img_path = "FWFFM1-Abnormal/_FWFFM1_398.jpg"
    json_path = "FWFFM1-Abnormal-json/_FWFFM1_398_keypoints.json"

    # Read image to get width/height (needed for normalization)
    img = cv2.imread(img_path)
    if img is None:
        raise FileNotFoundError(f"Image not found or unreadable: {img_path}")
    h, w = img.shape[:2]

    # Load + normalize
    kpts_xy, conf = load_openpose_keypoints_2d(json_path)
    kpts_norm = normalize_keypoints(kpts_xy, w, h)

    print("Pixel keypoints shape:", kpts_xy.shape)      # (25,2)
    print("Confidence shape:", conf.shape)              # (25,)
    print("First 3 pixel kpts:\n", kpts_xy[:3])
    print("First 3 normalized kpts:\n", kpts_norm[:3])
    print("Mean confidence:", float(np.mean(conf)))
