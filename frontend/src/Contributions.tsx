import { useEffect, useState } from 'react'

type Entry = {id:string, kind:string, name:string, detail:string, base:number, quality:number,
  growth:number, dimensions:string[], raw:number, at:string}

export function Contributions() {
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
    {error}
  </>
}
