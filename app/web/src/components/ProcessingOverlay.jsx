const PROCESSING_STEPS = ['Extracting poses', 'Classifying phases', 'Generating report']

export default function ProcessingOverlay({ step = 0 }) {
  return (
    <div className="absolute inset-0 z-30 flex flex-col items-center justify-center bg-galaxy/55 backdrop-blur-[1px] rounded-xl">
      <div className="relative w-16 h-16 mb-4">
        <div className="absolute inset-0 rounded-full border-4 border-white/20" />
        <div className="absolute inset-0 rounded-full border-4 border-transparent border-t-white spinner" />
        <div
          className="absolute inset-2 rounded-full border-2 border-transparent border-t-sky spinner"
          style={{ animationDuration: '1.3s' }}
        />
      </div>

      <p className="text-white font-display font-semibold text-sm">Processing your video</p>
      <p className="text-white/70 font-body text-xs mt-1">Analyzing temporal fall stages...</p>

      <div className="mt-4 flex items-center gap-2 text-[11px] font-body text-white/70">
        {PROCESSING_STEPS.map((label, idx) => (
          <div key={label} className="flex items-center gap-1.5">
            <span
              className={`h-2 w-2 rounded-full transition-all ${idx <= step ? 'bg-sky shadow-[0_0_8px_rgba(208,227,255,0.9)]' : 'bg-white/30'}`}
            />
            <span className="sm:hidden">
              {idx === 0 ? 'Extract' : idx === 1 ? 'Classify' : 'Generate'}
            </span>
            <span className="hidden sm:block">{label}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

