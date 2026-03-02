// Mock fall analysis data
// In production, this would come from backend analytics output.

export const PHASES = [
  { id: 'N', label: 'Normal', fullLabel: 'Normal', color: '#6ECC8E', textColor: '#0d4a24', timeStart: 0.0, timeEnd: 3.1 },
  { id: 'PF', label: 'Pre-Fall', fullLabel: 'Pre-Fall', color: '#F9B94E', textColor: '#5a3500', timeStart: 3.1, timeEnd: 5.6 },
  { id: 'F', label: 'Fall', fullLabel: 'Fall', color: '#EF5A5A', textColor: '#5a0000', timeStart: 5.6, timeEnd: 7.5 },
  { id: 'PO', label: 'Post-Fall', fullLabel: 'Post-Fall', color: '#A78BFA', textColor: '#2e0064', timeStart: 7.5, timeEnd: 10.2 },
]

const TOTAL_DURATION = 10.2

function generateData() {
  const data = []

  for (let t = 0; t <= TOTAL_DURATION; t += 0.2) {
    const phase = PHASES.find((p) => t >= p.timeStart && t <= p.timeEnd) || PHASES[PHASES.length - 1]

    let gradientMag
    let gradientVar
    let trunkDeflection
    const noise = () => (Math.random() - 0.5) * 0.12

    if (phase.id === 'N') {
      gradientMag = 0.14 + Math.sin(t * 2.8) * 0.05 + noise()
      gradientVar = 0.11 + Math.cos(t * 2.1) * 0.03 + noise()
      trunkDeflection = 4 + Math.sin(t * 1.4) * 1.8 + noise() * 3
    } else if (phase.id === 'PF') {
      const progress = (t - phase.timeStart) / (phase.timeEnd - phase.timeStart)
      gradientMag = 0.2 + progress * 0.38 + noise()
      gradientVar = 0.15 + progress * 0.33 + noise()
      trunkDeflection = 7 + progress * 18 + noise() * 4
    } else if (phase.id === 'F') {
      const progress = (t - phase.timeStart) / (phase.timeEnd - phase.timeStart)
      gradientMag = 0.68 + Math.sin(progress * Math.PI) * 0.5 + noise()
      gradientVar = 0.54 + Math.sin(progress * Math.PI) * 0.4 + noise()
      trunkDeflection = 28 + progress * 52 + noise() * 7
    } else {
      const progress = (t - phase.timeStart) / (phase.timeEnd - phase.timeStart)
      gradientMag = 0.36 - progress * 0.22 + noise()
      gradientVar = 0.26 - progress * 0.16 + noise()
      trunkDeflection = 77 - progress * 18 + noise() * 5
    }

    data.push({
      time: parseFloat(t.toFixed(1)),
      gradientMag: parseFloat(Math.max(0, gradientMag).toFixed(3)),
      gradientVar: parseFloat(Math.max(0, gradientVar).toFixed(3)),
      trunkDeflection: parseFloat(Math.max(0, trunkDeflection).toFixed(1)),
      phase: phase.id,
    })
  }

  return data
}

export const mockData = generateData()
export const TOTAL_DURATION_S = TOTAL_DURATION

