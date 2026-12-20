import { useEffect, useState } from 'react'

type Entry = {id:string, kind:string, name:string, detail:string, base:number, quality:number,
  growth:number, dimensions:string[], raw:number, at:string}

import type { Body } from './BodyEditor'

export function Contributions({bodies,token}:{bodies:Body[], token:string}) {
  const [busy, setBusy] = useState(false)
  const [entries, setEntries] = useState<Entry[]>([])
  const [error, report] = useState('')
  useEffect(() => {
    fetch('/api/v1/contributions').then(r => r.json()).then(setEntries)
      .catch(() => report('贡献记录读取失败'))
  }, [])
  return <>
    <p>累计原始单位 · 未折算拓知值</p>
    {['E','M'].map(kind => {
      const rows = entries.filter(e => e.kind === kind)
      return <div key={kind}>
        <h3>{kind === 'E' ? '探索 E' : '掌握 M'} · {rows.reduce((n,e)=>n+e.raw,0).toFixed(2)}</h3>
        {rows.map(e => <details key={e.id}>
          <summary>{e.name} · {e.raw.toFixed(2)}</summary>
          <p>{e.detail} · 基础 {e.base} × 质量 {e.quality}
            {kind === 'M' && <> × 新增比例 {e.growth}<br/>首次通过 · {e.dimensions.join('、') || '无'}</>}</p>
          <small>{new Date(e.at).toLocaleString()}</small>
        </details>)}
      </div>
    })}
    {bodies.length > 0 && <form onSubmit={async event => {
      event.preventDefault()
      const fields = new FormData(event.currentTarget)
      report('')
      setBusy(true)
      try {
        const response = await fetch('/api/v1/contributions', {
          method:'POST', headers:{'Content-Type':'application/json','X-Session':token},
          body:JSON.stringify({node:fields.get('node'), explanation:fields.get('explanation'),
            endpoint:localStorage.getItem('ai-address'), model:localStorage.getItem('ai-model')})
        })
        const result = await response.json()
        if (response.ok) setEntries(result)
        else report(typeof result.detail === 'string' ? result.detail : '请先配置本地模型')
      } catch { report('发现核验失败') }
      finally { setBusy(false) }
    }}>
      <label>发现对象<select name="node">{bodies.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}</select></label>
      <p>模块需有上级和至少三个不同成员。请说明与已有知识的联系及依据。</p>
      <label>范围与关联<textarea required maxLength={2000} name="explanation"/></label>
      <button disabled={busy}>确认并核验发现</button>
    </form>}
    <p role="status">{error}</p>
  </>
}
