import { useMemo, useRef, useState } from 'react'
import FallChart from './FallChart'
import PhaseToggleBar from './PhaseToggleBar'
import SegmentedTimeline from './SegmentedTimeline'
import VideoStageOverlay from './VideoStageOverlay'
import { getInstabilityAtTime, getStageByTime, STAGE_CONFIG, STAGE_ORDER } from '../stageConfig'

const GRAPHS = [
  { id: 'gradient-mag', title: 'Gradient Magnitude', dataKey: 'gradientMag', unit: '', color: '#334EAC' },
  { id: 'gradient-var', title: 'Gradient Variance', dataKey: 'gradientVar', unit: '', color: '#7096D1' },
  { id: 'trunk-def', title: 'Trunk Deflection', dataKey: 'trunkDeflection', unit: 'deg', color: '#F9B94E' },
]

const GRAPH_PLACEHOLDERS = [
  { id: 'variance', title: 'Variance (Placeholder)' },
  { id: 'whr', title: 'WHR (Placeholder)' },
]

export default function ResultsView({
  videoSrc,
  stages,
  instabilitySeries,
  chartSeries,
  currentTime,
  duration,
  onTimeUpdate,
  onLoadedMetadata,
  onSeek,
  onReset,
}) {
  const videoRef = useRef(null)
  const [chartsPhase, setChartsPhase] = useState('all')

  const currentStage = useMemo(() => {
    return getStageByTime(stages, currentTime)
  }, [stages, currentTime])

  const instability = useMemo(() => {
    return getInstabilityAtTime(instabilitySeries, currentTime)
  }, [instabilitySeries, currentTime])

  return (
    <>
      <section className="lg:col-span-3 rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-3 sm:p-4 bg-milkyway h-full flex flex-col">
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-display font-extrabold text-planetary text-lg sm:text-xl">Fall Review</h2>
          <button
            onClick={onReset}
            className="text-xs text-universe hover:text-planetary font-body transition-colors flex items-center gap-1 whitespace-nowrap"
          >
            <svg viewBox="0 0 20 20" fill="currentColor" className="w-3.5 h-3.5">
              <path fillRule="evenodd" d="M4 2a1 1 0 011 1v2.101a7.002 7.002 0 0111.601 2.566 1 1 0 11-1.885.666A5.002 5.002 0 005.999 7H9a1 1 0 010 2H4a1 1 0 01-1-1V3a1 1 0 011-1zm.008 9.057a1 1 0 011.276.61A5.002 5.002 0 0014.001 13H11a1 1 0 110-2h5a1 1 0 011 1v5a1 1 0 11-2 0v-2.101a7.002 7.002 0 01-11.601-2.566 1 1 0 01.61-1.276z" clipRule="evenodd" />
            </svg>
            New video
          </button>
        </div>
        <hr className="my-2 sm:my-3 border-planetary/50" />

        <div className="mb-3 flex sm:justify-end">
          <div className="w-full sm:w-auto sm:min-w-[360px] flex items-center gap-2 rounded-xl border border-planetary/40 bg-meteor/70 p-1.5 sm:ml-auto">
            <span className="px-1 text-xs font-display font-semibold text-galaxy/80">Temporal</span>
            <div className="flex-1 sm:w-[250px]">
            <SegmentedTimeline
              stages={stages}
              currentTime={currentTime}
              duration={duration}
              onSeek={(targetTime) => {
                if (videoRef.current) {
                  videoRef.current.currentTime = targetTime
                  videoRef.current.play()
                }
                onSeek(targetTime)
              }}
              activeStageKey={currentStage?.key}
              compact={true}
            />
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
          <div className="relative rounded-xl overflow-hidden border border-venus/60 bg-sky/20">
            <video
              ref={videoRef}
              src={videoSrc}
              className="w-full aspect-video object-cover"
              controls
              onTimeUpdate={onTimeUpdate}
              onLoadedMetadata={onLoadedMetadata}
            />
            <VideoStageOverlay currentStage={currentStage} currentTime={currentTime} instability={instability} />
            <div className="absolute left-2 top-2 rounded-full bg-milkyway/90 px-2 py-0.5 text-[10px] sm:text-xs font-body text-galaxy">
              Preview / Raw Video
            </div>
          </div>

          <div className="relative rounded-xl overflow-hidden border border-venus/60 bg-sky/20 aspect-video flex items-center justify-center">
            <span className="rounded-full bg-milkyway/90 px-3 py-1 text-xs sm:text-sm font-body text-galaxy border border-venus/60">
              Skeletal Only (Placeholder)
            </span>
          </div>
        </div>

        <div className="mt-3 rounded-xl border border-planetary/40 bg-meteor/60 p-2.5">
          <div className="mb-2 text-xs font-display font-semibold text-galaxy/80">Features</div>
          <div className="flex flex-wrap gap-2">
            <span className="rounded-full border border-planetary/40 bg-milkyway px-2.5 py-1 text-xs text-galaxy">Variance</span>
            <span className="rounded-full border border-planetary/40 bg-milkyway px-2.5 py-1 text-xs text-galaxy">WHR</span>
            <span className="rounded-full border border-planetary/40 bg-milkyway px-2.5 py-1 text-xs text-galaxy">COM Shift</span>
            <span className="rounded-full border border-planetary/40 bg-milkyway px-2.5 py-1 text-xs text-galaxy">Angular Velocity</span>
          </div>
        </div>
      </section>

      <section className="lg:col-span-4 rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-3 sm:p-4 bg-milkyway h-full flex flex-col">
        <div className="flex items-center justify-between gap-3">
          <h2 className="font-display font-extrabold text-planetary text-lg sm:text-xl">Graphs</h2>
          <span className="w-[78px] h-[20px]" aria-hidden="true" />
        </div>
        <hr className="my-2 sm:my-3 border-planetary/50" />

        <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap gap-x-3 gap-y-1 rounded-lg bg-meteor/50 px-3 py-2 border border-planetary/25">
            {STAGE_ORDER.map((key) => (
              <div key={key} className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full" style={{ backgroundColor: STAGE_CONFIG[key].color }} />
                <span className="text-xs text-universe/80 font-body">{STAGE_CONFIG[key].label}</span>
              </div>
            ))}
          </div>

          <div className="flex items-center gap-2 rounded-xl border border-planetary/40 bg-meteor/70 p-1.5 sm:ml-auto">
            <span className="px-1 text-xs font-display font-semibold text-galaxy/80">Filter</span>
            <PhaseToggleBar activePhase={chartsPhase} onPhaseSelect={setChartsPhase} showAll={true} />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5 flex-1">
          {GRAPHS.map((graph) => (
            <div key={graph.id} className="h-full">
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
          ))}
          {GRAPH_PLACEHOLDERS.map((graph) => (
            <div key={graph.id} className="bg-white rounded-2xl border border-venus/40 p-4 shadow-sm min-h-[216px] h-full flex flex-col">
              <h3 className="font-display font-semibold text-galaxy text-sm mb-3">{graph.title}</h3>
              <div className="flex-1 rounded-xl border border-dashed border-planetary/30 bg-meteor/40 flex items-center justify-center">
                <span className="text-xs font-body text-universe/90">Graph placeholder</span>
              </div>
            </div>
          ))}
        </div>
      </section>
    </>
  )
}

