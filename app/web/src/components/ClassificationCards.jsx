import { FALL_CLASSIFICATION_CONTENT, STAGE_CONFIG } from '../stageConfig'

export default function FallClassificationCards({ variant = 'sidebar', activeStageKey = null }) {
  const isTopRow = variant === 'topRow'
  const isResultsQuarter = variant === 'resultsQuarter'

  return (
    <section className="rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-3 sm:p-4 bg-milkyway h-full">
      <h2 className="font-display font-extrabold text-planetary text-lg sm:text-xl mb-2 sm:mb-3">
        Fall Classification
      </h2>
      <hr className="my-2 sm:my-3 border-planetary/50" />

      <div
        className={
          isTopRow
            ? 'grid grid-cols-2 gap-2 sm:gap-3 lg:grid-cols-4'
            : isResultsQuarter
              ? 'grid grid-cols-2 grid-rows-2 gap-2 sm:gap-3'
            : 'grid grid-cols-2 grid-rows-2 gap-2 sm:grid-cols-4 sm:grid-rows-1 lg:grid-cols-1 lg:grid-rows-4'
        }
      >
        {FALL_CLASSIFICATION_CONTENT.map((phase) => {
          const config = STAGE_CONFIG[phase.key]
          const isActive = activeStageKey === phase.key

          return (
            <div
              key={phase.key}
              className="rounded-xl border-2 border-planetary p-2 sm:p-3 bg-milkyway transition-all"
              style={{
                boxShadow: isActive ? `0 0 0 2px ${config.color}66` : 'none',
                opacity: activeStageKey && !isActive ? 0.65 : 1,
              }}
            >
              <span
                className={`inline-flex w-fit whitespace-nowrap px-2 py-0.5 rounded-full font-display font-bold text-milkyway text-sm ${config.badgeClass}`}
              >
                {config.label}
              </span>
              <p className="mt-1 text-planetary font-body leading-snug text-xs sm:text-sm">
                {phase.description}
              </p>
            </div>
          )
        })}
      </div>
    </section>
  )
}

