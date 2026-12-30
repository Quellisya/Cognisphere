import {useEffect,useRef,useState} from 'react'
import {Tasks} from './Tasks'
import {E3VerificationPanel} from './E3VerificationPanel'
import {e3Request,e3Scope,requestKey} from './E3EvaluationClient'
import {useText} from './Display'
import {E4ProjectPanel} from './E4ProjectPanel'
import type {VerificationTarget as ProjectVerificationTarget,CandidateTarget} from './E4ProjectPresentation'
import type {VerificationTarget} from './G3HomeOverview'

/** The guide CTA carries stable IDs, never a generated task or claim. Re-read the
 * exact server target before displaying the real existing verification form. */
export function G3VerificationRoute({path,token,workspaceId,profileInstanceId,target,onDismiss,onChanged,onOpenProjectVerification,onOpenProjectCandidate,startOnOpen=false,onConfigureAI}:{path:string;token:string;workspaceId?:string;profileInstanceId?:string;target:VerificationTarget;onDismiss:()=>void;onChanged?:()=>void;onOpenProjectVerification?:(target:ProjectVerificationTarget)=>void;onOpenProjectCandidate?:(target:CandidateTarget)=>void;startOnOpen?:boolean;onConfigureAI?:()=>void}){
 if(startOnOpen)return <DirectPlotVerification path={path} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} target={target} onChanged={onChanged} onConfigureAI={onConfigureAI}/>
 return <LegacyRoute path={path} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} target={target} onDismiss={onDismiss} onChanged={onChanged} onOpenProjectVerification={onOpenProjectVerification} onOpenProjectCandidate={onOpenProjectCandidate}/>
}
function LegacyRoute({path,token,workspaceId,profileInstanceId,target,onDismiss,onChanged,onOpenProjectVerification,onOpenProjectCandidate}:Parameters<typeof G3VerificationRoute>[0]){
 const [ready,setReady]=useState<(VerificationTarget & {name:string})|null>()
 useEffect(()=>{
  const ctrl=new AbortController()
  setReady(undefined)
  void fetch('/api/v2/learning-overview?'+new URLSearchParams({path,plotId:target.plotId}),{cache:'no-store',signal:ctrl.signal}).then(async r=>{
   if(!r.ok)throw Error();const d=await r.json();const t=d.target
   if(!t||(workspaceId&&d.workspaceId!==workspaceId)||t.plotId!==target.plotId||t.knowledgeId!==target.knowledgeId||t.noteId!==target.noteId||typeof t.name!=='string'||!Array.isArray(t.verificationTasks))throw Error()
   if(target.taskId&&(!t.verificationTasks.some((task:{id?:string})=>task.id===target.taskId)||t.nextAction!=='open-verification'))throw Error()
   if(!target.taskId&&t.nextAction!=='create-verification')throw Error()
   if(!ctrl.signal.aborted)setReady({...target,name:t.name})
  }).catch(()=>{if(!ctrl.signal.aborted)setReady(null)})
  return()=>ctrl.abort()
 },[path,workspaceId,target.plotId,target.knowledgeId,target.noteId,target.taskId])
 return <section data-testid="v2r-g3-verification-route" aria-label="知识核验">
  {ready===undefined?<p role="status">正在核对实际知识与核验任务…</p>:ready===null?<p role="alert">该地块或核验任务已发生变化，请返回建设指导并重新选择。</p>:<><p>核验当前知识：<strong>{ready.name}</strong>。仅当你确认并提交时才创建或核验任务。</p>{ready.taskId?<Tasks key={ready.knowledgeId+':'+ready.taskId} workspacePath={path} token={token} logs={[]} bodies={[{id:ready.knowledgeId,name:ready.name}]} requested={{...ready,workspaceId}} onDismiss={onDismiss} modernEvaluation workspaceId={workspaceId} profileInstanceId={profileInstanceId} onChanged={onChanged}/>:<E4ProjectPanel key={ready.knowledgeId} access={{path,token,workspaceId,profileInstanceId}} initialKnowledgeId={ready.knowledgeId} onChanged={onChanged} onOpenVerification={onOpenProjectVerification} onOpenCandidate={onOpenProjectCandidate}/>}</>}
 </section>
}

type DirectProps=Pick<Parameters<typeof G3VerificationRoute>[0],'path'|'token'|'workspaceId'|'profileInstanceId'|'target'|'onChanged'|'onConfigureAI'>
function DirectPlotVerification({path,token,workspaceId,profileInstanceId,target,onChanged,onConfigureAI}:DirectProps){
 const t=useText(),[task,setTask]=useState(''),[error,setError]=useState(''),[needsAI,setNeedsAI]=useState(false),[attempt,bump]=useState(0)
 const key=useRef<string|undefined>(undefined),bindingRef=useRef<string|undefined>(undefined)
 useEffect(()=>{
  const ctrl=new AbortController(),access={path,token,workspaceId,profileInstanceId,signal:ctrl.signal},route='/api/v2/learning/evaluation/plots/'+encodeURIComponent(target.plotId)
  setError('');setNeedsAI(false)
  void (async()=>{
   const info=e3Scope(await e3Request(access,route),access)
   if(ctrl.signal.aborted)return
   if(info.plotId!==target.plotId||info.knowledgeId!==target.knowledgeId||info.noteId!==target.noteId||typeof info.binding!=='string'||info.binding.length!==64)throw Error(t('知识地块已变化，请重新选择。'))
   if(!info.canStart){if(!ctrl.signal.aborted)setNeedsAI(true);return}
   if(bindingRef.current!==info.binding){key.current=undefined;bindingRef.current=info.binding}
   const language=document.documentElement.lang==='en'?'en':'zh-CN'
   const result=e3Scope(await e3Request(access,route+'/start','POST',{expectedBinding:info.binding,requestKey:key.current??(key.current=requestKey()),...(target.taskId?{preferredTaskId:target.taskId}:{}),...(profileInstanceId!==undefined?{expectedProfileInstanceId:profileInstanceId}:{}),questionLanguage:language}),access)
   if(result.plotId!==target.plotId||result.knowledgeId!==target.knowledgeId||result.noteId!==target.noteId||typeof result.taskId!=='string'||!result.taskId)throw Error(t('核验尚未完成，请重试。'))
   if(!ctrl.signal.aborted){setTask(result.taskId);onChanged?.()}
  })().catch(e=>{if(!ctrl.signal.aborted)setError(e instanceof Error?e.message:t('核验尚未完成，请重试。'))})
  return()=>ctrl.abort()
 },[path,token,workspaceId,profileInstanceId,target.plotId,target.knowledgeId,target.noteId,target.taskId,attempt])
 return <section aria-label={t('知识核验')} data-testid="v2r-direct-plot-verification">
  {task?<E3VerificationPanel taskId={task} path={path} token={token} workspaceId={workspaceId} profileInstanceId={profileInstanceId} onChanged={onChanged}/>:needsAI?<><p>{t('请先配置并启用 AI 服务，再开始核验。')}</p>{onConfigureAI&&<button onClick={onConfigureAI}>{t('配置 AI')}</button>}</>:error?<><p role="alert">{error}</p><button onClick={()=>{key.current=undefined;bump(n=>n+1)}}>{t('重新开始核验')}</button></>:<p role="status">{t('正在准备独立核验问题…')}</p>}
 </section>
}
