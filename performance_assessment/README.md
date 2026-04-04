# FallSight Performance Assessment

## What was measured

- Pose extraction time
- Feature computation time
- BiLSTM inference time
- Post-processing time
- End-to-end latency
- Effective processing rate (FPS)

## Method

- Input directory: `C:\Users\Princess Acnam\OneDrive\Documents\GitHub\fall-cycle\full-cctv\clips`
- Output directory: `C:\Users\Princess Acnam\OneDrive\Documents\GitHub\fall-cycle\performance_assessment`
- Videos processed: 17
- Runs per video: 5
- Warm-up runs excluded from summary: yes
- Successful measured runs: 68
- Failed runs: 0
- FPS formula: `total_frames / (end_to_end_ms / 1000)`
- Total frames come from the backend video metadata when available.
- Ground-truth phase labels: `C:\Users\Princess Acnam\OneDrive\Documents\GitHub\fall-cycle\full-cctv\clip_phase_labels.csv`

## Summary Means

- `pose_extraction`: 11827.0771 ms
- `feature_computation`: 8.1309 ms
- `bilstm_inference`: 170.1687 ms
- `post_processing`: 125.4416 ms
- `end_to_end_latency`: 12135.1858 ms
- `effective_processing_rate`: 19.4314 frames/sec

## Label Comparison

- Ground truth is expanded from the frame ranges in `clip_phase_labels.csv`.
- Predicted labels are reconstructed per frame from the model timeline output.
- Frames without ground-truth labels are excluded from accuracy.
- `frame_accuracy`: 0.5590 ratio
- `labeled_frames`: 224.9412 frames
- `matched_frames`: 121.1176 frames

## Environment

- Generated at: 2026-03-17 03:10:46 UTC
- Platform: Windows-11-10.0.26200-SP0
- Python: 3.13.3
- Processor: AMD64 Family 23 Model 104 Stepping 1, AuthenticAMD
- Machine: AMD64

## Files

- `timing_results.csv`: raw per-run timing rows
- `timing_summary.csv`: mean timing metrics across included runs
- `label_comparison.csv`: per-run predicted vs. ground-truth label agreement
- `label_comparison_summary.csv`: mean label comparison metrics across included runs
