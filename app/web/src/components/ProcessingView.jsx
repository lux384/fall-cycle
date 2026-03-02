export default function ProcessingView({ videoUrl }) {
  return (
    <section className="bg-white rounded-2xl shadow-sm shadow-universe/10 border border-venus/40 p-5 animate-fade-in h-full flex flex-col overflow-hidden">
      <h2 className="font-display font-bold text-galaxy text-lg mb-4">Analyze your Fall</h2>
      <hr className="my-2 sm:my-3 border-planetary/50"/>

      <div className="relative rounded-xl overflow-hidden bg-sky/20 border border-venus/60 flex-1 min-h-[16rem]">
        {videoUrl && (
          <video
            src={videoUrl}
            className="w-full h-full object-cover opacity-60"
            autoPlay
            muted
            loop
          />
        )}

        {/* Overlay */}
        <div className="absolute inset-0 flex flex-col items-center justify-center bg-galaxy/50">
          {/* Spinner rings */}
          <div className="relative w-16 h-16 mb-4">
            <div className="absolute inset-0 rounded-full border-4 border-white/10" />
            <div className="absolute inset-0 rounded-full border-4 border-transparent border-t-white spinner" />
            <div className="absolute inset-2 rounded-full border-2 border-transparent border-t-sky spinner" style={{animationDuration: '1.4s'}} />
          </div>
          <p className="text-white font-display font-semibold text-sm">Processing your video</p>
          <p className="text-white/50 font-body text-xs mt-1">Extracting skeletal keypoints...</p>
        </div>
      </div>

      {/* Progress dots */}
      <div className="flex justify-center gap-2 mt-4">
        {['Extracting poses', 'Classifying phases', 'Generating report'].map((step, i) => (
          <div key={i} className="flex items-center gap-1.5">
            <div
              className="w-2 h-2 rounded-full bg-planetary pulse-ring"
              style={{ animationDelay: `${i * 0.4}s` }}
            />
            <span className="text-xs text-universe/60 font-body hidden sm:block">{step}</span>
          </div>
        ))}
      </div>
    </section>
  )
}
