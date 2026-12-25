import { expect, test, vi } from 'vitest'
import { fireEvent, render } from '@testing-library/react'
import App from './LegacyApp'

test('pointer movement shifts the foreground farther until reduced motion is enabled', () => {
  const motion = new EventTarget()
  vi.stubGlobal('matchMedia', () => motion)
  const view = render(<App />)
  try {
    const layers = [...view.container.querySelectorAll('canvas[aria-hidden=true]')] as HTMLCanvasElement[]
    expect(layers.length).toBeGreaterThanOrEqual(2)
    const offsets = () => layers.map(layer => layer.style.transform)
    const initial = offsets()
    fireEvent.pointerMove(window, { clientX: innerWidth, clientY: 0 })
    expect(offsets()).not.toEqual(initial)
    expect(new Set(offsets()).size).toBeGreaterThan(1)
    Object.assign(motion, { matches: true })
    motion.dispatchEvent(new Event('change'))
    fireEvent.pointerMove(window, { clientX: 0, clientY: innerHeight })
    expect(offsets()).toEqual(initial)
  } finally {
    view.unmount()
    vi.unstubAllGlobals()
  }
})
