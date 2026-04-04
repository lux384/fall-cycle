const PLAYABLE_VIDEO_TYPES = [
  'video/mp4',
  'video/webm',
]

const PLAYABLE_VIDEO_EXTENSIONS = ['mp4', 'webm']
const MEDIA_ERROR_MESSAGES = {
  1: 'Video loading was aborted before playback completed.',
  2: 'A network error interrupted video loading.',
  3: 'The browser could not decode this video for preview playback.',
  4: 'This video container or codec is not supported for browser preview.',
}

function getVideoElement() {
  if (typeof document === 'undefined') return null
  return document.createElement('video')
}

function getExtension(fileName = '') {
  const match = /\.([a-z0-9]+)$/i.exec(fileName)
  return match ? match[1].toLowerCase() : ''
}

export function getAcceptedVideoExtensions() {
  return PLAYABLE_VIDEO_EXTENSIONS.map((ext) => `.${ext}`).join(',')
}

export function getSupportedVideoLabel() {
  return PLAYABLE_VIDEO_EXTENSIONS.map((ext) => ext.toUpperCase()).join(', ')
}

export function getUnplayableVideoMessage() {
  return `This app currently supports browser-playable videos only: ${getSupportedVideoLabel()}. Convert other files before uploading.`
}

export function getPreviewFailureMessage(mediaErrorMessage = '') {
  const suffix = mediaErrorMessage ? ` Details: ${mediaErrorMessage}` : ''
  return `Browser preview failed for this file, but analysis can still continue if processing succeeds.${suffix}`
}

export function describeVideoElementError(mediaError) {
  if (!mediaError) return null
  const code = Number(mediaError.code) || 0
  return {
    code,
    message: MEDIA_ERROR_MESSAGES[code] || 'The browser reported an unknown video preview error.',
  }
}

export function buildVideoDiagnosticPayload({ file, previewUrl, surface, videoElement }) {
  const error = describeVideoElementError(videoElement?.error)
  return {
    surface,
    fileName: file?.name || null,
    mimeType: file?.type || '(empty)',
    previewUrl: previewUrl || null,
    currentSrc: videoElement?.currentSrc || previewUrl || null,
    readyState: typeof videoElement?.readyState === 'number' ? videoElement.readyState : null,
    networkState: typeof videoElement?.networkState === 'number' ? videoElement.networkState : null,
    duration: Number.isFinite(videoElement?.duration) ? videoElement.duration : null,
    videoWidth: Number.isFinite(videoElement?.videoWidth) ? videoElement.videoWidth : null,
    videoHeight: Number.isFinite(videoElement?.videoHeight) ? videoElement.videoHeight : null,
    error,
  }
}

export function isBrowserPlayableVideo(file) {
  if (!file) return false

  const extension = getExtension(file.name)
  if (!PLAYABLE_VIDEO_EXTENSIONS.includes(extension)) return false

  const video = getVideoElement()
  if (!video) return PLAYABLE_VIDEO_TYPES.includes(file.type)

  const mimeCandidates = [file.type, ...PLAYABLE_VIDEO_TYPES.filter((type) => !file.type || type !== file.type)]
  const canPlayAny = mimeCandidates.some((mime) => {
    if (!mime) return false
    return video.canPlayType(mime) !== ''
  })

  return canPlayAny
}
