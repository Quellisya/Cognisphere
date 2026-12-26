import {useEffect,useState} from 'react'
import {Tasks} from './Tasks'
import {E4ProjectPanel} from './E4ProjectPanel'
import type {VerificationTarget as ProjectVerificationTarget,CandidateTarget} from './E4ProjectPresentation'
import type {VerificationTarget} from './G3HomeOverview'

/** The guide CTA carries stable IDs, never a generated task or claim. Re-read the
 * exact server target before displaying the real existing verification form. */
export function G3VerificationRoute({path,token,workspaceId,profileInstanceId,target,onDismiss,onChanged,onOpenProjectVerification,onOpenProjectCandidate}:{path:string;token:string;workspaceId?:string;profileInstanceId?:string;target:VerificationTarget;onDismiss:()=>void;onChanged?:()=>void;onOpenProjectVerification?:(target:ProjectVerificationTarget)=>void;onOpenProjectCandidate?:(target:CandidateTarget)=>void}){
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
