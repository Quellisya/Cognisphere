import { Profile, type ProfileEntry } from './Profile'
import { Weekly } from './Weekly'
import { useEffect, useState } from 'react'

type Due = {scope:string, dimension:string, cycle:string, prediction?:{trusted:boolean, independent:boolean}}
type Entry = ProfileEntry & {base:number, quality:number, growth:number}

import type { Body } from './BodyEditor'

export function Contributions({bodies,token,locate,workspacePath}:{bodies:Body[], token:string, locate:(b:Body)=>void, workspacePath:string}) {
  const query=workspacePath?'?path='+encodeURIComponent(workspacePath):''
  const [links, setLinks] = useState<{id:string,label:string}[]>([])
  const [pending, setPending] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  const [entries, setEntries] = useState<Entry[]>([])
  const [error, report] = useState('')
  useEffect(() => {
    const controller=new AbortController()
    const get=(url:string)=>fetch(url+query,{signal:controller.signal}).then(response=>{
      if(!response.ok)throw Error()
      return response.json()
    })
    Promise.all(['/api/v1/notes','/api/v1/links'].map(get))
      .then(([notes, edges])=>{
        if(controller.signal.aborted)return
        const names = new Map(notes.map((n:{id:string,body:string})=>[n.id,n.body.split('\n')[0]]))
        setLinks(edges.filter((e:{kind:string})=>e.kind!=='投影')
          .map((e:{id:string,node:string,target:string,kind:string})=>({
            id:e.id,label:[names.get(e.node),e.kind,names.get(e.target)].join(' → ')
          })))
      }).catch(()=>{if(!controller.signal.aborted)report('关系读取失败')})
    get('/api/v1/echoes').then(({due})=>{
      if(controller.signal.aborted)return
      setPending(due.filter((u:Due)=>u.prediction?.trusted && u.prediction.independent)
        .map((u:Due)=>u.scope+' · '+u.dimension+' · '+u.cycle))
    }).catch(()=>{if(!controller.signal.aborted)report('待核记录读取失败')})
    get('/api/v1/contributions').then(data=>{if(!controller.signal.aborted)setEntries(data)})
      .catch(() => {if(!controller.signal.aborted)report('贡献记录读取失败')})
    return()=>controller.abort()
  }, [query])
  return <>
    <Profile entries={entries} workspacePath={workspacePath}/>
    <Weekly bodies={bodies} locate={locate} entries={entries} workspacePath={workspacePath}/>
    <p>累计原始单位 · 未折算拓知值</p>
    {pending.map(item=><p key={item}>高可信自评 · 待核，预估比例未定，未入账 · {item}</p>)}
    {(['E','M','R','C'] as const).map(kind => {
      const rows = entries.filter(e => e.kind === kind)
      return <div key={kind}>
        <h3>{({E:'探索 E',M:'掌握 M',R:'复习 R',C:'连接 C'})[kind]} · {rows.reduce((n,e)=>n+e.raw,0).toFixed(2)}</h3>
        {rows.map(e => <details key={e.id}>
          <summary>{e.name} · {e.raw.toFixed(2)}</summary>
          <p>{e.detail} · 基础 {e.base} {kind !== 'R' && <>× 质量 {e.quality}</>}
            {kind === 'M' && <> × 新增比例 {e.growth}<br/>首次通过 · {e.dimensions.join('、') || '无'}</>}</p>
          <small>{new Date(e.at).toLocaleString()}</small>
        </details>)}
      </div>
    })}
    {[false,true].map(connection=>(connection ? links : bodies).length > 0 && <form key={String(connection)} onSubmit={async event => {
      event.preventDefault()
      const fields = new FormData(event.currentTarget)
      report('')
      setBusy(true)
      try {
        const response = await fetch('/api/v1/contributions'+(connection?'/connection':'')+query, {
          method:'POST', headers:{'Content-Type':'application/json','X-Session':token},
          body:JSON.stringify({node:fields.get('node'), link:fields.get('link'), category:fields.get('category'), explanation:fields.get('explanation'),
            endpoint:localStorage.getItem('ai-address'), model:localStorage.getItem('ai-model')})
        })
        const result = await response.json()
        if (response.ok) setEntries(result)
        else report(typeof result.detail === 'string' ? result.detail : '请先配置本地模型')
      } catch { report('发现核验失败') }
      finally { setBusy(false) }
    }}>
      {connection ? <>
        <label>跨域关系<select name="link">{links.map(l=><option key={l.id} value={l.id}>{l.label}</option>)}</select></label>
        <label>贡献类别<select name="category"><option value="C">跨域连接</option><option value="E">跨域入口</option></select></label>
        <label>跨域证据<textarea required maxLength={2000} name="explanation"/></label>
        <button disabled={busy}>核验跨域成果</button>
      </> : <>
      <label>发现对象<select name="node">{bodies.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}</select></label>
      <p>模块需有上级和至少三个不同成员。请说明与已有知识的联系及依据。</p>
      <label>范围与关联<textarea required maxLength={2000} name="explanation"/></label>
      <button disabled={busy}>确认并核验发现</button>
    </>}
    </form>)}
    <p role="status">{error}</p>
  </>
}
