// Mock fall analysis data
// In production, this would come from the backend API response.

export const PHASES = [
  { id: 'N',   label: 'Normal',    fullLabel: 'Normal',    color: '#6ECC8E', textColor: '#0d4a24', timeStart: 0,    timeEnd: 4.5  },
  { id: 'PrF', label: 'Pre-Fall',  fullLabel: 'Pre-Fall',  color: '#F9B94E', textColor: '#5a3500', timeStart: 4.5,  timeEnd: 7.0  },
  { id: 'F',   label: 'Fall',      fullLabel: 'Fall',      color: '#EF5A5A', textColor: '#5a0000', timeStart: 7.0,  timeEnd: 9.2  },
  { id: 'PoF', label: 'Post-Fall', fullLabel: 'Post-Fall', color: '#A78BFA', textColor: '#2e0064', timeStart: 9.2,  timeEnd: 14.0 },
]

const TOTAL_DURATION = 14.0

// Generate mock chart data points (one point per 0.2 seconds)
function generateData() {
  const data = []
  for (let t = 0; t <= TOTAL_DURATION; t += 0.2) {
    const phase = PHASES.find(p => t >= p.timeStart && t <= p.timeEnd) || PHASES[PHASES.length - 1]
    
    let gradientMag, gradientVar, trunkDeflection
    const noise = () => (Math.random() - 0.5) * 0.15

    if (phase.id === 'N') {
      gradientMag = 0.15 + Math.sin(t * 3) * 0.05 + noise()
      gradientVar = 0.12 + Math.cos(t * 2) * 0.03 + noise()
      trunkDeflection = 5 + Math.sin(t * 1.5) * 2 + noise() * 3
    } else if (phase.id === 'PrF') {
      const progress = (t - phase.timeStart) / (phase.timeEnd - phase.timeStart)
      gradientMag = 0.2 + progress * 0.4 + noise()
      gradientVar = 0.15 + progress * 0.35 + noise()
      trunkDeflection = 7 + progress * 18 + noise() * 5
    } else if (phase.id === 'F') {
      const progress = (t - phase.timeStart) / (phase.timeEnd - phase.timeStart)
      gradientMag = 0.7 + Math.sin(progress * Math.PI) * 0.5 + noise()
      gradientVar = 0.55 + Math.sin(progress * Math.PI) * 0.4 + noise()
      trunkDeflection = 30 + progress * 55 + noise() * 8
    } else {
      const progress = (t - phase.timeStart) / (phase.timeEnd - phase.timeStart)
      gradientMag = 0.35 - progress * 0.2 + noise()
      gradientVar = 0.25 - progress * 0.15 + noise()
      trunkDeflection = 80 - progress * 20 + noise() * 5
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
