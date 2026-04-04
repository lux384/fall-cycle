# Backend

## Install

```bash
pip install -r requirements.txt
```

## Setup checks

Validate the expected model files quickly:

```bash
python -m backend.check_setup
```

The preferred healthy runtime path expects the sliding-window artifacts and manifest:

- `training/model/bilstm_sw_model.keras`
- `training/model/bilstm_sw_scaler.pkl`
- `training/model/bilstm_sw_class_map.json`
- `training/model/bilstm_sw_inference_config.json`
- `training/model/manifest.json`

If those files are missing or incompatible, the API exposes degraded status in `/health` and inference result metadata.

## Run the API

```bash
uvicorn backend.api.main:app --reload
```

Current routes:

- `POST /api/v1/upload`
- `GET /api/v1/inference/{run_id}`
- `GET /health`

Current behavior notes:

- accepted uploads: `.mp4`, `.webm`
- job metadata is stored locally in SQLite at `backend/tmp/jobs.sqlite3`
- upload files are stored under `backend/tmp/uploads/`
- successful inference responses are compact by default
- extra debug fields are available with `?include_debug=1`

## Run backend tests

```bash
python -m pytest backend/tests -q
```
