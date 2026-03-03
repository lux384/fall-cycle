import { useEffect, useRef } from 'react'

export default function AboutPanel({ isOpen, onClose }) {
  const panelRef = useRef(null)

  useEffect(() => {
    const handleKey = (e) => { if (e.key === 'Escape') onClose() }
    if (isOpen) {
      document.addEventListener('keydown', handleKey)
      document.body.style.overflow = 'hidden'
    }
    return () => {
      document.removeEventListener('keydown', handleKey)
      document.body.style.overflow = ''
    }
  }, [isOpen, onClose])

  if (!isOpen) return null

  return (
    <div
      className="fixed inset-0 z-50 about-overlay bg-galaxy/60 flex items-start justify-end"
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
    >
      <div
        ref={panelRef}
        className="animate-slide-down w-full max-w-sm m-4 mt-16 bg-white rounded-2xl shadow-2xl shadow-galaxy/30 overflow-hidden"
      >
        {/* Header */}
        <div className="bg-galaxy px-5 py-4 flex items-center justify-between">
          <h2 className="font-display font-bold text-white text-lg">About FallSight</h2>
          <button
            onClick={onClose}
            className="w-7 h-7 rounded-full flex items-center justify-center text-white/60 hover:text-white hover:bg-white/10 transition-all text-lg leading-none"
          >
            ×
          </button>
        </div>

        {/* Body */}
        <div className="p-5 space-y-4">
          <p className="text-sm text-galaxy/80 leading-relaxed font-body">
            FallSight is a video-based fall phase analysis system designed to detect and characterize biomechanical changes during fall events. The system leverages pose estimation techniques to extract skeletal keypoints and derives temporal motion features to model instability patterns.
          </p>
          <p className="text-sm text-galaxy/80 leading-relaxed font-body">
            Through structured feature computation and phase classification, FallSight enables detailed examination of fall progression, supporting applications in elderly monitoring, rehabilitation research, and risk assessment studies.
          </p>

          <div className="bg-meteor rounded-xl p-4 space-y-2">
            <h3 className="font-display font-semibold text-galaxy text-sm">Phase Detection</h3>
            <p className="text-xs text-galaxy/70 font-body leading-relaxed">
              The system identifies four fall phases: Normal, Pre-Fall, Fall, and Post-Fall. Classification is based on pose-derived motion and instability features extracted over time.
            </p>
          </div>

          <a
            href="https://docs.google.com/document/d/17IpMmP6G7v4uS3OmtaMfFYSMNIxWgwbSYf4LQ0DDl6w/edit?usp=sharing"
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-2 w-full bg-planetary text-white rounded-xl px-4 py-3 font-display font-semibold text-sm hover:bg-galaxy transition-colors justify-center group"
          >
            Read Full Thesis Paper
            <svg viewBox="0 0 20 20" fill="currentColor" className="w-4 h-4 group-hover:translate-x-0.5 transition-transform">
              <path fillRule="evenodd" d="M10.293 3.293a1 1 0 011.414 0l6 6a1 1 0 010 1.414l-6 6a1 1 0 01-1.414-1.414L14.586 11H3a1 1 0 110-2h11.586l-4.293-4.293a1 1 0 010-1.414z" clipRule="evenodd" />
            </svg>
          </a>
        </div>
      </div>
    </div>
  )
}
