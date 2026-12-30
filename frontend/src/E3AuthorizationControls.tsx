import {useText} from './Display'
import {useState} from 'react'
import {authorizeAssessment,assessmentCovers,listAssessmentSessions,resumeAssessmentSession,grantReady,providerReady,refreshAssessmentGrant,revokeAssessmentGrant,cliSelectionReady,probeEvaluationCli,
 type AssessmentAccess,type AssessmentGrant,type AssessmentProvider,type AssessmentScopeTarget,type E3Execution,type E3CliProviderName,type E3CliReadiness,type E3CliSelection} from './E3EvaluationClient'
export function E3AuthorizationControls({access,provider,target,grant,onGrant,label,disabled=false,execution="native",onExecution,cliProviders,cliSelection,onCliSelection,onCliProviders,allowCliNotes=false,exactScope=false}:{
 access:AssessmentAccess;provider?:AssessmentProvider;target?:AssessmentScopeTarget;grant?:AssessmentGrant;onGrant:(g:AssessmentGrant|undefined)=>void;label:string;disabled?:boolean;execution?:E3Execution;onExecution?:(m:E3Execution)=>void;cliProviders?:E3CliReadiness[];cliSelection?:E3CliSelection;onCliSelection?:(s:E3CliSelection|undefined)=>void;onCliProviders?:(rows:E3CliReadiness[])=>void;allowCliNotes?:boolean;exactScope?:boolean
}){
 const t=useText()
 const [calls,setCalls]=useState(12),[chars,setChars]=useState(100000),[tokens,setTokens]=useState(24000),[minutes,setMinutes]=useState(30),[fee,setFee]=useState(''),[paid,setPaid]=useState(false),[consent,setConsent]=useState(false)
 const [busy,setBusy]=useState(false),[error,setError]=useState('')
 const covers=(g:AssessmentGrant)=>!!target&&assessmentCovers(g.target,target)&&(!exactScope||g.target.galaxyIds.length===target.galaxyIds.length&&g.target.noteIds.length===target.noteIds.length)
 const ready=grantReady(grant,provider)&&!!grant&&covers(grant)
 const [sessions,setSessions]=useState<Awaited<ReturnType<typeof listAssessmentSessions>>>([])
 async function findSessions(){if(!target||busy||disabled)return;setBusy(true);setError('');setSessions([]);try{const rows=await listAssessmentSessions(access,target);setSessions(exactScope?rows.filter(r=>r.galaxies===target.galaxyIds.length&&r.notes===target.noteIds.length):rows)}catch(e){setError(e instanceof Error?e.message:t('无法读取许可'))}finally{setBusy(false)}}
 const valid=providerReady(provider)&&!!target?.eligible&&consent&&Number.isInteger(calls)&&calls>=1&&calls<=50&&Number.isInteger(chars)&&chars>=100&&chars<=500000&&
  Number.isInteger(tokens)&&tokens>=calls&&tokens<=200000&&Number.isInteger(minutes)&&minutes>=1&&minutes<=60&&
  (!fee||Number.isSafeInteger(+fee)&&+fee>=0)&& (provider?.mode!=='online'||paid)
 async function run(fn:()=>Promise<AssessmentGrant>){if(busy||disabled)return;setBusy(true);setError('');try{onGrant(await fn())}
 catch(e){setError(e instanceof Error?e.message:t('未取得实际任务授权。'))}finally{setBusy(false)}}
 return <details className="e3-auth" data-testid="e3-evaluation-authorization"><summary>{t("评估服务与任务授权")+" "}{execution==='native'&&ready?t("· 已授权"):execution==='cli'&&cliSelectionReady(cliSelection,cliProviders,target,allowCliNotes)?t("· CLI 执行选择已确认"):''}</summary>
  <p>{t("客观答案可由规则独立判定；需要模型时，只按当前工作区的真实配置、范围和预算发送本次冻结题目、作答或明确选中的证据。")}</p>
  {onExecution&&<label>{t("评估执行器")}<select value={execution} disabled={disabled||busy} onChange={e=>onExecution(e.target.value as E3Execution)}><option value="native">{t("内置（本地 / 在线模型）")}</option><option value="cli">{t("外部 CLI（Codex / Claude）")}</option></select></label>}
  {execution==="cli"&&onCliSelection&&<CliConsent access={access} target={target} rows={cliProviders??[]} selected={cliSelection} onSelected={onCliSelection} onRows={onCliProviders} allowNotes={allowCliNotes} disabled={disabled}/>}
  {execution==="native"&&<>
  {provider&&<p>{t("当前服务：")}{provider.mode==='online'?t("在线"):provider.mode==='local'?t("本地"):provider.mode==='cli'?t("外部 CLI"):t("未配置")}{provider.model?' · '+provider.model:''} · {provider.nativeTools==='supported'?t("原生工具已验证"):t("原生工具尚未验证")}</p>}
  {!providerReady(provider)&&<p role="status">{t("请在 AI 向导配置并验证本地或在线评估服务。外部 CLI 只有在可信评估通道实际可用后才能用于评分。当前可查看历史、保存作答和完成客观题，不会自动改用其他服务。")}</p>}
  {target&&!target.eligible&&<p role="status">{t("当前对象的资料范围或分享权限不满足评估要求。")}{target.reason?t("请检查实际权限和证据范围。"):''}</p>}
  {grant&&<div data-e3-grant-id={grant.binding.receipt.id}>
   <strong>{ready?t("授权有效"):t("授权已用尽、失效或需刷新")}</strong>
   <p>{t("剩余")+" "}{grant.binding.receipt.remaining.calls}{" "+t("次调用 ·")+" "}{grant.binding.receipt.remaining.inputChars}{" "+t("字符 ·")+" "}{grant.binding.receipt.remaining.outputTokens} Token</p>
   <div className="e3-actions">
    <button type="button" disabled={busy||disabled} onClick={()=>void run(()=>refreshAssessmentGrant(access,grant))}>{t("刷新实际评估预算")}</button>
    <button type="button" disabled={busy||disabled||grant.binding.receipt.state!=='active'} onClick={()=>void run(()=>revokeAssessmentGrant(access,grant))}>{t("撤销评估授权")}</button>
   </div>
  </div>}
  {!ready&&providerReady(provider)&&target?.eligible&&<div><button type="button" disabled={busy||disabled} onClick={()=>void findSessions()}>{t("查找已有评估许可（无需重新授权）")}</button>{sessions.map(c=><button key={c.id} type="button" disabled={busy||disabled} onClick={()=>{if(provider&&target)void run(async()=>{const g=await resumeAssessmentSession(access,provider,target,c);if(!covers(g))throw Error(t('此许可范围与本次明确范围不一致，请选择其他许可或重新授权。'));return g})}}>{t("使用已有许可（本面板连续使用）：")}{c.galaxies}{" "+t("个星系 /")+" "}{c.notes}{" "+t("份资料 · 剩余")+" "}{c.calls}{" "+t("次 · 到期")+" "}{new Date(c.expiresAt*1000).toLocaleString()}</button>)}</div>}
  {!ready&&providerReady(provider)&&target?.eligible&&<fieldset disabled={busy||disabled}>
   <legend>{t("明确授权本次评估")}</legend>
   <p>{t("实际范围：")}{target.galaxyIds.length}{" "+t("个星系 /")+" "}{target.noteIds.length}{" "+t("项明确资料；不会自动发送完整笔记。")}</p>
   <div className="e3-grid">
    <label>{t("调用上限")}<input type="number" min="1" max="50" value={calls} onChange={e=>setCalls(+e.target.value)}/></label>
    <label>{t("输入字符上限")}<input type="number" min="100" max="500000" value={chars} onChange={e=>setChars(+e.target.value)}/></label>
    <label>{t("输出 Token 上限")}<input type="number" min="1" max="200000" value={tokens} onChange={e=>setTokens(+e.target.value)}/></label>
    <label>{t("授权时长（分钟）")}<input type="number" min="1" max="60" value={minutes} onChange={e=>setMinutes(+e.target.value)}/></label>
   </div>
   {provider?.mode==='online'&&<><label>{t("费用上限（分，可选）")}<input type="number" min="0" value={fee} onChange={e=>setFee(e.target.value)}/></label><label className="e3-check"><input type="checkbox" checked={paid} onChange={e=>setPaid(e.target.checked)}/>{t("明确允许在上述预算内产生在线费用")}</label></>}
   <label className="e3-check"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>{t("仅允许此次评估在已确认范围内使用模型；结果仍须按实际规则审查。")}</label>
   <button type="button" disabled={!valid} onClick={()=>{if(provider&&target)void run(()=>authorizeAssessment(access,provider,target,{calls,chars,tokens,ttlSeconds:minutes*60,allowPaid:provider.mode==='online'&&paid,feeCents:fee?+fee:null},label))}}>{t("授权本任务评估")}</button>
  </fieldset>}
  {error&&<p role="alert">{error}</p>}</>}
 </details>
}

function CliConsent({access,target,rows,selected,onSelected,onRows,allowNotes,disabled}:{
 access:AssessmentAccess;target?:AssessmentScopeTarget;rows:E3CliReadiness[];selected?:E3CliSelection;onSelected:(s:E3CliSelection|undefined)=>void;onRows?:(rows:E3CliReadiness[])=>void;allowNotes:boolean;disabled:boolean
}){
 const t=useText()
 const [provider,setProvider]=useState<E3CliProviderName>('codex'),[model,setModel]=useState(''),[chars,setChars]=useState(50000),[tokens,setTokens]=useState(4096)
 const [quota,setQuota]=useState(false),[scope,setScope]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const ready=cliSelectionReady(selected,rows,target,allowNotes),row=rows.find(r=>r.provider===provider)
 const available=!!row?.canStart&&!!target?.eligible&&(allowNotes||!target.noteIds.length)
 const selectedModel=row?.models.includes(model)?model:row?.models[0]??''
 const valid=available&&selectedModel&&quota&&scope&&Number.isSafeInteger(chars)&&chars>=100&&chars<=500000&&Number.isSafeInteger(tokens)&&tokens>=1&&tokens<=4096
 function change(fn:()=>void){onSelected(undefined);fn()}
 async function probe(){
  if(!onRows||busy||disabled)return
  setBusy(true);setError('');onSelected(undefined)
  try{onRows(await probeEvaluationCli(access,rows))}catch(e){setError(e instanceof Error?e.message:t('未获得实际 CLI 能力回执。'))}finally{setBusy(false)}
 }
 const label=(name:E3CliProviderName)=>name==='codex'?'Codex CLI':'Claude Code CLI'
 return <div data-testid="e3-cli-authorization" className="e3-preview">
  <p>{t("无需额外 API Key。只有受信隔离环境的实际能力预检通过才可选用，最终以本次真实评估回执为准。不自动使用内置模型。")}</p>
  {(['codex','claude'] as const).map(p=>{const r=rows.find(x=>x.provider===p);return <p key={p}>{label(p)} · {r?.canStart?(r.status==='mcp_observed'?t("已取得能力回执"):t("能力预检通过；待实际评估验证")):r?.configured&&r.models.length?t("评估环境已配置，尚待可信能力预检"):t("不可用：")+(r?.status==='isolation_required'?t("尚无受信隔离环境"):r?.status==='missing'?t("未发现可信安装"):r?.status==='login_required'?t("需登录用户已有 CLI 账号"):r?.status?t("实际能力预检未通过（")+r.status+t('）'):t("尚无实际评估模型"))}</p>})}
  {onRows&&<button type="button" disabled={disabled||busy||!rows.some(r=>r.models.length>0&&r.configured!==false)} onClick={()=>void probe()}>{t("检测 CLI 评估可用性")}</button>}
  {!allowNotes&&!!target?.noteIds.length&&<p role="status">{t("此任务直接关联原始笔记，当前 CLI 核验不支持；不会扩大发送范围。")}</p>}
  <fieldset disabled={disabled||busy}>
   <legend>{t("本任务 CLI 执行选择")}</legend>
   <label>{t("CLI 服务")}<select value={provider} onChange={e=>change(()=>{setProvider(e.target.value as E3CliProviderName);setModel('')})}>{(['codex','claude'] as const).map(p=><option key={p} value={p}>{label(p)}</option>)}</select></label>
   <label>{t("CLI 评估模型")}<select value={selectedModel} disabled={!available} onChange={e=>change(()=>setModel(e.target.value))}>{row?.models.length?row.models.map(m=><option key={m}>{m}</option>):<option value="">{t("尚无已验证模型")}</option>}</select></label>
   <div className="e3-grid"><label>{t("每次输入上限（字符）")}<input type="number" min="100" max="500000" value={chars} onChange={e=>change(()=>setChars(+e.target.value))}/></label><label>{t("每次输出 Token 上限")}<input type="number" min="1" max="4096" value={tokens} onChange={e=>change(()=>setTokens(+e.target.value))}/></label></div>
   <label className="e3-check"><input type="checkbox" checked={quota} onChange={e=>change(()=>setQuota(e.target.checked))}/>{t("允许使用所选 CLI 已有订阅额度或产生未知外部费用；无法保证计费金额。")}</label>
   <label className="e3-check"><input type="checkbox" checked={scope} onChange={e=>change(()=>setScope(e.target.checked))}/>{t("仅授权当前实际评估范围 (")}{target?.galaxyIds.length??0}{" "+t("星系 /")+" "}{target?.noteIds.length??0}{" "+t("已选资料)。每次主动评估只发起一次受控调用。")}</label>
   <div className="e3-actions"><button type="button" disabled={!valid||ready} onClick={()=>{if(target&&valid)onSelected({provider,model:selectedModel,galaxyIds:[...target.galaxyIds],noteIds:[...target.noteIds],maxInputChars:chars,maxOutputTokens:tokens,allowPaid:true,allowSubscriptionQuota:true})}}>{t("确认 CLI 评估选择")}</button>
    {ready&&<button type="button" onClick={()=>onSelected(undefined)}>{t("停止使用 CLI 评估")}</button>}</div>
  </fieldset>
  {ready&&<p role="status">{t("已确认执行选择（尚未调用）；下一次明确核验或评分会请求一份实际单次任务授权。")}</p>}
  {error&&<p role="alert">{error}</p>}
 </div>
}