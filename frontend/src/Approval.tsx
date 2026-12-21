import {useEffect, useRef, useState} from 'react'
import type {Body} from './BodyEditor'

export type Operation = {action:'新建'|'复用'|'迁移'|'删除', body:Body, reason:string}
type Revision = Record<string,string>
type Change = {changeId:string, undoOf:string|null, operations:Operation[], actor:string}
type Snapshot = {revision:Revision, bodies:Body[], history:Change[]}
type Props = {path:string, token:string, onApplied:(bodies:Body[],focusId:string)=>void}
type Plan = {proposalId:string, version:number, operations:Operation[], baseRevision?:Revision}

async function request<T>(url:string, token:string, data?:object):Promise<T> {
  const response = await fetch('/api/v2/changes'+url,{
    headers:{'X-Session':token,'Content-Type':'application/json'},
    method:'POST', body:JSON.stringify(data)
  })
  const result = await response.json()
  if (!response.ok) {
    const detail = result.detail
    throw Error(detail?.changes ? detail.changes.join('、')+'已变化，请重新讨论方案'
      : typeof detail==='string' ? detail : '请求无效，请检查方案')
  }
  return result
}

export function readChanges(path:string,token:string) {
  return request<Snapshot>('/read?path='+encodeURIComponent(path),token)
}

function useChanges({path,token,onApplied}:Props) {
  const [snapshot,setSnapshot] = useState<Snapshot>()
  const [error,setError] = useState('')
  const [busy,setBusy] = useState(false)
  const active = useRef(false)
  const locked = useRef(false)
  useEffect(()=>{
    let ignore = false
    active.current = true
    readChanges(path,token).then(value=>{if(!ignore) setSnapshot(value)})
      .catch(e=>{if(!ignore) setError(e.message)})
    return ()=>{ignore=true; active.current=false}
  },[path,token])
  async function submit(url:string,data:object) {
    if (!snapshot || locked.current) return
    locked.current = true
    setBusy(true)
    setError('')
    try {
      const result = await request<{bodies:Body[],focusId:string}>(url,token,
        {path,baseRevision:snapshot.revision,...data})
      if (!active.current) return
      onApplied(result.bodies,result.focusId)
      if (url==='/undo') {
        setSnapshot(await readChanges(path,token))
        setBusy(false)
        locked.current = false
      }
    } catch(e) {
      locked.current = false
      if (active.current) {
        setBusy(false)
        setError(e instanceof Error ? e.message : '提交失败，请重试')
      }
    }
  }
  return {snapshot,busy,submit,message:error?<p role="alert">{error}</p>:!snapshot?<p>正在读取星图…</p>:null}
}

export function Approval(props:Props & Plan & {onCancel:()=>void}) {
  const {operations,proposalId,version,baseRevision} = props
  const {snapshot,busy,submit,message} = useChanges(props)
  const [excluded,exclude] = useState<string[]>([])
  if (!snapshot) return <>{message}<button onClick={props.onCancel}>继续讨论</button></>
  const chosen = operations.filter(op=>!excluded.includes(op.body.id))
  const names = new Map([...snapshot.bodies,...operations.map(op=>op.body)].map(b=>[b.id,b.name]))
  const location = (id:string)=>id ? names.get(id) ?? '未知父级' : '认知核心'
  const before = new Map(snapshot.bodies.map(b=>[b.id,b]))
  const next = new Map(before)
  for (const {action,body} of chosen) {
    if (action==='删除') next.delete(body.id)
    else if (action!=='复用') next.set(body.id,body)
  }
  const missing = [...next.values()].find(b=>b.parent && !next.has(b.parent))
  const stale = baseRevision && Object.keys(snapshot.revision).some(k=>baseRevision[k]!==snapshot.revision[k])
  return <article>
    <h3>方案预览 · 第 {version} 版</h3>
    {operations.map(({body,action,reason})=>{
      const checked = !excluded.includes(body.id)
      return <p key={body.id}>
        <label><input type="checkbox" style={{width:'auto'}} checked={checked} disabled={busy}
          onChange={()=>exclude(checked?[...excluded,body.id]:excluded.filter(id=>id!==body.id))}/>
          {action} {body.name}</label>
        <br/>{action==='迁移' && location(before.get(body.id)?.parent ?? '')+' → '}
        {location(body.parent)} · {reason}
      </p>
    })}
    <p>已选 {chosen.length} 项 · 星图对象 {before.size} → {next.size}</p>
    {missing && <p role="alert">{missing.name} 缺少父级，请勾选父级或继续讨论归属。</p>}
    {stale && <p role="alert">星图或资料已变化，请重新讨论方案。</p>}
    {message}
    <button disabled={busy} onClick={()=>exclude([])}>全选</button>
    <button disabled={busy} onClick={props.onCancel}>取消预览，继续讨论</button>
    <button disabled={busy || stale || !!missing || !chosen.some(op=>op.action!=='复用')}
      onClick={()=>submit('',{proposalId,version,operations,selected:chosen.map(op=>op.body.id)})}>确认采用</button>
  </article>
}

export function UndoChanges(props:Props) {
  const {snapshot,busy,submit,message} = useChanges(props)
  const [selected,select] = useState('')
  const undone = new Set(snapshot?.history.map(item=>item.undoOf))
  return <details><summary>变更记录与撤销</summary>
    {message}
    {snapshot?.history.length===0 && <p>暂无变更</p>}
    {snapshot?.history.map(({changeId,actor,operations,undoOf})=>
      <article key={changeId}>
        <strong>{actor} · {undoOf?'撤销':undone.has(changeId)?'已撤销':'采用'}</strong>
        {operations.map(op=><p key={op.body.id}>{op.action} {op.body.name} · {op.reason}</p>)}
        {!undoOf && !undone.has(changeId) && (selected===changeId ?
          <><button disabled={busy} onClick={()=>select('')}>取消</button>
            <button disabled={busy} onClick={()=>submit('/undo',{changeId,reason:'创造者确认撤销本次变更'})}>确认撤销</button></>
          : <button disabled={busy} onClick={()=>select(changeId)}>撤销此次变更</button>)}
      </article>)}
  </details>
}
