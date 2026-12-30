import {saveError,saveFile} from './saveFile'
import { useEffect, useState } from 'react'

import { Chronicle, type Award } from './Chronicle'
import type {Body} from './BodyEditor'

type Snapshot = {
  start:string, timezone:string, dp:number, level:string, revision:number, h:number,
  components:Record<string,{raw:number,points:number}>,
  corrections:{reason:string, original:string}[]
}
type Reports = {current:Snapshot, history:Snapshot[][], lifetime:number}

function Summary({week,label,workspacePath}:{week:Snapshot,label:string,workspacePath?:string}) {
  const [preview,setPreview]=useState('')
  const [exportError,setExportError]=useState('')
  async function content(fmt:string):Promise<string>{
    const response=await fetch('/api/v1/weekly/'+week.start+'/'+week.revision+'/'+fmt+'?preview=true'+(workspacePath?'&path='+encodeURIComponent(workspacePath):''))
    if(!response.ok) throw Error()
    return (await response.json()).content
  }
  async function download(fmt:string){
    setExportError('')
    try {
      await saveFile(`weekly-${week.start}-r${week.revision}.${fmt}`,async()=>new Blob([await content(fmt)]))
    } catch {setExportError(saveError)}
  }
  return <details>
    <summary>{label} · {week.start} 起 · {week.dp.toFixed(2)} · {week.level}</summary>
    <p>持续性 H {week.h.toFixed(2)} · {week.timezone} · dp-v1</p>
    {Object.entries(week.components).map(([key,value])=>
      <p key={key}>{key} {value.raw.toFixed(3)} → {value.points.toFixed(2)} DP</p>)}
    {week.revision && <p>{['json','csv','md'].map(fmt=><button key={fmt} onClick={()=>download(fmt)}>{fmt==='md'?'Markdown':fmt.toUpperCase()}</button>)}</p>}
    {week.revision && <details><summary>查看或复制导出原文</summary>
      {['json','csv','md'].map(fmt=><button key={fmt} onClick={async()=>{
        try {
          setPreview(await content(fmt)); setExportError('')
        } catch {setExportError('导出原文读取失败')}
      }}>{fmt==='md'?'Markdown':fmt.toUpperCase()} 原文</button>)}
      {preview&&<textarea aria-label="可复制的报告原文" readOnly value={preview}/>}
    </details>}
    {exportError&&<p role="alert">{exportError}</p>}
    {week.corrections.map(c=><p key={c.original}>纠错 · {c.reason} · {c.original}</p>)}
  </details>
}

export function Weekly({entries,bodies,locate,workspacePath}:{entries:Award[],bodies:Body[],locate:(b:Body)=>void,workspacePath?:string}) {
  const [data,setData] = useState<Reports>()
  const [error,setError] = useState(false)
  useEffect(()=>{
    const controller = new AbortController()
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone
    fetch('/api/v1/weekly?zone='+encodeURIComponent(zone)+(workspacePath?'&path='+encodeURIComponent(workspacePath):''),{signal:controller.signal})
      .then(response=>{
        if (!response.ok) throw Error()
        return response.json()
      }).then(result=>{setData(result); setError(false)})
      .catch(()=>{if (!controller.signal.aborted) setError(true)})
    return ()=>controller.abort()
  },[entries,workspacePath])
  if (error) return <p role="alert">无法读取周报，请重新打开认知核心</p>
  if (!data) return <p>正在结算…</p>
  return <>
    <h3>累计拓知值 {data.lifetime.toFixed(2)}</h3>
    <Summary workspacePath={workspacePath} label="本周预估（未累计）" week={data.current}/>
    <h4>有效周报 · {data.history.length}</h4>
    {data.history.map(([latest,...old])=><section key={latest.start}>
      <Summary workspacePath={workspacePath} week={latest} label={'修订 '+latest.revision}/>
      {old.map(w=><Summary workspacePath={workspacePath} key={w.revision} week={w} label={'旧版 '+w.revision}/>)}
    </section>)}
    <Chronicle entries={entries} bodies={bodies} history={data.history} zone={data.current.timezone} locate={locate}/>
    <small>每周一结算，仅累计有效版本。分项独立四舍五入，合计可能相差 0.01。</small>
  </>
}
