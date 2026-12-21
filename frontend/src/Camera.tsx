import { useImperativeHandle, type Ref, useEffect, useRef, useState, type ReactNode } from 'react'

const home = { x: 0, y: 0, scale: 1 }

export type Lens = { read:()=>typeof home, move:(next?:typeof home)=>void }

export function Camera({ enabled, children, lens }: { lens?:Ref<Lens>, enabled: boolean, children: ReactNode }) {
  const [view, setView] = useState(home)
  const drag = useRef<{ id: number, x: number, y: number } | null>(null)
  const [origin, setOrigin] = useState<{ label: string, view: typeof home, trigger: HTMLElement } | null>(null)
  const [animate, setAnimate] = useState(false)

  useImperativeHandle(lens, () => ({
    read:()=>view,
    move:(next=home)=>{
      drag.current = null
      setAnimate(true)
      setView(next)
    }
  }))
  function enter(target: EventTarget) {
    if (lens) return
    if (!(target instanceof Element)) return
    const item = target.closest<HTMLElement>('.planets li')
    if (!item) return
    const map = viewport.current!
    const label = item.querySelector('[role=img]')?.getAttribute('aria-label')?.split(' · ')[0]
    if (!label) return
    const trigger = item.querySelector('button') ?? item
    setAnimate(true)
    setOrigin({ label, view: origin?.view ?? view, trigger })
    const scale = 2
    setView({
      x: (map.clientWidth / 2 - item.offsetLeft) * scale,
      y: (map.clientHeight / 2 - item.offsetTop) * scale,
      scale,
    })
  }
  const viewport = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!enabled) return
    const map = viewport.current!
    function overview() { setAnimate(false); setView(home) }
    map.addEventListener('overview', overview)
    function zoom(event: WheelEvent) {
      event.preventDefault()
      if (drag.current) return
      const bounds = map.getBoundingClientRect()
      const x = event.clientX - bounds.left - bounds.width / 2
      const y = event.clientY - bounds.top - bounds.height / 2
      setAnimate(false)
      setView(previous => {
        const scale = Math.max(.5, Math.min(4, previous.scale * Math.exp(-event.deltaY / 600)))
        const ratio = scale / previous.scale
        return { scale, x: x + (previous.x - x) * ratio, y: y + (previous.y - y) * ratio }
      })
    }
    function reset(event: KeyboardEvent) {
      if (event.key !== 'Home' || event.defaultPrevented || event.isComposing) return
      if (event.target instanceof Element && event.target.closest('input, textarea, select, [contenteditable]')) return
      event.preventDefault()
      drag.current = null
      setOrigin(null)
      setAnimate(true)
      setView(home)
    }
    map.addEventListener('wheel', zoom, { passive: false })
    window.addEventListener('keydown', reset)
    return () => {
      map.removeEventListener('overview', overview)
      map.removeEventListener('wheel', zoom)
      window.removeEventListener('keydown', reset)
    }
  }, [enabled])

  return <div ref={viewport} className="viewport" aria-keyshortcuts="Home Shift+Enter" role="region" aria-label="知识星图"
    onFocus={event => {
      const item = event.target
      if (!item.matches('.celestial') || !(event.relatedTarget instanceof Element && event.relatedTarget.hasAttribute('data-locate'))) return
      setAnimate(true)
      setView({x: event.currentTarget.clientWidth / 2 - item.offsetLeft,
        y: event.currentTarget.clientHeight / 2 - item.offsetTop, scale: 1})
    }}
    onDoubleClick={event => enter(event.target)}
    onKeyDown={event => {
      if (event.shiftKey && event.key === 'Enter') {
        event.preventDefault()
        enter(event.target)
      }
    }}
    onPointerDown={event => {
      if (!enabled || event.button !== 0 || (event.target as Element).closest('li, button, .core, span')) return
      setAnimate(false)
      event.currentTarget.setPointerCapture?.(event.pointerId)
      drag.current = { id: event.pointerId, x: event.clientX - view.x, y: event.clientY - view.y }
    }}
    onPointerMove={event => {
      const start = drag.current
      if (start?.id === event.pointerId) {
        setView({ ...view, x: event.clientX - start.x, y: event.clientY - start.y })
      }
    }}
    onPointerUp={() => drag.current = null}
    onLostPointerCapture={() => drag.current = null}>
    <div className="sky" data-animate={animate} role="group" aria-label={origin ? origin.label + '模块' : '全景'}
      style={{ transform: `translate(${view.x}px, ${view.y}px) scale(${view.scale})` }}>
      {children}
    </div>
    {origin && <div className="breadcrumb">
      <button onClick={() => {
        setAnimate(true)
        setView(origin.view)
        setOrigin(null)
        origin.trigger.focus({ preventScroll: true })
      }}>返回全景</button>
      <strong aria-live="polite"> / {origin.label}模块</strong>
    </div>}
  </div>
}
