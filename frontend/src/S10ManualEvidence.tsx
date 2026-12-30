import {useLayoutEffect,useRef,useState} from 'react'
import {cliTaskStatus,type CliAccess,type CliAccepted,type CliStartInput} from './S10ExternalAgentClient'

// No external MCP token, model name, identifiers, user strings or raw responses enter this report.
export function S10ManualEvidence({access,task,input}:{access:CliAccess;task:CliAccepted;input:CliStartInput}){
 const [report,setReport]=useState(''),[busy,setBusy]=useState(false),[failure,setFailure]=useState(false)
 const active=useRef<AbortController|null>(null)
 // Reset before the browser paints a different identity. Cleanup clears the lock
 // even when fetch ignores AbortSignal and the old promise resolves later.
 useLayoutEffect(()=>{
  setBusy(false);setReport('');setFailure(false)
  return()=>{active.current?.abort();active.current=null}
 },[access.path,access.token,task.taskId,task.grantRevision,task.externalSession,input.requestId,input.grantId,input.grantRevision,input.scopeId,input.provider,input.model,input.goal])
 async function observe(){
  if(active.current||task.externalSession!==true)return
  const ctrl=new AbortController();active.current=ctrl;setBusy(true);setFailure(false);setReport('')
  try{
   const v=await cliTaskStatus({...access,signal:ctrl.signal},task,input)
   if(ctrl.signal.aborted||active.current!==ctrl)return
   if(v.status==='revoked-or-expired'||v.externalSession!==true)throw Error()
   const complete=v.status==='completed'&&v.actualMcp===true
   const graphs=complete?v.receipts.filter(r=>r.graph).length:0,plans=complete?v.receipts.filter(r=>r.proposal).length:0
   setReport(JSON.stringify({schema:'s10.manual-observation.v1',observedAt:new Date().toISOString(),
    source:'product-status-only',selectedAdapter:input.provider==='codex'?'codex':'claude',taskStatus:v.status,
    mcpTaskRead:v.actualMcp===true,candidateGraphReceipts:graphs,domainPreviewReceipts:plans,
    providerAccount:'not-verified',peerKind:'cannot-distinguish-genuine-from-synthetic',billing:'unknown',
    formalWrite:'not-assessed',releaseDecision:'none'},null,2))
  }catch{if(!ctrl.signal.aborted&&active.current===ctrl)setFailure(true)}
  finally{if(active.current===ctrl){active.current=null;if(!ctrl.signal.aborted)setBusy(false)}}
 }
 function clear(){active.current?.abort();active.current=null;setBusy(false);setReport('');setFailure(false)}
 return <details onToggle={e=>{if(!e.currentTarget.open)clear()}}><summary>验收回执（可选）</summary>
  <p>只读取当前任务状态，不启动 CLI 或模型，不产生新的模型调用。回执只能证明知穹观察到了什么，不能证明外部账号、费用或正式写入。</p>
  <button type="button" disabled={busy} onClick={()=>void observe()}>读取脱敏回执</button>
  {failure&&<p role="status">未取得当前有效回执。上一次的结果已清除。</p>}
  {report&&<label>本次观察快照（可复制）<textarea readOnly rows={7} value={report} onFocus={e=>e.currentTarget.select()}/></label>}
 </details>
}
