import { lazy, Suspense } from 'react'
import './planets.css'

const Scene = lazy(() => import('./PlanetScene'))

export const planets = [
  { label: '光的折射', type: '海洋行星', x: .21, y: .37, scale: 1, color: '#62c7ff', seed: 17 },
  { label: '三棱镜', type: '环状气态行星', x: .78, y: .27, scale: .82, color: '#e9ae78', seed: 32 },
  { label: '可见光谱', type: '岩石行星', x: .72, y: .73, scale: .61, color: '#ec7962', seed: 58 },
] as const

const webgl = typeof WebGL2RenderingContext !== 'undefined' && !!document.createElement('canvas').getContext('webgl2')

export function DemoPlanets() {
  return (
    <div className="planets">
      <ul aria-label="示例知识节点">
        {planets.map(p => (
          <li key={p.label} style={{ left: p.x * 100 + '%', top: p.y * 100 + '%' }}>
            <div role="img" aria-label={p.label + ' · ' + p.type}
              style={{ marginTop: 'calc(var(--diameter) * ' + (-p.scale / 2) + ')', width: 'calc(var(--diameter) * ' + p.scale + ')', color: p.color }} />
            {p.label}
          </li>
        ))}
      </ul>
      {webgl &&
        <Suspense fallback={null}><Scene /></Suspense>}
    </div>
  )
}


