import os
import re
from pathlib import Path

import numpy as np
import pandas as pd
import cv2

# Step 5-6 (extract + normalize)
from fall_extract import load_openpose_keypoints_2d, normalize_keypoints

# Step 7-8 (features)
from fall_feature import (
    compute_centroid,
    compute_trunk_angle_deg,
    compute_whr,
    compute_gradient_magnitude,
    RollingVariance
)

ROOT = Path(".")  # current folder: Pre-VFall
SEQ = "FWFFM1"

# Map dataset folders to labels
CLASSES = [
    ("Normal",  f"{SEQ}-Normal",   f"{SEQ}-Normal-json"),
    ("Abnormal",f"{SEQ}-Abnormal", f"{SEQ}-Abnormal-json"),
    ("Fall",    f"{SEQ}-Fall",     f"{SEQ}-Fall-json"),
]

def extract_frame_id(name: str):
    """
    Matches: _FWFFM1_398.jpg and _FWFFM1_398_keypoints.json
    Returns frame id = 398
    """
    m = re.search(r"_(\d+)(?:_keypoints)?\.(?:jpg|jpeg|png|json)$", name, flags=re.IGNORECASE)
    return int(m.group(1)) if m else None

def build_maps(img_dir: Path, json_dir: Path):
    imgs = {}
    jsons = {}

    for p in img_dir.iterdir():
        if p.suffix.lower() in [".jpg", ".jpeg", ".png"]:
            fid = extract_frame_id(p.name)
            if fid is not None:
                imgs[fid] = p

    for p in json_dir.iterdir():
        if p.suffix.lower() == ".json":
            fid = extract_frame_id(p.name)
            if fid is not None:
                jsons[fid] = p

    frame_ids = sorted(set(imgs.keys()) & set(jsons.keys()))
    return frame_ids, imgs, jsons

def process_class(label: str, img_folder: str, json_folder: str):
    img_dir = ROOT / img_folder
    json_dir = ROOT / json_folder

    if not img_dir.exists() or not json_dir.exists():
        raise FileNotFoundError(f"Missing folder(s): {img_dir} or {json_dir}")

    frame_ids, imgs, jsons = build_maps(img_dir, json_dir)
    if not frame_ids:
        raise RuntimeError(f"No matching image-json pairs found for {label}")

    rows = []
    prev_centroid = None
    rv = RollingVariance(window_size=10)  # σ²G over last 10 Gt values

    for fid in frame_ids:
        img_path = imgs[fid]
        json_path = jsons[fid]

        # Load image to get width/height for normalization
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        h, w = img.shape[:2]

        # Step 5: load keypoints
        kpts_xy, conf = load_openpose_keypoints_2d(str(json_path))

        # Step 6: normalize keypoints
        kpts_norm = normalize_keypoints(kpts_xy, w, h)

        # Step 7: geometric features
        c = compute_centroid(kpts_norm, conf, conf_thr=0.1)
        theta = compute_trunk_angle_deg(kpts_norm)
        ratio = compute_whr(kpts_norm)

        # Step 8: motion features
        Gt = compute_gradient_magnitude(prev_centroid, c)
        sigmaG2 = rv.update(Gt)

        rows.append({
            "sequence": SEQ,
            "stage": label,
            "frame_id": fid,
            "img_path": str(img_path),
            "json_path": str(json_path),
            "width": w,
            "height": h,
            "centroid_x": float(c[0]),
            "centroid_y": float(c[1]),
            "theta_deg": float(theta),
            "WHR": float(ratio),
            "Gt": float(Gt),
            "sigmaG2_w10": float(sigmaG2),
            "mean_conf": float(np.mean(conf)),
        })

        prev_centroid = c

    return pd.DataFrame(rows)

def main():
    all_df = []
    for label, img_folder, json_folder in CLASSES:
        df = process_class(label, img_folder, json_folder)
        all_df.append(df)

    out = pd.concat(all_df, ignore_index=True).sort_values(["stage", "frame_id"])
    out_path = ROOT / f"{SEQ}_features.csv"
    out.to_csv(out_path, index=False)
    print(f"[OK] Saved: {out_path}")
    print(out.head(10).to_string(index=False))

if __name__ == "__main__":
    main()
