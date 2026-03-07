# Backend Setup

## 1. Install dependencies

```bash
pip install -r requirements.txt
```

Python used in this workspace is `3.13.x`. The pinned versions in `requirements.txt` were adjusted for this.

## 2. Ensure model artifacts exist

Expected files:

- `training/model/lstm_bilstm_scaler.pkl`
- `training/model/lstm_bilstm_model.keras`

If `.keras` is missing, the API still runs in fallback mode and returns heuristic stage timelines.

You can validate artifact presence quickly:

```bash
python -m backend.check_setup
```

## 3. Run the API

```bash
uvicorn backend.api.main:app --reload
```

## 4. Test endpoints

- `POST /api/v1/upload` (multipart field: `video`)
- `GET /api/v1/inference/{run_id}`
- `GET /health`
