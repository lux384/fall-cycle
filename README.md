# fall-cycle
thesis 2

## Video Processing Workflow
Use [`process_videos.py`](/c:/Users/Princess%20Acnam/OneDrive/Documents/GitHub/fall-cycle/process_videos.py) to batch-process clips in `sample-clips/`.

Dependencies:
- `opencv-python`
- `mediapipe`
- `numpy`
- `pandas`

Install:
```bash
pip install opencv-python mediapipe numpy pandas
```

Run:
```bash
python process_videos.py --blur
python process_videos.py --skeleton
python process_videos.py --all
```

Notes:
- Face blur outputs are written to `blurred-clips/`.
- Skeleton overlays are written to `skeleton-clips/`.
- Original files under `sample-clips/` are not modified.
