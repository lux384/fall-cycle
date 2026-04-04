# FallSight Performance Assessment

## What was measured

- Pose extraction time
- Feature computation time
- BiLSTM inference time
- Post-processing time
- End-to-end latency
- Effective processing rate (FPS)

## Method

- Input directory: `C:\Users\Princess Acnam\OneDrive\Documents\GitHub\fall-cycle\backend\tmp`
- Output directory: `C:\Users\Princess Acnam\OneDrive\Documents\GitHub\fall-cycle\performance_assessment_smoke`
- Videos processed: 4
- Runs per video: 1
- Warm-up runs excluded from summary: no
- Successful measured runs: 4
- Failed runs: 0
- FPS formula: `total_frames / (end_to_end_ms / 1000)`
- Total frames come from the backend video metadata when available.

## Summary Means

- `pose_extraction`: 5978.1225 ms
- `feature_computation`: 25.1703 ms
- `bilstm_inference`: 809.0320 ms
- `post_processing`: 106.9223 ms
- `end_to_end_latency`: 6927.8913 ms
- `effective_processing_rate`: 13.3578 frames/sec

## Environment

- Generated at: 2026-03-17 02:24:22 UTC
- Platform: Windows-11-10.0.26200-SP0
- Python: 3.13.3
- Processor: AMD64 Family 23 Model 104 Stepping 1, AuthenticAMD
- Machine: AMD64

## Files

- `timing_results.csv`: raw per-run timing rows
- `timing_summary.csv`: mean timing metrics across included runs
