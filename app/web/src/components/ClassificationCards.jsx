const phases = [
  {
    id: 'normal',
    label: 'Normal',
    badgeClass: 'badge-normal',
    cardClass: 'card-normal',
    description: 'Subject is standing or moving normally with stable posture and balanced gait.',
  },
  {
    id: 'prefall',
    label: 'Pre-Fall',
    badgeClass: 'badge-prefall',
    cardClass: 'card-prefall',
    description: 'Initial loss of balance detected. Body shows instability patterns.',
  },
  {
    id: 'fall',
    label: 'Fall',
    badgeClass: 'badge-fall',
    cardClass: 'card-fall',
    description: 'Active fall in progress. Rapid descent and loss of postural control detected.',
  },
  {
    id: 'postfall',
    label: 'Post-Fall',
    badgeClass: 'badge-postfall',
    cardClass: 'card-postfall',
    description: 'Subject down after fall. Critical assessment window.',
  },
]

export default function ClassificationCards() {
  return (
    <section className="rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-3 sm:p-4 lg:p-3 xl:p-4 h-full flex flex-col lg:overflow-hidden">
      <h2 className="font-display font-extrabold text-planetary text-lg sm:text-xl lg:text-lg xl:text-xl mb-2 sm:mb-1">
        Fall Classification
      </h2>
      <hr className="my-2 sm:my-3 border-planetary/50"/>
      <div className="grid grid-cols-2 grid-rows-2 sm:grid-cols-4 sm:grid-rows-1 lg:grid-cols-1 lg:grid-rows-4 gap-2 sm:gap-2 lg:gap-2 xl:gap-3 flex-1 min-h-0">
        {phases.map((phase) => (
          <div
            key={phase.id}
            className="rounded-xl p-2 sm:p-2 lg:p-2 xl:p-3 border-2 border-planetary h-full flex flex-col justify-center"
          >
            <span className={`inline-flex w-fit self-start whitespace-nowrap px-2 py-0.5 rounded-full font-bold font-display text-milkyway mb-1 text-sm sm:text-sm lg:text-sm xl:text-base ${phase.badgeClass}`}>
              {phase.label}
            </span>
            <p className="text-planetary font-body leading-snug text-xs sm:text-xs md:text-sm lg:text-xs xl:text-sm">
              {phase.description}
            </p>
          </div>
        ))}
      </div>
    </section>
  )
}
