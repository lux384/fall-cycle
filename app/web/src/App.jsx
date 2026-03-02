import { useState } from 'react'
import Navbar from './components/Navbar'
import AboutPanel from './components/AboutPanel'
import ClassificationCards from './components/ClassificationCards'
import UploadSection from './components/UploadSection'
import ProcessingView from './components/ProcessingView'
import ResultsView from './components/ResultsView'

// App states: 'upload' | 'processing' | 'results'
export default function App() {
  const [appState, setAppState] = useState('upload')
  const [aboutOpen, setAboutOpen] = useState(false)
  const [videoFile, setVideoFile] = useState(null)
  const [videoUrl, setVideoUrl] = useState(null)

  const handleFileSelect = (file) => {
    setVideoFile(file)
    if (videoUrl) URL.revokeObjectURL(videoUrl)
    setVideoUrl(URL.createObjectURL(file))
  }

  const handleProcess = () => {
    if (!videoFile) return
    setAppState('processing')
    // Simulate processing delay
    setTimeout(() => {
      setAppState('results')
    }, 3500)
  }

  const handleReset = () => {
    setAppState('upload')
    setVideoFile(null)
    if (videoUrl) URL.revokeObjectURL(videoUrl)
    setVideoUrl(null)
  }

  return (
    <div className="min-h-screen lg:h-screen lg:overflow-hidden bg-milkyway flex flex-col">
      <Navbar onAboutToggle={() => setAboutOpen(o => !o)} onLogoClick={handleReset} />

      {/* About Panel */}
      <AboutPanel isOpen={aboutOpen} onClose={() => setAboutOpen(false)} />

      {/* Main Content */}
      <main className="flex-1 w-full max-w-full mx-auto px-4 py-6 lg:overflow-hidden">
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6 items-start lg:h-full">
          <div className="lg:col-span-1 lg:sticky lg:top-0 lg:self-start lg:h-full lg:max-h-full lg:overflow-hidden">
            <ClassificationCards />
          </div>

          <div className="lg:col-span-3 lg:h-full lg:overflow-y-auto lg:pr-1">
            {appState === 'upload' && (
              <UploadSection
                videoFile={videoFile}
                videoUrl={videoUrl}
                onFileSelect={handleFileSelect}
                onProcess={handleProcess}
              />
            )}

            {appState === 'processing' && (
              <ProcessingView videoUrl={videoUrl} />
            )}

            {appState === 'results' && (
              <ResultsView videoUrl={videoUrl} onReset={handleReset} />
            )}
          </div>
        </div>
      </main>

      <footer className="text-center py-0.5 sm:py-1 text-xs leading-tight text-universe/60 font-body">
        2025 FallSight · TIP · All rights reserved
      </footer>
    </div>
  )
}

