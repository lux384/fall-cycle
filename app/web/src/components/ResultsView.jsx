import { useEffect, useMemo, useRef, useState } from 'react'
import FallChart from './FallChart'
import InstabilityMeter from './InstabilityMeter'
import PhaseToggleBar from './PhaseToggleBar'
import SegmentedTimeline from './SegmentedTimeline'
import SkeletonCanvas from './SkeletonCanvas'
import { getInstabilityAtTime, getStageByTime, STAGE_CONFIG, STAGE_ORDER } from '../stageConfig'

const GRAPHS = [
  { id: 'theta', title: 'Trunk Deflection (theta)', dataKey: 'thetaDeg', unit: 'deg', color: '#F9B94E' },
  { id: 'whr', title: 'WHR', dataKey: 'whr', unit: '', color: '#7CCBA2' },
  { id: 'vc', title: 'Centroid Velocity', dataKey: 'vc', unit: '', color: '#F28E2B' },
  { id: 'mean-g', title: 'Gradient Magnitude (|grad I|)', dataKey: 'meanG', unit: '', color: '#334EAC' },
  { id: 'sigma2g', title: 'Gradient Variance (sigma^2)', dataKey: 'sigma2G', unit: '', color: '#7096D1' },
]

const FEATURE_CARDS = [
  { id: 'trunkDeflection', label: 'Trunk Deflection', dataKey: 'thetaDeg', unit: 'deg' },
  { id: 'whr', label: 'WHR', dataKey: 'whr', unit: '' },
  { id: 'centroidVelocity', label: 'Centroid Velocity', dataKey: 'vc', unit: '' },
  { id: 'gradientMagnitude', label: 'Gradient Magnitude', dataKey: 'meanG', unit: '' },
  { id: 'gradientVariance', label: 'Gradient Variance', dataKey: 'sigma2G', unit: '' },
]

function missingSeries(data, key) {
  if (!Array.isArray(data) || !data.length) return true
  return !data.some((row) => Number.isFinite(Number(row?.[key])))
}

function formatFeatureValue(value, unit = '') {
  if (!Number.isFinite(Number(value))) return '-'
  const numericValue = Number(value)
  const absValue = Math.abs(numericValue)
  const asText = absValue > 0 && absValue < 0.001
    ? numericValue.toExponential(2)
    : new Intl.NumberFormat('en-US', { maximumFractionDigits: 4 }).format(numericValue)
  return unit === 'deg' ? `${asText}\u00B0` : asText
}

export default function ResultsView({
  videoSrc,
  videoPlaybackError,
  poseSeries,
  stages,
  instabilitySeries,
  chartSeries,
  currentTime,
  onCurrentTimeChange,
  onTimeUpdate,
  onLoadedMetadata,
  onSeek,
  onReset,
}) {
  const videoRef = useRef(null)
  const rafRef = useRef(null)
  const [chartsPhase, setChartsPhase] = useState('all')
  const [isVideoPlaying, setIsVideoPlaying] = useState(false)

  const currentStage = useMemo(() => getStageByTime(stages, currentTime), [stages, currentTime])
  const instability = useMemo(() => getInstabilityAtTime(instabilitySeries, currentTime), [instabilitySeries, currentTime])
  const currentStageConfig = currentStage ? STAGE_CONFIG[currentStage.key] : null
  const featureSummary = useMemo(() => {
    if (!Array.isArray(chartSeries) || !chartSeries.length) return null

    const summary = FEATURE_CARDS.map((feature) => {
      const values = chartSeries
        .map((row) => Number(row?.[feature.dataKey]))
        .filter((value) => Number.isFinite(value))

      if (!values.length) {
        return { ...feature, mean: null, peak: null }
      }

      const total = values.reduce((acc, value) => acc + value, 0)
      const peak = values.reduce((max, value) => (value > max ? value : max), values[0])
      return { ...feature, mean: total / values.length, peak }
    })

    const hasAnyData = summary.some((item) => item.mean != null)
    return hasAnyData ? summary : null
  }, [chartSeries])

  useEffect(() => {
    const video = videoRef.current
    if (!video || typeof onCurrentTimeChange !== 'function') return undefined

    const publishTime = () => onCurrentTimeChange(video.currentTime)
    const stopLoop = () => {
      setIsVideoPlaying(false)
      if (rafRef.current != null) {
        cancelAnimationFrame(rafRef.current)
        rafRef.current = null
      }
    }
    const runLoop = () => {
      publishTime()
      rafRef.current = requestAnimationFrame(runLoop)
    }
    const startLoop = () => {
      setIsVideoPlaying(true)
      if (rafRef.current == null) rafRef.current = requestAnimationFrame(runLoop)
    }

    publishTime()
    video.addEventListener('play', startLoop)
    video.addEventListener('pause', stopLoop)
    video.addEventListener('ended', stopLoop)
    video.addEventListener('seeking', publishTime)
    video.addEventListener('seeked', publishTime)
    video.addEventListener('timeupdate', publishTime)

    return () => {
      stopLoop()
      video.removeEventListener('play', startLoop)
      video.removeEventListener('pause', stopLoop)
      video.removeEventListener('ended', stopLoop)
      video.removeEventListener('seeking', publishTime)
      video.removeEventListener('seeked', publishTime)
      video.removeEventListener('timeupdate', publishTime)
    }
  }, [videoSrc, onCurrentTimeChange])

  return (
    <>
      <section className="lg:col-span-3 rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-3 sm:p-4 bg-milkyway h-full flex flex-col ui-pop-in">
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-display font-extrabold text-planetary text-lg sm:text-xl">Fall Review</h2>
          <button
            onClick={onReset}
            className="text-xs text-universe hover:text-planetary font-body transition-colors duration-200 flex items-center gap-1 whitespace-nowrap"
          >
            <svg viewBox="0 0 20 20" fill="currentColor" className="w-3.5 h-3.5">
              <path fillRule="evenodd" d="M4 2a1 1 0 011 1v2.101a7.002 7.002 0 0111.601 2.566 1 1 0 11-1.885.666A5.002 5.002 0 005.999 7H9a1 1 0 010 2H4a1 1 0 01-1-1V3a1 1 0 011-1zm.008 9.057a1 1 0 011.276.61A5.002 5.002 0 0014.001 13H11a1 1 0 110-2h5a1 1 0 011 1v5a1 1 0 11-2 0v-2.101a7.002 7.002 0 01-11.601-2.566 1 1 0 01.61-1.276z" clipRule="evenodd" />
            </svg>
            New video
          </button>
        </div>
        <hr className="my-2 sm:my-3 border-planetary/50" />

        <div className="mb-3 ui-pop-in" style={{ animationDelay: '50ms' }}>
          <div className="w-full grid grid-cols-1 md:grid-cols-2 items-center gap-2">
            <div className="h-11 grid grid-cols-[12rem_minmax(0,1fr)] items-center min-w-0">
              <div className="flex items-center gap-2 whitespace-nowrap justify-self-start transition-all duration-200">
                <span className="text-[11px] font-display font-semibold text-galaxy/80">STAGE:</span>
                <span key={currentStage?.key || 'unknown'} className="text-xs font-display font-bold text-planetary ui-pop-in">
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
          <div className="relative rounded-xl overflow-hidden border border-venus/60 bg-sky/20 ui-pop-in" style={{ animationDelay: '95ms' }}>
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
                onTimeUpdate={onTimeUpdate}
                onLoadedMetadata={onLoadedMetadata}
              />
            )}
            <div className="absolute left-2 top-2 rounded-full bg-milkyway/90 px-2 py-0.5 text-[10px] sm:text-xs font-body text-galaxy">
              Raw Video
            </div>
          </div>

          <div className="ui-pop-in" style={{ animationDelay: '130ms' }}>
            <SkeletonCanvas poseSeries={poseSeries} currentTime={currentTime} />
          </div>
        </div>
      </section>

      <section className="lg:col-span-4 rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-3 sm:p-4 bg-milkyway h-full flex flex-col ui-pop-in" style={{ animationDelay: '70ms' }}>
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-display font-extrabold text-planetary text-lg sm:text-xl">Graphs</h2>
          <span className="w-[78px] h-[20px]" aria-hidden="true" />
        </div>
        <hr className="my-2 sm:my-3 border-planetary/50" />

        <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap gap-x-3 gap-y-1 rounded-lg bg-meteor/50 px-3 py-2 border border-planetary/25 ui-pop-in" style={{ animationDelay: '120ms' }}>
            {STAGE_ORDER.map((key) => (
              <div key={key} className="flex items-center gap-1 transition-colors duration-200">
                <span className="w-2 h-2 rounded-full transition-all duration-200" style={{ backgroundColor: STAGE_CONFIG[key].color }} />
                <span className="text-xs text-universe/80 font-body">{STAGE_CONFIG[key].label}</span>
              </div>
            ))}
          </div>

          <div className="flex items-center gap-2 rounded-xl border border-planetary/40 bg-meteor/70 p-1.5 sm:ml-auto ui-pop-in" style={{ animationDelay: '160ms' }}>
            <span className="px-1 text-xs font-display font-semibold text-galaxy/80">Filter</span>
            <PhaseToggleBar activePhase={chartsPhase} onPhaseSelect={setChartsPhase} showAll={true} />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5 flex-1">
          {GRAPHS.map((graph, index) => (
            missingSeries(chartSeries, graph.dataKey) ? (
              <div
                key={graph.id}
                className="bg-white rounded-2xl border border-venus/40 p-4 shadow-sm min-h-[216px] h-full flex flex-col ui-pop-in"
                style={{ animationDelay: `${180 + index * 50}ms` }}
              >
                <h3 className="font-display font-semibold text-galaxy text-sm mb-3">{graph.title}</h3>
                <div className="flex-1 rounded-xl border border-dashed border-planetary/30 bg-meteor/40 flex items-center justify-center">
                  <span className="text-xs font-body text-universe/90">Missing feature data</span>
                </div>
              </div>
            ) : (
              <div key={graph.id} className="h-full ui-pop-in" style={{ animationDelay: `${180 + index * 50}ms` }}>
                <FallChart
                  title={graph.title}
                  dataKey={graph.dataKey}
                  unit={graph.unit}
                  color={graph.color}
                  data={chartSeries}
                  stages={stages}
                  activePhase={chartsPhase}
                  currentTime={currentTime}
                />
              </div>
            )
          ))}
        </div>
      </section>

      <section className="lg:col-span-4 rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-3 sm:p-4 bg-milkyway h-full flex flex-col ui-pop-in" style={{ animationDelay: '90ms' }}>
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-display font-extrabold text-planetary text-lg sm:text-xl">Feature Summary</h2>
          <span className="w-[78px] h-[20px]" aria-hidden="true" />
        </div>
        <hr className="my-2 sm:my-3 border-planetary/50" />

        {featureSummary ? (
          <div className="feature-summary-grid">
            {featureSummary.map((feature, index) => (
              <article
                key={feature.id}
                className="feature-summary-card ui-pop-in"
                style={{ animationDelay: `${120 + index * 45}ms` }}
              >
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

