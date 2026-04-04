import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import FallClassificationCards from './components/ClassificationCards'
import Navbar from './components/Navbar'
import UploadPanel from './components/UploadSection'
import { DEFAULT_STAGES, getStageByTime, makeDummyInstabilitySeries, STAGE_CONFIG } from './stageConfig'
import {
  buildVideoDiagnosticPayload,
  getPreviewFailureMessage,
  getUnplayableVideoMessage,
  isBrowserPlayableVideo,
} from './videoSupport'

const AboutPanel = lazy(() => import('./components/AboutPanel'))
const ResultsView = lazy(() => import('./components/ResultsView'))

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
const POLL_INTERVAL_MS = 1000
const POLL_TIMEOUT_MS = 3 * 60 * 1000

const LABEL_TO_STAGE_KEY = {
  n: 'N',
  normalactivity: 'N',
  normal: 'N',
  pf: 'PF',
  prefall: 'PF',
  prefalling: 'PF',
  f: 'F',
  fall: 'F',
  po: 'PO',
  postfall: 'PO',
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function parseApiError(payload, fallbackMessage) {
  if (typeof payload?.error?.message === 'string' && payload.error.message.trim()) return payload.error.message
  if (typeof payload?.message === 'string' && payload.message.trim()) return payload.message
  return fallbackMessage
}

function getApiData(payload) {
  return payload && typeof payload === 'object' && payload.data && typeof payload.data === 'object'
    ? payload.data
    : null
}

function toFiniteNumber(value) {
  const num = Number(value)
  return Number.isFinite(num) ? num : null
}

function normalizeStageKey(rawKey, rawLabel) {
  const rawKeyText = typeof rawKey === 'string' ? rawKey.trim() : ''
  const rawLabelText = typeof rawLabel === 'string' ? rawLabel.trim() : ''

  const upperKey = rawKeyText.toUpperCase()
  if (upperKey && STAGE_CONFIG[upperKey]) return upperKey

  const normalizedKeyToken = rawKeyText.toLowerCase().replace(/[^a-z]/g, '')
  const normalizedLabelToken = rawLabelText.toLowerCase().replace(/[^a-z]/g, '')
  if (LABEL_TO_STAGE_KEY[normalizedKeyToken]) return LABEL_TO_STAGE_KEY[normalizedKeyToken]
  if (LABEL_TO_STAGE_KEY[normalizedLabelToken]) return LABEL_TO_STAGE_KEY[normalizedLabelToken]
  return null
}

function normalizeTimeline(timeline) {
  if (!Array.isArray(timeline)) return []
  const parsed = timeline
    .map((stage) => {
      const key = normalizeStageKey(stage?.key, stage?.label)
      const start = toFiniteNumber(stage?.start)
      const end = toFiniteNumber(stage?.end)
      if (!key || start == null || end == null || end < start) return null
      return { key, label: STAGE_CONFIG[key].label, start, end: end === start ? start + 0.001 : end }
    })
    .filter(Boolean)
    .sort((a, b) => a.start - b.start)
  return parsed.length ? parsed : []
}

function normalizeInstabilitySeries(instabilitySeries) {
  if (!Array.isArray(instabilitySeries)) return []
  return instabilitySeries
    .map((point) => {
      const t = toFiniteNumber(point?.t)
      const rawValue = toFiniteNumber(point?.value)
      if (t == null || rawValue == null) return null
      const asPercent = rawValue <= 1 ? rawValue * 100 : rawValue
      return { t, value: Math.max(0, Math.min(100, asPercent)) }
    })
    .filter(Boolean)
    .sort((a, b) => a.t - b.t)
}

function normalizeChartSeries(timeIndex, features) {
  if (!Array.isArray(timeIndex) || !features) return []
  const theta = Array.isArray(features.theta_deg) ? features.theta_deg : []
  const whr = Array.isArray(features.whr) ? features.whr : []
  const vc = Array.isArray(features.vc) ? features.vc : []
  const meanG = Array.isArray(features.mean_G) ? features.mean_G : []
  const sigma2G = Array.isArray(features.sigma2G) ? features.sigma2G : []

  const lengths = [timeIndex.length, theta.length, whr.length, vc.length, meanG.length, sigma2G.length]
  if (lengths.some((n) => n <= 0)) return []
  const sampleCount = Math.min(...lengths)
  if (sampleCount <= 0) return []

  const points = []
  for (let i = 0; i < sampleCount; i += 1) {
    const time = toFiniteNumber(timeIndex[i])
    const thetaDeg = toFiniteNumber(theta[i])
    const whrVal = toFiniteNumber(whr[i])
    const vcVal = toFiniteNumber(vc[i])
    const meanGVal = toFiniteNumber(meanG[i])
    const sigma2GVal = toFiniteNumber(sigma2G[i])
    if (time == null || thetaDeg == null || whrVal == null || vcVal == null || meanGVal == null || sigma2GVal == null) continue
    points.push({ time, thetaDeg, whr: whrVal, vc: vcVal, meanG: meanGVal, sigma2G: sigma2GVal })
  }
  return points.sort((a, b) => a.time - b.time)
}

function normalizePoseSeries(debugPayload) {
  const series = debugPayload?.pose_landmarks
  if (!Array.isArray(series)) return []
  return series
    .map((frame) => {
      const t = toFiniteNumber(frame?.t)
      const landmarks = Array.isArray(frame?.landmarks) ? frame.landmarks : null
      if (t == null || !landmarks) return null
      const parsed = landmarks.map((lm) => ({
        x: toFiniteNumber(lm?.x),
        y: toFiniteNumber(lm?.y),
        vis: toFiniteNumber(lm?.vis),
      }))
      return { t, landmarks: parsed }
    })
    .filter(Boolean)
    .sort((a, b) => a.t - b.t)
}

export default function App() {
  const [mode, setMode] = useState('upload')
  const [aboutOpen, setAboutOpen] = useState(false)
  const [file, setFile] = useState(null)
  const [videoSrc, setVideoSrc] = useState(null)
  const [videoPlaybackError, setVideoPlaybackError] = useState('')
  const [stages, setStages] = useState(DEFAULT_STAGES)
  const [instabilitySeries, setInstabilitySeries] = useState(makeDummyInstabilitySeries(11))
  const [chartSeries, setChartSeries] = useState([])
  const [poseSeries, setPoseSeries] = useState([])
  const [apiError, setApiError] = useState('')
  const [processingStep, setProcessingStep] = useState(0)
  const [currentTime, setCurrentTime] = useState(0)

  const processingIntervalRef = useRef(null)
  const activeProcessIdRef = useRef(0)
  const preview = useMemo(() => ({ file, src: videoSrc }), [file, videoSrc])
  const currentStage = useMemo(() => getStageByTime(stages, currentTime), [stages, currentTime])
  const handleCurrentTimeChange = useCallback((nextTime) => setCurrentTime(nextTime), [])
  const handleSeek = useCallback((targetTime) => setCurrentTime(targetTime), [])

  useEffect(() => {
    return () => {
      activeProcessIdRef.current += 1
      if (processingIntervalRef.current) clearInterval(processingIntervalRef.current)
      if (videoSrc) URL.revokeObjectURL(videoSrc)
    }
  }, [videoSrc])

  const handleVideoPreviewEvent = useCallback((surface, eventType, videoElement) => {
    const diagnostic = buildVideoDiagnosticPayload({
      file,
      previewUrl: videoSrc,
      surface,
      videoElement,
    })

    if (eventType === 'error') {
      console.error('[VIDEO PREVIEW]', { eventType, ...diagnostic })
      setVideoPlaybackError(getPreviewFailureMessage(diagnostic.error?.message || ''))
      return
    }

    console.info('[VIDEO PREVIEW]', { eventType, ...diagnostic })
  }, [file, videoSrc])

  const handleFileSelected = (selectedFile) => {
    activeProcessIdRef.current += 1
    if (videoSrc) URL.revokeObjectURL(videoSrc)
    if (!selectedFile) {
      setFile(null)
      setVideoSrc(null)
      setVideoPlaybackError('')
      setCurrentTime(0)
      setStages(DEFAULT_STAGES)
      setInstabilitySeries(makeDummyInstabilitySeries(11))
      setChartSeries([])
      setPoseSeries([])
      setApiError('')
      if (mode !== 'upload') setMode('upload')
      return
    }
    const nextVideoSrc = URL.createObjectURL(selectedFile)
    const browserPlayable = isBrowserPlayableVideo(selectedFile)
    console.info('[VIDEO PREVIEW]', {
      eventType: 'selected',
      fileName: selectedFile.name,
      mimeType: selectedFile.type || '(empty)',
      previewUrl: nextVideoSrc,
      browserPlayable,
    })
    setFile(selectedFile)
    setVideoSrc(nextVideoSrc)
    setVideoPlaybackError(browserPlayable ? '' : getUnplayableVideoMessage())
    setCurrentTime(0)
    setApiError('')
    if (mode === 'results') setMode('upload')
  }

  const handleProcess = async () => {
    if (!file || !videoSrc || mode === 'processing') return
    const totalStart = performance.now()
    const processId = Date.now()
    activeProcessIdRef.current = processId
    setApiError('')
    setMode('processing')
    setProcessingStep(0)
    if (processingIntervalRef.current) clearInterval(processingIntervalRef.current)
    processingIntervalRef.current = setInterval(() => {
      setProcessingStep((prev) => (prev + 1) % 3)
    }, 700)

    try {
      const uploadForm = new FormData()
      uploadForm.append('video', file)
      const uploadStart = performance.now()
      const uploadResponse = await fetch(`${API_BASE_URL}/api/v1/upload`, { method: 'POST', body: uploadForm })
      const uploadMs = performance.now() - uploadStart
      const uploadPayload = await uploadResponse.json().catch(() => ({}))
      if (!uploadResponse.ok || uploadPayload?.status === 'error') throw new Error(parseApiError(uploadPayload, 'Upload failed.'))
      const uploadData = getApiData(uploadPayload)
      const runId = uploadData?.run_id
      if (!runId) throw new Error('Upload succeeded but no run_id was returned.')

      const startedAt = Date.now()
      const pollStart = performance.now()
      let pollCount = 0
      let inferencePayload = null
      while (Date.now() - startedAt <= POLL_TIMEOUT_MS) {
        if (activeProcessIdRef.current !== processId) return
        pollCount += 1
        const inferenceResponse = await fetch(`${API_BASE_URL}/api/v1/inference/${encodeURIComponent(runId)}`)
        const payload = await inferenceResponse.json().catch(() => ({}))
        if (!inferenceResponse.ok) throw new Error(parseApiError(payload, 'Failed to fetch inference result.'))
        const inferenceData = getApiData(payload)
        if (payload?.status === 'success') {
          inferencePayload = inferenceData?.result || null
          break
        }
        if (payload?.status !== 'processing') throw new Error(parseApiError(payload, 'Model inference failed.'))
        await sleep(POLL_INTERVAL_MS)
      }
      if (!inferencePayload) throw new Error('Inference timed out. Please try again.')

      const normalizeStart = performance.now()
      const normalizedStages = normalizeTimeline(inferencePayload.timeline)
      const normalizedInstability = normalizeInstabilitySeries(inferencePayload.instability_series)
      const normalizedCharts = normalizeChartSeries(inferencePayload.time_index, inferencePayload.features)
      const normalizedPoseSeries = normalizePoseSeries(inferencePayload.debug)
      const normalizeMs = performance.now() - normalizeStart

      if (!normalizedStages.length || !normalizedInstability.length || !normalizedCharts.length) {
        throw new Error('Inference response was incomplete. Please rerun inference.')
      }

      setStages(normalizedStages)
      setInstabilitySeries(normalizedInstability)
      setChartSeries(normalizedCharts)
      setPoseSeries(normalizedPoseSeries)
      setMode('results')

      console.info('[FRONTEND TIMING]', {
        runId,
        uploadMs: Number(uploadMs.toFixed(2)),
        pollingWaitMs: Number((performance.now() - pollStart).toFixed(2)),
        normalizeMs: Number(normalizeMs.toFixed(2)),
        totalUserWaitMs: Number((performance.now() - totalStart).toFixed(2)),
        pollCount,
        backendDiagnostics: inferencePayload?.debug?.diagnostics || null,
        apiTiming: inferencePayload?.debug?.api_timing || null,
        resultMeta: inferencePayload?.meta || null,
      })
    } catch (error) {
      setApiError(error instanceof Error ? error.message : 'Unable to process video.')
      setMode('upload')
    } finally {
      if (processingIntervalRef.current) clearInterval(processingIntervalRef.current)
      setProcessingStep(0)
    }
  }

  const handleReset = () => {
    activeProcessIdRef.current += 1
    if (processingIntervalRef.current) clearInterval(processingIntervalRef.current)
    setMode('upload')
    setFile(null)
    if (videoSrc) URL.revokeObjectURL(videoSrc)
    setVideoSrc(null)
    setVideoPlaybackError('')
    setCurrentTime(0)
    setStages(DEFAULT_STAGES)
    setInstabilitySeries(makeDummyInstabilitySeries(11))
    setChartSeries([])
    setPoseSeries([])
    setApiError('')
  }

  return (
    <div className="min-h-screen bg-milkyway flex flex-col">
      <Navbar onAboutToggle={() => setAboutOpen((open) => !open)} onLogoClick={handleReset} />
      {aboutOpen && (
        <Suspense fallback={null}>
          <AboutPanel isOpen={aboutOpen} onClose={() => setAboutOpen(false)} />
        </Suspense>
      )}

      <main className="flex-1 w-full max-w-[1440px] mx-auto px-2 sm:px-4 lg:px-6 py-2 sm:py-3">
        <div className="relative lg:min-h-[28rem]">
          <div className={`transition-all duration-500 ease-out ${mode === 'results' ? 'opacity-0 translate-y-3 pointer-events-none absolute inset-0 overflow-hidden' : 'opacity-100 translate-y-0 relative'}`}>
            <div className="grid grid-cols-1 lg:grid-cols-4 gap-3 sm:gap-4 items-start lg:items-stretch">
              <div className="lg:col-span-1">
                <FallClassificationCards variant="sidebar" activeStageKey={null} />
              </div>
              <div className="lg:col-span-3">
                <UploadPanel
                  preview={preview}
                  videoPlaybackError={videoPlaybackError}
                  onVideoPreviewEvent={handleVideoPreviewEvent}
                  onFileSelected={handleFileSelected}
                  onProcess={handleProcess}
                  isProcessing={mode === 'processing'}
                  processingStep={processingStep}
                  externalError={apiError}
                />
              </div>
            </div>
          </div>

          <div className={`transition-all duration-500 ease-out ${mode === 'results' ? 'opacity-100 translate-y-0 relative' : 'opacity-0 translate-y-3 pointer-events-none absolute inset-0 overflow-hidden'}`}>
            <div className="grid grid-cols-1 lg:grid-cols-4 gap-3 sm:gap-4 items-start lg:items-stretch">
              <div className="lg:col-span-1">
                <FallClassificationCards variant="resultsQuarter" activeStageKey={currentStage?.key || null} />
              </div>
              <Suspense
                fallback={
                  <section className="lg:col-span-3 rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-3 sm:p-4 bg-milkyway h-full flex items-center justify-center">
                    <p className="text-sm font-body text-universe/90">Loading results...</p>
                  </section>
                }
              >
                <ResultsView
                  videoSrc={videoSrc}
                  videoFile={file}
                  videoPlaybackError={videoPlaybackError}
                  onVideoPreviewEvent={handleVideoPreviewEvent}
                  poseSeries={poseSeries}
                  stages={stages}
                  instabilitySeries={instabilitySeries}
                  chartSeries={chartSeries}
                  currentTime={currentTime}
                  onCurrentTimeChange={handleCurrentTimeChange}
                  onSeek={handleSeek}
                  onReset={handleReset}
                />
              </Suspense>
            </div>
          </div>
        </div>
      </main>

      <footer className="text-center py-1 text-xs leading-tight text-universe/60 font-body">
        2025 FallSight - TIP - All rights reserved
      </footer>
    </div>
  )
}
