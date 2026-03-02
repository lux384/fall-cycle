import { STAGE_CONFIG } from '../stageConfig'

export default function SegmentedTimeline({ stages, currentTime, duration, onSeek, activeStageKey }) {
  const totalDuration = duration > 0 ? duration : stages[stages.length - 1]?.end || 1
  const indicatorLeft = `${Math.max(0, Math.min(100, (currentTime / totalDuration) * 100))}%`

  return (
    <div className="mt-3">
      <div className="relative rounded-xl border-2 border-planetary bg-universe p-1">
        <div className="flex gap-1">
          {stages.map((stage) => {
            const stageDuration = Math.max(0.01, stage.end - stage.start)
            const isActive = activeStageKey === stage.key
            const config = STAGE_CONFIG[stage.key]

            return (
              <button
                key={stage.key}
                onClick={() => onSeek(stage.start)}
                className="relative h-10 rounded-lg border border-planetary/80 font-display font-bold text-sm transition-all"
                style={{
                  flexGrow: stageDuration,
                  backgroundColor: isActive ? config.color : 'transparent',
                  color: isActive ? '#FFF9F0' : 'rgba(255, 249, 240, 0.45)',
                  boxShadow: isActive ? `0 0 10px ${config.color}55` : 'none',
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
          <div className="absolute top-0 bottom-0 w-0.5 rounded-full bg-milkyway shadow-[0_0_6px_rgba(255,249,240,0.9)]" style={{ left: indicatorLeft }} />
        </div>
      </div>
    </div>
  )
}

