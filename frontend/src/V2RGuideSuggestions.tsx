import {useEffect,useState} from 'react'
import {addSuggestion,guideState,setSuggestionStatus,type GuideState,type GuideSuggestion} from './GuideClient'
const labels:Record<GuideSuggestion['status'],string>={pending:'待处理',snoozed:'暂缓',ignored:'已忽略'}
export function GuideSuggestions({path,token}:{path:string;token:string}){
  const [state,setState]=useState<GuideState>(),[text,draft]=useState(''),[status,choose]=useState<GuideSuggestion['status']>('pending')
  const [busy,wait]=useState(false),[error,fail]=useState(''),[retry,reload]=useState(0)
  useEffect(()=>{const controller=new AbortController();fail('');guideState(path,controller.signal).then(data=>{if(!controller.signal.aborted)setState(data)}).catch(e=>{if(!controller.signal.aborted)fail(e instanceof Error?e.message:'读取建议失败')});return()=>controller.abort()},[path,retry])
  async function change(fn:()=>Promise<GuideState>){if(busy||!state)return;wait(true);fail('');try{setState(await fn())}catch(e){fail(e instanceof Error?e.message:'操作失败，请刷新建议后重试。')}finally{wait(false)}}
  return <section data-testid="v2r-guide-suggestions" className="cg-suggestions" aria-label="统一建议区">
    <h3>认知核心 · 统一建议区</h3><p>记录想法和向导建议。在这里暂缓或忽略不会生成 AI 笔记、正式关系、知识建筑或奖励。</p>
    <nav aria-label="建议状态">{Object.entries(labels).map(([id,label])=><button type="button" key={id} aria-pressed={status===id} onClick={()=>choose(id as GuideSuggestion['status'])}>{label}</button>)}</nav>
    <label>记录待整理建议<textarea value={text} maxLength={8000} onChange={e=>draft(e.target.value)}/></label>
    <button disabled={busy||!state||!text.trim()} onClick={()=>void change(async()=>{const result=await addSuggestion(token,path,text.trim(),'用户记录',state!.revision);draft('');choose('pending');return result})}>记录建议</button>
    {error&&<p role="alert">{error}<button onClick={()=>reload(n=>n+1)}>刷新建议</button></p>}
    {!state&&!error&&<p role="status">正在读取建议…</p>}
    {state&&<ul>{state.suggestions.filter(s=>s.status===status).map(s=><li key={s.id} data-suggestion-id={s.id}>
      <p>{s.text}</p><small>{s.source} · {labels[s.status]}</small><div>{Object.entries(labels).filter(([id])=>id!==s.status).map(([id,label])=><button key={id} disabled={busy} onClick={()=>void change(()=>setSuggestionStatus(token,path,s.id,id as GuideSuggestion['status'],state.revision))}>{id==='pending'?'恢复待处理':id==='ignored'?'忽略':label}</button>)}</div>
    </li>)}</ul>}
    {state&&!state.suggestions.some(s=>s.status===status)&&<p>暂无{labels[status]}建议。</p>}
  </section>
}
