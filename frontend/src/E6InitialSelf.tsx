import {useEffect,useState} from 'react'
import {readInitialSelf,saveInitialSelf,type E6Access,type E6InitialView} from './E6ReviewClient'
import {e6Error} from './E6ReviewPresentation'
import './e6-review.css'
type Props={access:E6Access;taskId:string;criterionIndex:number;revision?:number;onChanged?:()=>void}
export function E6InitialSelf(props:Props){return <Initial key={JSON.stringify([props.access.path,props.access.workspaceId,props.access.profileInstanceId,props.taskId,props.criterionIndex])} {...props}/>}
function Initial({access,taskId,criterionIndex,revision,onChanged}:Props){
 const [record,setRecord]=useState<E6InitialView>(),[busy,setBusy]=useState(false),[error,setError]=useState(''),[loading,setLoading]=useState(true)
 useEffect(()=>{const ctrl=new AbortController();setLoading(true);setError('')
  void readInitialSelf({...access,signal:ctrl.signal},taskId,criterionIndex).then(v=>{if(!ctrl.signal.aborted)setRecord(v)}).catch(e=>{if(!ctrl.signal.aborted)setError(e6Error(e))}).finally(()=>{if(!ctrl.signal.aborted)setLoading(false)})
  return()=>ctrl.abort()
 },[access.path,access.token,access.workspaceId,access.profileInstanceId,taskId,criterionIndex,revision])
 const currentRevision=record?.revision??revision
 async function save(independent:boolean){
  if(!record||record.assessment||(record.eligible===false||record.currentlyVerified===true)||currentRevision===undefined||busy)return
  setBusy(true);setError('')
  try{const assessment=await saveInitialSelf({...access,workspaceId:record.workspaceId,profileInstanceId:record.profileInstanceId},taskId,criterionIndex,currentRevision,independent)
   setRecord(old=>old?{...old,assessment}:old);onChanged?.();window.dispatchEvent(new Event('memory-change'))
  }catch(e){setError(e6Error(e))}finally{setBusy(false)}
 }
 return <section className="e6-initial-self" data-testid="e6-initial-self" data-task-id={taskId} data-criterion-index={criterionIndex}>
  <h4>首次独立核验前的自评</h4><p>此自评绑定真实任务与判据，只记录待核查的把握；首次正式掌握仍需独立证据。</p>
  {loading?<p role="status">正在读取实际自评…</p>:record?.assessment?<p>已记录：{record.assessment.independent?'自评能独立完成':'自评需要帮助'} {record.currentlyVerified?" · 历史自评保留；当前已有实际独立核验。":" · 待独立核验。正式分、建筑与贡献未因自评改变。"}</p>:(record?.eligible===false||record?.currentlyVerified===true)?<p>该真实判据目前不接受首次自评；可查看原有核验记录。</p>:record?<div className="e6-actions"><button type="button" disabled={busy||currentRevision===undefined} onClick={()=>void save(true)}>首次自评能独立完成</button><button type="button" disabled={busy||currentRevision===undefined} onClick={()=>void save(false)}>首次自评需要帮助</button></div>:null}
  {error&&<p role="alert">{error}</p>}
 </section>
}