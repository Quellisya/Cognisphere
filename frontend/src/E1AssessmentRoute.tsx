import {lazy,Suspense,useEffect,useState} from 'react'
import type {Body} from './BodyEditor'
import type {E1AssessmentTarget} from './E1GoalPanel'
import {readE1Goals,e1StatusText,type E1Goal} from './E1LearningClient'
import {readNavigation} from './V2RNavigationClient'
import type {KnowledgePlot} from './V2RSurfaceClient'
import type {LearningOverview} from './G3HomeOverview'
import {stableNoteHref} from './StableNoteLink'
import {Verification} from './Verification'
import {G3VerificationRoute} from './G3VerificationRoute'
import {Echoes} from './Echoes'
import {E2ResourcePanel,type E2AssessmentJump} from './E2ResourcePanel'
const PrivateResources=lazy(()=>import('./Resources').then(m=>({default:m.Resources})))

type RealTask={id:string;body_id?:string;scope:string;source:string;evidence:string;output:string;criteria:{dimension:string;standard:string}[]}
type Result={goal?:E1Goal;plot?:KnowledgePlot;overview?:LearningOverview;task?:RealTask}
export function E1AssessmentRoute({path,token,workspaceId,profileInstanceId,bodies,target,onDismiss,onOpenResourceAssessment}:{path:string;token:string;workspaceId?:string;profileInstanceId?:string;bodies:Body[];target:E1AssessmentTarget & {plotId?:string;criterionIndex?:number};onDismiss:()=>void;onOpenResourceAssessment?:(target:E2AssessmentJump)=>void}){
 const [data,setData]=useState<Result|null>(),[create,setCreate]=useState(false),[revision,refresh]=useState(0),[privateNote,setPrivateNote]=useState<string>()
 useEffect(()=>{const ctrl=new AbortController();setData(undefined);setCreate(false);setPrivateNote(undefined)
  async function load(){
   let goal:E1Goal|undefined
   if(target.goalId){const result=await readE1Goals({path,token,workspaceId,signal:ctrl.signal});if(workspaceId&&result.workspaceId!==workspaceId)throw Error();goal=result.goals.find(x=>x.id===target.goalId);if(!goal)throw Error()
    if(target.stageId){const stage=goal.stageRecords.find(s=>s.id===target.stageId);if(!stage||target.taskId&&stage.taskId!==target.taskId||target.knowledgeId&&stage.knowledgeId&&stage.knowledgeId!==target.knowledgeId)throw Error()}}
   if(target.reviewUnitId){if(!ctrl.signal.aborted)setData({goal});return}
   let plot:KnowledgePlot|undefined,overview:LearningOverview|undefined,task:RealTask|undefined
   const fetchJSON=async(url:string)=>{const r=await fetch(url,{cache:'no-store',signal:ctrl.signal});if(!r.ok)throw Error();return r.json()}
   if(target.knowledgeId){const nav=await readNavigation(path,ctrl.signal);if(workspaceId&&nav.workspaceId!==workspaceId)throw Error()
    const matches=nav.plots.filter(p=>p.knowledgeId===target.knowledgeId&&(!target.plotId||p.id===target.plotId));if(matches.length!==1)throw Error();plot=matches[0]
    overview=await fetchJSON('/api/v2/learning-overview?'+new URLSearchParams({path,plotId:plot.id}))
    if(!overview?.target||workspaceId&&overview.workspaceId!==workspaceId||overview.target.knowledgeId!==plot.knowledgeId||overview.target.plotId!==plot.id||overview.target.noteId!==plot.noteId)throw Error()}
   if(target.taskId){const tasks=await fetchJSON('/api/v1/tasks?'+new URLSearchParams({path}));task=Array.isArray(tasks)?tasks.find(t=>t.id===target.taskId):undefined
    if(!task||!Array.isArray(task.criteria)||!task.criteria.length||plot&&!(overview?.target?.verificationTasks.some(t=>t.id===task?.id)||task.body_id===plot.knowledgeId||task.body_id===plot.noteId))throw Error()}
   if(target.criterionIndex!==undefined&&(!Number.isInteger(target.criterionIndex)||target.criterionIndex<0||!task?.criteria[target.criterionIndex]))throw Error()
   if(!task&&!plot)throw Error()
   if(!ctrl.signal.aborted)setData({goal,plot,overview,task})
  }
  void load().catch(()=>{if(!ctrl.signal.aborted)setData(null)})
  return()=>ctrl.abort()
 },[path,workspaceId,profileInstanceId,target.goalId,target.stageId,target.knowledgeId,target.plotId,target.taskId,target.reviewUnitId,target.criterionIndex,revision])
 const selected=data?.overview?.target,href=data?.plot&&stableNoteHref(workspaceId,data.plot.noteId)
 return <section data-testid="v2r-e1-assessment-route" aria-label="学习成果评估">
  {!data?<p role={data===null?'alert':'status'}>{data===null?'实际成果或证据目标不可用，请返回重新选择。':'正在核对实际学习成果与证据…'}</p>:<>
   {data.goal&&<section><h3>{data.goal.scope}</h3><p>目标状态：{e1StatusText[data.goal.currentStatus]} · {data.goal.outcome}</p><p>实际模拟成绩 {data.goal.assessment.metrics.mock.length} 项 · 正式外部成绩 {data.goal.assessment.metrics.official.length} 项 · 独立核验 {data.goal.assessment.metrics.independent.filter(m=>m.qualified).length} 项</p></section>}
   {target.reviewUnitId?<><h3>指定实际复习</h3><Echoes key={target.reviewUnitId} token={token} bodies={bodies} workspacePath={path} scopedProfile targetReviewUnitId={target.reviewUnitId}/></>:<>
   {data.plot&&selected&&<><h3>{data.plot.name}</h3><p>{selected.state==='unlocked'?'已核验解锁建设':selected.state==='pending'?'待建 · 仍需核验':'来源或状态待核对'} · 合格独立任务 {selected.qualifiedTaskCount??'尚未记录'} · 剩余 {selected.remainingIndependentTasks??'尚未记录'}</p>
    <ul>{selected.verificationTasks.map(t=><li key={t.id}>{t.scope} · 合格标准 {t.qualifiedCriteria}/{t.criterionCount} · 尚缺 {t.remainingCriteria}</li>)}</ul>
    {href&&!data.plot.sourceMissing&&<details><summary>原始笔记佐证（可选）</summary><a href={href} target="_blank" rel="noopener">独立打开原始笔记</a></details>}</>}
   {data.task?<><h3>{data.task.scope}</h3>{target.criterionIndex!==undefined&&<p>本次关注的实际核验标准：{data.task.criteria[target.criterionIndex].dimension} · {data.task.criteria[target.criterionIndex].standard}</p>}<p>实际提交成果：{data.task.output||'尚未记录'}</p><details><summary>实际证据及来源</summary><p>{data.task.source}</p><p>{data.task.evidence||'尚未记录'}</p></details><Verification key={data.task.id} id={data.task.id} token={token} criteria={data.task.criteria} workspacePath={path} scopedProfile/></>:selected&&data.plot&&selected.nextAction==='create-verification'?<>{create?<G3VerificationRoute path={path} token={token} workspaceId={workspaceId} target={{plotId:data.plot.id,noteId:data.plot.noteId,knowledgeId:data.plot.knowledgeId}} onDismiss={()=>{setCreate(false);refresh(n=>n+1)}}/>:<button type="button" onClick={()=>setCreate(true)}>提交证明并开始实际核验</button>}</>:selected&&data.plot&&selected.nextAction==='open-verification'?<section><p>请选择实际核验任务：</p>{selected.verificationTasks.map(t=><ExistingTask key={t.id} id={t.id} path={path} token={token} title={t.scope}/>)}</section>:<p>无下一步未完成核验；请查看真实状态或复习，不新增证据。</p>}
   {data.plot&&selected&&!data.plot.sourceMissing&&<E2ResourcePanel key={data.plot.knowledgeId} path={path} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} knowledgeId={data.plot.knowledgeId} noteId={data.plot.noteId} goalId={data.goal?.id} onOpenAssessment={onOpenResourceAssessment} onOpenPrivateResources={setPrivateNote}/>}
   {privateNote&&<section aria-label="原始私人附件"><button type="button" onClick={()=>setPrivateNote(undefined)}>关闭原始附件</button><Suspense fallback={<p role="status">正在加载本地原始附件…</p>}><PrivateResources key={privateNote} node={privateNote} token={token} context="" workspacePath={path} showExternalRecommendations={false}/></Suspense></section>}
   </>}
  </>}
  <button type="button" onClick={onDismiss}>返回原入口</button>
 </section>
}
function ExistingTask({id,path,token,title}:{id:string;path:string;token:string;title:string}){const [task,setTask]=useState<RealTask|null>(),[open,setOpen]=useState(false);useEffect(()=>{if(!open)return;const c=new AbortController();void fetch('/api/v1/tasks?'+new URLSearchParams({path}),{cache:'no-store',signal:c.signal}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(x=>{const t=Array.isArray(x)?x.find(v=>v.id===id):undefined;if(!t||!Array.isArray(t.criteria))throw Error();if(!c.signal.aborted)setTask(t)}).catch(()=>{if(!c.signal.aborted)setTask(null)});return()=>c.abort()},[open,path,id]);return <details onToggle={e=>setOpen(e.currentTarget.open)}><summary>查看核验 · {title}</summary>{open&&(task?<Verification id={task.id} token={token} criteria={task.criteria} workspacePath={path} scopedProfile/>:<p>{task===null?'核验不可用':'正在读取核验记录'}</p>)}</details>}
