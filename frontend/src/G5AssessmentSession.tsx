import {useEffect,useRef,useState} from 'react'
import type {GuideSettings} from './GuideClient'
import type {GuideScope} from './V2RGuideAccess'
import {createAgentGrant,type AgentGrant} from './S10AgentClient'
const same=(a:string[],b:string[])=>a.length===b.length&&a.every(x=>b.includes(x))
export function G5AssessmentSession({path,token,profile,scope,galaxies,galaxyLabelPrefix,onCreated}:{galaxyLabelPrefix?:string;path:string;token:string;profile?:GuideSettings;scope?:GuideScope;galaxies:{id:string;name:string}[];onCreated:()=>void}){
 const [source,setSource]=useState<'new'|'existing'>('new'),[chosen,pick]=useState<string[]>([]),[calls,setCalls]=useState(12),[chars,setChars]=useState(100000),[tokens,setTokens]=useState(24000),[fee,setFee]=useState(''),[minutes,setMinutes]=useState(60),[paid,setPaid]=useState(false),[consent,setConsent]=useState(false),[busy,wait]=useState(false),[result,success]=useState<AgentGrant>(),[error,fail]=useState('')
 const request=useRef<AbortController|undefined>(undefined);useEffect(()=>()=>request.current?.abort(),[path,token])
 useEffect(()=>{setConsent(false);setPaid(false);success(undefined)},[path,token,scope?.id,profile?.revision])
 const exact=source==='existing'&&!!scope&&!scope.parentId&&Array.isArray(scope.noteIds)&&scope.model===profile?.model
 const ids=source==='existing'&&exact?scope!.galaxyIds:chosen,notes=source==='existing'&&exact?scope!.noteIds!:[],ready=!!profile?.configured&&profile.mode!=='skip'&&profile.nativeTools==='supported',positive=(n:number,max:number)=>Number.isInteger(n)&&n>=1&&n<=max
 const valid=ready&&consent&&ids.length>0&&ids.every(id=>galaxies.some(g=>g.id===id))&&(source==='new'||exact)&&positive(calls,50)&&positive(chars,500000)&&positive(tokens,200000)&&tokens>=calls&&positive(minutes,60)&&(!fee||Number.isInteger(+fee)&&+fee>=0&&+fee<=100000000)&&(profile?.mode!=='online'||paid)&&(source!=='existing'||calls<=scope!.remainingCalls&&chars<=scope!.remainingInputChars)
 function reset(){setConsent(false);setPaid(false);success(undefined);fail('')}
 async function submit(){if(!valid||busy||!profile)return;wait(true);fail('');success(undefined);const c=new AbortController();request.current=c;try{
 let current=scope
 if(source==='new'){const response=await fetch('/api/v2/guide/scopes',{method:'POST',cache:'no-store',signal:c.signal,headers:{'X-Session':token,'Content-Type':'application/json'},body:JSON.stringify({path,label:'学习评估会话授权',galaxyIds:ids,noteIds:[],maxCalls:calls,maxInputChars:chars})});if(!response.ok)throw Error('未能建立限定评估范围。');current=await response.json()}
 if(!current||!current.id||current.parentId!==null||current.model!==profile.model||!Array.isArray(current.galaxyIds)||!same(current.galaxyIds,ids)||!Array.isArray(current.noteIds)||!same(current.noteIds,notes))throw Error('返回的根资料范围与所选范围不一致；未建立调用授权。')
 const binding=await createAgentGrant({path,token,signal:c.signal},{scopeId:current.id,purpose:'task',capabilities:['learning-eval'],assessmentReuse:'scoped-session',maxCalls:calls,maxInputChars:chars,maxOutputTokens:tokens,maxFeeCents:fee?+fee:null,ttlSeconds:minutes*60,allowPaid:profile.mode==='online'&&paid})
 if(binding.receipt.assessmentReuse!=='scoped-session'||!binding.receipt.limits)throw Error('未获得可复用评估授权标记；请刷新授权清单核对。')
 if(!c.signal.aborted){success(binding.receipt);onCreated();resetConsent()}
 }catch(e){if(!c.signal.aborted)fail(e instanceof Error?e.message:'授权未确认；请先刷新清单，勿重复提交。')}finally{if(!c.signal.aborted){wait(false);onCreated()}}}
 function resetConsent(){setConsent(false);setPaid(false)}
 return <details aria-label="学习评估会话授权"><summary>学习评估会话授权</summary><p>为同一模型、资料范围和预算中的多次独立核验、考试与复习一次授权。每项评估仍须真实作答及取得核验结果；不授权普通聊天、原始笔记发送、文件材料或正式成绩写入。</p><p>模型：{ready?profile!.model:'请先配置并通过原生工具调用检查'} · 最长有效 60 分钟，且随限定资料范围失效。</p>
 <fieldset disabled={busy}><legend>选择限定范围</legend><label><input type="radio" name="g5-scope" checked={source==='new'} onChange={()=>{setSource('new');reset()}}/>新建根范围（明确不附笔记）</label><label><input type="radio" name="g5-scope" disabled={!scope||!!scope.parentId||!Array.isArray(scope.noteIds)} checked={source==='existing'} onChange={()=>{setSource('existing');reset()}}/>仅复用已选的精确根资料范围</label>
 {source==='new'?galaxies.map(g=><label key={g.id}><input type="checkbox" checked={chosen.includes(g.id)} onChange={e=>{pick(old=>e.target.checked?[...old,g.id]:old.filter(x=>x!==g.id));reset()}}/>{galaxyLabelPrefix}{g.name}</label>):<p>{exact?scope!.label:'资料范围不可用于评估授权'}</p>}
 <p>选定星系：{ids.map(id=>galaxies.find(g=>g.id===id)?.name??'未显示名称的星系').join('、')||'尚未选择'} · 固定笔记范围 {notes.length} 份（不自动发送原文）</p>{notes.length>0&&<details><summary>查看限定笔记标识</summary><ul>{notes.map(n=><li key={n}>{n}</li>)}</ul></details>}
 <div className="s10-budget-grid"><label>最多调用<input type="number" min={1} max={50} value={calls} onChange={e=>{setCalls(+e.target.value);reset()}}/></label><label>总输入字符<input type="number" min={1} max={500000} value={chars} onChange={e=>{setChars(+e.target.value);reset()}}/></label><label>总输出 Token<input type="number" min={1} max={200000} value={tokens} onChange={e=>{setTokens(+e.target.value);reset()}}/></label><label>费用硬上限（分，可选）<input type="number" min={0} value={fee} onChange={e=>{setFee(e.target.value);reset()}}/></label><label>最长分钟<input type="number" min={1} max={60} value={minutes} onChange={e=>{setMinutes(+e.target.value);reset()}}/></label></div>
 {profile?.mode==='online'&&<label><input type="checkbox" checked={paid} onChange={e=>{setPaid(e.target.checked);setConsent(false)}}/>允许预算内在线费用；了解未设置费用硬上限时费用可能未知。</label>}
 <label><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>我确认仅在上述固定范围和预算内复用学习评估许可</label><button type="button" disabled={!valid} onClick={()=>void submit()}>建立评估会话授权</button></fieldset>
 {result&&<p role="status">已取得评估会话授权回执；到期 {new Date(result.expiresAt*1000).toLocaleString()}，剩余 {result.remaining.calls} 次。可在独立评估任务中选择已有会话。</p>}{error&&<p role="alert">{error}</p>}</details>
}