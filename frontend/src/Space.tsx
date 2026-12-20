import { useEffect, useRef } from 'react'
import './space.css'

function draw(layer: HTMLCanvasElement, near: boolean) {
  if (!window.CanvasRenderingContext2D) return
  const ctx = layer.getContext('2d')
  if (!ctx) return
  const w = layer.clientWidth
  const h = layer.clientHeight
  const scale = Math.min(devicePixelRatio, 2)
  layer.width = w * scale
  layer.height = h * scale
  ctx.scale(scale, scale)
  let seed = near ? 159 : 731
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647

  // A broken diagonal ribbon, denser toward the two outer arms.
  if (!near) {
    ctx.globalCompositeOperation = 'lighter'
    for (let i = 0; i < 1800; i++) {
      const t = random()
      const x = t * w
      const y = (.78 - .62 * t + .09 * Math.sin(10 * t) + (random() + random() - 1) * .19) * h
      const r = (4 + 110 * random() ** 3) * Math.min(w, h) / 850
      const glow = ctx.createRadialGradient(x, y, 0, x, y, r)
      glow.addColorStop(0, t < .55 ? '#52baff' : '#bb97ff')
      glow.addColorStop(1, 'transparent')
      ctx.globalAlpha = .004 + .045 * Math.abs(t - .5)
      ctx.fillStyle = glow
      ctx.fillRect(x - r, y - r, 2 * r, 2 * r)
    }
  }
  for (let i = 0; i < w * h / (near ? 8200 : 620); i++) {
    const x = random() * w
    const y = random() * h
    const radius = near ? .6 + random() ** 5 : .2 + random() * .52
    ctx.globalAlpha = .2 + random() * .7
    ctx.fillStyle = random() > .88 ? '#ffdfae' : '#d0e8ff'
    if (near) {
      ctx.shadowColor = ctx.fillStyle
      ctx.shadowBlur = scale * radius * 5
    }
    ctx.beginPath()
    ctx.arc(x, y, radius, 0, Math.PI * 2)
    ctx.fill()
  }
}

export function Space({reducedMotion}: {reducedMotion?:boolean}={}) {
  const far = useRef<HTMLCanvasElement>(null)
  const near = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const layers = [far.current!, near.current!]
    const paint = () => layers.forEach((layer, i) => draw(layer, i === 1))
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)')
    function move(event: PointerEvent) {
      if (reducedMotion ?? reduced?.matches) return
      layers.forEach((layer, i) => {
        const depth = i ? 36 : 10
        const x = (.5 - event.clientX / innerWidth) * depth
        const y = (.5 - event.clientY / innerHeight) * depth
        layer.style.transform = `translate(${x}px, ${y}px)`
      })
    }
    const reset = () => layers.forEach(layer => layer.style.transform = '')
    reset()
    paint()
    window.addEventListener('resize', paint)
    window.addEventListener('pointermove', move)
    reduced?.addEventListener('change', reset)
    return () => {
      window.removeEventListener('resize', paint)
      window.removeEventListener('pointermove', move)
      reduced?.removeEventListener('change', reset)
    }
  }, [reducedMotion])
  return (
    <div className="space">
      <canvas ref={far} aria-hidden="true" />
      <canvas ref={near} aria-hidden="true" />
    </div>
  )
}
