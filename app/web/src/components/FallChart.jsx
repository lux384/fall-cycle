import { useMemo } from 'react'
import {
  ResponsiveContainer, AreaChart, Area, XAxis, YAxis,
  CartesianGrid, Tooltip, ReferenceLine, ReferenceArea
} from 'recharts'
import { mockData, PHASES } from '../mockData'

const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload?.length) {
    return (
      <div className="bg-galaxy/90 text-white rounded-lg px-3 py-2 text-xs font-body shadow-xl">
        <p className="text-white/60 mb-1">t = {label}s</p>
        {payload.map((p, i) => (
          <p key={i} style={{ color: p.color }}>{p.name}: {p.value}</p>
        ))}
      </div>
    )
  }
  return null
}

export default function FallChart({ title, dataKey, unit, color, activePhase, currentTime }) {
  const filteredData = useMemo(() => {
    if (activePhase === 'all' || !activePhase) return mockData
    const phase = PHASES.find(p => p.id === activePhase)
    if (!phase) return mockData
    return mockData.filter(d => d.time >= phase.timeStart && d.time <= phase.timeEnd)
  }, [activePhase])

  const activePhaseData = PHASES.find(p => p.id === activePhase)

  return (
    <div className="bg-white rounded-2xl border border-venus/40 p-4 shadow-sm">
      <h3 className="font-display font-semibold text-galaxy text-sm mb-3">{title}</h3>
      <ResponsiveContainer width="100%" height={160}>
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
            tickFormatter={v => `${v}s`}
          />
          <YAxis
            tick={{ fontSize: 9, fill: '#7096D1' }}
            tickLine={false}
            axisLine={false}
            tickFormatter={v => unit ? `${v}${unit}` : v}
          />
          <Tooltip content={<CustomTooltip />} />

          {/* Phase background regions (only in 'all' mode) */}
          {activePhase === 'all' && PHASES.map(phase => (
            <ReferenceArea
              key={phase.id}
              x1={phase.timeStart}
              x2={phase.timeEnd}
              fill={phase.color}
              fillOpacity={0.06}
            />
          ))}

          {/* Current time indicator */}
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

      {/* Phase labels legend (only in all mode) */}
      {activePhase === 'all' && (
        <div className="flex flex-wrap gap-x-3 gap-y-1 mt-2">
          {PHASES.map(phase => (
            <div key={phase.id} className="flex items-center gap-1">
              <div className="w-2 h-2 rounded-full" style={{ backgroundColor: phase.color }} />
              <span className="text-xs text-universe/70 font-body">{phase.fullLabel}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
