# Optimization and Refactor Report

## 1. Executive Summary

Overall codebase health is mixed. The system has a clear product direction and a reasonable top-level split between a React frontend, a FastAPI API, and a Python inference pipeline, but several high-impact issues are concentrated around the runtime path. The most important problem is that the live backend computes different features from the training pipeline, which puts model correctness, maintainability, and future tuning at risk. The second major theme is performance: checked-in assessment artifacts show end-to-end latency is dominated by pose extraction rather than model inference.

Top strengths:
- The runtime path is already separated into `app/web`, `backend/api`, and `backend/pipeline`, which gives a workable foundation for staged refactors.
- The frontend uses code splitting and some render controls (`lazy`, `memo`, `useDeferredValue`, `startTransition`) instead of rendering everything eagerly.
- The repository includes performance assessment scripts and checked-in benchmark summaries, which provides real evidence instead of guesswork.

Top weaknesses:
- Runtime and training feature engineering have drifted apart.
- The backend job model is in-memory, process-local, and unbounded.
- API contracts are inconsistent across frontend and backend.
- Large generated assets and temporary artifacts are tracked in the repository, creating major workflow drag.
- Testing, CI, and environment setup documentation are thin or stale.

Overall priority recommendation:
- Must-fix: unify runtime and training feature engineering, then stabilize the backend execution model and API contract before attempting deeper UI or model work.
- Should-fix: reduce payload size, tighten repo hygiene, and add basic verification tooling.
- Nice-to-have: simplify frontend state/render flow after the backend contract is stable.

## 2. System Overview

This repository appears to implement a fall-phase analysis system with three main runtime layers:

- Frontend: `app/web` is a Vite/React application that uploads a video, polls the backend, and renders raw video, a skeleton view, a stage timeline, and several feature charts.
- API layer: `backend/api/main.py` exposes `/api/v1/upload`, `/api/v1/inference/{run_id}`, and `/health`.
- Inference pipeline: `backend/pipeline/*` extracts pose landmarks, derives time-series features, runs a BiLSTM-based stage model, then post-processes outputs into timeline/chart payloads.

Supporting subsystems:
- Training/data scripts in `training/script` build pose CSVs, feature CSVs, and aggregated datasets.
- Assessment scripts in `scripts/run_performance_assessment.py` and checked-in outputs under `performance_assessment` benchmark runtime behavior and label agreement.
- Large media/data directories such as `full-cctv`, `blurred-clips`, `skeleton-clips`, and `backend/tmp` are present in the workspace and partly tracked by Git.

Observed runtime interaction flow:
- `app/web/src/App.jsx` uploads a selected video to `POST /api/v1/upload`.
- The frontend then polls `GET /api/v1/inference/{run_id}` every second for up to three minutes.
- `backend/api/main.py` stores uploaded files under `backend/tmp/uploads`, adds a FastAPI background task, and writes job state into the global `RUNS` dictionary from `backend/pipeline/schemas.py`.
- `backend/pipeline/runner.py` calls `pose.py`, `features.py`, `inference.py`, and `postprocess.py`, then returns a payload containing stage timeline, feature arrays, instability series, and debug data.

Important assumptions and uncertainties:
- Inference: the project is intended to use the checked-in BiLSTM artifacts under `training/model`, but the backend can silently fall back when artifacts are missing or TensorFlow fails to load. This is an inference from `backend/pipeline/inference.py`.
- Deployment: no CI/CD or deployment manifests were found, so operational assumptions below are based on local-development behavior only.
- Database: no database integration was found. State appears to be entirely process-local and file-backed.

## 3. Key Findings

### Finding 1: Runtime and training feature engineering are not the same system
- Severity: Critical
- Category: Architecture / Refactor
- Locations: `backend/pipeline/features.py`, `training/script/phase2_compute_features.py`, `backend/pipeline/inference.py`
- Problem: The live backend derives `theta_deg`, `whr`, `vc`, `mean_G`, and `sigma2G` differently from the training scripts. Runtime `whr` is shoulder-width divided by hip-width (`backend/pipeline/features.py:46`), while training `WHR` uses full-body bounding-box width over height (`training/script/phase2_compute_features.py:91`). Runtime `vc` is absolute vertical torso-center velocity (`backend/pipeline/features.py:50-51`), while training `vc` is full centroid movement magnitude (`training/script/phase2_compute_features.py:99`). Runtime uses rolling windows of 5 and 10 for `mean_G` and `sigma2G` (`backend/pipeline/features.py:73-74`), while training uses visibility masking, coordinate smoothing, and a 30-frame variance window (`training/script/phase2_compute_features.py:34-36`, `57`, `74`, `109`, `121`, `146-159`).
- Why it matters: Model artifacts are only trustworthy if inference-time features match training-time features. This drift can lower accuracy, make metrics hard to interpret, and cause future model work to optimize the wrong pipeline.
- Recommended improvement: Move shared feature engineering into one importable module used by both training and runtime. Version the feature schema alongside the model and scaler artifacts, and reject artifact loading when schema versions do not match.
- Expected impact: Highest impact on correctness, maintainability, and research reproducibility.
- Estimated effort: Medium

### Finding 2: Pose extraction is the dominant runtime bottleneck
- Severity: High
- Category: Performance
- Locations: `backend/pipeline/pose.py`, `backend/pipeline/runner.py`, `performance_assessment/timing_summary.csv`
- Problem: Checked-in benchmark data shows mean pose extraction time is `11827.08 ms` out of `12135.19 ms` total end-to-end latency, while feature computation is `8.13 ms` and BiLSTM inference is `170.17 ms` (`performance_assessment/timing_summary.csv`). The pipeline performs frame-by-frame MediaPipe processing in `backend/pipeline/pose.py`, and the rest of the backend is comparatively cheap.
- Why it matters: Optimization effort spent on charts, post-processing, or model math will deliver little user-visible benefit until pose extraction cost is reduced.
- Recommended improvement: Prioritize pose-stage optimizations first: reduce frame count more deliberately, make target FPS and resolution presets explicit per mode, cache extracted pose data when rerunning the same clip, and consider an offline or worker-based pose stage before synchronous API consumption.
- Expected impact: Largest reduction in user wait time and backend compute cost.
- Estimated effort: Medium

### Finding 3: Backend job orchestration is volatile and does not scale beyond a single process
- Severity: High
- Category: Architecture / Reliability
- Locations: `backend/api/main.py`, `backend/pipeline/schemas.py`
- Problem: Jobs are stored in the process-local `RUNS` dictionary (`backend/pipeline/schemas.py:17`) and created via FastAPI `BackgroundTasks` (`backend/api/main.py:8`, `79`, `97`). Uploaded files are copied into `backend/tmp/uploads` (`backend/api/main.py:16-17`, `89-93`), but there is no TTL cleanup, no queue depth control, no worker isolation, no retry model, and no persistence across restarts.
- Why it matters: A server restart loses job state, parallel uploads compete inside the web process, memory usage can grow without bounds, and long-running work can degrade API responsiveness.
- Recommended improvement: Separate transport from execution. Introduce a small job abstraction with persisted metadata, explicit lifecycle cleanup, and a worker boundary. Even a simple file-backed queue or SQLite-backed job table would be a meaningful improvement over global memory.
- Expected impact: Better reliability, clearer failure handling, and safer scaling for multiple users.
- Estimated effort: Medium

### Finding 4: The API contract is inconsistent and security defaults are too loose
- Severity: High
- Category: Security / Architecture
- Locations: `backend/api/main.py`, `app/web/src/videoSupport.js`, `app/web/src/App.jsx`
- Problem: The backend enables `allow_origins=["*"]` together with `allow_credentials=True` (`backend/api/main.py:22-23`), which is a poor default and often invalid in real deployments. The backend accepts `.avi` and `.mov` uploads (`backend/api/main.py:85`), while the frontend allows only `mp4` and `webm` (`app/web/src/videoSupport.js:6`, `19`, `23`, `34`). Error behavior is also inconsistent: some failures use `HTTPException`, while unsupported formats and unknown `run_id` return JSON `{status:"error"}` payloads with normal response flow (`backend/api/main.py:79-85`, `124`).
- Why it matters: Contract mismatches create confusing UX, brittle client code, and unnecessary support/debugging cost. Loose CORS defaults increase risk if the app is exposed outside local development.
- Recommended improvement: Define a single API contract for accepted formats, response status codes, and error shapes. Drive both frontend validation and backend validation from shared constants or a generated schema, and replace wildcard CORS with explicit allowed origins by environment.
- Expected impact: Stronger reliability, better security posture, and easier client/server integration.
- Estimated effort: Small

### Finding 5: Large generated and temporary artifacts are tracked in Git and dominating the repository
- Severity: High
- Category: DevEx / Maintainability
- Locations: repository root, `full-cctv`, `blurred-clips`, `skeleton-clips`, `backend/tmp`, `__pycache__`
- Problem: Git currently tracks roughly 3,934 generated or data-heavy files across directories such as `full-cctv`, `blurred-clips`, `skeleton-clips`, `performance_assessment`, `backend/tmp`, and `__pycache__`. Current local size signals are also substantial: `full-cctv` is about `1529.27 MB`, `skeleton-clips` about `149.30 MB`, `blurred-clips` about `134.49 MB`, and `backend/tmp` about `56.28 MB`. Only `app/web/.gitignore` exists; there is no root ignore policy.
- Why it matters: Large tracked binaries slow clones, merges, reviews, and backups. They also increase the odds of accidental conflicts, such as the currently conflicted `backend/pipeline/__pycache__/runner.cpython-313.pyc`.
- Recommended improvement: Add a root `.gitignore`, stop tracking temp/build/cache artifacts, move benchmark/media outputs to ignored directories or external storage, and document which datasets are canonical versus derived.
- Expected impact: Major improvement to developer workflow, repository health, and collaboration safety.
- Estimated effort: Small

### Finding 6: The inference payload is much larger than the primary UI path needs
- Severity: High
- Category: Performance / Architecture
- Locations: `backend/pipeline/postprocess.py`, `app/web/src/App.jsx`
- Problem: The backend serializes full feature arrays, instability series, stage probabilities, instability component arrays, and full pose landmark sequences into JSON (`backend/pipeline/postprocess.py:229-296`). The frontend polls until completion, then normalizes large arrays in the client (`app/web/src/App.jsx:112`, `201-231`). Debug payloads are bundled into the same main response instead of being optional.
- Why it matters: Larger payloads increase serialization cost, transfer time, browser memory pressure, and client normalization time. This will become more painful on longer videos or weaker devices.
- Recommended improvement: Split payloads by use case. Return a compact default inference response for the main results screen, and expose optional debug/detail endpoints or query flags for pose landmarks and per-frame probability arrays.
- Expected impact: Lower backend CPU, smaller network transfers, and smoother frontend rendering on longer clips.
- Estimated effort: Medium

### Finding 7: Frontend playback synchronization still does more work than necessary
- Severity: Medium
- Category: Performance / Maintainability
- Locations: `app/web/src/App.jsx`, `app/web/src/components/ResultsView.jsx`, `app/web/src/components/SkeletonCanvas.jsx`, `app/web/src/components/FallChart.jsx`
- Problem: The results screen publishes current time through both `requestAnimationFrame` and media events (`app/web/src/components/ResultsView.jsx:120-145`), then recomputes stage lookup, instability lookup, chart indicators, nearest-pose selection, and canvas drawing repeatedly. `App.jsx` also stores all major result arrays in one top-level component, so time changes can propagate broadly. `SkeletonCanvas.jsx` performs additional size measurement work (`54`, `83-96`) on top of the playback loop.
- Why it matters: The current approach is acceptable for small clips, but it will become increasingly expensive as payload size and visualization density grow.
- Recommended improvement: Isolate playback time from static result data, push expensive derived computations closer to the chart/canvas components, and consider publishing time at a fixed lower rate for non-video overlays.
- Expected impact: Moderate reduction in unnecessary rerenders and better responsiveness on low-power devices.
- Estimated effort: Medium

### Finding 8: Tooling, tests, and onboarding docs lag behind the actual system
- Severity: Medium
- Category: Testing / DevEx
- Locations: `app/web/package.json`, `README.md`, `requirements.txt`, repository root
- Problem: The frontend package defines only `dev`, `build`, and `preview` scripts (`app/web/package.json:6-9`), even though ESLint config exists. No automated frontend or backend tests were found. The root `README.md` still centers on `process_videos.py` (`README.md:4-25`) rather than the main app/API flow, and the root `requirements.txt` is not a real requirements manifest; it contains notes plus a reference to `extract_features_from_pose_csv`, which does not exist (`requirements.txt:3`, `8-10`).
- Why it matters: Weak verification and stale docs increase onboarding cost and make refactors riskier for a student or small-team environment.
- Recommended improvement: Add minimal lint/test entrypoints, create one authoritative setup document, and replace the root `requirements.txt` notes file with a real environment manifest or rename it to documentation.
- Expected impact: Better onboarding, safer refactors, and clearer developer expectations.
- Estimated effort: Small

## 4. Performance Optimization Opportunities

1. Reduce pose extraction cost before touching the rest of the stack.
   Evidence: `performance_assessment/timing_summary.csv` shows pose extraction is about 97 percent of total runtime.
   Recommendation: expose runtime profiles for "fast", "balanced", and "quality" pose extraction by controlling target FPS and maximum dimension in `backend/pipeline/pose.py`.

2. Make large debug payloads opt-in.
   Evidence: `backend/pipeline/postprocess.py:229-296` serializes multiple full-length arrays and pose landmarks by default.
   Recommendation: default `/api/v1/inference/{run_id}` to a compact payload and move debug artifacts behind a query flag or secondary endpoint.

3. Avoid repeated client-side normalization of large arrays in the main app component.
   Evidence: `app/web/src/App.jsx:112-231` normalizes timeline, instability, chart, and pose arrays in the same orchestration component that also owns upload state.
   Recommendation: normalize once per response in a dedicated adapter module and memoize static results separately from playback state.

4. Trim font and asset overhead.
   Evidence: local Poppins font assets are about `2.9 MB` in `app/web/public/fonts`, while `app/web/index.html:8-9` also loads Google Fonts for the same family.
   Recommendation: choose one font delivery strategy, subset the family to used weights, and stop shipping all 18 local `.ttf` variants unless offline packaging is required.

5. Simplify chart and playback updates for long clips.
   Evidence: `ResultsView.jsx` uses both media events and `requestAnimationFrame`, and `FallChart.jsx` rebuilds SVG models from arrays.
   Recommendation: lower non-essential update frequency, keep chart models stable while scrubbing, and consider precomputing chart geometry when data loads.

6. Cache expensive intermediate artifacts.
   Evidence: the pipeline repeatedly runs pose extraction and feature generation for each upload; no cache key or reused intermediate output was found.
   Recommendation: cache pose CSV or feature arrays by file hash and processing profile where practical.

## 5. Refactoring Opportunities

1. Unify feature engineering into a single shared module.
   Safe refactor path: extract one canonical feature-engineering library, adapt training scripts to call it first, then switch runtime to the same codepath under feature-parity tests.

2. Separate API orchestration from pipeline execution.
   Safe refactor path: keep current endpoints, but move upload validation, job-state transitions, storage concerns, and execution concerns into distinct services. This can happen behind the existing API surface.

3. Centralize API schema and validation rules.
   Safe refactor path: define shared request/response models and allowed upload types in one place, then consume them from both the backend and frontend adapter code.

4. Reduce `App.jsx` orchestration density.
   Safe refactor path: split upload flow, polling flow, and result normalization into hooks or service modules. Keep `App.jsx` as a screen coordinator rather than a transport/state transformer.

5. Version model artifacts together with feature schema.
   Safe refactor path: add a small manifest that records required features, preprocessing rules, and artifact versions, then validate it before model load.

6. Replace silent fallback behavior with explicit degraded-mode signaling.
   Safe refactor path: preserve fallback support, but surface it clearly in API responses and health checks instead of silently returning uniform probabilities or NaN-driven outputs.

7. Remove dead or stale UI code once the runtime contract is stable.
   Safe refactor path: confirm whether components such as `ProcessingView.jsx` and data such as `mockData.js` are still needed, then delete or repurpose them with a small cleanup PR.

## 6. Architecture Assessment

Separation of concerns:
- The top-level split is sensible, but boundaries are weaker inside each layer than they appear.
- Backend pipeline modules are reasonably separated by stage, yet API transport, file storage, job state, and execution are still coupled inside `backend/api/main.py`.
- Frontend view composition is modular, but the main state orchestration is centralized in `App.jsx`.

Modularity and dependency boundaries:
- Backend modules are importable and mostly linear, which is good.
- The most important missing boundary is between feature definition and model artifacts. The current model contract is implicit instead of enforced.
- Frontend/backend boundaries are weak because response shapes are inferred ad hoc from payload fields rather than from a shared schema.

Layering and configuration:
- `backend/pipeline/pose.py` is the strongest configuration example because it supports environment-based FPS and dimension tuning.
- Much of the rest of the system still relies on hardcoded constants, default paths, and implicit conventions.
- Configuration is not yet organized into environment-specific profiles for development, benchmarking, and production-like runs.

Extensibility:
- The current architecture is workable for a single-user or demo-scale system.
- It is not yet a good fit for multi-user, multi-worker, or production-like operation because execution is bound to web-process memory and local temp storage.

Architecture fit for current system size:
- For a thesis or small-team prototype, the architecture is understandable and pragmatic.
- For the next stage of growth, the system needs stronger contracts and less duplication more than it needs a full rewrite.

## 7. Reliability, Security, and Testing Risks

Reliability risks:
- Job state is lost on process restart because it lives in `RUNS`.
- `backend/pipeline/pose.py:263-264` keeps the pipeline alive with NaN landmarks after fallback failure, and `backend/pipeline/inference.py:169-178` can return uniform probabilities when the model is not ready. Those degraded modes are useful for survivability but risky when not surfaced clearly to the caller.
- Broad `except Exception` handling appears in multiple runtime and script paths, which reduces observability and can hide specific recovery opportunities.

Security risks:
- `backend/api/main.py:22-23` uses permissive CORS defaults.
- No upload size limits, auth controls, or explicit resource guards were found in the API.
- Temporary uploads are written to disk without visible cleanup or retention controls.

Testing risks:
- No automated unit, integration, or end-to-end tests were found for the runtime path.
- Performance assessment exists, but it validates throughput more than API correctness or frontend/backend compatibility.
- The most critical missing tests are feature-parity tests between training and runtime, API contract tests, and regression tests for timeline generation.

Most urgent must-fix items in this category:
- Surface degraded inference modes explicitly.
- Replace wildcard CORS defaults for non-local use.
- Add feature-parity and API contract tests before changing model-related logic.

## 8. Dependency and Tooling Review

Dependency overlap and bloat:
- The frontend ships both local Poppins assets and Google Fonts, which is unnecessary unless there is an explicit offline requirement.
- `jspdf`, `jspdf-autotable`, and `recharts` are meaningful dependencies, but there is no evidence of bundle-budget monitoring or dependency review.

Tooling gaps:
- `app/web/package.json` lacks `lint`, `test`, and analysis scripts even though ESLint config exists.
- No root-level `.gitignore` was found.
- No CI workflow files were found.
- The repository contains tracked generated outputs, temporary uploads, caches, and benchmark artifacts that should be managed outside the main source tree or behind clear ignore rules.

Documentation issues:
- The root README is not aligned to the current main system.
- The root `requirements.txt` is effectively documentation, not a Python dependency file.
- `backend/README.md` is closer to the live runtime, but the workspace still lacks one authoritative setup and troubleshooting guide.

Recommended tooling baseline:
- Add a root `.gitignore`.
- Add `npm run lint` and at least one frontend test command.
- Add a minimal backend test runner and a contract/parity test target.
- Add a small CI workflow for lint plus smoke tests.

## 9. Prioritized Action Plan

### Quick Wins

| Priority | Recommendation | Impact | Effort | Suggested Order |
| --- | --- | --- | --- | --- |
| P1 | Align accepted upload formats, error shapes, and status codes between `app/web` and `backend/api` | High | Small | 1 |
| P1 | Add a root `.gitignore` and stop tracking temp, cache, build, and derived media outputs | High | Small | 2 |
| P1 | Make debug-heavy inference payload fields optional by default | High | Small | 3 |
| P2 | Replace the root `requirements.txt` notes file with a real manifest or rename it into documentation | Medium | Small | 4 |
| P2 | Add `lint` and smoke-test scripts plus one minimal CI workflow | Medium | Small | 5 |

### Medium-Term Improvements

| Priority | Recommendation | Impact | Effort | Suggested Order |
| --- | --- | --- | --- | --- |
| P1 | Build one shared feature-engineering implementation used by both runtime and training | Critical | Medium | 1 |
| P1 | Introduce persisted job metadata, cleanup, and bounded execution instead of global in-memory `RUNS` | High | Medium | 2 |
| P1 | Add feature-parity tests and API contract tests before further model tuning | High | Medium | 3 |
| P2 | Split frontend upload/polling/result normalization into dedicated hooks or adapters | Medium | Medium | 4 |
| P2 | Surface degraded-mode signals in API responses and health checks | Medium | Medium | 5 |

### Larger Refactors

| Priority | Recommendation | Impact | Effort | Suggested Order |
| --- | --- | --- | --- | --- |
| P1 | Move pose extraction behind a worker or dedicated processing service/profile | High | Large | 1 |
| P1 | Version model artifacts together with feature schema and preprocessing manifest | High | Large | 2 |
| P2 | Introduce a compact summary API plus optional detail/debug endpoints | High | Large | 3 |
| P2 | Rework result rendering around stable precomputed chart models for longer clips | Medium | Large | 4 |

## 10. Suggested Refactor Roadmap

### Phase 1: Safe high-value cleanup
- Align frontend/backend upload rules and error contracts.
- Add root ignore rules and remove tracked temp/cache/build artifacts from source control.
- Make oversized debug payload fields optional.
- Repair documentation so setup instructions match the live app and API.
- Add minimal linting and smoke-test automation.

### Phase 2: Structural improvements
- Extract one shared feature-engineering module and add parity tests against current training outputs.
- Refactor the API into upload validation, job state, and execution services.
- Introduce persisted job metadata with cleanup and bounded concurrency.
- Split frontend orchestration into smaller hooks or modules.

### Phase 3: Deeper architectural changes
- Move pose extraction out of the request-serving process.
- Version model, scaler, and feature schema together and enforce compatibility at load time.
- Offer compact result responses by default with optional detail retrieval for debugging and research workflows.

## 11. Appendix: Notable Code Smells / File-Specific Notes

- `scripts/export_skeletal_videos.py:109` expects `extract_pose_dataframe(video_path)` to return two values, but the live function returns three. This script likely breaks in its current form.
- `app/web/index.html:8-9` loads Google Fonts while local Poppins files are also bundled under `app/web/public/fonts`.
- `app/web/src/components/AboutPanel.jsx` contains an encoding issue in the close button text (`Ã—`), which is small but user-visible.
- `app/web/src/components/ProcessingView.jsx` appears present but unused in the current runtime path.
- `backend/pipeline/postprocess.py` duplicates several feature names in the response (`trunk_deflection` and `theta_deg`, `gradient_magnitude` and `mean_G`, `gradient_variance` and `sigma2G`), which increases payload size and contract surface area.
- `backend/pipeline/pose.py:282-283` interpolates landmark gaps after frame skipping, which is pragmatic for continuity but should be explicitly documented because it changes the semantic meaning of "measured" versus "synthesized" frames.
- `performance_assessment/label_comparison_summary.csv` reports mean frame accuracy of about `0.559`, which reinforces that correctness work should take priority over cosmetic optimization.
