import { useState, useEffect, useRef } from 'react'
import { ReactFlow, MarkerType } from '@xyflow/react'
import '@xyflow/react/dist/style.css'

export function Graph({ labels, selected, choose, back }: {
  labels: string[], selected: string, choose: (label: string) => void, back: () => void
}) {
  const modal = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = modal.current!
    if (dialog.showModal) dialog.showModal()
    else dialog.open = true
  }, [])
  const [network, switchView] = useState(false)
  const [filter, setFilter] = useState('全部')
  const nodes = (network ? labels : ['光学', ...labels]).map((id, i) => ({
    id, type: network ? 'default' : i ? 'output' : 'input',
    data: { label: id === '光学' ? id :
      <button aria-pressed={selected === id} onClick={() => choose(id)}>{id}</button> },
    position: network ? { x: i === 1 ? 110 : 0, y: i * 158 }
      : { x: i ? (i - 2) * 165 : 0, y: i ? 160 : 0 }
  }))
  const relations = network ? [
    { source: '光的折射', target: '三棱镜', label: '先修' },
    { source: '三棱镜', target: '可见光谱', label: '展示' },
  ].filter(edge => filter === '全部' || edge.label === filter)
    : labels.map(target => ({ source: '光学', target, label: '包含' }))
  const edges = relations.map(edge => ({
    ...edge, id: edge.target, markerEnd: { type: MarkerType.ArrowClosed },
    style: { stroke: '#94bde9', strokeWidth: 2 },
    labelBgStyle: { fill: '#16233a' }, labelStyle: { fill: '#eef5ff' }
  }))
  return <dialog className="local-graph" ref={modal} aria-label="光学星系" onCancel={back}
    onPointerDown={e => e.stopPropagation()} onKeyDown={e => e.stopPropagation()}>
    <button onClick={back}>返回星图</button> / 光学星系 /
    <button aria-pressed={!network} onClick={() => switchView(false)}>知识树</button>
    <button aria-pressed={network} onClick={() => switchView(true)}>语义网络</button>
    {network && <select aria-label="关系类型" value={filter} onChange={e => setFilter(e.target.value)}>
      <option>全部</option><option>先修</option><option>展示</option>
    </select>}
    <div style={{height:'52dvh'}}>
      <ReactFlow key={String(network)} nodes={nodes} edges={edges} fitView
        nodesConnectable={false} nodesDraggable={false} elementsSelectable={false}
        nodesFocusable={false} edgesFocusable={false} />
    </div>
    <strong aria-live="polite">已选 · {selected}</strong>
    {edges.map(edge => <div key={edge.id}>
      {edge.source}{network ? ' → ' + edge.label + ' → ' : ' › '}{edge.target}
    </div>)}
  </dialog>
}
