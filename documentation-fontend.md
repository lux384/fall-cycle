## 1. Project Overview

The frontend is a single-page React app for local fall-event review. It currently handles:

- Video file selection (drag/drop or file picker)
- Local video preview
- Simulated processing state
- Results UI (stage cards, stage timeline, graph panels, stage overlay)

Backend is expected to provide:

- Video upload handling
- Inference execution
- Stage segmentation output
- Instability scoring
- Time-series features for graph rendering

Current frontend flow:

1. Upload video
2. Show local preview
3. Click `Process Video`
4. Simulated processing overlay runs (`~2.2s`)
5. Results view opens
6. Video playback drives stage highlight + instability display
7. Graphs + timeline support review/seek

Current backend status: frontend is mocked/simulated. No real API calls exist yet.  
Key references: [App.jsx](C:/Users/Princess%20Acnam/OneDrive/Documents/GitHub/fall-cycle/app/web/src/App.jsx), [FallChart.jsx](C:/Users/Princess%20Acnam/OneDrive/Documents/GitHub/fall-cycle/app/web/src/components/FallChart.jsx), [mockData.js](C:/Users/Princess%20Acnam/OneDrive/Documents/GitHub/fall-cycle/app/web/src/mockData.js).

## 2. Tech Stack

- Framework: React 18 + Vite 5
- Styling: Tailwind CSS + custom CSS variables/animations in `src/index.css`
- State management: React local state in top-level `App` + prop drilling
- Charting: Recharts (`AreaChart`, `ReferenceLine`, `ReferenceArea`)
- File handling:
  - Accepts `mp4`, `avi`, `mov`, `webm`
  - Uses `URL.createObjectURL(file)` for local preview
  - Revokes object URL on cleanup/reset
- Third-party libraries:
  - `react`, `react-dom`
  - `recharts`
  - `jspdf`, `jspdf-autotable` (installed but currently unused in shown components)

## 3. Local Development Setup

Node requirement:

- Minimum: Node 18+
- Recommended: Node 20 LTS

Setup:

```bash
cd app/web
npm install
npm run dev
```

Default frontend URL (Vite): `http://localhost:5173`

Environment variables:

- Currently required: none
- Recommended for integration: `.env` with:
```bash
VITE_API_BASE_URL=http://localhost:8000
```

Expected backend base URL for localhost integration: `http://localhost:8000`

## 4. Folder Structure Explanation

Current actual structure under `app/web/src`:

- `App.jsx`: top-level orchestration (`mode`, selected file, stages, instability, timing)
- `main.jsx`: React bootstrap
- `index.css`: Tailwind directives + global theme/animations
- `stageConfig.js`: stage constants, labels, time formatting, helper functions
- `mockData.js`: generated mock feature timeline for charts
- `components/`: all UI components

`components/` key files:

- `UploadSection.jsx`: upload/drop zone, type validation, process button, processing overlay
- `ResultsView.jsx`: results layout, video player, timeline, phase filter, graphs
- `FallChart.jsx`: per-feature chart (currently reads from `mockData` directly)
- `SegmentedTimeline.jsx`: clickable stage segments + current-time indicator
- `VideoStageOverlay.jsx`: live stage + instability text on video
- `ClassificationCards.jsx`: Normal/Pre-Fall/Fall/Post-Fall cards
- `ProcessingOverlay.jsx`: visual processing state
- `Navbar.jsx`, `AboutPanel.jsx`: shell/navigation

Requested folders status:

- `/pages`: not present
- `/sections`: not present
- `/hooks`: not present
- `/utils`: not present
- `/assets` in `src`: not present (assets are in `public/`)

API handling files:

- None currently (`fetch`/`axios` not implemented).

## 5. Application Flow (Step-by-Step)

1. Upload video  
Handled by `UploadSection.jsx` via file input or drag-drop.

2. Preview generation  
`App.jsx` stores file and generates `videoSrc = URL.createObjectURL(file)`. Preview shown in `UploadSection.jsx`.

3. Processing state  
On `Process Video`, `App.jsx` switches `mode` to `processing`, animates step dots, waits fixed timer (`PROCESSING_TOTAL_MS = 2200`).

4. Display results  
After timer, `mode = results`; `ResultsView.jsx` renders.

5. Graph rendering  
`ResultsView.jsx` mounts 3 `FallChart` instances:
- `gradientMag`
- `gradientVar`
- `trunkDeflection`  
Currently data source is internal `mockData` in `FallChart.jsx`.

6. Stage classification display  
`ClassificationCards.jsx` uses active stage key from current playback time (`getStageByTime`).

7. Review controls  
- Native video controls (`<video controls>`)
- Stage timeline seek (`SegmentedTimeline.jsx`)
- Graph phase filter (`PhaseToggleBar.jsx`)
- Reset/new video button (`ResultsView` -> `onReset`)

## 6. Expected Backend API Contract

### 6.1 Upload Endpoint

- Method: `POST`
- Route: `/api/v1/upload`
- Content-Type: `multipart/form-data`
- Field name: `video` (type: binary file)

Example request:

```http
POST /api/v1/upload
Content-Type: multipart/form-data
FormData:
  video: <file>
```

Success response:

```json
{
  "status": "success",
  "run_id": "abc123"
}
```

Data types:

- `status`: string
- `run_id`: string (unique inference job ID)

### 6.2 Processing / Inference Endpoint

Recommended pattern (polling):

- Method: `GET`
- Route: `/api/v1/inference/{run_id}`
- Response includes job status + final payload when complete

In-progress response:

```json
{
  "status": "processing",
  "run_id": "abc123",
  "progress": 0.42
}
```

Completed response:

```json
{
  "status": "success",
  "run_id": "abc123",
  "stage": "Post-Fall",
  "instability": 0.64,
  "timeline": [
    { "key": "N", "label": "Normal", "start": 0.0, "end": 3.1 },
    { "key": "PF", "label": "Pre-Fall", "start": 3.1, "end": 5.6 },
    { "key": "F", "label": "Fall", "start": 5.6, "end": 7.5 },
    { "key": "PO", "label": "Post-Fall", "start": 7.5, "end": 10.2 }
  ],
  "instability_series": [
    { "t": 0.0, "value": 0.12 },
    { "t": 0.2, "value": 0.10 }
  ],
  "features": {
    "gradient_magnitude": [0.14, 0.16, 0.15],
    "gradient_variance": [0.11, 0.10, 0.12],
    "trunk_deflection": [4.2, 4.0, 5.1]
  },
  "time_index": [0.0, 0.2, 0.4],
  "units": {
    "gradient_magnitude": "normalized",
    "gradient_variance": "normalized",
    "trunk_deflection": "deg",
    "instability": "0-1"
  }
}
```

### 6.3 Error Handling Format

Use consistent error payload across endpoints:

```json
{
  "status": "error",
  "message": "Model inference failed"
}
```

Optional extension:

```json
{
  "status": "error",
  "code": "INFERENCE_FAILED",
  "message": "Model inference failed",
  "run_id": "abc123"
}
```

## 7. Frontend State Requirements for Integration

Current `App.jsx` state relevant to backend:

- `mode: 'upload' | 'processing' | 'results'`
- `file: File | null`
- `videoSrc: string | null`
- `stages: Array<{key,label,start,end}>`
- `instabilitySeries: Array<{t:number,value:number}>`
- `processingStep: number`
- `currentTime: number`
- `duration: number`

Components depending on backend-driven data:

- `ResultsView.jsx`: consumes `stages`, `instabilitySeries`, `currentTime`, `duration`
- `SegmentedTimeline.jsx`: depends on `stages` + `duration`
- `VideoStageOverlay.jsx`: depends on stage lookup + instability lookup
- `ClassificationCards.jsx`: stage highlighting via active key

Must update for real integration:

- Replace simulated timer logic in `handleProcess`
- Add upload + inference API calls
- Replace `setStages(DEFAULT_STAGES)` with backend `timeline`
- Replace `setInstabilitySeries(makeDummyInstabilitySeries(...))` with backend `instability_series`
- Refactor `FallChart.jsx` to receive feature data via props (remove direct `mockData` import)

Currently mocked:

- Stage segmentation
- Instability series
- Graph feature series
- Processing progression timing

## 8. Graph Data Format Requirements

Required structure for charts:

- Shared `time_index: number[]` (seconds)
- Feature arrays of equal length:
  - `gradient_magnitude: number[]`
  - `gradient_variance: number[]`
  - `trunk_deflection: number[]`

Constraints:

- All arrays must have same length `N`
- `time_index[i]` corresponds to each feature value at index `i`
- Strictly increasing time index
- Recommended sample interval: `0.1s` or `0.2s`
- No missing (`null`/`NaN`) values

Units:

- `gradient_magnitude`: normalized (0..1 or bounded float)
- `gradient_variance`: normalized
- `trunk_deflection`: degrees

Normalization:

- If model outputs raw unbounded scales, normalize server-side before response or provide explicit min/max metadata.

## 9. Video Processing Behavior

Thumbnail generation logic (current):

- No true thumbnail extraction.
- UI uses a muted `<video>` element with object URL; browser shows first available frame in preview area.

Processing overlay behavior:

- When processing starts, overlay blocks upload area and shows rotating step indicators.
- `processingStep` cycles every `700ms`.
- Completion currently triggered by fixed timeout (`2200ms`), not backend status.

Loading state handling:

- `isProcessing = mode === 'processing'`
- Disables input/remove/process actions while processing

UI transition triggers:

- `upload -> processing`: user clicks `Process Video`
- `processing -> results`: currently timeout completion
- `results -> upload`: reset/new video

## 10. Integration Checklist

- [ ] Upload endpoint connected (`multipart/form-data`, field `video`)
- [ ] Inference endpoint connected (run_id-based result fetch/poll)
- [ ] Remove mock stage/instability generation from `App.jsx`
- [ ] Refactor `FallChart.jsx` to accept backend feature data via props
- [ ] Loading states bound to real request lifecycle
- [ ] Error states tested (upload failure, inference failure, malformed response)
- [ ] Graph rendering validated (array lengths, units, scale)
- [ ] Timeline alignment verified against video duration and `time_index`

## 11. Known Limitations (Localhost Only)

- No authentication
- No persistent database
- No production build/deployment hardening
- No backend-managed file storage defined in frontend contract
- Assumes single local user/session
- No retry/backoff strategy implemented yet
- No API abstraction layer currently (direct integration still to be added)

## 12. Future Production Considerations (Optional)

- Configure strict CORS policy
- Move video storage to managed object storage
- Use async job queue/workers for inference
- Add authentication/authorization
- Introduce API versioning (`/api/v1/...`)
- Add observability (structured logs, metrics, tracing)
- Add response schema validation and typed client layer