import {useText} from './Display'
import {noteReferences,stableNoteHref} from './StableNoteLink'
import { Resources } from './Resources'
import { createPortal } from 'react-dom'
import { ReactFlow, MarkerType, Controls } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { Tasks } from './Tasks'
import { useEffect, useRef, useState } from 'react'

import type { Body } from './BodyEditor'

type Link = { id: string, node: string, target: string, kind: string }
type Structure = {links: Link[], aliases: Record<string,string>, revision:number, history:{label:string}[]}
type Note = { id?: string, expected_version?: string, source: string, body: string }
type Target = { noteId?:string, bodyId?:string, query?:string, create?:boolean }
type GrowthView = {bodies:Body[],choose:(body:Body)=>void,notes:Note[],projected:(id:string|undefined,target:string)=>boolean}
type NotesProps = {
  workspacePath:string, locate:(body:Body)=>void, token:string, bodies:Body[],
  renderGrowth?:(view:GrowthView)=>void, choose?:(body:Body)=>void,
  related?:React.RefObject<(id:string)=>string[]>, sky?:HTMLDivElement|null,
  requested?:Target, onSaved?:()=>void, onOpenMap?:()=>void,workspaceId?:string
}
const blank = { source: '', body: '' }

type Learning = {
  evidence: {id:string, evidence:string, verification:{history:{passed:boolean}[]}}[]
  reviews: {id:string}[]
}

function NoteEvidence({query}:{query:string}) {
  const [data, setData] = useState<Learning | null>()
  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/v2/neighborhood?' + query, {signal:controller.signal}).then(async response => {
      if (!response.ok) throw Error()
      setData(await response.json())
    }).catch(() => {if (!controller.signal.aborted) setData(null)})
    return () => controller.abort()
  }, [query])
  if (data === null) return <p>无法读取学习证据</p>
  if (!data) return null
  const passed = data.evidence.flatMap(task => task.verification.history).filter(item => item.passed).length
  return <section>
    <h4>学习证据</h4>
    <p>通过 {passed} 次 · 复习单元 {data.reviews.length} 个</p>
    {data.evidence.map(task => <p key={task.id}>{task.evidence}</p>)}
  </section>
}

export function Notes({workspacePath, locate, token, bodies, sky, renderGrowth, choose:chooseBody, related:lookup,
  requested,onSaved,onOpenMap,workspaceId}:NotesProps) {
  const scoped=(action:string)=>'/api/v1/'+action+(action.includes('?')?'&':'?')+'path='+encodeURIComponent(workspacePath)
  const tr=useText()
  const [structure, update] = useState<Structure>({links:[], aliases:{}, revision:0, history:[]})
  const {links, aliases} = structure
  const [preview, show] = useState('')
  const [records, list] = useState<Note[]>([])
  const notes = records.filter(n => !aliases[n.id!])
  const title = (id:string) => records.find(n => n.id === id)?.body.split('\n')[0] ?? bodies.find(g => g.id === id)?.name ?? id
  const [filter, setFilter] = useState(requested?.bodyId ?? '')
  const active = bodies.find(g => g.id === filter)

  const [view, switchTo] = useState('列表')
  const [selected, select] = useState<string>()
  const [page, paginate] = useState(0)
  const dialog = useRef<HTMLDialogElement>(null)

  const [draft, edit] = useState<Note>(blank)
  const textarea=useRef<HTMLTextAreaElement>(null)
  const [referenceChoice,setReferenceChoice]=useState('')
  const [referenceTrail,setReferenceTrail]=useState<{id:string,scroll:number}[]>([])
  const activeReference=referenceTrail.at(-1)?.id
  const [reference,setReference]=useState<Note>()
  const [referenceError,setReferenceError]=useState('')
  const referenceTitle=useRef<HTMLHeadingElement>(null)
  const restoreDraft=useRef<{start:number,end:number,scroll:number,boxScroll:number}|undefined>(undefined)
  const restoreReferenceScroll=useRef<number|undefined>(undefined)
  function followReference(id:string){
    if(!id||activeReference===id||busy)return
    if(!activeReference){
      const node=textarea.current
      restoreDraft.current=node?{start:node.selectionStart,end:node.selectionEnd,scroll:node.scrollTop,boxScroll:dialog.current?.scrollTop??0}:undefined
    }
    setReference(undefined);setReferenceError('')
    setReferenceTrail(previous=>[...previous,{id,scroll:dialog.current?.scrollTop??0}])
  }
  function backReference(){
    const frame=referenceTrail.at(-1)
    if(!frame)return
    if(referenceTrail.length>1){restoreReferenceScroll.current=frame.scroll;setReference(undefined);setReferenceError('')}
    setReferenceTrail(previous=>previous.slice(0,-1))
  }
  useEffect(()=>{
    if(activeReference){
      const controller=new AbortController()
      const exact=Object.hasOwn(aliases,activeReference)?aliases[activeReference]:activeReference
      setReference(undefined);setReferenceError('')
      fetch('/api/v2/neighborhood?'+new URLSearchParams({path:workspacePath,entityId:exact}),
        {signal:controller.signal,cache:'no-store'}).then(async response=>{
          if(!response.ok)throw Error()
          const data=await response.json()
          const record:Note|undefined=Array.isArray(data.notes)?data.notes.find((item:Note)=>item.id===exact):undefined
          if(!record)throw Error()
          if(!controller.signal.aborted)setReference(record)
        }).catch(()=>{if(!controller.signal.aborted)setReferenceError('笔记链接已失效，或目标已删除/不可访问。')})
      return()=>controller.abort()
    }
    const cursor=restoreDraft.current
    if(cursor){restoreDraft.current=undefined;requestAnimationFrame(()=>{
      textarea.current?.focus({preventScroll:true})
      textarea.current?.setSelectionRange(cursor.start,cursor.end)
      if(textarea.current)textarea.current.scrollTop=cursor.scroll
      if(dialog.current)dialog.current.scrollTop=cursor.boxScroll
    })}
  },[activeReference,workspacePath,aliases])
  useEffect(()=>{
    if(!activeReference)return
    referenceTitle.current?.focus({preventScroll:true})
    if(dialog.current)dialog.current.scrollTop=restoreReferenceScroll.current??0
    if(reference||referenceError)restoreReferenceScroll.current=undefined
  },[activeReference,reference,referenceError])
  const projection = links.find(link => link.node === draft.id && link.kind === '投影' && link.target === filter)
  const evidenceQuery = new URLSearchParams({path:workspacePath, entityId:draft.id ?? ''})
  if (projection) evidenceQuery.set('projectionId',projection.id)
  const [status, report] = useState('')
  const [disk, compare] = useState<Note>()
  const [busy, saving] = useState(false)
  const [loaded,setLoaded]=useState(false)
  useEffect(() => {
    const controller=new AbortController()
    const read=(action:string)=>fetch(scoped(action),{signal:controller.signal}).then(async response=>{
      if(!response.ok) throw Error()
      return response.json()
    })
    Promise.all([read('structure'),read('notes')]).then(([nextStructure,nextRecords])=>{
      if(controller.signal.aborted)return
      update(nextStructure)
      list(nextRecords)
      setLoaded(true)
    }).catch(()=>{if(!controller.signal.aborted)report('无法读取笔记，请检查当前工作区。')})
    return()=>controller.abort()
  }, [workspacePath])

  const requestedOpened=useRef(false)
  useEffect(()=>{
    if(!loaded || !requested || requestedOpened.current || (!requested.create && !requested.noteId)) return
    requestedOpened.current=true
    const target=requested.create?blank:records.find(item=>item.id===(aliases[requested.noteId!] ?? requested.noteId))
    if(target) open(target)
    else report('无法找到请求的笔记。')
  },[loaded,requested,records,aliases])


  async function conflict(response: Response) {
    if (response.status !== 409) return false
    const {detail} = await response.json()
    report('无法提交，结构已变化，请刷新。' + (detail?.changes?.join('、') ?? ''))
    return true
  }

  async function change(target: string, kind: string, remove = false) {
    saving(true)
    try {
      const response = await fetch(scoped('links?remove=' + remove), {
        method: 'PUT', body: JSON.stringify({node:draft.id, target, kind}),
        headers: {'Content-Type':'application/json', 'X-Session':token,'X-Revision':String(structure.revision)}
      })
      if (await conflict(response)) return
      if (!response.ok) throw Error()
      update(await response.json())
      report('关联已更新')
      onSaved?.()
    } catch {
      report('无法更新关联，请刷新重试')
    } finally {
      saving(false)
    }
  }

  const projected = (node: string | undefined, target: string) =>
    links.some(link => link.node === node && link.kind === '投影' && link.target === target)
  const [query, search] = useState(requested?.query ?? '')
  const [natural, enable] = useState(false)
  const [concepts, index] = useState<string[][] | null>([])
  useEffect(() => {
    if (!natural) return
    fetch('/concepts.json').then(r => r.json()).then(data => {
      if (!Array.isArray(data) || !data.every(group => Array.isArray(group) &&
        group.every(word => typeof word === 'string' && word.trim()))) throw Error()
      index(data)
    }).catch(() => index(null))
  }, [natural])
  const keyword = query.trim().toLowerCase()
  const [state, setState] = useState('')
  const [relation, setRelation] = useState('')
  useEffect(() => {
    if(renderGrowth && chooseBody) renderGrowth({bodies,choose:chooseBody,notes,projected})
    if(lookup) lookup.current = id => notes.filter(n => projected(n.id,id)).map(n => title(n.id!))
  }, [records, structure, lookup, bodies, renderGrowth, chooseBody])
  const hasProjection = (note: Note) => bodies.some(g => projected(note.id, g.id))
  const terms = natural ? (concepts ?? []).filter(group =>
    group.some(term => keyword.includes(term))).flat() : []
  const direct = new Set<string>()
  if (keyword) {
    for (const note of records) {
      const text = note.body.toLowerCase()
      const fuzzy = natural && concepts && keyword.length > 3 &&
        [...keyword].some((_, i) => i + 3 <= keyword.length && text.includes(keyword.slice(i, i + 3)))
      if (text.includes(keyword) || terms.some(term => text.includes(term)) || fuzzy)
        direct.add(aliases[note.id!] ?? note.id!)
    }
  }
  const related = new Set<string>()
  if (natural && keyword) {
    for (const {node, target} of links) {
      if (direct.has(node)) related.add(target)
      if (direct.has(target)) related.add(node)
    }
  }
  const visible = notes.filter(note => (!active || projected(note.id, active.id))
    && (!state || hasProjection(note) === (state === '已投影'))
    && (!relation || links.some(link => link.kind === relation &&
      (link.node === note.id || link.target === note.id)))
    && (!keyword || direct.has(note.id!) || related.has(note.id!)))
    .sort((a,b) => Number(direct.has(b.id!)) - Number(direct.has(a.id!)))
  const matches = keyword && !state && !relation ? bodies.filter(item =>
    (!active || item.parent === active.id || item.id === active.id)
    && item.name.toLowerCase().includes(keyword)) : []
  const options = bodies.map(g => <option key={g.id} value={g.id}>{g.name}</option>)

  async function commit(action: "merge" | "undo") {
    saving(true)
    try {
      const response = await fetch(scoped(action), {
        method:'POST', body:JSON.stringify({node:draft.id,target:preview}),
        headers:{'Content-Type':'application/json','X-Session':token,'X-Revision':String(structure.revision)}
      })
      if (await conflict(response)) return
      if (!response.ok) throw Error()
      update(await response.json())
      dialog.current?.close()
      onSaved?.()
    } catch {
      report('无法变更结构，请刷新重试')
    } finally {
      saving(false)
    }
  }

  function open(note: Note) {
    show('')
    compare(undefined)
    select(note.id)
    setReferenceTrail([]);setReferenceChoice('');restoreDraft.current=undefined
    edit(note)
    report('')
    if(dialog.current&&!dialog.current.open){if(typeof dialog.current.showModal==='function')dialog.current.showModal();else dialog.current.setAttribute('open','')}
  }

  async function save() {
    saving(true)
    try {
      const response = await fetch(scoped('capture'), {
        method: 'POST', body: JSON.stringify(draft),
        headers: {'Content-Type':'application/json', 'X-Session':token, 'Idempotency-Key':crypto.randomUUID(),'X-Revision':String(structure.revision)}
      })
      if (response.status === 409) {
        const {current, changes} = (await response.json()).detail
        if (changes) {
          report('结构已变化，草稿尚未保存。' + changes.join('、'))
          return
        }
        if (current) {
          compare(current)
          return
        }
      }
      if (!response.ok) throw Error()
      compare(undefined)
      const saved: Note = await response.json()
      list([saved, ...records.filter(n => n.id !== saved.id)])
      select(saved.id)
      paginate(0)
      edit(saved)
      report('已保存')
      onSaved?.()
    } catch {
      report('无法保存，请检查笔记文件')
    } finally {
      saving(false)
    }
  }

  const [destination, choose] = useState('')
  const [batch, reveal] = useState(false)
  const galaxy = bodies.find(g => g.id === destination)
  const [sort, order] = useState('默认顺序')
  if (sort !== '默认顺序') {
    visible.sort((a,b) => title(a.id!).localeCompare(title(b.id!), 'zh-CN'))
    if (sort === '标题降序') visible.reverse()
  }
  useEffect(() => paginate(0), [query, relation, state, filter])
  const start = Math.min(page, Math.max(0, Math.ceil(visible.length/30)-1)) * 30
  const local = visible.slice(start, start + 30)
  const button = (note: Note) => <button key={note.id} aria-pressed={selected === note.id}
    onClick={() => open(note)}>      {natural && keyword && <small aria-hidden="true">{direct.has(note.id!) ? '匹配' : '关联'} · {note.source || '本地笔记'}<br/></small>}{note.body.trim().split('\n')[0].slice(0,36)}</button>
  const tree = view === '知识树'
  const ids = new Set(local.map(n => n.id))
  const relations = tree ? local.flatMap(note => {
    const parents = bodies.filter(g => (!active || active === g) && projected(note.id, g.id))
    return (parents.length ? parents.map(g => g.id) : ['未归属']).map(source =>
      ({source, target: note.id!, label:'投影'}))
  }) : links.filter(l => l.kind !== '投影' && ids.has(l.node) && ids.has(l.target))
    .map(l => ({source:l.node, target:l.target, label:l.kind}))
  const roots = tree ? Array.from(new Set(relations.map(r => r.source))) : []
  const nodes = [
    ...roots.map((id, i) => ({id, type:'input', data:{label:bodies.find(g => g.id === id)?.name ?? id},
      position:{x:i*190, y:0}})),
    ...local.map((note,i) => ({id:note.id!, type:tree ? 'output' : 'default',
      data:{label:button(note)}, position:{x:(i%5)*190, y:160*(1+Math.floor(i/5))}}))
  ]
  return <>
    <p>{notes.length ? notes.length + tr(' 条笔记') : tr('尚无知识节点')}</p>
    <input type="search" aria-label={tr("搜索知识")} placeholder={tr("关键词或别名")} value={query} onChange={e => search(e.target.value)}/>
    <label><input type="checkbox" checked={natural} onChange={e => enable(e.target.checked)}/>{tr("自然语言检索")}</label>
    {natural && !concepts && <p>{tr("概念索引不可用，仍可关键词检索")}</p>}
    {!!bodies.length && <select aria-label={tr("按星系筛选")} value={active?.id ?? ''}
      onChange={e => {paginate(0); setFilter(e.target.value)}}>
      <option value="">{tr("全部星系")}</option>{options}
    </select>}
    <select aria-label={tr("整理状态")} value={state} onChange={e => setState(e.target.value)}>
      <option value="">{tr("全部状态")}</option><option value="已投影">{tr("已投影")}</option><option value="未投影">{tr("未投影")}</option>
    </select>
    <select aria-label={tr("按关系筛选")} value={relation} onChange={e => setRelation(e.target.value)}>
      <option value="">{tr("全部关系")}</option><option value="依赖">{tr("依赖")}</option><option value="应用">{tr("应用")}</option><option value="对比">{tr("对比")}</option>
    </select>
    {(query || state || relation || active) && <>
      {!visible.length && !matches.length && <p>{tr("没有匹配结果")}</p>}
      <button onClick={() => { search(''); setState(''); setRelation(''); setFilter('') }}>{tr("清除筛选")}</button>
    </>}
    {matches.map(item => <button data-locate key={item.id} onClick={() =>
      locate(item)}>{tr("定位 ·")} {item.name}</button>)}
    <nav aria-label={tr("知识视图")}>
      {['星图','知识树','关系网络','列表'].map(name =>
        <button key={name} aria-pressed={view === name} onClick={() => {
          if (name === '星图' && onOpenMap) return onOpenMap()
          if (name === '星图') sky?.dispatchEvent(new Event('overview', {bubbles:true}))
          switchTo(name)
        }}>{tr(name)}</button>)}
    </nav>
    {visible.length > 30 && <div>
      <button disabled={!page} onClick={() => paginate(page-1)}>{tr("上一页")}</button>
      {start+1}–{start+local.length} / {visible.length}
      <button disabled={start+30 >= visible.length} onClick={() => paginate(page+1)}>{tr("下一页")}</button>
    </div>}
    {view === '列表' && <>
      <select aria-label={tr("列表排序")} value={sort} onChange={e => {order(e.target.value); paginate(0)}}>
        <option value="默认顺序">{tr("默认顺序")}</option><option value="标题升序">{tr("标题升序")}</option><option value="标题降序">{tr("标题降序")}</option>
      </select>
      {!!local.length && !!bodies.length && <>
        <select aria-label={tr("批量投影目标")} value={destination} onChange={e => {choose(e.target.value); reveal(false)}}>
          <option value="">{tr("选择目标星系")}</option>{options}
        </select>
        <button disabled={!galaxy} onClick={() => reveal(!batch)}>{tr(batch ? '关闭预览' : '预览本页投影')}</button>
        {batch && galaxy && <details open>
          <summary>{tr("本页 →")} {galaxy.name}{tr("（仅预览，未写入）")}</summary>
          <ul>{local.map(n => <li key={n.id}>{title(n.id!)} · {tr(projected(n.id, destination) ? '已有投影' : '新增投影')}</li>)}</ul>
        </details>}
      </>}
      <div role="group" aria-label={tr("笔记列表")}>{local.map(button)}</div>
    </>}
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
    <button disabled={!loaded} onClick={() => open(blank)}>{tr("捕获想法")}</button>
    <Tasks workspacePath={workspacePath} bodies={bodies} token={token} logs={notes}/>
    {!!structure.history.length && <details>
      <summary>{tr("变更历史")}</summary>
      <button disabled={busy} onClick={() => commit('undo')}>{tr("撤销上次变更")}</button>
      <ol reversed>{structure.history.map((item,i) => <li key={structure.revision-i}>{item.label}</li>)}</ol>
    </details>}
    {status.startsWith('无法') && <p role="alert">{status}</p>}
    <dialog ref={dialog} className="notes" aria-label="笔记编辑"
      onCancel={e=>{if(activeReference){e.preventDefault();backReference()}}}
      onClose={()=>{edit(blank);setReferenceTrail([]);restoreDraft.current=undefined}}>
      {activeReference&&<section data-testid="v2r-draft-reference" aria-label="参考笔记">
        <button type="button" onClick={backReference}>{referenceTrail.length>1?'返回上一笔记':'返回草稿'}</button>
        <h3 tabIndex={-1} ref={referenceTitle}>{reference?reference.body.trim().split('\n')[0]||'参考笔记':'参考笔记'}</h3>
        {reference?<><p>{reference.source||'未注明来源'}</p><pre>{reference.body}</pre>
          {stableNoteHref(workspaceId,reference.id)&&<a data-stable-note-link href={stableNoteHref(workspaceId,reference.id)} target="_blank" rel="noopener">稳定笔记链接</a>}
          {noteReferences(reference.body,workspaceId).filter(item=>item.noteId!==activeReference).map(item=><button
            type="button" key={item.noteId} onClick={()=>followReference(item.noteId)}>{item.title}</button>)}
        </>:<p role={referenceError?'alert':'status'}>{referenceError||'正在读取…'}</p>}
      </section>}
      <div hidden={!!activeReference}>
      <form onSubmit={e => { e.preventDefault(); save() }} onChange={() => {show(''); report('')}}>
        <label>{tr("Markdown 原文")}<textarea ref={textarea} rows={8} required disabled={busy} value={draft.body}
          onChange={e => edit({...draft, body:e.target.value})}/></label>
        <label>{tr("来源")}<input disabled={busy} value={draft.source}
          onChange={e => edit({...draft, source:e.target.value})}/></label>
        {disk && <div role="alert">
          {tr("文件已被外部修改，草稿尚未保存。磁盘版本如下")}
          <pre style={{whiteSpace:"pre-wrap"}}>{disk.body}</pre>
          {tr("来源 ·")} {disk.source}
          <div><button type="button" onClick={() => {
            edit({...draft, expected_version: disk.expected_version})
            compare(undefined)
            report("已确认差异，再次保存将替换磁盘版本")
          }}>{tr("保留草稿并确认差异")}</button>
          <button type="button" onClick={() => {edit(disk); compare(undefined)}}>{tr("采用磁盘版本")}</button></div>
        </div>}
        <p role="status">{status}</p>
        <button disabled={busy || !draft.body.trim()}>{tr("保存笔记")}</button>
        <button disabled={busy} type="button" onClick={() => dialog.current?.close()}>{tr("关闭")}</button>
      </form>
      {stableNoteHref(workspaceId,draft.id)&&<p><a data-stable-note-link href={stableNoteHref(workspaceId,draft.id)} target="_blank" rel="noopener">稳定笔记链接</a></p>}
      {notes.some(item=>item.id!==draft.id)&&<div>
        <label>查阅已有笔记<select value={referenceChoice} disabled={busy} onChange={e=>setReferenceChoice(e.target.value)}>
          <option value="">选择笔记</option>{notes.filter(item=>item.id!==draft.id).map(item=><option key={item.id} value={item.id}>{title(item.id!)}</option>)}
        </select></label>
        <button type="button" disabled={busy||!referenceChoice} onClick={()=>followReference(referenceChoice)}>打开参考笔记</button>
      </div>}
      {noteReferences(draft.body,workspaceId).filter(item=>item.noteId!==draft.id).map(item=><button type="button" key={item.noteId} disabled={busy}
        onClick={()=>followReference(item.noteId)}>阅读链接 · {item.title}</button>)}
      {draft.id && <NoteEvidence key={evidenceQuery.toString()} query={evidenceQuery.toString()}/>}
      {draft.id && <Resources key={draft.id} node={draft.id} token={token} context={draft.body} workspacePath={workspacePath}/>}
      {records.filter(n => draft.id && aliases[n.id!] === draft.id).map(n =>
        <details key={n.id}><summary>{tr("合并来源 ·")} {n.source || title(n.id!)}</summary><pre>{n.body}</pre></details>)}
      {draft.id && !!bodies.length && <form onSubmit={e => {
        e.preventDefault()
        change(String(new FormData(e.currentTarget).get('galaxy')), '投影')
      }}>
        <label>{tr("投影至")}<select name="galaxy">{options}</select></label>
        <button disabled={busy}>{tr("添加投影")}</button>
        {bodies.filter(g => projected(draft.id, g.id)).map(g =>
          <button key={g.id} type="button" disabled={busy}
            onClick={() => change(g.id, '投影', true)}>{tr("移除投影 ·")} {g.name}</button>)}
      </form>}
      {draft.id && notes.length > 1 && <form onSubmit={e => {
        e.preventDefault()
        const data = new FormData(e.currentTarget)
        change(String(data.get('target')), String(data.get('kind')))
      }}>
        <label>{tr("联系类型")}<select name="kind">
          <option value="依赖">{tr("依赖")}</option><option value="应用">{tr("应用")}</option><option value="对比">{tr("对比")}</option>
        </select></label>
        <label>{tr("目标笔记")}<select name="target" onChange={() => show('')}>
          {notes.filter(n => n.id !== draft.id).map(n =>
            <option key={n.id} value={n.id}>{n.body.trim().split('\n')[0]}</option>)}
        </select></label>
        <button disabled={busy}>{tr("建立联系")}</button>
        <button type="button" disabled={busy || records.find(n => n.id === draft.id) !== draft}
          onClick={e => show(String(new FormData(e.currentTarget.form!).get('target')))}>{tr("预览合并")}</button>
        {preview && <section>
          <p>{tr("将")} {title(draft.id)} {tr("合并至")} {title(preview)}{tr("，保留原文与来源，去除重复联系和自引用。")}</p>
          {links.filter(l => l.node === draft.id || l.target === draft.id).map(l =>
            <div key={l.id}>{title(l.node === draft.id ? preview : l.node)} → {l.kind} → {title(l.target === draft.id ? preview : l.target)}</div>)}
          <button type="button" disabled={busy} onClick={() => commit('merge')}>{tr("确认合并")}</button>
          <button type="button" onClick={() => show('')}>{tr("取消合并")}</button>
        </section>}
        {links.filter(link => link.node === draft.id && link.kind !== '投影').map(link =>
          <div key={link.id}>
            <span>{tr(link.kind)} · {notes.find(n => n.id === link.target)?.body.trim().split('\n')[0] ?? '笔记缺失'}</span>
            <button type="button" disabled={busy} onClick={()=>followReference(link.target)}>阅读关联笔记</button>
            <button type="button" disabled={busy} onClick={() => change(link.target, link.kind, true)}>{tr("移除联系")}</button>
          </div>)}
      </form>}
      </div>
    </dialog>
  </>
}
