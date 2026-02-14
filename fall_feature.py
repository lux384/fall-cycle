# fall_feature.py
# PART 2.5 — Feature Computation (Step 7 & Step 8)

import numpy as np
import math
from collections import deque
from typing import Optional

# OpenPose BODY_25 indices (common convention)
RSHOULDER, LSHOULDER = 2, 5
RHIP, LHIP = 8, 11


def compute_centroid(kpts_norm: np.ndarray, conf: Optional[np.ndarray] = None, conf_thr: float = 0.1):
    """
    Step 7 — Centroid (c)
    Returns centroid of normalized joints.
    If conf is provided, uses only joints with conf >= conf_thr.
    """
    if conf is None:
        return np.mean(kpts_norm, axis=0)

    valid = conf >= conf_thr
    if np.any(valid):
        return np.mean(kpts_norm[valid], axis=0)

    return np.mean(kpts_norm, axis=0)  # fallback


def compute_trunk_angle_deg(kpts_norm: np.ndarray) -> float:
    """
    Step 7 — Trunk Deflection Angle (θ)
    Uses midpoint of shoulders and midpoint of hips.
    Angle is measured relative to the vertical axis (in degrees).
    """
    shoulder_mid = (kpts_norm[RSHOULDER] + kpts_norm[LSHOULDER]) / 2.0
    hip_mid = (kpts_norm[RHIP] + kpts_norm[LHIP]) / 2.0

    dx = float(shoulder_mid[0] - hip_mid[0])
    dy = float(shoulder_mid[1] - hip_mid[1])

    # angle from vertical axis: atan2(dx, dy)
    theta = abs(math.degrees(math.atan2(dx, dy)))
    return float(theta)


def compute_whr(kpts_norm: np.ndarray) -> float:
    """
    Step 7 — Width–Height Ratio (WHR)
    WHR = (x_max - x_min) / (y_max - y_min)
    """
    width = float(kpts_norm[:, 0].max() - kpts_norm[:, 0].min())
    height = float(kpts_norm[:, 1].max() - kpts_norm[:, 1].min())
    return (width / height) if height > 1e-9 else 0.0


def compute_gradient_magnitude(prev_centroid: Optional[np.ndarray], curr_centroid: np.ndarray) -> float:
    """
    Step 8 — Gradient Magnitude (G_t)
    Euclidean distance between consecutive centroids.
    """
    if prev_centroid is None:
        return 0.0
    return float(np.linalg.norm(curr_centroid - prev_centroid))


class RollingVariance:
    """
    Step 8 — Gradient Variance (σ²_G)
    Rolling variance over last N gradient values (windowed).
    """
    def __init__(self, window_size: int = 10):
        self.window_size = window_size
        self.buf = deque(maxlen=window_size)

    def update(self, value: float) -> float:
        self.buf.append(value)
        if len(self.buf) < 2:
            return 0.0
        return float(np.var(np.array(self.buf), ddof=0))


# -------------------------
# QUICK USAGE EXAMPLE
# -------------------------
if __name__ == "__main__":
    # Example inputs (replace with your real ones)
    # kpts_norm: (25,2), conf: (25,)
    kpts_norm = np.random.rand(25, 2)
    conf = np.random.rand(25)

    prev_centroid = None
    rv = RollingVariance(window_size=10)

    # Per-frame feature computation
    c = compute_centroid(kpts_norm, conf, conf_thr=0.1)
    theta = compute_trunk_angle_deg(kpts_norm)
    ratio = compute_whr(kpts_norm)

    Gt = compute_gradient_magnitude(prev_centroid, c)
    sigmaG2 = rv.update(Gt)

    print("Centroid:", c)
    print("Theta (deg):", theta)
    print("WHR:", ratio)
    print("Gt:", Gt)
    print("sigmaG2 (rolling var):", sigmaG2)
