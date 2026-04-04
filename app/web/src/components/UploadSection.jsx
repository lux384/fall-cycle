import { useCallback, useEffect, useRef, useState } from 'react'
import ProcessingOverlay from './ProcessingOverlay'
import {
  getAcceptedVideoExtensions,
  getSupportedVideoLabel,
  getUnplayableVideoMessage,
  isBrowserPlayableVideo,
} from '../videoSupport'

const ACCEPTED_EXT = getAcceptedVideoExtensions()

export default function UploadPanel({
  preview,
  videoPlaybackError = '',
  onVideoPreviewEvent,
  onFileSelected,
  onProcess,
  isProcessing = false,
  processingStep = 0,
  externalError = '',
}) {
  const inputRef = useRef(null)
  const [dragging, setDragging] = useState(false)
  const [error, setError] = useState('')
  const [acceptedFlash, setAcceptedFlash] = useState(false)

  const hasPreview = Boolean(preview?.file && preview?.src)
  const showPreviewFallback = hasPreview && Boolean(videoPlaybackError)

  const validate = useCallback((file) => {
    if (!file) return false
    if (isBrowserPlayableVideo(file)) {
      setError('')
      return true
    }
    setError(getUnplayableVideoMessage())
    return false
  }, [])

  const handleFile = useCallback((file) => {
    if (validate(file)) {
      setAcceptedFlash(true)
      onFileSelected(file)
    }
  }, [onFileSelected, validate])

  useEffect(() => {
    if (!acceptedFlash) return undefined
    const timer = setTimeout(() => setAcceptedFlash(false), 420)
    return () => clearTimeout(timer)
  }, [acceptedFlash])

  const onDrop = useCallback((event) => {
    event.preventDefault()
    setDragging(false)
    const file = event.dataTransfer.files?.[0]
    if (file) handleFile(file)
  }, [handleFile])

  const onDragOver = (event) => {
    event.preventDefault()
    event.dataTransfer.dropEffect = 'copy'
    setDragging(true)
  }

  const onDragLeave = () => setDragging(false)

  return (
    <section className="rounded-2xl shadow-sm shadow-universe/10 border-2 border-planetary p-3 sm:p-4 h-full bg-milkyway grid grid-rows-[auto_auto_1fr_auto] gap-3">
      <h2 className="font-display font-extrabold text-planetary text-lg sm:text-xl">Analyze your Fall</h2>
      <hr className="border-planetary/50" />

      <div
        className={`relative rounded-xl border-2 border-dashed transition-all duration-300 ${isProcessing ? 'cursor-default' : 'cursor-pointer'}
        ${dragging ? 'dropzone-active border-planetary bg-sky' : 'border-venus/60 bg-meteor/50 hover:border-planetary/60 hover:bg-sky/30'}
        ${acceptedFlash ? 'dropzone-accepted' : ''}
        ${isProcessing ? 'p-0' : hasPreview ? 'p-3' : 'p-6 sm:p-8'}
        h-full flex items-center justify-center overflow-hidden`}
        onDrop={isProcessing ? undefined : onDrop}
        onDragOver={isProcessing ? undefined : onDragOver}
        onDragLeave={isProcessing ? undefined : onDragLeave}
        onClick={isProcessing ? undefined : () => inputRef.current?.click()}
      >
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPTED_EXT}
          className="hidden"
          onChange={(event) => {
            handleFile(event.target.files?.[0])
            event.target.value = ''
          }}
          disabled={isProcessing}
        />

        {hasPreview && isProcessing ? (
          <div className="absolute inset-0 z-0 pointer-events-none bg-galaxy/20 ui-pop-in">
            {showPreviewFallback ? (
              <div className="w-full h-full flex items-center justify-center px-5 text-center bg-slate-500/70">
                <div>
                  <p className="font-display font-semibold text-white text-sm">Preview unavailable</p>
                  <p className="text-xs font-body text-white/85 mt-2">{videoPlaybackError}</p>
                </div>
              </div>
            ) : (
              <video
                key={preview.src}
                src={preview.src}
                className="w-full h-full object-cover"
                controls={false}
                autoPlay
                loop
                muted
                playsInline
                preload="metadata"
                onLoadedMetadata={(event) => onVideoPreviewEvent?.('upload-processing', 'loadedmetadata', event.currentTarget)}
                onCanPlay={(event) => onVideoPreviewEvent?.('upload-processing', 'canplay', event.currentTarget)}
                onError={(event) => onVideoPreviewEvent?.('upload-processing', 'error', event.currentTarget)}
              />
            )}
          </div>
        ) : hasPreview ? (
          <div className="w-full h-full flex flex-col items-center justify-center gap-3 ui-pop-in">
            <div className="h-[1in] sm:h-[3in] min-h-[8rem] max-h-full flex items-center justify-center">
              {showPreviewFallback ? (
                <div className="w-full h-full rounded-lg border border-venus/60 bg-slate-500/80 flex items-center justify-center px-4 text-center">
                  <div>
                    <p className="font-display font-semibold text-white text-sm">Preview unavailable</p>
                    <p className="text-xs font-body text-white/85 mt-2">{videoPlaybackError}</p>
                    <p className="text-[11px] font-body text-white/70 mt-2">Processing can still continue with this file.</p>
                  </div>
                </div>
              ) : (
                <video
                  key={preview.src}
                  src={preview.src}
                  className="w-full h-full object-contain rounded-lg border border-venus/60 bg-sky/20"
                  controls={false}
                  muted
                  playsInline
                  preload="metadata"
                  onLoadedMetadata={(event) => onVideoPreviewEvent?.('upload', 'loadedmetadata', event.currentTarget)}
                  onCanPlay={(event) => onVideoPreviewEvent?.('upload', 'canplay', event.currentTarget)}
                  onError={(event) => onVideoPreviewEvent?.('upload', 'error', event.currentTarget)}
                />
              )}
            </div>
            <div className="flex items-center gap-2 bg-sky rounded-full px-3 py-1">
              <svg viewBox="0 0 20 20" fill="currentColor" className="w-4 h-4 text-planetary flex-shrink-0">
                <path fillRule="evenodd" d="M4 3a2 2 0 00-2 2v10a2 2 0 002 2h12a2 2 0 002-2V5a2 2 0 00-2-2H4zm3 2h6v4H7V5zm8 8v2h1v-2h-1zm-2-8h2v2h-2V5zm2 4h-2v2h2V9zm-4-4h2v2h-2V5zm0 4h2v2h-2V9zm-2-4h2v2h-2V5zm0 4h2v2h-2V9zm-4 4v2h8v-2H7zm-2-4H3v2h2v-2zm0-2H3V7h2v2zm0-4H3V5h2v2z" clipRule="evenodd" />
              </svg>
              <span className="text-xs font-body font-medium text-planetary truncate max-w-xs">
                {preview.file.name}
              </span>
              <button
                onClick={(event) => {
                  event.stopPropagation()
                  onFileSelected(null)
                }}
                className="ml-1 text-universe hover:text-galaxy transition-colors duration-200 text-base leading-none"
                aria-label="Remove file"
                disabled={isProcessing}
              >
                &times;
              </button>
            </div>
          </div>
        ) : (
          <div className="w-full h-full flex flex-col items-center justify-center gap-3 pointer-events-none ui-pop-in">
            <div className="w-12 h-12 rounded-full bg-sky flex items-center justify-center">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="w-6 h-6 text-planetary">
                <path strokeLinecap="round" strokeLinejoin="round" d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
              </svg>
            </div>
            <div className="text-center">
              <p className="font-display font-semibold text-galaxy text-sm">Drop your video here</p>
              <p className="text-xs text-universe/70 mt-0.5">or click to browse</p>
            </div>
            <p className="text-xs text-universe/50 font-body">Supported formats: {getSupportedVideoLabel()}</p>
          </div>
        )}

        {isProcessing && <ProcessingOverlay step={processingStep} />}
      </div>

      <div className="flex items-center gap-3">
        {(error || externalError) && (
          <p className="text-xs text-red-500 font-body">
            {error || externalError}
          </p>
        )}

        <div className="ml-auto">
          <button
            onClick={onProcess}
            disabled={!hasPreview || isProcessing}
            className={`px-6 py-2.5 rounded-full font-display font-semibold text-sm transition-all duration-200
              ${hasPreview && !isProcessing
                ? 'bg-planetary text-white hover:bg-galaxy shadow-md shadow-planetary/30 hover:shadow-galaxy/30 hover:-translate-y-0.5 active:scale-95'
                : 'bg-meteor text-universe/50 cursor-not-allowed'}
            `}
          >
            {isProcessing ? 'Processing...' : 'Process Video'}
          </button>
        </div>
      </div>
    </section>
  )
}
