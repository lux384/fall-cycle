import { memo, useMemo } from 'react'
import FallChart from './FallChart'
import PhaseToggleBar from './PhaseToggleBar'
import { STAGE_CONFIG, STAGE_ORDER } from '../stageConfig'

const GRAPHS = [
  { id: 'theta', title: 'Trunk Deflection (theta)', dataKey: 'thetaDeg', unit: 'deg', color: '#F9B94E' },
  { id: 'whr', title: 'WHR', dataKey: 'whr', unit: '', color: '#7CCBA2' },
  { id: 'vc', title: 'Centroid Velocity', dataKey: 'vc', unit: '', color: '#F28E2B' },
  { id: 'mean-g', title: 'Gradient Magnitude (|grad I|)', dataKey: 'meanG', unit: '', color: '#334EAC' },
  { id: 'sigma2g', title: 'Gradient Variance (sigma^2)', dataKey: 'sigma2G', unit: '', color: '#7096D1' },
]

function missingSeries(data, key) {
  if (!Array.isArray(data) || !data.length) return true
  return !data.some((row) => Number.isFinite(Number(row?.[key])))
}

function downsampleSeries(data, maxPoints = 180) {
  if (!Array.isArray(data) || data.length <= maxPoints) return data
  const step = Math.ceil(data.length / maxPoints)
  const sampled = []
  for (let i = 0; i < data.length; i += step) sampled.push(data[i])
  const lastPoint = data[data.length - 1]
  if (sampled[sampled.length - 1] !== lastPoint) sampled.push(lastPoint)
  return sampled
}

function ResultsChartsPanel({
  chartSeries,
  stages,
  chartsPhase,
  onChartsPhaseChange,
  currentTime,
}) {
  const filteredSeries = useMemo(() => {
    if (!Array.isArray(chartSeries) || !chartSeries.length) return []
    if (chartsPhase === 'all' || !chartsPhase) return chartSeries
    const targetStage = stages.find((stage) => stage.key === chartsPhase)
    if (!targetStage) return chartSeries
    return chartSeries.filter((point) => point.time >= targetStage.start && point.time <= targetStage.end)
  }, [chartSeries, chartsPhase, stages])

  const displaySeries = useMemo(() => downsampleSeries(filteredSeries), [filteredSeries])

  return (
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
          <PhaseToggleBar activePhase={chartsPhase} onPhaseSelect={onChartsPhaseChange} showAll={true} />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5 flex-1">
        {GRAPHS.map((graph) => (
          missingSeries(displaySeries, graph.dataKey) ? (
            <div key={graph.id} className="bg-white rounded-2xl border border-venus/40 p-4 shadow-sm min-h-[216px] h-full flex flex-col">
              <h3 className="font-display font-semibold text-galaxy text-sm mb-3">{graph.title}</h3>
              <div className="flex-1 rounded-xl border border-dashed border-planetary/30 bg-meteor/40 flex items-center justify-center">
                <span className="text-xs font-body text-universe/90">Missing feature data</span>
              </div>
            </div>
          ) : (
            <div key={graph.id} className="h-full">
              <FallChart
                title={graph.title}
                dataKey={graph.dataKey}
                unit={graph.unit}
                color={graph.color}
                data={displaySeries}
                stages={stages}
                activePhase={chartsPhase}
                currentTime={currentTime}
              />
            </div>
          )
        ))}
      </div>
    </section>
  )
}

export default memo(ResultsChartsPanel)
