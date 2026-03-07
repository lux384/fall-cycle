import { useMemo } from 'react'
import {
  ResponsiveContainer, AreaChart, Area, XAxis, YAxis,
  CartesianGrid, Tooltip, ReferenceLine, ReferenceArea,
} from 'recharts'
import { STAGE_CONFIG } from '../stageConfig'

const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload?.length) {
    return (
      <div className="bg-galaxy/90 text-white rounded-lg px-3 py-2 text-xs font-body shadow-xl">
        <p className="text-white/60 mb-1">t = {label}s</p>
        {payload.map((point, idx) => (
          <p key={idx} style={{ color: point.color }}>{point.name}: {point.value}</p>
        ))}
      </div>
    )
  }
  return null
}

export default function FallChart({ title, dataKey, unit, color, data = [], stages = [], activePhase, currentTime }) {
  const filteredData = useMemo(() => {
    if (!Array.isArray(data) || !data.length) return []
    if (activePhase === 'all' || !activePhase) return data
    const targetStage = stages.find((stage) => stage.key === activePhase)
    if (!targetStage) return data
    return data.filter((point) => point.time >= targetStage.start && point.time <= targetStage.end)
  }, [activePhase, data, stages])

  return (
    <div className="bg-white rounded-2xl border border-venus/40 p-4 shadow-sm min-h-[216px] h-full">
      <h3 className="font-display font-semibold text-galaxy text-sm mb-3">{title}</h3>
      <ResponsiveContainer width="100%" height={145}>
        <AreaChart data={filteredData} margin={{ top: 5, right: 5, bottom: 0, left: -10 }}>
          <defs>
            <linearGradient id={`grad-${dataKey}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={color} stopOpacity={0.25} />
              <stop offset="95%" stopColor={color} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#EDF0F5" />
          <XAxis
            dataKey="time"
            tick={{ fontSize: 9, fill: '#7096D1' }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(value) => `${value}s`}
          />
          <YAxis
            tick={{ fontSize: 9, fill: '#7096D1' }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(value) => (unit ? `${value}${unit}` : value)}
          />
          <Tooltip content={<CustomTooltip />} />

          {activePhase === 'all' && Array.isArray(stages) && stages.map((stage) => (
            <ReferenceArea
              key={`${stage.key}-${stage.start}-${stage.end}`}
              x1={stage.start}
              x2={stage.end}
              fill={STAGE_CONFIG[stage.key]?.color || color}
              fillOpacity={0.06}
            />
          ))}

          {currentTime != null && (
            <ReferenceLine
              x={parseFloat(currentTime.toFixed(1))}
              stroke="#334EAC"
              strokeWidth={2}
              strokeDasharray="4 2"
            />
          )}

          <Area
            type="monotone"
            dataKey={dataKey}
            stroke={color}
            strokeWidth={2}
            fill={`url(#grad-${dataKey})`}
            dot={false}
            activeDot={{ r: 4, fill: color }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

