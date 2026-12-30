import {useEffect,useState} from 'react'
import {C6GuideBadge} from './C6GuideVisual'
import {readD2Suggestions,type D2MaintenanceTarget,type D2Suggestion} from './D2MaintenanceClient'
import {useText} from './Display'
import './v2r-guide-launcher.css'

export type V2RGuideLauncherProps={
 path:string;token:string;workspaceIdentity?:string;name?:string;revision?:number
 visible?:boolean;open?:boolean;testId?:string;onOpen:()=>void;onClose?:()=>void
 onOpenWarning?:(target:D2MaintenanceTarget)=>void
}

/** Lightweight floating entry. Only existing pending problems warrant a quiet
 * warning; relationship candidates are not warnings. Reads never start a scan,
 * authorize a model, reveal original fragments or change suggestion state. */
export function V2RGuideLauncher({path,token,workspaceIdentity,name,revision=0,visible=true,open=false,testId='v2r-c6-guide-launcher',onOpen,onClose,onOpenWarning}:V2RGuideLauncherProps){
 const t=useText()
 const identity=JSON.stringify([path,workspaceIdentity??null,token])
 const [problem,setProblem]=useState<{identity:string;revision:number;item:D2Suggestion}>()
 const [hidden,setHidden]=useState<{identity:string;key:string}>()
 useEffect(()=>{
  if(!visible||open||!onOpenWarning)return
  let controller:AbortController|undefined
  const refresh=()=>{
   if(document.visibilityState==='hidden')return
   controller?.abort();const next=new AbortController();controller=next
   void Promise.allSettled(['evidence-review','missing-reference'].map(kind=>readD2Suggestions({path,token,signal:next.signal},{status:'pending',kind,limit:1}))).then(results=>{
    if(next.signal.aborted)return
    const item=results.flatMap((result,index)=>result.status==='fulfilled'?result.value.items.filter(s=>s.status==='pending'&&s.kind===['evidence-review','missing-reference'][index]):[])[0]
    setProblem(item?{identity,revision,item}:undefined)
   })
  }
  refresh();const interval=window.setInterval(refresh,120_000)
  document.addEventListener('visibilitychange',refresh)
  return()=>{controller?.abort();window.clearInterval(interval);document.removeEventListener('visibilitychange',refresh)}
  // onOpenWarning may be a new closure after any App render. Its identity is
  // irrelevant to a read; only whether a warning destination exists matters.
 },[path,token,identity,revision,visible,open,!!onOpenWarning])
 const item=problem?.identity===identity&&problem.revision===revision?problem.item:undefined
 const key=item?`${item.id}:${item.revision}`:''
 const showWarning=!open&&!!onOpenWarning&&!!item&&!(hidden?.identity===identity&&hidden.key===key)
 return <div className="v2r-guide-launcher" data-v2r-guide-launcher hidden={!visible||open}>
  {showWarning&&item&&<aside className="v2r-guide-launcher-warning" aria-label="向导警示" data-suggestion-id={item.id} data-suggestion-revision={item.revision}>
   <button className="v2r-guide-warning-open" type="button" onClick={()=>onOpenWarning?.({suggestionId:item.id,tab:'suggestions'})}>
    <span aria-hidden="true">!</span><span>{item.kind==='evidence-review'?'有知识依据待复核':'有笔记引用待检查'}<small>查看详情</small></span>
   </button><button className="v2r-guide-warning-dismiss" type="button" aria-label="暂时关闭此警示（保留建议）" onClick={()=>setHidden({identity,key})}>×</button>
  </aside>}
  <button className="v2r-guide-launcher-trigger" type="button" data-testid={testId} aria-label={t('AI 向导')} aria-haspopup="dialog" aria-expanded={open}
   title={name?`${name} · ${t('AI 向导')}`:t('AI 向导')} onClick={open?onClose:onOpen}>
   <C6GuideBadge name={name} decorative/>
   <span>{t('AI 向导')}</span><i aria-hidden="true"/>
  </button>
 </div>
}
