const PLAYABLE_VIDEO_TYPES = [
  'video/mp4',
  'video/webm',
]

const PLAYABLE_VIDEO_EXTENSIONS = ['mp4', 'webm']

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
