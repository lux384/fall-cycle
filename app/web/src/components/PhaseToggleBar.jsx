import { STAGE_CONFIG, STAGE_ORDER } from '../stageConfig'

export default function PhaseToggleBar({ activePhase, onPhaseSelect, showAll = true }) {
  return (
    <div className="flex flex-wrap gap-1">
      {showAll && (
        <button
          onClick={() => onPhaseSelect('all')}
          className={`px-2.5 py-1 rounded-lg border text-xs font-display font-semibold transition-all
            ${activePhase === 'all'
              ? 'bg-planetary text-milkyway border-planetary'
              : 'bg-white/80 text-universe border-planetary/40 hover:text-galaxy hover:border-planetary'}
          `}
        >
          All
        </button>
      )}

      {STAGE_ORDER.map((key) => {
        const stage = STAGE_CONFIG[key]
        const isActive = activePhase === key

        return (
          <button
            key={key}
            onClick={() => onPhaseSelect(key)}
            className={`px-2.5 py-1 rounded-lg border text-xs font-display font-semibold transition-all
              ${isActive
                ? 'border-planetary'
                : 'bg-white/80 text-universe border-planetary/40 hover:text-galaxy hover:border-planetary'}
            `}
            style={isActive ? { backgroundColor: stage.color, color: '#FFF9F0' } : {}}
          >
            {key}
          </button>
        )
      })}
    </div>
  )
}

