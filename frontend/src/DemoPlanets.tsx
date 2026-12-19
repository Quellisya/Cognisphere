import { Graph } from './Graph'
import { createPortal } from 'react-dom'
import { useCallback, useRef, useState, useEffect, lazy, Suspense } from 'react'
import './planets.css'

const Scene = lazy(() => import('./PlanetScene'))

export const planets = [
  { label: '光的折射', type: '海洋行星', x: .25, y: .37, scale: 1, color: '#62c7ff', seed: 17 },
  { label: '三棱镜', type: '环状气态行星', x: .69, y: .27, scale: .82, color: '#e9ae78', seed: 32 },
  { label: '可见光谱', type: '岩石行星', x: .72, y: .73, scale: .61, color: '#ec7962', seed: 58 },
] as const

const webgl = typeof WebGL2RenderingContext !== 'undefined' && !!document.createElement('canvas').getContext('webgl2')

const notes = {
  光的折射: ['光穿过不同介质时，传播方向可能改变。', '空气与水的光路图', '入射角与折射角测量表'],
  三棱镜: ['三棱镜通过色散分离白光中的不同颜色。', '白光分解实验步骤', '色带观察记录'],
  可见光谱: ['人眼能感知的光按波长排列形成连续色带。', '波长对照表', '光谱标注练习'],
}
type Planet = typeof planets[number]
const neighbors = (p: Planet) => planets.filter(other => other !== p && [p.label, other.label].includes('三棱镜'))

export function DemoPlanets({low, pure}: {low?: boolean, pure?: boolean}) {
  const [selection, select] = useState<{ planet: Planet, trigger: HTMLButtonElement }>()
  const [preview, show] = useState<Planet>()
  const [host, setHost] = useState<HTMLElement | null>(null)
  const [chat, setChat] = useState(true)
  const [open, setOpen] = useState(false)
  const [request, ask] = useState<Planet>()
  const [phase, setPhase] = useState('待机')
  useEffect(() => {
    if (phase !== '处理中') return
    const timer = setTimeout(() => setPhase('等待确认'), 350)
    return () => clearTimeout(timer)
  }, [phase])
  const attach = useCallback((node: HTMLDivElement | null) => setHost(node?.closest('main') ?? null), [])
  const triggers = useRef(new Map<string, HTMLButtonElement>())
  const [graph, openGraph] = useState(false)
  const current = selection?.planet
  function close() {
    select(undefined)
    selection?.trigger.focus()
  }
  useEffect(() => {
    if (!selection || graph) return
    function escape(event: KeyboardEvent) {
      if (event.key === 'Escape' && !event.defaultPrevented) close()
    }
    window.addEventListener('keydown', escape)
    return () => window.removeEventListener('keydown', escape)
  }, [selection, graph])
  return (
    <div className="planets" ref={attach}>
      {host && createPortal(<>
        <button className="beacon" aria-label="宇宙管理系统" aria-expanded={open}
          onClick={() => { setChat(true); setOpen(!open) }}>◇ 助手</button>
        {open && current && <div className="panel-tabs glass" role="tablist" aria-label="切换面板">
          <button role="tab" aria-selected={!chat} onClick={() => setChat(false)}>详情</button>
          <button role="tab" aria-selected={chat} onClick={() => setChat(true)}>助手</button>
        </div>}
        {open && <div className="assistant glass" data-inactive={current && !chat} role="region" aria-label="模拟对话">
          <button aria-label="关闭助手" onClick={() => setOpen(false)}>×</button>
          <strong>宇宙管理系统</strong>
          <p>模拟对话 · 仅使用本地示例</p>
          <div role="status">{phase}</div>
          {request && <p>你说：查看{request.label}的联系</p>}
          {phase === '等待确认' && request ? <>
            选择{request.label}并打开详情？
            <div>
              <button onClick={() => {
                select({ planet: request, trigger: host.querySelector<HTMLButtonElement>('.beacon')! })
                setPhase('完成')
              }}>确认选择</button>
              <button onClick={() => { ask(undefined); setPhase('待机') }}>取消</button>
            </div>
          </> : phase !== '处理中' && <>
            {request && <p>{request.label}关联了{neighbors(request).map(p => p.label).join('、')}。</p>}
            {planets.map(p => <div key={p.label}><button onClick={() => {
              ask(p)
              setPhase('处理中')
            }}>查看{p.label}的联系</button></div>)}
          </>}
        </div>}
      </>, host)}
      {preview && <svg className="routes" role="img"
        aria-label={preview.label + '关联' + neighbors(preview).map(p => p.label).join('、')}>
        {neighbors(preview).map(p => <line key={p.label}
          x1={preview.x * 100 + '%'} y1={preview.y * 100 + '%'}
          x2={p.x * 100 + '%'} y2={p.y * 100 + '%'} />)}
      </svg>}
      <ul inert={pure} aria-label="示例知识节点">
        {planets.map(p => (
          <li key={p.label} style={{ left: p.x * 100 + '%', top: p.y * 100 + '%' }}>
            <button ref={el => { if (el) triggers.current.set(p.label, el) }} data-dim={preview && preview !== p && !neighbors(preview).includes(p)}
              onMouseEnter={() => show(p)} onMouseLeave={() => show(undefined)}
              onFocus={() => show(p)} onBlur={() => show(undefined)}
              aria-label={p.label} aria-pressed={current === p}
              onClick={event => { setChat(false); select({ planet: p, trigger: event.currentTarget }) }}>
              <i role="img" aria-label={p.label + ' · ' + p.type}
              style={{ marginTop: 'calc(var(--diameter) * ' + (-p.scale / 2) + ')', width: 'calc(var(--diameter) * ' + p.scale + ')', color: p.color }} />
              {p.label}
            </button>
          </li>
        ))}
      </ul>
      {current && createPortal(
        <aside className="details" data-inactive={open && chat} aria-label="天体详情" aria-live="polite">
          <button aria-label="关闭详情" onClick={close}>×</button>
          <h2>{current.label}</h2>
          ◇ 未核验 · 演示数据
          <button onClick={() => openGraph(true)}>进入光学星系</button>
          {graph && <Graph labels={planets.map(p => p.label)} selected={current.label}
            choose={label => select({ planet: planets.find(p => p.label === label)!, trigger: triggers.current.get(label)! })}
            back={() => openGraph(false)} />}
          <dl>
            <dt>概览</dt><dd>{notes[current.label][0]}</dd>
            <dt>关联</dt><dd>{neighbors(current).map(p => p.label).join('、')}</dd>
            <dt>资源</dt><dd>{notes[current.label][1]}</dd>
            <dt>证据</dt><dd>{notes[current.label][2]}</dd>
          </dl>
        </aside>, selection.trigger.closest('main')!)}
      {webgl && !low &&
        <Suspense fallback={null}><Scene /></Suspense>}
    </div>
  )
}
