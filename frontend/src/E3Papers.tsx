import {useRef,useState} from 'react'
import {Content} from './Exam'
import {E3AuthorizationControls} from './E3AuthorizationControls'
import {E3ExamDesk} from './E3ExamDesk'
import {examOptions,generateExam,startExam,readExam,type E3Options,type E3Generate,type E3Paper,type E3Attempt,type E3DiagnosisAction} from './E3ExamClient'
import {E3Error,grantReady,refreshAssessmentGrant,requestKey,type AssessmentAccess,type AssessmentGrant,type AssessmentScopeTarget} from './E3EvaluationClient'
import './e3-assessment.css'
type Props={access:AssessmentAccess;onOpenDiagnosis?:(target:E3DiagnosisAction)=>void;onChanged?:()=>void}
const errorText=(e:unknown)=>e instanceof Error?e.message:'未取得实际试卷回执。'
const fresh=():Omit<E3Generate,'requestKey'>=>({mode:'模拟卷',scope:'',kind:'单选',difficulty:'中等',minutes:30,points:10,count:5,materials:[],goal:''})
export function E3Papers(props:Props){return <Papers key={JSON.stringify([props.access.path,props.access.workspaceId,props.access.profileInstanceId])} {...props}/>}
function Papers({access,onOpenDiagnosis,onChanged}:Props){
 const dialog=useRef<HTMLDialogElement>(null),[options,setOptions]=useState<E3Options>(),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const [plan,setPlan]=useState(fresh),[galaxies,setGalaxies]=useState<string[]>([]),[grant,setGrant]=useState<AssessmentGrant>()
 const [retryFresh,setRetryFresh]=useState(false)
 const [paper,setPaper]=useState<E3Paper>(),[exam,setExam]=useState<E3Attempt>(),[legacy,setLegacy]=useState<E3Attempt>()
 const [openEpoch,setEpoch]=useState(0),epoch=useRef(0),generation=useRef<{fingerprint:string;key:string}|undefined>(undefined),generating=useRef(false)
 const pin:AssessmentAccess={...access,...(options?{workspaceId:options.workspaceId,profileInstanceId:options.profileInstanceId}:{})}
 const sourceTargets=plan.materials.map(id=>options?.materialTargets?.[id])
 const selectedNotes=[...new Set(sourceTargets.flatMap(t=>t?.noteIds??[]))]
 const target:AssessmentScopeTarget={galaxyIds:[...galaxies],noteIds:selectedNotes,eligible:galaxies.length>0&&sourceTargets.every(t=>t&&t.galaxyIds.every(id=>galaxies.includes(id)))}
 const ready=grantReady(grant,options?.provider),sameScope=!!grant&&target.galaxyIds.length===grant.target.galaxyIds.length&&target.noteIds.length===grant.target.noteIds.length&&target.galaxyIds.every(id=>grant.target.galaxyIds.includes(id))&&target.noteIds.every(id=>grant.target.noteIds.includes(id))
 const direct=options?.provider.directEnabled!==undefined
 const valid=plan.scope.trim().length>0&&plan.scope.length<=500&&Number.isInteger(plan.minutes)&&plan.minutes>=1&&plan.minutes<=600&&Number.isInteger(plan.points)&&plan.points>=1&&plan.points<=100&&Number.isInteger(plan.count)&&plan.count>=1&&plan.count<=50&&(direct?options?.provider.directEnabled===true&&(plan.mode==="模拟卷"||!!plan.targetTaskId||!!plan.goal):target.eligible&&ready&&sameScope)
 const lockScope=grant?.binding.receipt.state==='active'&&grant.binding.receipt.expiresAt*1000>Date.now()
 async function load(opening=false){
  const i=++epoch.current;setEpoch(i);setBusy(true);setError('')
  if(opening){
   generation.current=undefined;setRetryFresh(false);setPlan(fresh());setGalaxies([]);setGrant(undefined);setExam(undefined);setLegacy(undefined);setPaper(undefined);setOptions(undefined)
   if(!dialog.current?.open)dialog.current?.showModal()
  }
  try{const response=await examOptions(access);if(epoch.current!==i)return
   setOptions(response)
   if(opening&&response.galaxies.length===1)setGalaxies([response.galaxies[0].id])
  }catch(e){if(epoch.current===i)setError(errorText(e))}finally{if(epoch.current===i)setBusy(false)}
 }
 function update<K extends keyof typeof plan>(name:K,value:(typeof plan)[K]){setRetryFresh(false);setPlan(p=>({...p,[name]:value}))}
 function toggle(array:string[],id:string,checked:boolean){return checked?[...new Set([...array,id])]:array.filter(v=>v!==id)}
 async function generate(){
  if(!valid||(!direct&&!grant)||busy||generating.current)return
  generating.current=true
  setBusy(true);setError('');setRetryFresh(false)
  try{
   const input={...plan,scope:plan.scope.trim(),...(direct?{questionLanguage:"zh-CN" as const}:{})}
   const fingerprint=JSON.stringify(input)
   if(!direct||!generation.current||generation.current.fingerprint!==fingerprint)generation.current={fingerprint,key:requestKey()}
   const generated=await generateExam(pin,{...input,requestKey:generation.current.key},direct?undefined:grant)
   generation.current=undefined
   setPaper(generated)
  }catch(e){setError(errorText(e));setRetryFresh(direct&&e instanceof E3Error&&e.retryFresh)}
  finally{
   if(!direct&&grant)try{setGrant(await refreshAssessmentGrant(pin,grant))}catch{/* Never invent remaining authorization. */}
   generating.current=false;setBusy(false)
  }
 }
 async function start(id:string,existing=false){
  if(busy)return
  setBusy(true);setError('')
  try{const actual=existing?await readExam(pin,id):await startExam(pin,id);setExam(actual);setLegacy(undefined);setPaper(undefined);onChanged?.()}
  catch(e){setError(errorText(e))}finally{setBusy(false)}
 }
 async function back(){setExam(undefined);setLegacy(undefined);await load()}
 function close(){if(exam||busy)return;epoch.current++;dialog.current?.close()}
 return <>
  <button type="button" onClick={()=>void load(true)}>配置试卷</button>
  <dialog ref={dialog} className="e3-papers-dialog" data-testid="e3-papers-dialog" data-open-epoch={openEpoch} onCancel={event=>{if(exam||busy){event.preventDefault();return}epoch.current++}}>
   <div className="e3-assessment e3-papers">
    {!exam&&<header><div><h2>成果评估 · 试卷</h2><p>独立检验学习成果。模拟分数不代表正式成绩、掌握度或资源奖励。</p></div><button type="button" disabled={busy} onClick={close}>关闭</button></header>}
    {exam&&options?<E3ExamDesk access={pin} initial={exam} provider={options.provider} cliProviders={options.cliProviders} initialGrant={sameScope?grant:undefined} onExit={()=>void back()} onChanged={onChanged} onOpenDiagnosis={onOpenDiagnosis?target=>{dialog.current?.close();onOpenDiagnosis(target)}:undefined}/>:legacy?<section>
     <button onClick={()=>void back()} type="button">返回试卷列表</button><h3>历史模拟卷 · {legacy.paper.scope}</h3><p>旧版记录只读保留；不会用旧服务重新出题或变更成绩。未交卷旧记录仍保留原始作答。</p>
     {legacy.paper.questions.map((q,i)=><article className="e3-question" key={i}><h4>第 {i+1} 题</h4><Content value={q}/><p>原始回答：</p><Content value={legacy.answers[i]||'未作答'}/>{legacy.grades?.[i]&&<p>历史评分 {legacy.grades[i]?.score}/{legacy.paper.points} · {legacy.grades[i]?.basis}</p>}</article>)}
    </section>:paper?<section className="e3-preview" aria-label="真实试卷预览" data-testid="e3-paper-preview">
     <h3>已生成试卷 · {paper.scope}</h3><p>{paper.mode} · {paper.kind} · {paper.questions.length} 题 · {paper.minutes} 分钟 · 满分 {paper.total}</p>
     <p>开始后才计时，不显示客观标准答案。</p>{paper.generationReceipt?.id&&<small>真实组卷回执 · {paper.generationReceipt.id}</small>}
     {paper.questions.map((q,i)=><article key={i} className="e3-question"><h4>第 {i+1} 题 · {paper.points} 分</h4><Content value={q}/></article>)}
     <div className="e3-actions"><button type="button" className="e3-primary" disabled={busy} onClick={()=>void start(paper.id)}>开始考试</button><button type="button" disabled={busy} onClick={()=>setPaper(undefined)}>返回配置</button></div>
    </section>:<>
     {options&&<div className="e3-papers-grid">
      <section>
       <h3>新建模拟评估</h3>
       <fieldset disabled={busy} className="e3-plan">
        <label>组卷目标<input list="e3-scopes" value={plan.scope} maxLength={500} placeholder="选择实际核验主题或输入模拟范围" onChange={e=>{update('scope',e.target.value);update('targetTaskId',null);update('goal','')}}/></label>
        <datalist id="e3-scopes">{options.scopes.map(s=><option key={s} value={s}/>)}</datalist>
        {direct&&!!options.tasks?.length&&<label>核验对象（可选）<select value={plan.targetTaskId??""} onChange={e=>{const t=options.tasks?.find(v=>v.id===e.target.value);update("targetTaskId",t?.id??null);update("goal","");if(t)update("scope",t.scope)}}><option value="">自由主题</option>{options.tasks.map(t=><option key={t.id} value={t.id}>{t.scope}</option>)}</select></label>}
        {(!direct||options.goals.length>0)&&<label>关联学习目标（可选）<select value={plan.goal} onChange={e=>{update('goal',e.target.value);update('targetTaskId',null);const g=options.goals.find(v=>v.id===e.target.value);if(g)update('scope',g.scope)}}><option value="">不关联目标</option>{options.goals.map(g=><option key={g.id} value={g.id}>{g.scope} · {g.outcome}</option>)}</select></label>}
        <details open={!direct}><summary>题型、难度与时间（可选）</summary><div className="e3-grid"><label>试卷目的<select value={plan.mode} onChange={e=>update('mode',e.target.value as E3Generate['mode'])}><option>模拟卷</option><option>摸底卷</option></select></label>
        <label>题型<select value={plan.kind} onChange={e=>update('kind',e.target.value)}>{['单选','简答','论述','计算','案例分析'].map(k=><option key={k}>{k}</option>)}</select></label>
        <label>难度<select value={plan.difficulty} onChange={e=>update('difficulty',e.target.value)}>{['基础','中等','困难'].map(k=><option key={k}>{k}</option>)}</select></label>
        <label>考试时间（分钟）<input type="number" min="1" max="600" value={plan.minutes} onChange={e=>update('minutes',+e.target.value)}/></label>
        <label>题数<input type="number" min="1" max="50" value={plan.count} onChange={e=>update('count',+e.target.value)}/></label>
        <label>每题分值<input type="number" min="1" max="100" value={plan.points} onChange={e=>update('points',+e.target.value)}/></label></div></details>
        <p>{plan.kind} · {plan.count} 题 · {plan.minutes} 分钟 · 满分 {plan.count*plan.points}。{plan.mode==="摸底卷"&&"仅使用实际待核验目标。"}</p>
       </fieldset>
       {(!direct||Object.keys(options.materials).length>0)&&<fieldset disabled={busy||(!direct&&lockScope)}>
        <legend>{direct?"可选资料":"明确评估范围"}</legend>
        {!direct&&<>
        {options.galaxies.length?options.galaxies.map(g=><label className="e3-check" key={g.id}><input type="checkbox" checked={galaxies.includes(g.id)} onChange={e=>setGalaxies(old=>toggle(old,g.id,e.target.checked))}/>{g.name}</label>):<p>尚无可授权的实际星系。</p>}</>}
        <details><summary>资料（可选，默认不附加）</summary>{Object.entries(options.materials).length?Object.entries(options.materials).map(([id,title])=><label className="e3-check" key={id}><input type="checkbox" disabled={!options.materialTargets?.[id]||!direct&&!options.materialTargets[id].galaxyIds.every(g=>galaxies.includes(g))||plan.materials.length>=10&&!plan.materials.includes(id)} checked={plan.materials.includes(id)} onChange={e=>update('materials',toggle(plan.materials,id,e.target.checked))}/>{title}</label>):<p>没有明确可分享的资料。</p>}</details>
       </fieldset>}
       {!direct&&lockScope&&<p className="e3-muted">更改资料或星系前请撤销当前授权，避免扩大范围。</p>}
       {!direct&&<E3AuthorizationControls exactScope access={pin} provider={options.provider} target={target} grant={grant} onGrant={setGrant} label="考试组卷与评分" disabled={busy}/>}
       {direct&&!options.provider.directEnabled&&<p role="status">请在 AI 服务设置启用向导，之后直接生成试卷。</p>}
       <button type="button" className="e3-primary" disabled={!valid||busy} onClick={()=>void generate()}>生成实际试卷</button>{!direct&&<p className="e3-muted">外部 CLI 可在可信能力验证后用于已交卷的主观题评分与复评；组卷当前需要实际原生服务。</p>}
      </section>
      <section aria-label="试卷历史"><h3>真实考试记录</h3>
       {!options.attempts.length&&<p className="e3-muted">还没有试卷记录。</p>}
       {options.attempts.map(a=><article className="e3-attempt" key={a.id} data-attempt-id={a.id}><strong>{a.paper.scope}</strong><p>{a.paper.mode} · {a.paper.kind} · {a.submitted?'已交卷':a.expired?'时限已到，待确定交卷':'进行中'} {a.legacy?' · 历史版本':''}</p><button type="button" disabled={busy} onClick={()=>a.legacy?setLegacy(a):void start(a.id,true)}>{a.legacy?'查看历史记录':a.submitted?'查看真实结果':'继续考试'}</button></article>)}
      </section>
     </div>}
     {busy&&<p role="status">正在读取或处理真实评估请求...</p>}
     {error&&<p role="alert">{error} <button type="button" disabled={busy} onClick={()=>void load()}>重新读取实际评估</button>{retryFresh&&<button type="button" disabled={busy||!valid} onClick={()=>{generation.current=undefined;void generate()}}>重新发起本次组卷（可能计费）</button>}</p>}
    </>}
   </div>
  </dialog>
 </>
}