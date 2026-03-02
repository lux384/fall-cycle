import { PHASES } from '../mockData'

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
      {PHASES.map((phase) => (
        <button
          key={phase.id}
          onClick={() => onPhaseSelect(phase.id)}
          className={`px-2.5 py-1 rounded-lg border text-xs font-display font-semibold transition-all
            ${activePhase === phase.id
              ? 'border-planetary'
              : 'bg-white/80 text-universe border-planetary/40 hover:text-galaxy hover:border-planetary'}
          `}
          style={activePhase === phase.id ? {
            backgroundColor: phase.color,
            color: '#FFF9F0',
          } : {}}
        >
          {phase.id}
        </button>
      ))}
    </div>
  )
}
