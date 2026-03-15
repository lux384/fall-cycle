import { memo, useEffect, useMemo, useRef, useState } from 'react'

const CONNECTIONS = [
  [11, 12], [11, 13], [13, 15], [12, 14], [14, 16],
  [11, 23], [12, 24], [23, 24], [23, 25], [25, 27],
  [24, 26], [26, 28], [27, 31], [28, 32],
]

function findNearestPoseIndex(poseSeries, currentTime) {
  if (!poseSeries?.length) return -1
  let low = 0
  let high = poseSeries.length - 1

  while (low <= high) {
    const mid = Math.floor((low + high) / 2)
    const t = poseSeries[mid].t
    if (t < currentTime) {
      low = mid + 1
    } else if (t > currentTime) {
      high = mid - 1
    } else {
      return mid
    }
  }

  const leftIndex = Math.max(0, high)
  const rightIndex = Math.min(poseSeries.length - 1, low)
  const left = poseSeries[leftIndex]
  const right = poseSeries[rightIndex]
  return Math.abs(left.t - currentTime) <= Math.abs(right.t - currentTime) ? leftIndex : rightIndex
}

function SkeletonCanvas({ poseSeries, currentTime = 0 }) {
  const canvasRef = useRef(null)
  const containerRef = useRef(null)
  const [canvasSize, setCanvasSize] = useState({ width: 0, height: 0 })
  const currentPoseIndex = useMemo(() => findNearestPoseIndex(poseSeries, currentTime), [poseSeries, currentTime])
  const currentPose = currentPoseIndex >= 0 ? poseSeries[currentPoseIndex] : null

  useEffect(() => {
    const element = containerRef.current
    if (!element) return undefined

    const updateSize = () => {
      const rect = element.getBoundingClientRect()
      const width = Math.round(rect.width)
      const height = Math.round(rect.height)
      setCanvasSize((prev) => (
        prev.width === width && prev.height === height ? prev : { width, height }
      ))
    }

    updateSize()
    const rafId = requestAnimationFrame(updateSize)

    if (typeof ResizeObserver === 'undefined') {
      window.addEventListener('resize', updateSize)
      return () => {
        cancelAnimationFrame(rafId)
        window.removeEventListener('resize', updateSize)
      }
    }

    const observer = new ResizeObserver((entries) => {
      const entry = entries[0]
      if (!entry) return
      const width = Math.round(entry.contentRect.width)
      const height = Math.round(entry.contentRect.height)
      setCanvasSize((prev) => (
        prev.width === width && prev.height === height ? prev : { width, height }
      ))
    })

    observer.observe(element)
    window.addEventListener('resize', updateSize)
    return () => {
      cancelAnimationFrame(rafId)
      observer.disconnect()
      window.removeEventListener('resize', updateSize)
    }
  }, [])

  useEffect(() => {
    const element = containerRef.current
    if (!element) return
    const rect = element.getBoundingClientRect()
    const width = Math.round(rect.width)
    const height = Math.round(rect.height)
    if (width && height) {
      setCanvasSize((prev) => (
        prev.width === width && prev.height === height ? prev : { width, height }
      ))
    }
  }, [poseSeries?.length, currentTime])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const liveRect = containerRef.current?.getBoundingClientRect()
    const width = Math.round(liveRect?.width || canvasSize.width)
    const height = Math.round(liveRect?.height || canvasSize.height)
    if (!width || !height) return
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
  }, [canvasSize.height, canvasSize.width, currentPose])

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
    <div ref={containerRef} className="relative rounded-xl overflow-hidden border border-venus/60 bg-black aspect-video">
      <canvas ref={canvasRef} className="w-full h-full block" />
      <div className="absolute left-2 top-2 rounded-full bg-milkyway/90 px-2 py-0.5 text-[10px] sm:text-xs font-body text-galaxy">
        Skeleton View
      </div>
    </div>
  )
}

export default memo(SkeletonCanvas)

