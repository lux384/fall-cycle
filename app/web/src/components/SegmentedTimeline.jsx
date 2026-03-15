import { memo } from 'react'
import { STAGE_CONFIG } from '../stageConfig'

function SegmentedTimeline({ stages, onSeek, activeStageKey, compact = false, isPlaying = false }) {
  return (
    <div className="relative">
      <div className="flex gap-1">
        {stages.map((stage, index) => {
          const stageDuration = Math.max(0.01, stage.end - stage.start)
          const isActive = activeStageKey === stage.key
          const config = STAGE_CONFIG[stage.key]

          return (
            <button
              key={stage.key}
              onClick={() => onSeek(stage.start)}
              className={`relative rounded-lg border border-planetary/40 font-display font-semibold text-xs transition-colors duration-150 ${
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
                <span className={`absolute left-2 right-2 bottom-1 h-0.5 bg-milkyway rounded-full ${isPlaying ? 'sync-pulse' : ''}`} />
              )}
            </button>
          )
        })}
      </div>
    </div>
  )
}

export default memo(SegmentedTimeline)
