import { useEffect, useMemo, useRef, useState } from 'react'
import AboutPanel from './components/AboutPanel'
import FallClassificationCards from './components/ClassificationCards'
import Navbar from './components/Navbar'
import ResultsView from './components/ResultsView'
import UploadPanel from './components/UploadSection'
import { DEFAULT_STAGES, getStageByTime, makeDummyInstabilitySeries } from './stageConfig'

const PROCESSING_TOTAL_MS = 2200

export default function App() {
  const [mode, setMode] = useState('upload')
  const [aboutOpen, setAboutOpen] = useState(false)

  const [file, setFile] = useState(null)
  const [videoSrc, setVideoSrc] = useState(null)

  const [stages, setStages] = useState(DEFAULT_STAGES)
  const [instabilitySeries, setInstabilitySeries] = useState(makeDummyInstabilitySeries(11))

  const [processingStep, setProcessingStep] = useState(0)
  const [currentTime, setCurrentTime] = useState(0)
  const [duration, setDuration] = useState(0)

  const processingTimerRef = useRef(null)
  const processingIntervalRef = useRef(null)

  const preview = useMemo(() => ({ file, src: videoSrc }), [file, videoSrc])
  const currentStage = useMemo(() => getStageByTime(stages, currentTime), [stages, currentTime])

  useEffect(() => {
    return () => {
      if (processingTimerRef.current) clearTimeout(processingTimerRef.current)
      if (processingIntervalRef.current) clearInterval(processingIntervalRef.current)
      if (videoSrc) URL.revokeObjectURL(videoSrc)
    }
  }, [videoSrc])

  const handleFileSelected = (selectedFile) => {
    if (videoSrc) URL.revokeObjectURL(videoSrc)

    if (!selectedFile) {
      setFile(null)
      setVideoSrc(null)
      setCurrentTime(0)
      setDuration(0)
      if (mode !== 'upload') setMode('upload')
      return
    }

    setFile(selectedFile)
    setVideoSrc(URL.createObjectURL(selectedFile))
    setCurrentTime(0)
    setDuration(0)
    if (mode === 'results') setMode('upload')
  }

  const handleProcess = () => {
    if (!videoSrc || mode === 'processing') return

    setMode('processing')
    setProcessingStep(0)

    if (processingIntervalRef.current) clearInterval(processingIntervalRef.current)
    processingIntervalRef.current = setInterval(() => {
      setProcessingStep((prev) => (prev + 1) % 3)
    }, 700)

    if (processingTimerRef.current) clearTimeout(processingTimerRef.current)
    processingTimerRef.current = setTimeout(() => {
      if (processingIntervalRef.current) clearInterval(processingIntervalRef.current)
      setStages(DEFAULT_STAGES)
      setInstabilitySeries(makeDummyInstabilitySeries(11))
      setMode('results')
      setProcessingStep(0)
    }, PROCESSING_TOTAL_MS)
  }

  const handleReset = () => {
    if (processingTimerRef.current) clearTimeout(processingTimerRef.current)
    if (processingIntervalRef.current) clearInterval(processingIntervalRef.current)

    setMode('upload')
    setFile(null)
    if (videoSrc) URL.revokeObjectURL(videoSrc)
    setVideoSrc(null)
    setCurrentTime(0)
    setDuration(0)
  }

  return (
    <div className="min-h-screen bg-milkyway flex flex-col">
      <Navbar onAboutToggle={() => setAboutOpen((open) => !open)} onLogoClick={handleReset} />
      <AboutPanel isOpen={aboutOpen} onClose={() => setAboutOpen(false)} />

      <main className="flex-1 w-full max-w-[1440px] mx-auto px-2 sm:px-4 lg:px-6 py-2 sm:py-3">
        <div className="relative lg:min-h-[28rem]">
          <div
            className={`transition-all duration-500 ease-out ${mode === 'results'
              ? 'opacity-0 translate-y-3 pointer-events-none absolute inset-0 overflow-hidden'
              : 'opacity-100 translate-y-0 relative'}
            `}
          >
            <div className="grid grid-cols-1 lg:grid-cols-4 gap-3 sm:gap-4 items-start lg:items-stretch">
              <div className="lg:col-span-1">
                <FallClassificationCards variant="sidebar" activeStageKey={null} />
              </div>

              <div className="lg:col-span-3">
                <UploadPanel
                  preview={preview}
                  onFileSelected={handleFileSelected}
                  onProcess={handleProcess}
                  isProcessing={mode === 'processing'}
                  processingStep={processingStep}
                />
              </div>
            </div>
          </div>

          <div
            className={`transition-all duration-500 ease-out ${mode === 'results'
              ? 'opacity-100 translate-y-0 relative'
              : 'opacity-0 translate-y-3 pointer-events-none absolute inset-0 overflow-hidden'}
            `}
          >
            <div className="grid grid-cols-1 lg:grid-cols-4 gap-3 sm:gap-4 items-start lg:items-stretch">
              <div className="lg:col-span-1">
                <FallClassificationCards variant="resultsQuarter" activeStageKey={currentStage?.key || null} />
              </div>

              <ResultsView
                videoSrc={videoSrc}
                stages={stages}
                instabilitySeries={instabilitySeries}
                currentTime={currentTime}
                duration={duration}
                onTimeUpdate={(event) => setCurrentTime(event.currentTarget.currentTime)}
                onLoadedMetadata={(event) => {
                  const mediaDuration = event.currentTarget.duration || 0
                  setDuration(mediaDuration)
                }}
                onSeek={(targetTime) => {
                  setCurrentTime(targetTime)
                }}
                onReset={handleReset}
              />
            </div>
          </div>
        </div>
      </main>

      <footer className="text-center py-1 text-xs leading-tight text-universe/60 font-body">
        2025 FallSight - TIP - All rights reserved
      </footer>
    </div>
  )
}

