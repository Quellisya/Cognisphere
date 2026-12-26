import {useText} from './Display'
import {useEffect, useState} from 'react'
import {guideSettings,type GuideSettings} from './GuideClient'

type Question = {index:number, question:string}
type Grade = {score:number, reason:string, passed:boolean, at:string, objection?:string, supplement?:string}
type Review = {credited?:number,count:number, limit:number, revision:number, current:Question|null, history:(Question & Grade & {
  mode:string, answer:string, versions?:Grade[]
})[]}

export function Verification({id, criteria, token,workspacePath,scopedProfile=false}:{
  id:string, criteria:{dimension:string, standard:string}[], token:string, workspacePath?:string;scopedProfile?:boolean
}) {
  const tr=useText()
  const url = '/api/v1/tasks/'+id+'/verification'+(workspacePath?'?path='+encodeURIComponent(workspacePath):'')
  const [review, update] = useState<Review>()
  const [answer, write] = useState('')
  const [mode, choose] = useState("独立")
  const [busy, wait] = useState(false)
  const [error, report] = useState('')
  const useScoped=!!workspacePath&&scopedProfile
  const [profile,setProfile]=useState<{path:string;value:GuideSettings|null}>()
  useEffect(()=>{
    if(!useScoped||!workspacePath)return
    const ctrl=new AbortController()
    void guideSettings(workspacePath,ctrl.signal).then(value=>{if(!ctrl.signal.aborted)setProfile({path:workspacePath,value})}).catch(()=>{if(!ctrl.signal.aborted)setProfile({path:workspacePath,value:null})})
    return()=>ctrl.abort()
  },[workspacePath,useScoped])
  const currentProfile=profile?.path===workspacePath?profile?.value:undefined
  const isLocalReady=(p:GuideSettings|null|undefined)=>!!(p?.mode==='local'&&p.configured&&p.endpoint&&p.model)
  const allowLocal=!useScoped||isLocalReady(currentProfile)
  useEffect(()=>{
    fetch(url).then(r=>{if(!r.ok)throw Error();return r.json()}).then(update).catch(()=>report('无法读取核验记录'))
  },[url])
  if (!review) return <p>{error || '正在读取记录'}</p>
  const {count,limit,revision, current, history} = review
  const passed = new Set(history.filter(h=>h.passed).map(h=>h.index))
  const complete = passed.size===criteria.length
  async function send(action:string, target?:number, form?:HTMLFormElement) {
    const fields = form && new FormData(form)
    wait(true)
    report('')
    try {
      let endpoint='',model=''
      if(['ask','answer','appeal'].includes(action)){
        if(useScoped&&workspacePath){
          // Revalidate the actual workspace's own configured local provider; never use the online key or a stale browser address.
          const fresh=await guideSettings(workspacePath);setProfile({path:workspacePath,value:fresh})
          if(!isLocalReady(fresh)){report('请先在 AI 向导中配置当前工作区的本地兼容核验服务；本阶段在线向导仍可独立使用。');return}
          endpoint=fresh.endpoint;model=fresh.model
        }else{endpoint=localStorage.getItem('ai-address')||'';model=localStorage.getItem('ai-model')||''}
      }
      const response = await fetch(url,{method:'POST',headers:{'X-Session':token,'Content-Type':'application/json'},
        body:JSON.stringify({action, revision, mode, target, objection:fields?.get("objection"), answer:fields?.get("supplement") ?? answer,endpoint,model})})
      if (!response.ok) throw Error()
      update(await response.json())
      window.dispatchEvent(new Event('memory-change'))
      form?.reset()
      write('')
      choose('独立')
    } catch { report('核验未完成，请检查本地 AI 配置与回复格式，或重新打开任务') }
    finally { wait(false) }
  }
  return <fieldset disabled={busy}>
    {!!review.credited && <p>{tr("本次实践抵扣")} {review.credited} {tr("项到期复习")}</p>}<h3>{tr(complete?'通过':passed.size?'部分通过':history.length?'待补证据':'待核验 · 尚未点亮')}</h3>
    {criteria.map((c,i)=><p key={i}><strong>{c.dimension} · {tr(passed.has(i)?'已点亮':'待补证')}</strong> {c.standard}</p>)}
    {history.map((h,i)=><details key={i}>
      <summary>{tr(h.mode)} · {h.question} · {tr(h.passed?'通过':'未点亮')}</summary>
      <p>{criteria[h.index].dimension} · {h.answer}</p>
      {h.reason && <>
        {[...(h.versions || []), h].map((v,n)=><article key={n}>
          <strong>{tr(n?'复评':'原判')} v{n+1} · {v.score}/4 · {tr(v.passed?'通过':'未点亮')}</strong>
          <small> {new Date(v.at).toLocaleString()}</small>
          {v.objection && <p>{tr("异议 ·")} {v.objection}<br/>{tr("补证 ·")} {v.supplement}</p>}
          <p>{v.reason}</p>
        </article>)}
        {!current && <form onSubmit={e=>{e.preventDefault(); send('appeal',i,e.currentTarget)}}>
          <label>{tr("申诉理由")}<textarea name="objection" required maxLength={2000}/></label>
          <label>{tr("补充证据")}<textarea name="supplement" required maxLength={16000}/></label>
          <p>{tr("发送至本地模型，仅复评此项，沿用原作答方式。")}</p>
          <button disabled={!allowLocal}>{tr("提交复评")}</button>
        </form>}
      </>}
    </details>)}
    {!complete && <>
      <p>{tr("请先测试本地兼容服务。核验会将本任务及作答发送到本地模型。")}</p>
      {useScoped&&!allowLocal&&<p role="status">{currentProfile===undefined?'正在读取当前工作区服务…':'本阶段核验使用已配置的本地兼容服务。请先在 AI 向导中配置本地模型；在线向导仍可独立使用。'}</p>}
      {current ? <>
        <p>{tr("第")} {count}/{limit} {tr("题 ·")} {criteria[current.index].dimension}</p>
        <label>{tr("作答方式")}<select value={mode} onChange={e=>choose(e.target.value)}>
          {['独立','提示后','开卷','自评'].map(m=><option key={m} value={m}>{tr(m)}</option>)}
        </select></label>
        <p>{current.question}</p>
        <label>{tr("本题回答")}<textarea value={answer} onChange={e=>write(e.target.value)}/></label>
        <button disabled={!answer.trim()||!allowLocal} onClick={()=>send('answer')}>{tr("提交回答")}</button>
        <button onClick={()=>send('skip')}>{tr("跳过本题")}</button>
      </> : <button disabled={!allowLocal} onClick={()=>send('ask')}>{tr(count?'下一题':history.length?'补证核验':'开始核验')}</button>}
      {count>0 && <button onClick={()=>send('end')}>{tr("提前结束")}</button>}
    </>}
    {error && <p role="alert">{error}</p>}
  </fieldset>
}
