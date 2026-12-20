import {useEffect, useState} from "react"

type Job = {
  id:string, raw:string, mode:string, style:string, state:string, log:string[],
  keyword?:string, title?:string, suggestion?:{keyword:string,title:string}
}

export function Maintenance({path,token,mode,endpoint,model}:Record<string,string>) {
  const [jobs,list] = useState<Job[]>([])
  const [style,choose] = useState("协作")
  const [auto,allow] = useState(false)
  const [paid,approve] = useState(false)
  const [raw,write] = useState("")
  const [id,identify] = useState(()=>crypto.randomUUID())
  const [busy,wait] = useState(false)
  const [error,report] = useState("")
  const [open,toggle] = useState(false)
  useEffect(()=>approve(false),[mode,endpoint,model])
  async function request(action="", submit=false) {
    wait(true)
    try {
      const response = await fetch("/api/v1/maintenance"+action,{
        method:"POST", headers:{"Content-Type":"application/json","X-Session":token,"X-Workspace":encodeURIComponent(path)},
        body:submit?JSON.stringify({id,style,raw,auto,paid,mode,model,endpoint}):undefined
      })
      if (!response.ok) throw Error()
      list(await response.json())
      report("")
      if (submit) {
        write("")
        identify(crypto.randomUUID())
        approve(false)
        allow(false)
      }
    } catch { report("维护请求失败，请刷新任务或重试") }
    finally { wait(false) }
  }
  useEffect(()=>{
    if (!open || busy || error || !jobs.some(j=>j.state==="处理中")) return
    const timer=setTimeout(()=>request(),750)
    return ()=>clearTimeout(timer)
  },[open,busy,jobs,error])
  return <details onToggle={e=>{
    toggle(e.currentTarget.open)
    if(e.currentTarget.open) void request()
  }}>
    <summary>后台维护</summary>
    <label>维护方式<select value={style} onChange={e=>{choose(e.target.value);allow(false)}}>
      {["协作","快速记录","自动维护"].map(s=><option key={s}>{s}</option>)}
    </select></label>
    <p>{style==="协作"?"先保存讨论草稿，确认标题后收录。":"先保存原文到维护记录，再生成建议。"}仅发送下方原文。取消保留记录，已发请求可能计费。</p>
    <label>记录原文<textarea value={raw} maxLength={31000} onChange={e=>{write(e.target.value);identify(crypto.randomUUID());approve(false)}}/></label>
    {style==="自动维护" && <label><input type="checkbox" checked={auto} onChange={e=>allow(e.target.checked)}/>允许本次自动添加关键词</label>}
    {mode==="online" && <label><input type="checkbox" checked={paid} onChange={e=>approve(e.target.checked)}/>授权本次后台付费调用</label>}
    <button disabled={busy||!model.trim()||!raw.trim()||(mode==="online"&&!paid)} onClick={()=>request("",true)}>提交维护</button>
    <button disabled={busy} onClick={()=>request()}>刷新任务</button>
    {error && <p role="alert">{error}</p>}
    {jobs.map(j=>{
      const button=(action:string,paid=false)=><button disabled={busy} onClick={()=>request("/"+j.id+"/"+action+(paid?"?paid=true":""))}>{paid?"授权付费并":""}{action}</button>
      return <article key={j.id}>
        <strong>{j.title||j.style} · {j.state}</strong>
        <p style={{whiteSpace:"pre-wrap"}}>{j.raw}</p>
        {j.keyword && <><p>已添加关键词 · {j.keyword}</p>{button("撤销关键词")}</>}
        {j.state==="处理中" && button("暂停")}
        {["失败","暂停"].includes(j.state) && button("重试",j.mode==="online")}
        {j.suggestion && j.state!=="已取消" && <>
          {!j.keyword && <p>{j.suggestion.keyword} {button("添加关键词")}</p>}
          {j.title?button("撤销标题"):<p>建议标题 · {j.suggestion.title} {button("确认标题")}</p>}
        </>}
        {!["已确认","已取消"].includes(j.state) && button("取消")}
        <ol>{j.log.map((s,i)=><li key={i}>{s}</li>)}</ol>
      </article>
    })}
  </details>
}
