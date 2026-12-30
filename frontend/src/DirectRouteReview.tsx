import {useEffect,useRef,useState} from 'react'
import {previewE1Goal,confirmE1Goal,type E1GoalDraft,type E1GoalPreview,type E1Access} from './E1LearningClient'
export function DirectRouteReview({a,initial,requestKey,onChanged,openRoute,cancel}:{a:E1Access;initial:E1GoalDraft;requestKey:string;onChanged?:()=>void;openRoute?:(id:string)=>void;cancel:()=>void}){
 const [draft,edit]=useState(initial),[busy,setBusy]=useState(false),[error,report]=useState(''),[saved,done]=useState(''),[locked,lock]=useState(false)
 const pending=useRef<E1GoalPreview|undefined>(undefined),running=useRef(false),owner=useRef<AbortController|undefined>(undefined)
 useEffect(()=>{const controller=new AbortController();owner.current=controller;return()=>controller.abort()},[])
 async function save(){
  if(running.current||saved||!owner.current)return;running.current=true;setBusy(true);report('')
  const access={...a,signal:owner.current.signal}
  try{
   const preview=pending.current??await previewE1Goal(access,{operation:'create',draft})
   if(access.signal.aborted)return
   if(preview.blocking.length)throw new Error(preview.blocking.join('；'))
   pending.current=preview;lock(true)
   const response=await confirmE1Goal(access,preview,requestKey)
   if(!access.signal.aborted){done(response.goal.id);onChanged?.()}
  }catch(e){if(!access.signal.aborted)report(e instanceof Error?e.message:'暂未保存，可重试。')}
  finally{running.current=false;if(!access.signal.aborted)setBusy(false)}
 }
 if(saved)return <section aria-label="路线已保存"><strong>路线已保存</strong>{openRoute&&<button onClick={()=>openRoute(saved)}>查看路线</button>}</section>
 return <section aria-label="学习路线草案"><h3>{draft.scope}</h3><p>{draft.outcome}</p><ol>{draft.stageRecords.map((s,i)=><li key={i}>{s.title}{s.knowledgeId?' · 已关联知识'+(draft.stageRecords.filter(x=>x.knowledgeId===s.knowledgeId).length>1?'（共享完整核验）':''):' · 待选择核验对象'}</li>)}</ol><p>目标日期：{draft.deadline}（可调整，不自动排入日程）</p>
 <details><summary>调整路线</summary><fieldset disabled={busy||locked}><label>路线名称<input value={draft.scope} onChange={e=>edit({...draft,scope:e.target.value})}/></label><label>核验目标<input value={draft.outcome} onChange={e=>edit({...draft,outcome:e.target.value})}/></label><label>目标日期<input type="date" value={draft.deadline} onChange={e=>edit({...draft,deadline:e.target.value})}/></label>{draft.stageRecords.map((stage,i)=><label key={i}>阶段 {i+1}<input value={stage.title} onChange={e=>edit({...draft,stageRecords:draft.stageRecords.map((s,j)=>i===j?{...s,title:e.target.value}:s)})}/></label>)}</fieldset></details>
 {error&&<p role="alert">{error}</p>}<button disabled={busy||!draft.scope.trim()||!draft.deadline||!draft.outcome.trim()||draft.stageRecords.some(s=>!s.title.trim())} onClick={()=>void save()}>{busy?'保存中…':locked?'重试保存':'保存这条路线'}</button><button disabled={busy||locked} onClick={cancel}>放弃草案</button></section>
}
