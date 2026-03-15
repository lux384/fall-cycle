import { memo } from 'react'

function InstabilityMeter({ value = 0 }) {
  const clamped = Math.max(0, Math.min(100, Math.round(value)))

  return (
    <div className="flex items-center gap-2 min-w-[11rem]">
      <span className="text-xs font-display font-semibold text-galaxy whitespace-nowrap">Instability: {clamped}%</span>
      <div className="relative h-2.5 flex-1 rounded-full bg-meteor border border-planetary/25 overflow-hidden">
        <div
          className="absolute left-0 top-0 h-full rounded-full bg-gradient-to-r from-[#6ECC8E] via-[#F9B94E] to-[#EF5A5A] transition-[width] duration-150"
          style={{ width: `${clamped}%` }}
        />
      </div>
    </div>
  )
}

export default memo(InstabilityMeter)
