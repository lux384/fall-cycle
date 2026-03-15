export const STAGE_CONFIG = {
  N: {
    key: 'N',
    label: 'Normal',
    shortLabel: 'N',
    color: '#6ECC8E',
    textColor: '#0d4a24',
    badgeClass: 'badge-normal',
  },
  PF: {
    key: 'PF',
    label: 'Pre-Fall',
    shortLabel: 'PF',
    color: '#F9B94E',
    textColor: '#5a3500',
    badgeClass: 'badge-prefall',
  },
  F: {
    key: 'F',
    label: 'Fall',
    shortLabel: 'F',
    color: '#EF5A5A',
    textColor: '#5a0000',
    badgeClass: 'badge-fall',
  },
  PO: {
    key: 'PO',
    label: 'Post-Fall',
    shortLabel: 'PO',
    color: '#A78BFA',
    textColor: '#2e0064',
    badgeClass: 'badge-postfall',
  },
}

export const STAGE_ORDER = ['N', 'PF', 'F', 'PO']

export const DEFAULT_STAGES = [
  { key: 'N', label: STAGE_CONFIG.N.label, start: 0, end: 3.1 },
  { key: 'PF', label: STAGE_CONFIG.PF.label, start: 3.1, end: 5.6 },
  { key: 'F', label: STAGE_CONFIG.F.label, start: 5.6, end: 7.5 },
  { key: 'PO', label: STAGE_CONFIG.PO.label, start: 7.5, end: 10.2 },
]

export const FALL_CLASSIFICATION_CONTENT = [
  {
    key: 'N',
    description: 'Subject is standing or moving normally with stable posture and balanced gait.',
  },
  {
    key: 'PF',
    description: 'Initial loss of balance detected. Body shows instability patterns.',
  },
  {
    key: 'F',
    description: 'Active fall in progress. Rapid descent and loss of postural control detected.',
  },
  {
    key: 'PO',
    description: 'Subject down after fall. Critical assessment window.',
  },
]

export function getStageByTime(stages, time) {
  if (!stages?.length) return null
  if (time < stages[0].start) return stages[0]
  let low = 0
  let high = stages.length - 1

  while (low <= high) {
    const mid = Math.floor((low + high) / 2)
    const stage = stages[mid]
    if (time < stage.start) {
      high = mid - 1
    } else if (time >= stage.end) {
      low = mid + 1
    } else {
      return stage
    }
  }

  return stages[Math.min(low, stages.length - 1)] || stages[stages.length - 1]
}

export function formatVideoTime(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return '00:00'
  const mins = Math.floor(seconds / 60)
  const secs = Math.floor(seconds % 60)
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`
}

export function makeDummyInstabilitySeries(totalSeconds = 11) {
  const series = []
  for (let t = 0; t <= totalSeconds; t += 1) {
    let value = 18
    if (t >= 3 && t < 6) value = 40 + (t - 3) * 12
    if (t >= 6 && t < 8) value = 82 + (t - 6) * 8
    if (t >= 8) value = Math.max(28, 72 - (t - 8) * 14)
    series.push({ t, value: Math.max(0, Math.min(100, Math.round(value))) })
  }
  return series
}

export function getInstabilityAtTime(series, time) {
  if (!series?.length) return 0
  let low = 0
  let high = series.length - 1

  while (low <= high) {
    const mid = Math.floor((low + high) / 2)
    const point = series[mid]
    if (point.t < time) {
      low = mid + 1
    } else if (point.t > time) {
      high = mid - 1
    } else {
      return point.value
    }
  }

  const left = series[Math.max(0, high)]
  const right = series[Math.min(series.length - 1, low)]
  if (!left) return right?.value ?? 0
  if (!right) return left.value
  return Math.abs(left.t - time) <= Math.abs(right.t - time) ? left.value : right.value
}

