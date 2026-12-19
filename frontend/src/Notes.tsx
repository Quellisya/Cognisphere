import { useEffect, useRef, useState } from 'react'

import type { Body } from './BodyEditor'

type Link = { id: string, node: string, target: string, kind: string }
type Note = { id?: string, expected_version?: string, source: string, body: string }
const blank = { source: '', body: '' }

export function Notes({token, bodies}: {token: string, bodies: Body[]}) {
  const galaxies = bodies.filter(body => body.kind === '星系')
  const [links, setLinks] = useState<Link[]>([])
  const [filter, setFilter] = useState('')
  const active = galaxies.find(g => g.id === filter)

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
  const [query, search] = useState('')
  const keyword = query.trim().toLowerCase()
  const [state, setState] = useState('')
  const [relation, setRelation] = useState('')
  const hasProjection = (note: Note) => galaxies.some(g => projected(note.id, g.id))
  const visible = notes.filter(note => (!active || projected(note.id, active.id))
    && (!state || hasProjection(note) === (state === '已投影'))
    && (!relation || links.some(link => link.kind === relation &&
      (link.node === note.id || link.target === note.id)))
    && note.body.toLowerCase().includes(keyword))
  const matches = keyword && !state && !relation ? bodies.filter(item =>
    (!active || item.parent === active.id || item.id === active.id)
    && item.name.toLowerCase().includes(keyword)) : []
  const options = galaxies.map(g => <option key={g.id} value={g.id}>{g.name}</option>)

  function open(note: Note) {
    compare(undefined)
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
      edit(saved)
      report('已保存')
    } catch {
      report('无法保存，请检查笔记文件')
    } finally {
      saving(false)
    }
  }

  return <>
    <p>{notes.length ? notes.length + ' 条笔记' : '尚无知识节点'}</p>
    <input type="search" aria-label="搜索知识" placeholder="关键词或别名" value={query} onChange={e => search(e.target.value)}/>
    {!!galaxies.length && <select aria-label="按星系筛选" value={active?.id ?? ''}
      onChange={e => setFilter(e.target.value)}>
      <option value="">全部星系</option>{options}
    </select>}
    <select aria-label="整理状态" value={state} onChange={e => setState(e.target.value)}>
      <option value="">全部状态</option><option>已投影</option><option>未投影</option>
    </select>
    <select aria-label="按关系筛选" value={relation} onChange={e => setRelation(e.target.value)}>
      <option value="">全部关系</option><option>依赖</option><option>应用</option><option>对比</option>
    </select>
    {(query || state || relation || active) && <>
      {!visible.length && !matches.length && <p>没有匹配结果</p>}
      <button onClick={() => { search(''); setState(''); setRelation(''); setFilter('') }}>清除筛选</button>
    </>}
    {matches.map(item => <button data-locate key={item.id} onClick={() =>
      document.getElementById('body-' + item.id)?.focus({preventScroll:true})}>定位 · {item.name}</button>)}
    {visible.map(note => <button key={note.id} onClick={() => open(note)}>
      {note.body.trim().split('\n')[0].slice(0,36)}
    </button>)}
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

