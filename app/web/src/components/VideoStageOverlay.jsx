import { formatVideoTime, STAGE_CONFIG } from '../stageConfig'

export default function VideoStageOverlay({ currentStage, currentTime = 0, instability = 0 }) {
  const config = currentStage ? STAGE_CONFIG[currentStage.key] : null

  return (
    <div className="absolute top-3 left-3 rounded-xl border border-planetary/35 bg-galaxy/85 px-3 py-2 text-milkyway shadow-lg">
      <div className="flex items-center gap-2 text-xs font-display font-semibold">
        <span>STAGE: {currentStage?.label || 'Unknown'}</span>
        {config && <span className="h-2 w-2 rounded-full" style={{ backgroundColor: config.color }} />}
      </div>
      <div className="mt-1 flex items-center gap-3 text-[11px] font-body text-milkyway/80">
        <span>t={formatVideoTime(currentTime)}</span>
        <span>{Math.round(instability)}% instability</span>
      </div>
    </div>
  )
}

