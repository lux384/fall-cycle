import { Suspense, lazy, startTransition, useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import InstabilityMeter from './InstabilityMeter'
import SegmentedTimeline from './SegmentedTimeline'
import SkeletonCanvas from './SkeletonCanvas'
import { getInstabilityAtTime, getStageByTime, STAGE_CONFIG } from '../stageConfig'

const ResultsChartsPanel = lazy(() => import('./ResultsChartsPanel'))

const FEATURE_CARDS = [
  { id: 'trunkDeflection', label: 'Trunk Deflection', dataKey: 'thetaDeg', unit: 'deg' },
  { id: 'whr', label: 'WHR', dataKey: 'whr', unit: '' },
  { id: 'centroidVelocity', label: 'Centroid Velocity', dataKey: 'vc', unit: '' },
  { id: 'gradientMagnitude', label: 'Gradient Magnitude', dataKey: 'meanG', unit: '' },
  { id: 'gradientVariance', label: 'Gradient Variance', dataKey: 'sigma2G', unit: '' },
]

function formatFeatureValue(value, unit = '') {
  if (!Number.isFinite(Number(value))) return '-'
  const numericValue = Number(value)
  const absValue = Math.abs(numericValue)
  const asText = absValue > 0 && absValue < 0.001
    ? numericValue.toExponential(2)
    : new Intl.NumberFormat('en-US', { maximumFractionDigits: 4 }).format(numericValue)
  return unit === 'deg' ? `${asText}\u00B0` : asText
}

function DeferredPanelPlaceholder({ title, body }) {
  return (
    <section className="lg:col-span-4 rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-3 sm:p-4 bg-milkyway h-full flex flex-col">
      <div className="flex items-center justify-between gap-3">
        <h2 className="font-display font-extrabold text-planetary text-lg sm:text-xl">{title}</h2>
        <span className="w-[78px] h-[20px]" aria-hidden="true" />
      </div>
      <hr className="my-2 sm:my-3 border-planetary/50" />
      <div className="grid flex-1 place-items-center rounded-xl border border-dashed border-planetary/30 bg-meteor/40 px-4 py-8">
        <p className="text-sm font-body text-universe/90">{body}</p>
      </div>
    </section>
  )
}

export default function ResultsView({
  videoSrc,
  videoFile,
  videoPlaybackError,
  onVideoPreviewEvent,
  poseSeries,
  stages,
  instabilitySeries,
  chartSeries,
  currentTime,
  onCurrentTimeChange,
  onSeek,
  onReset,
}) {
  const videoRef = useRef(null)
  const rafRef = useRef(null)
  const lastPublishRef = useRef(-1)
  const [chartsPhase, setChartsPhase] = useState('all')
  const [isVideoPlaying, setIsVideoPlaying] = useState(false)
  const chartRenderToken = useMemo(() => ({ chartSeries, stages }), [chartSeries, stages])
  const [visibleChartToken, setVisibleChartToken] = useState(null)
  const deferredChartTime = useDeferredValue(currentTime)
  const showCharts = visibleChartToken === chartRenderToken

  const currentStage = useMemo(() => getStageByTime(stages, currentTime), [stages, currentTime])
  const instability = useMemo(() => getInstabilityAtTime(instabilitySeries, currentTime), [instabilitySeries, currentTime])
  const currentStageConfig = currentStage ? STAGE_CONFIG[currentStage.key] : null

  const featureSummary = useMemo(() => {
    if (!Array.isArray(chartSeries) || !chartSeries.length) return null

    const summary = FEATURE_CARDS.map((feature) => {
      let total = 0
      let count = 0
      let peak = null

      for (const row of chartSeries) {
        const value = Number(row?.[feature.dataKey])
        if (!Number.isFinite(value)) continue
        total += value
        count += 1
        peak = peak == null || value > peak ? value : peak
      }

      if (!count) return { ...feature, mean: null, peak: null }
      return { ...feature, mean: total / count, peak }
    })

    return summary.some((item) => item.mean != null) ? summary : null
  }, [chartSeries])

  useEffect(() => {
    const timer = setTimeout(() => {
      startTransition(() => setVisibleChartToken(chartRenderToken))
    }, 180)
    return () => clearTimeout(timer)
  }, [chartRenderToken])

  useEffect(() => {
    const video = videoRef.current
    if (!video || typeof onCurrentTimeChange !== 'function') return undefined

    const publishTime = (force = false) => {
      const now = performance.now()
      if (!force && lastPublishRef.current >= 0 && now - lastPublishRef.current < 90) return
      lastPublishRef.current = now
      onCurrentTimeChange(video.currentTime)
    }

    const stopLoop = () => {
      setIsVideoPlaying(false)
      if (rafRef.current != null) {
        cancelAnimationFrame(rafRef.current)
        rafRef.current = null
      }
    }

    const handleSeeking = () => publishTime(true)
    const handleTimeUpdate = () => publishTime(true)
    const runLoop = () => {
      publishTime(false)
      rafRef.current = requestAnimationFrame(runLoop)
    }
    const startLoop = () => {
      setIsVideoPlaying(true)
      publishTime(true)
      if (rafRef.current == null) rafRef.current = requestAnimationFrame(runLoop)
    }

    publishTime(true)
    video.addEventListener('play', startLoop)
    video.addEventListener('pause', stopLoop)
    video.addEventListener('ended', stopLoop)
    video.addEventListener('seeking', handleSeeking)
    video.addEventListener('seeked', handleSeeking)
    video.addEventListener('timeupdate', handleTimeUpdate)
    video.addEventListener('loadedmetadata', handleTimeUpdate)

    return () => {
      stopLoop()
      video.removeEventListener('play', startLoop)
      video.removeEventListener('pause', stopLoop)
      video.removeEventListener('ended', stopLoop)
      video.removeEventListener('seeking', handleSeeking)
      video.removeEventListener('seeked', handleSeeking)
      video.removeEventListener('timeupdate', handleTimeUpdate)
      video.removeEventListener('loadedmetadata', handleTimeUpdate)
    }
  }, [videoSrc, onCurrentTimeChange])

  return (
    <>
      <section className="lg:col-span-3 rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-3 sm:p-4 bg-milkyway h-full flex flex-col">
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-display font-extrabold text-planetary text-lg sm:text-xl">Fall Review</h2>
          <button
            onClick={onReset}
            className="text-xs text-universe hover:text-planetary font-body transition-colors duration-150 flex items-center gap-1 whitespace-nowrap"
          >
            <svg viewBox="0 0 20 20" fill="currentColor" className="w-3.5 h-3.5">
              <path fillRule="evenodd" d="M4 2a1 1 0 011 1v2.101a7.002 7.002 0 0111.601 2.566 1 1 0 11-1.885.666A5.002 5.002 0 005.999 7H9a1 1 0 010 2H4a1 1 0 01-1-1V3a1 1 0 011-1zm.008 9.057a1 1 0 011.276.61A5.002 5.002 0 0014.001 13H11a1 1 0 110-2h5a1 1 0 011 1v5a1 1 0 11-2 0v-2.101a7.002 7.002 0 01-11.601-2.566 1 1 0 01.61-1.276z" clipRule="evenodd" />
            </svg>
            New video
          </button>
        </div>
        <hr className="my-2 sm:my-3 border-planetary/50" />

        <div className="mb-3">
          <div className="w-full grid grid-cols-1 md:grid-cols-2 items-center gap-2">
            <div className="h-11 grid grid-cols-[12rem_minmax(0,1fr)] items-center min-w-0">
              <div className="flex items-center gap-2 whitespace-nowrap justify-self-start">
                <span className="text-[11px] font-display font-semibold text-galaxy/80">STAGE:</span>
                <span key={currentStage?.key || 'unknown'} className="text-xs font-display font-bold text-planetary">
                  {currentStage?.label || 'Unknown'}
                </span>
                {currentStageConfig && <span className="h-2 w-2 rounded-full soft-glow" style={{ backgroundColor: currentStageConfig.color }} />}
              </div>
              <div className="w-[12.5rem] max-w-full justify-self-start">
                <InstabilityMeter value={instability} />
              </div>
            </div>
            <div className="h-11 flex items-center justify-end min-w-0">
              <div className="w-full max-w-[26rem] flex items-center gap-2 min-w-0">
                <span className="px-1 text-xs font-display font-semibold text-galaxy/80 whitespace-nowrap">Temporal</span>
                <div className="flex-1 min-w-0">
                  <SegmentedTimeline
                    stages={stages}
                    onSeek={(targetTime) => {
                      if (videoRef.current) {
                        videoRef.current.currentTime = targetTime
                        videoRef.current.play()
                      }
                      onSeek(targetTime)
                    }}
                    activeStageKey={currentStage?.key}
                    compact={true}
                    isPlaying={isVideoPlaying}
                  />
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
          <div className="relative rounded-xl overflow-hidden border border-venus/60 bg-sky/20">
            {videoPlaybackError ? (
              <div className="w-full aspect-video bg-slate-500/80 flex items-center justify-center px-6 text-center">
                <div>
                  <p className="font-display font-semibold text-white text-sm">Raw video unavailable</p>
                  <p className="text-xs font-body text-white/85 mt-2">{videoPlaybackError}</p>
                </div>
              </div>
            ) : (
              <video
                key={videoSrc || 'no-video'}
                ref={videoRef}
                src={videoSrc}
                className="w-full aspect-video object-cover"
                controls
                preload="metadata"
                playsInline
                onLoadedMetadata={(event) => onVideoPreviewEvent?.('results', 'loadedmetadata', event.currentTarget)}
                onCanPlay={(event) => onVideoPreviewEvent?.('results', 'canplay', event.currentTarget)}
                onError={(event) => onVideoPreviewEvent?.('results', 'error', event.currentTarget)}
              />
            )}
            <div className="absolute left-2 top-2 rounded-full bg-milkyway/90 px-2 py-0.5 text-[10px] sm:text-xs font-body text-galaxy">
              Raw Video
            </div>
            {videoFile && (
              <div className="absolute right-2 top-2 max-w-[65%] truncate rounded-full bg-milkyway/90 px-2 py-0.5 text-[10px] sm:text-xs font-body text-galaxy">
                {videoFile.name}
              </div>
            )}
          </div>

          <div>
            <SkeletonCanvas poseSeries={poseSeries} currentTime={currentTime} />
          </div>
        </div>
      </section>

      {showCharts ? (
        <Suspense fallback={<DeferredPanelPlaceholder title="Graphs" body="Loading charts..." />}>
          <ResultsChartsPanel
            chartSeries={chartSeries}
            stages={stages}
            chartsPhase={chartsPhase}
            onChartsPhaseChange={setChartsPhase}
            currentTime={deferredChartTime}
          />
        </Suspense>
      ) : (
        <DeferredPanelPlaceholder title="Graphs" body="Preparing charts..." />
      )}

      <section className="lg:col-span-4 rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-3 sm:p-4 bg-milkyway h-full flex flex-col">
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-display font-extrabold text-planetary text-lg sm:text-xl">Feature Summary</h2>
          <span className="w-[78px] h-[20px]" aria-hidden="true" />
        </div>
        <hr className="my-2 sm:my-3 border-planetary/50" />

        {featureSummary ? (
          <div className="feature-summary-grid">
            {featureSummary.map((feature) => (
              <article key={feature.id} className="feature-summary-card">
                <h3 className="feature-summary-name">{feature.label}</h3>
                <p className="feature-summary-main">{formatFeatureValue(feature.mean, feature.unit)}</p>
                <div className="feature-summary-meta">
                  <p>Peak: {formatFeatureValue(feature.peak, feature.unit)}</p>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <div className="rounded-xl border border-dashed border-planetary/35 bg-meteor/40 px-4 py-6 text-center">
            <p className="font-display font-semibold text-planetary text-base">No features computed yet.</p>
            <p className="text-sm font-body text-universe/90 mt-1">Upload and process a video to generate feature statistics.</p>
          </div>
        )}
      </section>
    </>
  )
}
