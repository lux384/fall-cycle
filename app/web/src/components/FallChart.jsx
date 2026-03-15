import { memo, useId, useMemo, useState } from 'react'
import { STAGE_CONFIG } from '../stageConfig'

const SVG_WIDTH = 320
const SVG_HEIGHT = 160
const CHART_LEFT = 34
const CHART_RIGHT = 10
const CHART_TOP = 8
const CHART_BOTTOM = 22
const CHART_WIDTH = SVG_WIDTH - CHART_LEFT - CHART_RIGHT
const CHART_HEIGHT = SVG_HEIGHT - CHART_TOP - CHART_BOTTOM
const GRID_LINES = 4
const X_TICKS = 4

const METRIC_DESCRIPTIONS = {
  thetaDeg: 'Trunk angle from vertical. Higher values indicate larger leaning.',
  whr: 'Body width-to-height ratio over time. Spikes may indicate posture collapse.',
  vc: 'Centroid velocity of body movement. Higher values mean faster body motion.',
  meanG: 'Mean image gradient magnitude representing overall motion intensity.',
  sigma2G: 'Gradient variance representing motion spread and texture change.',
}

function formatNumber(value, decimals = 3) {
  const num = Number(value)
  if (!Number.isFinite(num)) return '-'
  if (num !== 0 && Math.abs(num) < 0.001) return num.toExponential(2)
  return num.toFixed(decimals).replace(/\.?0+$/, '')
}

function buildChartModel(data, dataKey) {
  if (!Array.isArray(data) || !data.length) return null

  const points = data
    .map((point) => ({
      time: Number(point?.time),
      value: Number(point?.[dataKey]),
    }))
    .filter((point) => Number.isFinite(point.time) && Number.isFinite(point.value))

  if (!points.length) return null

  const minTime = points[0].time
  const maxTime = points[points.length - 1].time
  let minValue = Math.min(...points.map((point) => point.value))
  let maxValue = Math.max(...points.map((point) => point.value))

  if (minValue === maxValue) {
    const padding = minValue === 0 ? 1 : Math.abs(minValue) * 0.1
    minValue -= padding
    maxValue += padding
  }

  const timeSpan = Math.max(maxTime - minTime, 1e-6)
  const valueSpan = Math.max(maxValue - minValue, 1e-6)

  const mapped = points.map((point) => {
    const x = CHART_LEFT + ((point.time - minTime) / timeSpan) * CHART_WIDTH
    const y = CHART_TOP + (1 - ((point.value - minValue) / valueSpan)) * CHART_HEIGHT
    return { ...point, x, y }
  })

  const linePath = mapped
    .map((point, index) => `${index === 0 ? 'M' : 'L'} ${point.x.toFixed(2)} ${point.y.toFixed(2)}`)
    .join(' ')

  const areaPath = `${linePath} L ${mapped[mapped.length - 1].x.toFixed(2)} ${(CHART_TOP + CHART_HEIGHT).toFixed(2)} L ${mapped[0].x.toFixed(2)} ${(CHART_TOP + CHART_HEIGHT).toFixed(2)} Z`

  return { points: mapped, minTime, maxTime, minValue, maxValue, linePath, areaPath }
}

function findNearestPoint(points, mouseX) {
  if (!points?.length) return null
  let best = points[0]
  let bestDistance = Math.abs(best.x - mouseX)
  for (let index = 1; index < points.length; index += 1) {
    const point = points[index]
    const distance = Math.abs(point.x - mouseX)
    if (distance < bestDistance) {
      best = point
      bestDistance = distance
    }
  }
  return best
}

function FallChart({ title, dataKey, unit, color, data = [], stages = [], activePhase, currentTime }) {
  const gradientId = useId().replace(/:/g, '')
  const metricDescription = METRIC_DESCRIPTIONS[dataKey] || ''
  const [hoveredPoint, setHoveredPoint] = useState(null)

  const model = useMemo(() => buildChartModel(data, dataKey), [data, dataKey])

  const indicatorX = useMemo(() => {
    if (currentTime == null || !model) return null
    const clampedTime = Math.min(Math.max(currentTime, model.minTime), model.maxTime)
    return CHART_LEFT + ((clampedTime - model.minTime) / Math.max(model.maxTime - model.minTime, 1e-6)) * CHART_WIDTH
  }, [currentTime, model])

  const stageAreas = useMemo(() => {
    if (!model || activePhase !== 'all' || !Array.isArray(stages)) return []
    const span = Math.max(model.maxTime - model.minTime, 1e-6)
    return stages.map((stage) => {
      const start = Math.max(model.minTime, stage.start)
      const end = Math.min(model.maxTime, stage.end)
      if (end <= start) return null
      const x = CHART_LEFT + ((start - model.minTime) / span) * CHART_WIDTH
      const width = ((end - start) / span) * CHART_WIDTH
      return {
        key: `${stage.key}-${stage.start}-${stage.end}`,
        x,
        width,
        color: STAGE_CONFIG[stage.key]?.color || color,
      }
    }).filter(Boolean)
  }, [activePhase, color, model, stages])

  const yTicks = useMemo(() => {
    if (!model) return []
    return Array.from({ length: GRID_LINES + 1 }, (_, index) => {
      const ratio = index / GRID_LINES
      const value = model.maxValue - ratio * (model.maxValue - model.minValue)
      const y = CHART_TOP + ratio * CHART_HEIGHT
      return { value, y }
    })
  }, [model])

  const xTicks = useMemo(() => {
    if (!model) return []
    return Array.from({ length: X_TICKS + 1 }, (_, index) => {
      const ratio = index / X_TICKS
      const value = model.minTime + ratio * (model.maxTime - model.minTime)
      const x = CHART_LEFT + ratio * CHART_WIDTH
      return { value, x }
    })
  }, [model])

  return (
    <div className="bg-white rounded-2xl border border-venus/40 p-4 shadow-sm min-h-[216px] h-full">
      <div className="mb-2 flex items-center gap-2">
        <h3 className="font-display font-semibold text-galaxy text-sm">{title}</h3>
        {metricDescription && (
          <span
            className="inline-flex h-4 min-w-4 items-center justify-center rounded-full border border-planetary/40 text-[10px] font-display font-bold text-planetary transition-colors duration-200"
            title={metricDescription}
          >
            i
          </span>
        )}
      </div>

      {model ? (
        <div className="relative">
          <svg
            viewBox={`0 0 ${SVG_WIDTH} ${SVG_HEIGHT}`}
            className="w-full h-40 block"
            onPointerLeave={() => setHoveredPoint(null)}
            onPointerMove={(event) => {
              const rect = event.currentTarget.getBoundingClientRect()
              const scaleX = SVG_WIDTH / Math.max(rect.width, 1)
              const localX = (event.clientX - rect.left) * scaleX
              setHoveredPoint(findNearestPoint(model.points, localX))
            }}
          >
            <defs>
              <linearGradient id={`grad-${gradientId}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={color} stopOpacity="0.25" />
                <stop offset="95%" stopColor={color} stopOpacity="0.02" />
              </linearGradient>
            </defs>

            {stageAreas.map((stage) => (
              <rect
                key={stage.key}
                x={stage.x}
                y={CHART_TOP}
                width={stage.width}
                height={CHART_HEIGHT}
                fill={stage.color}
                opacity="0.08"
              />
            ))}

            {yTicks.map((tick, index) => (
              <g key={`y-${index}`}>
                <line x1={CHART_LEFT} y1={tick.y} x2={CHART_LEFT + CHART_WIDTH} y2={tick.y} stroke="#EDF0F5" strokeDasharray="3 3" />
                <text x={CHART_LEFT - 4} y={tick.y + 3} textAnchor="end" fontSize="9" fill="#7096D1">
                  {unit ? `${formatNumber(tick.value, 2)}${unit}` : formatNumber(tick.value, 2)}
                </text>
              </g>
            ))}

            {xTicks.map((tick, index) => (
              <g key={`x-${index}`}>
                <text x={tick.x} y={SVG_HEIGHT - 4} textAnchor="middle" fontSize="9" fill="#7096D1">
                  {formatNumber(tick.value, 1)}s
                </text>
              </g>
            ))}

            <path d={model.areaPath} fill={`url(#grad-${gradientId})`} />
            <path d={model.linePath} fill="none" stroke={color} strokeWidth="1.8" />

            {indicatorX != null && (
              <line
                x1={indicatorX}
                y1={CHART_TOP}
                x2={indicatorX}
                y2={CHART_TOP + CHART_HEIGHT}
                stroke="#334EAC"
                strokeWidth="2"
                strokeDasharray="4 2"
              />
            )}

            {hoveredPoint && (
              <>
                <line
                  x1={hoveredPoint.x}
                  y1={CHART_TOP}
                  x2={hoveredPoint.x}
                  y2={CHART_TOP + CHART_HEIGHT}
                  stroke={color}
                  strokeWidth="1"
                  strokeDasharray="2 2"
                  opacity="0.5"
                />
                <circle cx={hoveredPoint.x} cy={hoveredPoint.y} r="3" fill={color} />
              </>
            )}
          </svg>

          {hoveredPoint && (
            <div className="absolute right-2 top-2 bg-galaxy/90 text-white rounded-lg px-3 py-2 text-xs font-body shadow-xl pointer-events-none">
              <p className="text-white/60 mb-1">Time: {formatNumber(hoveredPoint.time, 2)}s</p>
              <p style={{ color }}>
                {title}: {formatNumber(hoveredPoint.value, 2)}{unit}
              </p>
            </div>
          )}
        </div>
      ) : (
        <div className="h-40 rounded-xl border border-dashed border-planetary/30 bg-meteor/40 flex items-center justify-center">
          <span className="text-xs font-body text-universe/90">Missing chart data</span>
        </div>
      )}
    </div>
  )
}

export default memo(FallChart)
