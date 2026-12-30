import { useText } from './Display'
import { Papers } from './Papers'
import { Verification } from './Verification'
import {E3VerificationPanel} from './E3VerificationPanel'
import {E3Papers} from './E3Papers'
import type {E3DiagnosisAction} from './E3ExamClient'
import {E4ProjectPanel} from './E4ProjectPanel'
import type {VerificationTarget as ProjectVerificationTarget,CandidateTarget} from './E4ProjectPresentation'
import { useEffect, useRef, useState } from 'react'

const criterion = { dimension: '理解', standard: '' }
const blank = { core:false, body_id:"", source:'外部成果', evidence:'', scope:'', output:'', difficulty:'普通知识学习', criteria:[criterion] }
type Task = typeof blank & {id?:string}
type RequestedTask={plotId:string;knowledgeId:string;noteId:string;taskId?:string;name:string;workspaceId?:string}

export function Tasks({workspacePath, token, logs, bodies,requested,onDismiss,modernEvaluation=false,workspaceId,profileInstanceId,onOpenDiagnosis,onChanged,onOpenProjectVerification,onOpenProjectCandidate}:{workspacePath:string, bodies:{id:string,name:string}[], token:string, logs:{id?:string,body:string}[],requested?:RequestedTask,onDismiss?:()=>void,modernEvaluation?:boolean,workspaceId?:string,profileInstanceId?:string,onOpenDiagnosis?:(target:E3DiagnosisAction)=>void,onChanged?:()=>void,onOpenProjectVerification?:(target:ProjectVerificationTarget)=>void,onOpenProjectCandidate?:(target:CandidateTarget)=>void}) {
  const t = useText()
  const tasksUrl='/api/v1/tasks?path='+encodeURIComponent(workspacePath)
  const dialog = useRef<HTMLDialogElement>(null)
  const [tasks, list] = useState<Task[]>([])
  const draftKey = `task-draft:v1:${workspacePath}${requested?':knowledge:'+requested.knowledgeId:''}`
  const initialDraft=()=>requested?{...blank,body_id:requested.knowledgeId,scope:requested.name}:blank
  const [draft, setDraft] = useState<Task>(() => {
    if(modernEvaluation&&!requested)return blank
    try {
      const saved = JSON.parse(sessionStorage.getItem(draftKey) ?? "null")
      if (!saved?.id && Array.isArray(saved?.criteria) && saved.criteria.length &&
          saved.criteria.every((c:typeof criterion) => typeof c?.dimension === "string" && typeof c.standard === "string") &&
          Object.keys(blank).every(key => typeof saved[key] === typeof blank[key as keyof typeof blank])&&(!requested||saved.body_id===requested.knowledgeId)) return saved
    } catch { /* Browser storage may be unavailable. */ }
    return initialDraft()
  })
  const [history, view] = useState<Task | null>(null)
  const [targetLoading,setTargetLoading]=useState(!!requested)
  const [targetRefused,setTargetRefused]=useState(false)
  const task = history ?? draft
  function edit(next:Task) {
    view(null)
    setDraft(next)
    try {
      if (next === blank) sessionStorage.removeItem(draftKey)
      else sessionStorage.setItem(draftKey, JSON.stringify(next))
    } catch { report("浏览器无法保存草稿，刷新后更改可能丢失") }
  }
  const [error, report] = useState('')
  const [busy, saving] = useState(false)
  function change(fields: Partial<Task>) {
    edit({...task,...fields})
  }
  async function open(signal?:AbortSignal) {
    if(!dialog.current?.open)dialog.current?.showModal()
    report('')
    try {
      const response = await fetch(tasksUrl,{cache:'no-store',signal})
      if (!response.ok) throw Error()
      const all:Task[]=await response.json()
      if(signal?.aborted)return
      if(requested){
        const selected=requested.taskId?all.find(t=>t.id===requested.taskId):null
        if(requested.taskId&&!selected){setTargetRefused(true);report('原核验任务已失效，请返回并重新选择。');return}
        if(selected)view(selected)
        // The server scope was checked by the route. Show only this task or the selected knowledge's own draft.
        list(all.filter(t=>t.id===requested.taskId||t.body_id===requested.knowledgeId||t.body_id===requested.noteId))
      }else list(all)
    } catch {if(!signal?.aborted){report('无法读取任务');if(requested)setTargetRefused(true)}}
    finally{if(!signal?.aborted)setTargetLoading(false)}
  }
  useEffect(()=>{if(!requested)return;const ctrl=new AbortController();void open(ctrl.signal);return()=>ctrl.abort()},[requested?.knowledgeId,requested?.taskId,tasksUrl])
  async function freeze() {
    if(requested&&(requested.taskId||task.body_id!==requested.knowledgeId||targetRefused||targetLoading))return
    saving(true)
    report('')
    try {
      if(requested){
        const check=await fetch('/api/v2/learning-overview?'+new URLSearchParams({path:workspacePath,plotId:requested.plotId}),{cache:'no-store'})
        if(!check.ok){report('核验目标已变化，请返回重新选择。');setTargetRefused(true);return}
        const data=await check.json(), current=data.target
        if(!current||requested.workspaceId&&data.workspaceId!==requested.workspaceId||current.plotId!==requested.plotId||current.knowledgeId!==requested.knowledgeId||current.noteId!==requested.noteId||current.nextAction!=='create-verification'){report('核验目标已变化，请返回重新选择。');setTargetRefused(true);return}
      }
      const response = await fetch(tasksUrl, {
        method:'POST', headers:{'Content-Type':'application/json','X-Session':token},
        body:JSON.stringify(task)
      })
      if (!response.ok) throw Error()
      const frozen = await response.json()
      edit(initialDraft())
      view(frozen)
      window.dispatchEvent(new Event('memory-change'))
      list([frozen,...tasks])
    } catch { report('无法冻结，请检查内容是否完整') }
    finally { saving(false) }
  }
  if(modernEvaluation&&!requested)return <>
    <E3Papers access={{path:workspacePath,token,workspaceId,profileInstanceId}} onOpenDiagnosis={onOpenDiagnosis} onChanged={onChanged}/>
    <E4ProjectPanel access={{path:workspacePath,token,workspaceId,profileInstanceId}} onOpenVerification={onOpenProjectVerification} onOpenCandidate={onOpenProjectCandidate} onChanged={onChanged}/>
  </>
  return <>
    {!requested&&<><Papers token={token}/><button onClick={()=>void open()}>{t('提交成果')}</button></>}
    <dialog className="notes" ref={dialog} aria-label={requested?'知识核验':undefined} data-testid={requested?'v2r-g3-verification-dialog':undefined} onClose={onDismiss} onCancel={e=>{if(busy)e.preventDefault()}}>
      <button disabled={busy} onClick={()=>dialog.current?.close()}>{t('返回工作区')}</button>
      {!requested&&<button disabled={busy} onClick={()=>edit(blank)}>{t('新建任务')}</button>}
      {!requested&&history && draft !== blank && <button onClick={()=>view(null)}>{t('继续编辑草稿')}</button>}
      {!requested&&tasks.map(t=><button disabled={busy} key={t.id} onClick={()=>view(t)}>{t.scope}</button>)}
      {targetLoading?<p role="status">正在读取实际核验任务…</p>:targetRefused?<p role="alert">{error}</p>:<>
      {task.id ? modernEvaluation?<E3VerificationPanel key={task.id} path={workspacePath} token={token} workspaceId={workspaceId??requested?.workspaceId} profileInstanceId={profileInstanceId} taskId={task.id} onChanged={onChanged}/>:<Verification key={task.id} id={task.id} criteria={task.criteria} token={token} workspacePath={workspacePath} scopedProfile={!!requested}/> : <h3>{t('待确认核验范围')}</h3>}
      <p>{t('仅阅读不点亮。确认后无法修改，每项标准均需独立通过。')}</p>
      {error && <p role="alert">{t(error)}</p>}
      <form onSubmit={e=>{e.preventDefault(); freeze()}}>
        <fieldset disabled={busy || !!task.id}>
          <legend>{t(task.source)}</legend>
          {!task.id&&!requested && <label>{t('从日志导入')}<select value="" onChange={e=>{
            const log = logs.find(n=>n.id===e.target.value)
            if (log) edit({...blank, source:'学习日志', body_id:log.id ?? '', evidence:log.body, scope:log.body.trim().split('\n')[0].slice(0,500)})
          }}>
            <option value="" disabled>{t('选择一篇笔记替换草稿')}</option>
            {logs.map(n=><option key={n.id} value={n.id}>{n.body.trim().split('\n')[0]}</option>)}
          </select></label>}
          <label>{t('成果原文')}<textarea required maxLength={32000} value={task.evidence} onChange={e=>change({evidence:e.target.value})}/></label>
          {(!!bodies.length || !!task.body_id) && <label>{t('关联天体')}<select value={task.body_id ?? ''} disabled={!!requested} onChange={e=>change({body_id:e.target.value})}>
            <option value="">{t('不关联')}</option>
            {task.body_id && !bodies.some(b=>b.id===task.body_id) &&
              <option value={task.body_id}>{t('学习日志')} · {task.scope}</option>}
            {bodies.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}
          </select></label>}
          <label>{t('核验范围')}<input required maxLength={500} value={task.scope} onChange={e=>change({scope:e.target.value})}/></label>
          <label><input type="checkbox" checked={task.core ?? false} onChange={e=>change({core:e.target.checked})}/>{t('核心知识')}</label>
          <label>{t('难度')}<select value={task.difficulty} onChange={e=>change({difficulty:e.target.value})}>
            {['简单概念核验','普通知识学习','核心原理理解','综合实践任务','高难度综合项目'].map(d=><option key={d} value={d}>{t(d)}</option>)}
          </select></label>
          <label>{t('独立产出')}<textarea required maxLength={2000} value={task.output} onChange={e=>change({output:e.target.value})}/></label>
          {task.criteria.map((item,i)=>{
            function update(fields:Partial<typeof criterion>) {
              change({criteria:task.criteria.map((c,j)=>j===i ? {...item,...fields} : c)})
            }
            return <div key={i}>
              <label>{t('必需维度')}<select value={item.dimension} onChange={e=>update({dimension:e.target.value})}>
                {['识别','回忆','理解','关联','应用','迁移'].map(d=><option key={d} value={d}>{t(d)}</option>)}
              </select></label>
              <label>{t('验收标准')}<textarea required maxLength={2000} value={item.standard} onChange={e=>update({standard:e.target.value})}/></label>
              {task.criteria.length>1 && <button type="button" onClick={()=>change({criteria:task.criteria.filter((_,j)=>i!==j)})}>{t('移除此项')}</button>}
            </div>
          })}
          {!task.id && <>
            <button type="button" disabled={task.criteria.length>=32} onClick={()=>change({criteria:[...task.criteria,criterion]})}>{t('增加标准')}</button>
            <button>{t('确认并冻结')}</button>
          </>}
        </fieldset>
      </form>
      </>}
    </dialog>
  </>
}
