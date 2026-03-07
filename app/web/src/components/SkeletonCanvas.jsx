import { useEffect, useMemo, useRef } from 'react'

const CONNECTIONS = [
  [11, 12], [11, 13], [13, 15], [12, 14], [14, 16],
  [11, 23], [12, 24], [23, 24], [23, 25], [25, 27],
  [24, 26], [26, 28], [27, 31], [28, 32],
]

function findNearestPose(poseSeries, currentTime) {
  if (!poseSeries?.length) return null
  let best = poseSeries[0]
  let bestDist = Math.abs(best.t - currentTime)
  for (let i = 1; i < poseSeries.length; i += 1) {
    const d = Math.abs(poseSeries[i].t - currentTime)
    if (d < bestDist) {
      best = poseSeries[i]
      bestDist = d
    }
  }
  return best
}

export default function SkeletonCanvas({ poseSeries, currentTime = 0 }) {
  const canvasRef = useRef(null)
  const currentPose = useMemo(() => findNearestPose(poseSeries, currentTime), [poseSeries, currentTime])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const width = canvas.clientWidth
    const height = canvas.clientHeight
    canvas.width = width
    canvas.height = height

    ctx.fillStyle = '#000000'
    ctx.fillRect(0, 0, width, height)

    if (!currentPose?.landmarks?.length) return

    const pts = currentPose.landmarks
    ctx.strokeStyle = '#6ECC8E'
    ctx.lineWidth = 2
    for (const [a, b] of CONNECTIONS) {
      const p1 = pts[a]
      const p2 = pts[b]
      if (!p1 || !p2) continue
      if (!Number.isFinite(p1.x) || !Number.isFinite(p1.y) || !Number.isFinite(p2.x) || !Number.isFinite(p2.y)) continue
      ctx.beginPath()
      ctx.moveTo(p1.x * width, p1.y * height)
      ctx.lineTo(p2.x * width, p2.y * height)
      ctx.stroke()
    }

    ctx.fillStyle = '#F9B94E'
    for (const p of pts) {
      if (!p) continue
      if (!Number.isFinite(p.x) || !Number.isFinite(p.y)) continue
      const x = p.x * width
      const y = p.y * height
      ctx.beginPath()
      ctx.arc(x, y, 2.8, 0, Math.PI * 2)
      ctx.fill()
    }
  }, [currentPose])

  if (!poseSeries?.length) {
    return (
      <div className="relative rounded-xl overflow-hidden border border-venus/60 bg-black aspect-video flex items-center justify-center">
        <span className="rounded-full bg-milkyway/90 px-3 py-1 text-xs sm:text-sm font-body text-galaxy border border-venus/60">
          Skeleton unavailable
        </span>
      </div>
    )
  }

  return (
    <div className="relative rounded-xl overflow-hidden border border-venus/60 bg-black aspect-video">
      <canvas ref={canvasRef} className="w-full h-full block" />
      <div className="absolute left-2 top-2 rounded-full bg-milkyway/90 px-2 py-0.5 text-[10px] sm:text-xs font-body text-galaxy">
        Skeleton View
      </div>
    </div>
  )
}

