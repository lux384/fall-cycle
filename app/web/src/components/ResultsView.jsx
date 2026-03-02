import { useState, useRef, useEffect } from 'react'
import PhaseToggleBar from './PhaseToggleBar'
import FallChart from './FallChart'
import { PHASES, TOTAL_DURATION_S } from '../mockData'

const GRAPHS = [
  { id: 'gradient-mag', title: 'Gradient Magnitude', dataKey: 'gradientMag', unit: '', color: '#334EAC' },
  { id: 'gradient-var', title: 'Gradient Variance', dataKey: 'gradientVar', unit: '', color: '#7096D1' },
  { id: 'trunk-def',    title: 'Trunk Deflection',  dataKey: 'trunkDeflection', unit: '°', color: '#F9B94E' },
]

function getPhaseAtTime(time) {
  return PHASES.find(p => time >= p.timeStart && time <= p.timeEnd) || null
}

export default function ResultsView({ videoUrl, onReset }) {
  const videoRef = useRef(null)
  const [currentTime, setCurrentTime] = useState(0)
  const [videoDuration, setVideoDuration] = useState(TOTAL_DURATION_S)
  const [videoActivePhase, setVideoActivePhase] = useState(null)
  const [chartsPhase, setChartsPhase] = useState('all')

  useEffect(() => {
    const video = videoRef.current
    if (!video) return

    const onTimeUpdate = () => {
      const t = video.currentTime
      const relativeT = (t / video.duration) * TOTAL_DURATION_S
      setCurrentTime(relativeT)
      const phase = getPhaseAtTime(relativeT)
      setVideoActivePhase(phase?.id || null)
    }
    const onLoaded = () => setVideoDuration(video.duration)

    video.addEventListener('timeupdate', onTimeUpdate)
    video.addEventListener('loadedmetadata', onLoaded)
    return () => {
      video.removeEventListener('timeupdate', onTimeUpdate)
      video.removeEventListener('loadedmetadata', onLoaded)
    }
  }, [])

  const jumpToPhase = (phaseId) => {
    const video = videoRef.current
    if (!video) return
    const phase = PHASES.find(p => p.id === phaseId)
    if (!phase) return
    const targetTime = (phase.timeStart / TOTAL_DURATION_S) * (video.duration || TOTAL_DURATION_S)
    video.currentTime = targetTime
    video.play()
  }

  const handleExportPDF = () => {
    window.print()
  }

  return (
    <>
      {/* Video Section */}
      <section className="rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-5 animate-fade-in">
        <div className="flex flex-col gap-3 mb-4 md:flex-row md:items-center md:justify-between">
          <h2 className="font-display font-bold text-galaxy text-lg">Analyze your Fall</h2>
          <hr className="my-0.5 sm:my-1.5 border-planetary/50"/>
          <div className="rounded-xl border border-planetary/40 bg-meteor/70 p-1.5 md:flex-1 md:max-w-[20rem]">
            <PhaseToggleBar
              activePhase={videoActivePhase}
              onPhaseSelect={jumpToPhase}
              showAll={false}
            />
          </div>
          <button
            onClick={onReset}
            className="text-xs text-universe hover:text-planetary font-body transition-colors flex items-center gap-1"
          >
            <svg viewBox="0 0 20 20" fill="currentColor" className="w-3.5 h-3.5">
              <path fillRule="evenodd" d="M4 2a1 1 0 011 1v2.101a7.002 7.002 0 0111.601 2.566 1 1 0 11-1.885.666A5.002 5.002 0 005.999 7H9a1 1 0 010 2H4a1 1 0 01-1-1V3a1 1 0 011-1zm.008 9.057a1 1 0 011.276.61A5.002 5.002 0 0014.001 13H11a1 1 0 110-2h5a1 1 0 011 1v5a1 1 0 11-2 0v-2.101a7.002 7.002 0 01-11.601-2.566 1 1 0 01.61-1.276z" clipRule="evenodd" />
            </svg>
            New video
          </button>
        </div>

        {/* Video Player */}
        <div className="rounded-xl overflow-hidden bg-black">
          <video
            ref={videoRef}
            src={videoUrl}
            className="w-full aspect-video object-contain"
            controls
          />
        </div>
      </section>

      {/* Graphs Section */}
      <section className="lg:col-span-2 rounded-2xl shadow-sm shadow-universe/10 border border-2 border-planetary p-5 animate-fade-in">
        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="font-display font-bold text-galaxy text-lg">Graphs</h2>
          <div className="flex items-center gap-2 rounded-xl border border-planetary/40 bg-meteor/70 p-1.5">
            <span className="px-1 text-xs font-display font-semibold text-galaxy/80">Filter</span>
            <PhaseToggleBar
              activePhase={chartsPhase}
              onPhaseSelect={setChartsPhase}
              showAll={true}
            />
          </div>
        </div>
        <hr className="my-2 sm:my-3 border-planetary/50"/>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {GRAPHS.map((graph) => (
            <div key={graph.id}>
              <FallChart
                title={graph.title}
                dataKey={graph.dataKey}
                unit={graph.unit}
                color={graph.color}
                activePhase={chartsPhase}
                currentTime={currentTime}
              />
            </div>
          ))}
        </div>
      </section>

      {/* Export */}
      <div className="lg:col-span-2 flex justify-end pb-4">
        <button
          onClick={handleExportPDF}
          className="flex items-center gap-2 px-6 py-3 bg-planetary text-white rounded-full font-display font-semibold text-sm hover:bg-galaxy transition-all shadow-md shadow-planetary/30 hover:shadow-galaxy/30 active:scale-95"
        >
          <svg viewBox="0 0 20 20" fill="currentColor" className="w-4 h-4">
            <path fillRule="evenodd" d="M6 2a2 2 0 00-2 2v12a2 2 0 002 2h8a2 2 0 002-2V7.414A2 2 0 0015.414 6L12 2.586A2 2 0 0010.586 2H6zm5 6a1 1 0 10-2 0v3.586l-1.293-1.293a1 1 0 10-1.414 1.414l3 3a1 1 0 001.414 0l3-3a1 1 0 00-1.414-1.414L11 11.586V8z" clipRule="evenodd" />
          </svg>
          Export Report
        </button>
      </div>
    </>
  )
}
