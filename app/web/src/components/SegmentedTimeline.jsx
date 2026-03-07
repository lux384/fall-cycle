import { STAGE_CONFIG } from '../stageConfig'

export default function SegmentedTimeline({ stages, currentTime, duration, onSeek, activeStageKey, compact = false }) {
  const totalDuration = duration > 0 ? duration : stages[stages.length - 1]?.end || 1
  const indicatorLeft = `${Math.max(0, Math.min(100, (currentTime / totalDuration) * 100))}%`

  return (
    <div className="relative">
      <div className="flex gap-1">
        {stages.map((stage) => {
          const stageDuration = Math.max(0.01, stage.end - stage.start)
          const isActive = activeStageKey === stage.key
          const config = STAGE_CONFIG[stage.key]

          return (
            <button
              key={stage.key}
              onClick={() => onSeek(stage.start)}
              className={`relative rounded-lg border border-planetary/40 font-display font-semibold text-xs transition-all ${
                compact ? 'h-7 px-2.5 py-1 text-xs' : 'h-9'
              }`}
              style={{
                flexGrow: stageDuration,
                backgroundColor: isActive ? config.color : 'rgba(255, 255, 255, 0.8)',
                color: isActive ? '#FFF9F0' : '#7096D1',
                boxShadow: isActive ? `0 0 8px ${config.color}44` : 'none',
              }}
            >
              {stage.key}
              {isActive && (
                <span className="absolute left-2 right-2 bottom-1 h-0.5 bg-milkyway rounded-full animate-pulse" />
              )}
            </button>
          )
        })}
      </div>

      <div className="pointer-events-none absolute inset-x-1 bottom-0.5 h-2">
        <div
          className="absolute top-0 bottom-0 w-0.5 rounded-full bg-planetary shadow-[0_0_5px_rgba(51,78,172,0.7)]"
          style={{ left: indicatorLeft }}
        />
      </div>
    </div>
  )
}
