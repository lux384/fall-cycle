import { useMemo } from 'react'
import {
  ResponsiveContainer, AreaChart, Area, XAxis, YAxis,
  CartesianGrid, Tooltip, ReferenceLine, ReferenceArea,
} from 'recharts'
import { STAGE_CONFIG } from '../stageConfig'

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

const CustomTooltip = ({ active, payload, label, unit = '' }) => {
  if (active && payload?.length) {
    const point = payload[0]
    return (
      <div className="bg-galaxy/90 text-white rounded-lg px-3 py-2 text-xs font-body shadow-xl">
        <p className="text-white/60 mb-1">Time: {formatNumber(label, 2)}s</p>
        <p style={{ color: point.color }}>
          {point.name}: {formatNumber(point.value, 2)}{unit}
        </p>
      </div>
    )
  }
  return null
}

export default function FallChart({ title, dataKey, unit, color, data = [], stages = [], activePhase, currentTime }) {
  const metricDescription = METRIC_DESCRIPTIONS[dataKey] || ''

  const filteredData = useMemo(() => {
    if (!Array.isArray(data) || !data.length) return []
    if (activePhase === 'all' || !activePhase) return data
    const targetStage = stages.find((stage) => stage.key === activePhase)
    if (!targetStage) return data
    return data.filter((point) => point.time >= targetStage.start && point.time <= targetStage.end)
  }, [activePhase, data, stages])

  const indicatorTime = useMemo(() => {
    if (currentTime == null || !Array.isArray(filteredData) || !filteredData.length) return null

    const times = filteredData
      .map((point) => Number(point?.time))
      .filter((time) => Number.isFinite(time))
    if (!times.length) return null
    const minTime = Math.min(...times)
    const maxTime = Math.max(...times)

    return Math.min(Math.max(currentTime, minTime), maxTime)
  }, [currentTime, filteredData])

  return (
    <div className="bg-white rounded-2xl border border-venus/40 p-4 shadow-sm min-h-[216px] h-full transition-all duration-300 ui-pop-in">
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
      <ResponsiveContainer width="100%" height={160}>
        <AreaChart data={filteredData} margin={{ top: 8, right: 10, bottom: 6, left: 2 }}>
          <defs>
            <linearGradient id={`grad-${dataKey}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={color} stopOpacity={0.25} />
              <stop offset="95%" stopColor={color} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#EDF0F5" />
          <XAxis
            dataKey="time"
            type="number"
            domain={['dataMin', 'dataMax']}
            height={20}
            tick={{ fontSize: 9, fill: '#7096D1' }}
            tickLine={false}
            axisLine={false}
            tickMargin={4}
            tickFormatter={(value) => `${formatNumber(value, 1)}s`}
          />
          <YAxis
            width={38}
            tick={{ fontSize: 9, fill: '#7096D1' }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(value) => (unit ? `${formatNumber(value, 2)}${unit}` : formatNumber(value, 2))}
          />
          <Tooltip content={<CustomTooltip unit={unit} />} />

          {activePhase === 'all' && Array.isArray(stages) && stages.map((stage) => (
            <ReferenceArea
              key={`${stage.key}-${stage.start}-${stage.end}`}
              x1={stage.start}
              x2={stage.end}
              fill={STAGE_CONFIG[stage.key]?.color || color}
              fillOpacity={0.08}
            />
          ))}

          <Area
            type="monotone"
            dataKey={dataKey}
            stroke={color}
            strokeWidth={2}
            fill={`url(#grad-${dataKey})`}
            dot={false}
            activeDot={{ r: 4, fill: color }}
            isAnimationActive={true}
            animationDuration={260}
            animationEasing="ease-out"
          />

          {indicatorTime != null && (
            <ReferenceLine
              x={indicatorTime}
              stroke="#334EAC"
              strokeWidth={2}
              strokeDasharray="4 2"
            />
          )}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}
