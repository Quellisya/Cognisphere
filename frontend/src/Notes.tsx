import { createPortal } from 'react-dom'
import { ReactFlow, MarkerType, Controls } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { useEffect, useRef, useState } from 'react'

import type { Body } from './BodyEditor'

type Link = { id: string, node: string, target: string, kind: string }
type Note = { id?: string, expected_version?: string, source: string, body: string }
const blank = { source: '', body: '' }

export function Notes({token, bodies, sky}: {sky: HTMLDivElement | null, token: string, bodies: Body[]}) {
  const galaxies = bodies.filter(body => body.kind === '星系')
  const [links, setLinks] = useState<Link[]>([])
  const [filter, setFilter] = useState('')
  const active = galaxies.find(g => g.id === filter)

  const [view, switchTo] = useState('列表')
  const [selected, select] = useState<string>()
  const [page, paginate] = useState(0)
  const dialog = useRef<HTMLDialogElement>(null)
  const [notes, list] = useState<Note[]>([])
  const [draft, edit] = useState<Note>(blank)
  const [status, report] = useState('')
  const [disk, compare] = useState<Note>()
  const [busy, saving] = useState(false)
  useEffect(() => {
    fetch('/api/v1/links').then(async response => {
      if (!response.ok) throw Error()
      setLinks(await response.json())
    }).catch(() => report('无法读取关联'))
    fetch('/api/v1/notes').then(async response => {
      if (!response.ok) throw Error()
      list(await response.json())
    }).catch(() => report('无法读取笔记，请检查文件'))
  }, [])

  async function change(target: string, kind: string, remove = false) {
    saving(true)
    try {
      const response = await fetch('/api/v1/links?remove=' + remove, {
        method: 'PUT', body: JSON.stringify({node:draft.id, target, kind}),
        headers: {'Content-Type':'application/json', 'X-Session':token}
      })
      if (!response.ok) throw Error()
      setLinks(await response.json())
      report('关联已更新')
    } catch {
      report('无法更新关联，请刷新重试')
    } finally {
      saving(false)
    }
  }

  const projected = (node: string | undefined, target: string) =>
    links.some(link => link.node === node && link.kind === '投影' && link.target === target)
  const visible = active ? notes.filter(note => projected(note.id, active.id)) : notes
  const options = galaxies.map(g => <option key={g.id} value={g.id}>{g.name}</option>)

  function open(note: Note) {
    compare(undefined)
    select(note.id)
    edit(note)
    report('')
    dialog.current?.showModal()
  }

  async function save() {
    saving(true)
    try {
      const response = await fetch('/api/v1/capture', {
        method: 'POST', body: JSON.stringify(draft),
        headers: {'Content-Type':'application/json', 'X-Session':token, 'Idempotency-Key':crypto.randomUUID()}
      })
      if (response.status === 409) {
        const current = (await response.json()).detail.current
        if (current) {
          compare(current)
          return
        }
      }
      if (!response.ok) throw Error()
      compare(undefined)
      const saved: Note = await response.json()
      list([saved, ...notes.filter(n => n.id !== saved.id)])
      select(saved.id)
      paginate(0)
      edit(saved)
      report('已保存')
    } catch {
      report('无法保存，请检查笔记文件')
    } finally {
      saving(false)
    }
  }

  const start = page * 30
  const local = visible.slice(start, start + 30)
  const button = (note: Note) => <button key={note.id} aria-pressed={selected === note.id}
    onClick={() => open(note)}>{note.body.trim().split('\n')[0].slice(0,36)}</button>
  const tree = view === '知识树'
  const ids = new Set(local.map(n => n.id))
  const relations = tree ? local.flatMap(note => {
    const parents = galaxies.filter(g => (!active || active === g) && projected(note.id, g.id))
    return (parents.length ? parents.map(g => g.id) : ['未归属']).map(source =>
      ({source, target: note.id!, label:'投影'}))
  }) : links.filter(l => l.kind !== '投影' && ids.has(l.node) && ids.has(l.target))
    .map(l => ({source:l.node, target:l.target, label:l.kind}))
  const roots = tree ? Array.from(new Set(relations.map(r => r.source))) : []
  const nodes = [
    ...roots.map((id, i) => ({id, type:'input', data:{label:galaxies.find(g => g.id === id)?.name ?? id},
      position:{x:i*190, y:0}})),
    ...local.map((note,i) => ({id:note.id!, type:tree ? 'output' : 'default',
      data:{label:button(note)}, position:{x:(i%5)*190, y:160*(1+Math.floor(i/5))}}))
  ]
  return <>
    <p>{notes.length ? notes.length + ' 条笔记' : '尚无知识节点'}</p>
    {!!galaxies.length && <select aria-label="按星系筛选" value={active?.id ?? ''}
      onChange={e => {paginate(0); setFilter(e.target.value)}}>
      <option value="">全部星系</option>{options}
    </select>}
    <nav aria-label="知识视图">
      {['星图','知识树','关系网络','列表'].map(name =>
        <button key={name} aria-pressed={view === name} onClick={() => switchTo(name)}>{name}</button>)}
    </nav>
    {visible.length > 30 && <div>
      <button disabled={!page} onClick={() => paginate(page-1)}>上一页</button>
      {start+1}–{start+local.length} / {visible.length}
      <button disabled={start+30 >= visible.length} onClick={() => paginate(page+1)}>下一页</button>
    </div>}
    {view === '列表' && local.map(button)}
    {view === '星图' && sky && createPortal(local.map((note,i) => {
      const angle = i * 2*Math.PI / Math.min(local.length, 15)
      const radius = i < 15 ? 33 : 49
      return <div className="note-star" key={note.id}
        style={{left:50+radius*Math.cos(angle)+'%',top:50+radius*Math.sin(angle)+'%'}}>
        {button(note)}
      </div>
    }), sky)}
    {(tree || view === '关系网络') && !!local.length && <div className="note-network">
      <ReactFlow key={view+start+filter} nodes={nodes} fitView minZoom={0.1}
        nodesConnectable={false} nodesDraggable={false} elementsSelectable={false}
        edges={relations.map((edge,i) => ({...edge,id:String(i),markerEnd:{type:MarkerType.ArrowClosed}}))}>
        <Controls showInteractive={false}/>
      </ReactFlow>
    </div>}
    <button onClick={() => open(blank)}>捕获想法</button>
    {status.startsWith('无法读取') && <p role="alert">{status}</p>}
    <dialog ref={dialog} className="notes">
      <form onSubmit={e => { e.preventDefault(); save() }} onChange={() => report('')}>
        <label>Markdown 原文<textarea rows={8} required disabled={busy} value={draft.body}
          onChange={e => edit({...draft, body:e.target.value})}/></label>
        <label>来源<input disabled={busy} value={draft.source}
          onChange={e => edit({...draft, source:e.target.value})}/></label>
        {disk && <div role="alert">
          文件已被外部修改，草稿尚未保存。磁盘版本如下
          <pre style={{whiteSpace:"pre-wrap"}}>{disk.body}</pre>
          来源 · {disk.source}
          <div><button type="button" onClick={() => {
            edit({...draft, expected_version: disk.expected_version})
            compare(undefined)
            report("已确认差异，再次保存将替换磁盘版本")
          }}>保留草稿并确认差异</button>
          <button type="button" onClick={() => {edit(disk); compare(undefined)}}>采用磁盘版本</button></div>
        </div>}
        <p role="status">{status}</p>
        <button disabled={busy || !draft.body.trim()}>保存笔记</button>
        <button disabled={busy} type="button" onClick={() => dialog.current?.close()}>关闭</button>
      </form>
      {draft.id && !!galaxies.length && <form onSubmit={e => {
        e.preventDefault()
        change(String(new FormData(e.currentTarget).get('galaxy')), '投影')
      }}>
        <label>投影至<select name="galaxy">{options}</select></label>
        <button disabled={busy}>添加投影</button>
        {galaxies.filter(g => projected(draft.id, g.id)).map(g =>
          <button key={g.id} type="button" disabled={busy}
            onClick={() => change(g.id, '投影', true)}>移除投影 · {g.name}</button>)}
      </form>}
      {draft.id && notes.length > 1 && <form onSubmit={e => {
        e.preventDefault()
        const data = new FormData(e.currentTarget)
        change(String(data.get('target')), String(data.get('kind')))
      }}>
        <label>联系类型<select name="kind">
          <option>依赖</option><option>应用</option><option>对比</option>
        </select></label>
        <label>目标笔记<select name="target">
          {notes.filter(n => n.id !== draft.id).map(n =>
            <option key={n.id} value={n.id}>{n.body.trim().split('\n')[0]}</option>)}
        </select></label>
        <button disabled={busy}>建立联系</button>
        {links.filter(link => link.node === draft.id && link.kind !== '投影').map(link =>
          <div key={link.id}>
            <span>{link.kind} · {notes.find(n => n.id === link.target)?.body.trim().split('\n')[0] ?? '笔记缺失'}</span>
            <button type="button" disabled={busy} onClick={() => change(link.target, link.kind, true)}>移除联系</button>
          </div>)}
      </form>}
    </dialog>
  </>
}

