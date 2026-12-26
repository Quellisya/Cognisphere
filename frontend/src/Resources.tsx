import { useEffect, useState } from 'react'

import { ExternalResources } from './ExternalResources'

type Resource = {source:string, body:string, duplicate?:string}

export function Resources({node,token,context,workspacePath,showExternalRecommendations=true}:{node:string,token:string,context:string,workspacePath?:string;showExternalRecommendations?:boolean}) {
  const [items,list] = useState<Resource[]>([])
  const [preview,show] = useState<Resource>()
  const [file,choose] = useState<File>()
  const [url,address] = useState("")
  const [busy,work] = useState(false)
  const [error,warn] = useState('')
  async function load(input?:File, save=false) {
    work(true)
    warn('')
    show(undefined)
    choose(input)
    try {
      if (input && input.size > 10000000) throw Error()
      const query = new URLSearchParams({save:String(save)})
      if(workspacePath) query.set('path',workspacePath)
      const response = await fetch('/api/v1/resources/'+node+'?'+query, {
        method:'POST', headers:{'X-Session':token,'X-Source':encodeURIComponent(input?.name ?? ''),'Content-Type':'application/octet-stream'}, body:input
      })
      if (!response.ok) throw Error()
      const data = await response.json()
      list(data.items)
      show(data.preview)
    } catch {
      warn('读取失败，请检查资料后重试')
    } finally {
      work(false)
    }
  }
  async function webpage(local?:File) {
    work(true)
    show(undefined)
    choose(local)
    warn('')
    try {
      let source = local?.name
      let content: string
      if(local) content = await local.text()
      else {
        const target = new URL(url)
        if(!['https:', 'http:'].includes(target.protocol)) throw Error()
        const response = await fetch(target,{credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(15000)})
        if(!response.ok || !response.headers.get('content-type')?.includes('text/html')) throw Error()
        source = target.href
        content = await response.text()
      }
      const template = document.createElement('template')
      template.innerHTML = content
      template.content.querySelectorAll('script,style,noscript').forEach(el=>el.remove())
      template.content.querySelectorAll('p,div,br,li,h1,h2,h3').forEach(el=>el.after('\n'))
      await load(new File([template.content.textContent ?? ''],source!))
    } catch {
      warn('读取失败，请检查网络或导入保存的 HTML')
      work(false)
    }
  }
  useEffect(()=>{ void load() },[node])
  return <fieldset disabled={busy}>
    <legend>私人资料 · 仅保存在本地</legend>
    <label>资料文件<input type="file" accept=".md,.markdown,.txt,.pdf,.html,.htm,.png,.jpg,.jpeg,.gif,.webp" onChange={e=>{
      const next = e.target.files?.[0]
      e.target.value=''
      if(next) void (/\.html?$/i.test(next.name) ? webpage(next) : load(next))
    }}/></label>
    <label>网页地址<input type="url" value={url} onChange={e=>address(e.target.value)}/></label>
    <button disabled={!url} onClick={()=>webpage()}>读取网页</button>
    {error && <p role="alert">{error}<button onClick={()=>file ? load(file) : webpage()}>重试</button></p>}
    {preview && <>
      {preview.source}
      {preview.duplicate && <p>重复内容 · 已有 {preview.duplicate}</p>}
      <pre style={{maxHeight:200,overflow:"auto",whiteSpace:"pre-wrap"}}>{preview.body}</pre>
      <button onClick={()=>load(file,true)}>关联资料</button>
    </>}
    {showExternalRecommendations&&<ExternalResources context={context} save={file=>load(file,true)}/>}
    {items.map((item,index)=><details key={index}><summary>{item.source}</summary><pre style={{maxHeight:200,overflow:"auto",whiteSpace:"pre-wrap"}}>{item.body}</pre></details>)}
  </fieldset>
}
