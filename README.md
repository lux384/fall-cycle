# Fall Cycle

Prototype repository for the FallSight thesis workflow. The repo currently contains:

- `app/web/`: React + Vite frontend
- `backend/`: FastAPI API, pose/inference pipeline, and backend tests
- `training/`: training and dataset-prep scripts plus model artifacts
- media / assessment folders used for sample inputs and research outputs

## Run the backend

Install the current backend and test dependencies:

```bash
pip install -r requirements.txt
```

Start the API:

```bash
uvicorn backend.api.main:app --reload
```

The current backend routes are:

- `POST /api/v1/upload`
- `GET /api/v1/inference/{run_id}`
- `GET /health`

High-level flow:

1. Upload a `.mp4` or `.webm` file to `/api/v1/upload`
2. The backend stores local job metadata in SQLite under `backend/tmp/jobs.sqlite3`
3. Poll `/api/v1/inference/{run_id}` until `status` becomes `success`
4. The success payload contains compact default result data, while extra debug fields are available with `?include_debug=1`

Model loading now validates the feature schema against `training/model/manifest.json`. If artifacts are missing or incompatible, `/health` and inference metadata expose degraded status instead of silently claiming a healthy model path.

## Run the frontend

From `app/web/`:

```bash
npm install
npm run dev
```

Set `VITE_API_BASE_URL` if the API is not running on `http://localhost:8000`.

## Run backend tests

```bash
python -m pytest backend/tests -q
```

## Optional media processing helper

`process_videos.py` can still be used to generate blurred or skeletonized outputs from clips in `sample-clips/`:

```bash
python process_videos.py --blur
python process_videos.py --skeleton
python process_videos.py --all
```
