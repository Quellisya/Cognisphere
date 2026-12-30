import {lazy,Suspense,useEffect,useState} from 'react'
import type {Body} from './BodyEditor'
import type {E1AssessmentTarget} from './E1GoalPanel'
import {readE1Goals,e1StatusText,type E1Goal} from './E1LearningClient'
import {readNavigation} from './V2RNavigationClient'
import type {KnowledgePlot} from './V2RSurfaceClient'
import type {LearningOverview} from './G3HomeOverview'
import {stableNoteHref} from './StableNoteLink'
import {E3VerificationPanel} from './E3VerificationPanel'
import type {E3DiagnosisAction} from './E3ExamClient'
import type {CandidateTarget} from './E4ProjectPresentation'
import {G3VerificationRoute} from './G3VerificationRoute'
import {E6ReviewPanel} from './E6ReviewPanel'
import {readReviewQueue} from './E6ReviewClient'
import {E2ResourcePanel} from './E2ResourcePanel'
import {E5KnowledgeMasteryPanel} from './E5MasteryOverview'
const PrivateResources=lazy(()=>import('./Resources').then(m=>({default:m.Resources})))

type RealTask={id:string;body_id?:string;scope:string;source:string;evidence:string;output:string;criteria:{dimension:string;standard:string}[]}
type Result={goal?:E1Goal;plot?:KnowledgePlot;overview?:LearningOverview;task?:RealTask}
export type AssessmentRouteTarget=E1AssessmentTarget & {plotId?:string;noteId?:string;criterionIndex?:number;diagnosis?:E3DiagnosisAction}
type DiagnosisChoice={name:string;target:E1AssessmentTarget&{plotId?:string}}
function DiagnosisChoices({path,token,workspaceId,profileInstanceId,action,onChoose,onLearningRoute}:{path:string;token:string;workspaceId?:string;profileInstanceId?:string;action:E3DiagnosisAction;onChoose?:(target:DiagnosisChoice['target'])=>void;onLearningRoute?:(goalId:string)=>void}){
 const [choices,setChoices]=useState<DiagnosisChoice[]|null>(),[goal,setGoal]=useState<E1Goal>()
 useEffect(()=>{const c=new AbortController()
  void (async()=>{
   const [nav,review,goals]=await Promise.all([readNavigation(path,c.signal),readReviewQueue({path,token,workspaceId,profileInstanceId,signal:c.signal}),action.goalId?readE1Goals({path,token,workspaceId,signal:c.signal}):Promise.resolve(undefined)])
   if(workspaceId&&(nav.workspaceId!==workspaceId||goals&&goals.workspaceId!==workspaceId))throw Error()
   const actual=nav.plots.filter(p=>action.knowledgeIds.includes(p.knowledgeId)).map(p=>({name:p.name,target:{knowledgeId:p.knowledgeId,plotId:p.id}}))
   const units=review.units
   const reviews=units.filter(u=>typeof u.id==='string'&&action.unitIds.includes(u.id)).map(u=>({name:(u.scope??'实际复习')+' · '+(u.dimension??'核验')+(review.due.includes(u.unitId)?' · 待复习':' · 未到期'),target:{reviewUnitId:u.id}}))
   if(!c.signal.aborted){setChoices([...actual,...reviews]);setGoal(goals?.goals.find(g=>g.id===action.goalId))}
  })().catch(()=>{if(!c.signal.aborted)setChoices(null)})
  return()=>c.abort()
 },[path,token,workspaceId,profileInstanceId,action])
 return <section aria-label="考试诊断后续评估"><h3>针对实际薄弱项继续评估</h3><p>{action.reason}</p>{goal&&onLearningRoute&&<p><button type="button" onClick={()=>onLearningRoute(goal.id)}>查看已保存学习目标 · {goal.scope}</button></p>}{choices===undefined?<p role="status">正在核对真实关联项…</p>:choices===null?<p role="alert">关联目标不可用，请返回重新读取。</p>:choices.length>0?<ul>{choices.map((item,i)=><li key={JSON.stringify(item.target)+i}><button type="button" disabled={!onChoose} onClick={()=>onChoose?.(item.target)}>{item.name}</button></li>)}</ul>:<p>当前没有可以直接定位的关联知识或复习单元；不自动新建或安排。</p>}</section>
}
export function E1AssessmentRoute({path,token,workspaceId,profileInstanceId,bodies,target,onDismiss,onOpenResourceAssessment,onOpenLearningRoute,onAssessmentChanged,onOpenProjectCandidate}:{path:string;token:string;workspaceId?:string;profileInstanceId?:string;bodies:Body[];target:AssessmentRouteTarget;onDismiss:()=>void;onOpenResourceAssessment?:(target:AssessmentRouteTarget)=>void;onOpenLearningRoute?:(goalId:string)=>void;onAssessmentChanged?:()=>void;onOpenProjectCandidate?:(target:CandidateTarget)=>void}){
 const [data,setData]=useState<Result|null>(),[revision,refresh]=useState(0),[privateNote,setPrivateNote]=useState<string>()
 useEffect(()=>{const ctrl=new AbortController();setData(undefined);setPrivateNote(undefined)
  async function load(){
   if(target.diagnosis){if(!ctrl.signal.aborted)setData({});return}
   let goal:E1Goal|undefined
   if(target.goalId){const result=await readE1Goals({path,token,workspaceId,signal:ctrl.signal});if(workspaceId&&result.workspaceId!==workspaceId)throw Error();goal=result.goals.find(x=>x.id===target.goalId);if(!goal)throw Error()
    if(target.stageId){const stage=goal.stageRecords.find(s=>s.id===target.stageId);if(!stage||target.taskId&&stage.taskId!==target.taskId||target.knowledgeId&&stage.knowledgeId&&stage.knowledgeId!==target.knowledgeId)throw Error()}}
   if(target.reviewUnitId||target.reviewQueue){if(!ctrl.signal.aborted)setData({goal});return}
   if(target.reviewKnowledgeId){const nav=await readNavigation(path,ctrl.signal);if(workspaceId&&nav.workspaceId!==workspaceId||!nav.plots.some(p=>p.knowledgeId===target.reviewKnowledgeId&&(!target.plotId||p.id===target.plotId)))throw Error();if(!ctrl.signal.aborted)setData({goal});return}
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
 },[path,workspaceId,profileInstanceId,target.goalId,target.stageId,target.knowledgeId,target.plotId,target.taskId,target.reviewUnitId,target.reviewKnowledgeId,target.reviewQueue,target.criterionIndex,target.diagnosis,revision])
 const selected=data?.overview?.target,href=data?.plot&&stableNoteHref(workspaceId,data.plot.noteId)
 function evaluationChanged(){
  onAssessmentChanged?.()
  const plot=data?.plot;if(!plot)return
  void fetch('/api/v2/learning-overview?'+new URLSearchParams({path,plotId:plot.id}),{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(overview=>{
   if((!workspaceId||overview.workspaceId===workspaceId)&&overview.target?.plotId===plot.id&&overview.target?.knowledgeId===plot.knowledgeId)setData(old=>old?.plot?.id===plot.id?{...old,overview}:old)
  }).catch(()=>{/* Current assessment record remains available, without invented overview. */})
 }
 return <section data-testid="v2r-e1-assessment-route" aria-label="学习成果评估">
  {target.diagnosis?<DiagnosisChoices path={path} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} action={target.diagnosis} onChoose={onOpenResourceAssessment} onLearningRoute={onOpenLearningRoute}/>:!data?<p role={data===null?'alert':'status'}>{data===null?'实际成果或证据目标不可用，请返回重新选择。':'正在核对实际学习成果与证据…'}</p>:<>
   {data.goal&&<section><h3>{data.goal.scope}</h3><p>目标状态：{e1StatusText[data.goal.currentStatus]} · {data.goal.outcome}</p><p>实际模拟成绩 {data.goal.assessment.metrics.mock.length} 项 · 正式外部成绩 {data.goal.assessment.metrics.official.length} 项 · 独立核验 {data.goal.assessment.metrics.independent.filter(m=>m.qualified).length} 项</p></section>}
   {target.reviewUnitId||target.reviewKnowledgeId||target.reviewQueue?<><h3>指定实际复习</h3><E6ReviewPanel access={{path,token,workspaceId,profileInstanceId}} targetReviewUnitId={target.reviewUnitId} knowledgeId={target.reviewKnowledgeId} goalId={target.goalId} revision={revision} onChanged={evaluationChanged} onOpenKnowledge={target=>{const {reviewUnitId:_,...actual}=target;if(actual.knowledgeId||actual.taskId)onOpenResourceAssessment?.(actual)}}/></>:<>
   {data.plot&&selected&&<><h3>{data.plot.name}</h3><p>{selected.state==='unlocked'?'已核验解锁建设':selected.state==='pending'?'待建 · 仍需核验':'来源或状态待核对'} · 合格独立任务 {selected.qualifiedTaskCount??'尚未记录'} · 剩余 {selected.remainingIndependentTasks??'尚未记录'}</p>
    <ul>{selected.verificationTasks.map(t=><li key={t.id}>{t.scope} · 合格标准 {t.qualifiedCriteria}/{t.criterionCount} · 尚缺 {t.remainingCriteria}</li>)}</ul>
    {href&&!data.plot.sourceMissing&&<details><summary>原始笔记佐证（可选）</summary><a href={href} target="_blank" rel="noopener">独立打开原始笔记</a></details>}</>}
   {data.task?<><h3>{data.task.scope}</h3>{target.criterionIndex!==undefined&&<p>本次关注的实际核验标准：{data.task.criteria[target.criterionIndex].dimension} · {data.task.criteria[target.criterionIndex].standard}</p>}<p>实际提交成果：{data.task.output||'尚未记录'}</p><details><summary>实际证据及来源</summary><p>{data.task.source}</p><p>{data.task.evidence||'尚未记录'}</p></details><E3VerificationPanel key={data.task.id} taskId={data.task.id} path={path} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} criterionIndex={target.criterionIndex} onChanged={evaluationChanged}/></>:selected&&data.plot&&selected.nextAction==='create-verification'?<G3VerificationRoute path={path} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} onChanged={evaluationChanged} onOpenProjectVerification={onOpenResourceAssessment} onOpenProjectCandidate={onOpenProjectCandidate} target={{plotId:data.plot.id,noteId:data.plot.noteId,knowledgeId:data.plot.knowledgeId}} onDismiss={()=>refresh(n=>n+1)}/>:selected&&data.plot&&selected.nextAction==='open-verification'?<section><p>请选择实际核验任务：</p>{selected.verificationTasks.map(t=><ExistingTask key={t.id} id={t.id} path={path} token={token} title={t.scope} workspaceId={workspaceId} profileInstanceId={profileInstanceId} onChanged={evaluationChanged}/>)}</section>:<p>无下一步未完成核验；请查看真实状态或复习，不新增证据。</p>}
   {data.plot&&selected&&workspaceId&&<E5KnowledgeMasteryPanel key={data.plot.knowledgeId} access={{path,token,workspaceId,profileInstanceId}} knowledgeId={data.plot.knowledgeId} scopeId={data.plot.planetId} revision={revision} onOpenVerification={onOpenResourceAssessment} onOpenReview={onOpenResourceAssessment?target=>onOpenResourceAssessment({...target,reviewKnowledgeId:target.knowledgeId}):undefined}/>}
    {data.plot&&selected&&!data.plot.sourceMissing&&<E2ResourcePanel key={data.plot.knowledgeId} path={path} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} knowledgeId={data.plot.knowledgeId} noteId={data.plot.noteId} goalId={data.goal?.id} onOpenAssessment={onOpenResourceAssessment} onOpenPrivateResources={setPrivateNote}/>}
   {privateNote&&<section aria-label="原始私人附件"><button type="button" onClick={()=>setPrivateNote(undefined)}>关闭原始附件</button><Suspense fallback={<p role="status">正在加载本地原始附件…</p>}><PrivateResources key={privateNote} node={privateNote} token={token} context="" workspacePath={path} showExternalRecommendations={false}/></Suspense></section>}
   </>}
  </>}
  <button type="button" onClick={onDismiss}>返回原入口</button>
 </section>
}
function ExistingTask({id,path,token,title,workspaceId,profileInstanceId,onChanged}:{id:string;path:string;token:string;title:string;workspaceId?:string;profileInstanceId?:string;onChanged?:()=>void}){const [task,setTask]=useState<RealTask|null>(),[open,setOpen]=useState(false);useEffect(()=>{if(!open)return;const c=new AbortController();void fetch('/api/v1/tasks?'+new URLSearchParams({path}),{cache:'no-store',signal:c.signal}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(x=>{const t=Array.isArray(x)?x.find(v=>v.id===id):undefined;if(!t||!Array.isArray(t.criteria))throw Error();if(!c.signal.aborted)setTask(t)}).catch(()=>{if(!c.signal.aborted)setTask(null)});return()=>c.abort()},[open,path,id]);return <details onToggle={e=>setOpen(e.currentTarget.open)}><summary>查看核验 · {title}</summary>{open&&(task?<E3VerificationPanel taskId={task.id} path={path} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} onChanged={onChanged}/>:<p>{task===null?'核验不可用':'正在读取核验记录'}</p>)}</details>}
