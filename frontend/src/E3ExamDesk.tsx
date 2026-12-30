import {useEffect,useRef,useState} from 'react'
import {Content} from './Exam'
import {E3AuthorizationControls} from './E3AuthorizationControls'
import {
 assessExam,authorizeCliExam,confirmExamAppeal,diagnoseExam,fileAsPdfData,previewExamAppeal,readExam,saveExam,uploadExamPdf,
 type E3AppealPreview,type E3Attempt,type E3Grade,type E3DiagnosisAction
} from './E3ExamClient'
import {E6ExamReviewBridge} from './E6ExamReviewBridge'
import {E3Error,grantReady,assessmentCovers,refreshAssessmentGrant,requestKey,rec,identifier,cliSelectionReady,type AssessmentAccess,type AssessmentGrant,type AssessmentProvider,type AssessmentScopeTarget,type E3Execution,type E3CliSelection,type E3CliReadiness} from './E3EvaluationClient'
import './e3-assessment.css'
type Draft={answers:string[];marked:boolean[]}
type SavedDraft=Draft&{revision:number;id:string}
type Props={access:AssessmentAccess;initial:E3Attempt;provider:AssessmentProvider;cliProviders?:E3CliReadiness[];target?:AssessmentScopeTarget;initialGrant?:AssessmentGrant;onExit:()=>void;onChanged?:()=>void;onOpenDiagnosis?:(target:E3DiagnosisAction)=>void}
const errorText=(e:unknown)=>e instanceof Error?e.message:'未取得真实考试回执。'
const same=(x:Draft,y:Draft)=>x.answers.every((v,i)=>v===y.answers[i])&&x.marked.every((v,i)=>v===y.marked[i])
const causesList=['知识缺失','概念混淆','遗忘','方法错误','计算错误','迁移不足','审题错误']
const asDraft=(e:Draft):Draft=>({answers:[...e.answers],marked:[...e.marked]})
export function E3ExamDesk(props:Props){return <Desk key={JSON.stringify([props.access.path,props.initial.workspaceId,props.initial.profileInstanceId,props.initial.id])} {...props}/>}
function Desk({access,initial,provider,cliProviders,target,initialGrant,onExit,onChanged,onOpenDiagnosis}:Props){
 const pin:AssessmentAccess={...access,workspaceId:initial.workspaceId,profileInstanceId:initial.profileInstanceId}
 const draftKey='v2r.e3.exam.draft:'+JSON.stringify([initial.workspaceId,initial.profileInstanceId,initial.id])
 function recovered():SavedDraft|undefined{
  try{const x=JSON.parse(sessionStorage.getItem(draftKey)??'null')
   if(!initial.submitted&&x?.id===initial.id&&Number.isInteger(x.revision)&&Array.isArray(x.answers)&&x.answers.length===initial.answers.length&&x.answers.every((v:unknown)=>typeof v==='string')&&
    Array.isArray(x.marked)&&x.marked.length===initial.marked.length&&x.marked.every((v:unknown)=>typeof v==='boolean')&&!same(x,initial))return x
  }catch{/* Local recovery may be unavailable. */}
 }
 const [exam,setExam]=useState(initial),[draft,setDraft]=useState<Draft>(()=>asDraft(initial)),[recovery,setRecovery]=useState(recovered)
 const [now,setNow]=useState(Date.now),[saving,setSaving]=useState(false),[busy,setBusy]=useState(false),[status,setStatus]=useState('已读取实际试卷'),[error,setError]=useState('')
 const initialScope=initial.scopeTarget??target
 const exactGrant=initialGrant&&initialScope?.eligible&&initialGrant.target.galaxyIds.length===initialScope.galaxyIds.length&&initialGrant.target.noteIds.length===initialScope.noteIds.length&&initialScope.galaxyIds.every(id=>initialGrant.target.galaxyIds.includes(id))&&initialScope.noteIds.every(id=>initialGrant.target.noteIds.includes(id))?initialGrant:undefined
 const [execution,setExecution]=useState<E3Execution>("native"),[cliSelection,setCliSelection]=useState<E3CliSelection>()
 const [grant,setGrant]=useState<AssessmentGrant|undefined>(exactGrant),[pdfFiles,setPdfFiles]=useState<Record<number,File|undefined>>({})
 const [code,setCode]=useState<Record<number,boolean>>({}),[objections,setObjections]=useState<Record<number,string>>({})
 const [preview,setPreview]=useState<E3AppealPreview>(),[causeEdits,setCauses]=useState<Record<number,string>>({})
 const latest=useRef(draft),server=useRef(initial),timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined),inFlight=useRef(false)
 const mounted=useRef(true),lastRequest=useRef<{fingerprint:string;key:string}|undefined>(undefined),expiryAttempted=useRef(false)
 const left=Math.max(0,Math.ceil(exam.deadline-now/1000)),dirty=!same(draft,exam)
 const locked=exam.submitted||left===0||busy||!!recovery
 const modelTarget=exam.scopeTarget??target
 const direct=provider.directEnabled!==undefined
 const [retryFresh,setRetryFresh]=useState<(()=>void)|undefined>(undefined)
 const scoringRequest=useRef<{fingerprint:string;key:string}|undefined>(undefined)
 function scoringKey(fingerprint:string){if(scoringRequest.current?.fingerprint!==fingerprint)scoringRequest.current={fingerprint,key:requestKey()};return scoringRequest.current.key}
 const ready=direct?provider.directEnabled===true&&modelTarget?.eligible===true:execution==="cli"?cliSelectionReady(cliSelection,cliProviders,modelTarget,true):grantReady(grant,provider)&&!!grant&&!!modelTarget&&assessmentCovers(grant.target,modelTarget)
 const grades=exam.grades??exam.paper.questions.map(()=>null)
 const causeValues=grades.map((g,i)=>causeEdits[i]??exam.causes?.[i]??g?.cause??'')
 const gradedCount=grades.filter(g=>g!==null).length
 const scoreSum=grades.reduce((n,g)=>n+(g?.score??0),0)
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;if(timer.current)clearTimeout(timer.current)}},[])
 useEffect(()=>{if(exam.submitted)return;const t=setInterval(()=>setNow(Date.now()),500);return()=>clearInterval(t)},[exam.submitted])
 useEffect(()=>{
  if(!exam.submitted&&left===0&&!expiryAttempted.current&&!recovery&&!saving&&!inFlight.current){
   expiryAttempted.current=true;void persist(true)
  }
 },[left,exam.submitted,recovery,saving])
 function store(next:Draft){
  try{if(!server.current.submitted&&!same(next,server.current))sessionStorage.setItem(draftKey,JSON.stringify({...next,id:server.current.id,revision:server.current.revision}))
   else sessionStorage.removeItem(draftKey)}
  catch{/* No claim of local storage if disabled. */}
 }
 function clearStorage(){try{sessionStorage.removeItem(draftKey)}catch{}}
 function applyAuthoritative(next:E3Attempt){
  server.current=next;setExam(next)
  const d=asDraft(next);latest.current=d;setDraft(d);setRecovery(undefined)
  clearStorage()
  onChanged?.()
 }
 function schedule(){
  if(timer.current)clearTimeout(timer.current)
  timer.current=setTimeout(()=>void persist(false),350)
 }
 function update(next:Draft){
  if(locked)return
  latest.current=next;setDraft(next);store(next);setStatus('有待保存作答');setError('')
  schedule()
 }
 async function persist(submit=false):Promise<boolean>{
  if(timer.current){clearTimeout(timer.current);timer.current=undefined}
  if(server.current.submitted)return true
  if(inFlight.current)return false
  const next=asDraft(latest.current),revision=server.current.revision
  if(!submit&&same(next,server.current))return true
  inFlight.current=true;setSaving(true);setError('');setStatus(submit?'正在确认实际交卷':'正在保存实际草稿')
  const fingerprint=JSON.stringify([revision,next,submit]),key=lastRequest.current?.fingerprint===fingerprint?lastRequest.current.key:requestKey()
  lastRequest.current={fingerprint,key}
  try{
   const result=await saveExam(pin,server.current.id,{...next,revision,submit,requestKey:key})
   if(!mounted.current)return false
   server.current=result;setExam(result);lastRequest.current=undefined
   if(result.submitted||same(next,latest.current)){
    const d=asDraft(result);latest.current=d;setDraft(d);clearStorage()
   }else{store(latest.current);schedule()}
   setStatus(result.submitted?'实际交卷已确认':'实际草稿已保存')
   if(result.submitted)onChanged?.()
   return true
  }catch(e){
   if(mounted.current){setError(errorText(e));setStatus('保存未确认；本地未确认草稿保留');store(latest.current)}
   return false
  }finally{inFlight.current=false;if(mounted.current)setSaving(false)}
 }
 async function reload(){
  if(inFlight.current||busy)return
  setBusy(true);setError('')
  try{
   const actual=await readExam(pin,exam.id)
   const d=asDraft(latest.current),unconfirmed=!same(d,server.current)
   if(actual.submitted){applyAuthoritative(actual);setStatus('已读取真实交卷状态')}
   else{
    applyAuthoritative(actual)
    if(unconfirmed&&!same(d,actual)){const copy={...d,id:actual.id,revision:actual.revision};setRecovery(copy);try{sessionStorage.setItem(draftKey,JSON.stringify(copy))}catch{}}
    setStatus('已重新读取实际试卷')
   }
  }catch(e){setError(errorText(e))}finally{setBusy(false)}
 }
 async function exit(){
  if(recovery){onExit();return}
  if(await persist(false))onExit()
 }
 function restore(){
  if(!recovery||exam.submitted)return
  const d=asDraft(recovery);setRecovery(undefined);latest.current=d;setDraft(d);store(d);setStatus('已恢复本地未确认作答，请保存实际版本')
  schedule()
 }
 async function act(fn:()=>Promise<void>,refreshGrant=false,retry?:()=>void){
  if(busy||inFlight.current)return
  setBusy(true);setNoticeClear();setRetryFresh(undefined)
  try{await fn()}catch(e){setError(errorText(e));if(direct&&e instanceof E3Error&&e.retryFresh&&retry)setRetryFresh(()=>retry)}
  finally{
   if(refreshGrant&&grant)try{const next=await refreshAssessmentGrant(pin,grant);if(mounted.current)setGrant(next)}catch{/* Real meter may need explicit refresh. */}
   if(mounted.current)setBusy(false)
  }
 }
 function setNoticeClear(){setError('');setStatus('')}
 async function upload(index:number){
  const file=pdfFiles[index]
  if(!file||locked)return
  if(!await persist(false))return
  return act(async()=>{
   const data=await fileAsPdfData(file)
   const actual=await uploadExamPdf(pin,exam.id,{revision:server.current.revision,index,filename:file.name,data})
   applyAuthoritative(actual);setPdfFiles(old=>({...old,[index]:undefined}));setStatus('已取得本题 PDF 实际接收记录。文件不会自动发给模型。')
  })
 }
 async function assess(index?:number){
  if(!ready||!exam.submitted||execution==="native"&&!direct&&!grant||execution==="cli"&&!cliSelection)return
  return act(async()=>{
   const original=server.current
   const authority=direct?undefined:execution==="cli"&&cliSelection?await authorizeCliExam(pin,original,cliSelection,"grade",index):grant!
   const actual=await assessExam(pin,exam.id,original.revision,authority,index,scoringKey(JSON.stringify(["grade",original.revision,index])))
   scoringRequest.current=undefined
   applyAuthoritative(actual);setStatus('已读取实际评分回执。未取得分数的项目继续待核验。')
  },!direct&&execution==="native",()=>{scoringRequest.current=undefined;void assess(index)})
 }
 async function appeal(index:number){
  if(!ready||!objections[index]?.trim()||!exam.submitted||execution==="native"&&!direct&&!grant||execution==="cli"&&!cliSelection)return
  return act(async()=>{
   const original=server.current,objection=objections[index].trim()
   const authority=direct?undefined:execution==="cli"&&cliSelection?await authorizeCliExam(pin,original,cliSelection,"appeal",index,objection):grant!
   const actual=await previewExamAppeal(pin,original,authority,index,objection,scoringKey(JSON.stringify(["appeal",original.revision,index,objection])))
   scoringRequest.current=undefined
   setPreview(actual);setStatus('实际复评候选已准备；在你确认前原判不变。')
  },!direct&&execution==="native",()=>{scoringRequest.current=undefined;void appeal(index)})
 }
 async function confirmAppeal(){
  if(!preview)return
  return act(async()=>{
   const actual=await confirmExamAppeal(pin,exam.id,preview)
   applyAuthoritative(actual);setPreview(undefined);setStatus('已应用实际复评回执；原判历史保留。')
  })
 }
 async function diagnose(confirm:boolean){
  return act(async()=>{
   const actual=await diagnoseExam(pin,exam.id,server.current.revision,causeValues,confirm)
   applyAuthoritative(actual);setCauses({});setStatus(confirm?'已取得实际下一步建议，未自动调整学习计划。':'真实错因已保存。')
  })
 }
 const blockedDiagnosis=grades.some((g,i)=>g!==null&&g.score<exam.paper.points&&!causeValues[i]?.trim())
 return <section className="e3-assessment e3-exam" aria-label="独立考试作答" data-testid="e3-exam-desk" data-exam-id={exam.id} data-revision={exam.revision}>
  <header>
   <button type="button" disabled={busy||saving} onClick={()=>void exit()}>返回试卷列表</button>
   <h2>{exam.paper.scope}</h2>
   <p>{exam.paper.mode} · 模拟评估（不是正式成绩或掌握度） · 满分 {exam.paper.total} 分</p>
  </header>
  <div className="e3-exam-controls">
   <strong>{exam.submitted?'实际已交卷':left?'剩余 '+Math.floor(left/60)+':'+String(left%60).padStart(2,'0'):'考试时限已到，等待实际交卷状态'}</strong>
   <p role="status">{status}</p>
   <div className="e3-answer-nav" aria-label="答题卡">{draft.answers.map((answer,i)=><button key={i} type="button" onClick={()=>document.getElementById('e3-answer-'+i)?.focus()}>{i+1}{answer.trim()||exam.pdfAnswers?.some(p=>p.index===i)?' ✓':' ○'}{draft.marked[i]?' ★':''}</button>)}</div>
   {exam.credited!==undefined&&<p>实际抵扣到期复习 {exam.credited} 项</p>}
  </div>
  {recovery&&!exam.submitted&&<aside role="alert" className="e3-conflict"><strong>发现未确认的本地草稿</strong><p>选择恢复后才会写入当前真实版本；不会自动覆盖已有答案。</p><div className="e3-actions"><button type="button" onClick={restore}>恢复本地未确认作答</button><button type="button" onClick={()=>{setRecovery(undefined);clearStorage()}}>保留服务端版本</button></div></aside>}
  {exam.submitted&&<section className="e3-summary" aria-label="模拟成绩">
   <h3>模拟成绩 · {gradedCount===grades.length?scoreSum+'/'+exam.paper.total:'尚未完整评分'}</h3><p>实际已评分 {gradedCount}/{grades.length} 项 · 已取得 {scoreSum} 分。未评项目不是零分，也不是掌握度。</p>
   {exam.paper.kind!=='单选'&&<>{!direct&&<E3AuthorizationControls access={pin} provider={provider} target={modelTarget} grant={grant} onGrant={setGrant} label="考试评分与复评" disabled={busy} execution={execution} onExecution={m=>{setExecution(m);setCliSelection(undefined)}} cliProviders={cliProviders} cliSelection={cliSelection} onCliSelection={setCliSelection} allowCliNotes/>}{direct&&!provider.directEnabled&&<p role="status">请在 AI 服务设置启用向导，之后直接评分与复评。</p>}
    {gradedCount<grades.length&&<button type="button" disabled={!ready||busy} onClick={()=>void assess()}>评估尚未核验的主观题</button>}</>}
  </section>}
  {exam.paper.questions.map((question,i)=>{
   const g=grades[i],pdf=exam.pdfAnswers?.find(p=>p.index===i)
   return <article key={i} className="e3-question" data-question-index={i}>
    <h3>第 {i+1} 题 · {exam.paper.kind} · {exam.paper.points} 分</h3>{exam.paper.modules?.[i]&&<p className="e3-muted">考查模块：{exam.paper.modules[i]}</p>}
    <Content value={question}/>
    <label className="e3-check"><input type="checkbox" disabled={locked} checked={draft.marked[i]} onChange={e=>update({...draft,marked:draft.marked.map((x,j)=>i===j?e.target.checked:x)})}/>标记第 {i+1} 题</label>
    {exam.paper.kind==='单选'?<label>第 {i+1} 题回答<select id={'e3-answer-'+i} value={draft.answers[i]} disabled={locked} onChange={e=>update({...draft,answers:draft.answers.map((x,j)=>i===j?e.target.value:x)})}><option value="">未作答</option>{['A','B','C','D'].map(v=><option key={v}>{v}</option>)}</select></label>:<>
     {!exam.submitted&&<label>作答编辑方式<select value={code[i]?'code':'text'} onChange={e=>setCode(old=>({...old,[i]:e.target.value==='code'}))}><option value="text">在线文字 / 公式</option><option value="code">代码（仅提交，不执行）</option></select></label>}
     <label>第 {i+1} 题回答<textarea id={'e3-answer-'+i} className={code[i]?'e3-code':undefined} readOnly={locked} maxLength={16000} value={draft.answers[i]} rows={5} onChange={e=>update({...draft,answers:draft.answers.map((x,j)=>i===j?e.target.value:x)})}/></label>
     {draft.answers[i]&&<details><summary>实际作答格式预览</summary><Content value={draft.answers[i]}/></details>}
     {!exam.submitted&&<div className="e3-pdf">
      <label>第 {i+1} 题 PDF 作答<input type="file" accept=".pdf,application/pdf" disabled={locked||saving} onChange={e=>{const file=e.target.files?.[0];e.target.value='';setPdfFiles(old=>({...old,[i]:file}))}}/></label>
      {pdfFiles[i]&&<p>待关联：{pdfFiles[i]?.name} <button type="button" disabled={locked||saving} onClick={()=>void upload(i)}>关联本题 PDF</button></p>}
     </div>}
    </>}
    {pdf&&<p data-testid={'e3-pdf-receipt-'+i}>PDF 真实接收 · {pdf.filename} · {pdf.status==='extracted'?'已提取可核验文本':'未能读取，待补文本'}（{pdf.textLength} 字符）</p>}
    {exam.submitted&&<><h4>{exam.paper.kind==='单选'?'客观规则判定（冻结标准答案，不由模型改分）':'主观答卷评估'}</h4>
      {g?<GradeView grade={g} points={exam.paper.points} label="当前实际结果"/>:<p>待核验 · 暂无实际分数。</p>}
      {!g&&exam.paper.kind!=='单选'&&<button type="button" disabled={!ready||busy} onClick={()=>void assess(i)}>评估本题</button>}
      {!!exam.gradeVersions?.[i]?.length&&<details><summary>历史评分版本（{exam.gradeVersions[i].length}）</summary>{exam.gradeVersions[i].map((v,j)=><GradeView key={j} grade={v} points={exam.paper.points} label={'历史版本 '+(j+1)}/>)}</details>}
      {g&&g.score<exam.paper.points&&<div className="e3-diagnosis"><label>第 {i+1} 题错因<input list="e3-cause-types" maxLength={100} value={causeValues[i]} disabled={busy} onChange={e=>setCauses(old=>({...old,[i]:e.target.value}))}/></label></div>}
      {g&&exam.paper.kind!=='单选'&&<details><summary>申诉 / 针对本题复评</summary><label>申诉理由与独立依据<textarea rows={3} maxLength={2000} value={objections[i]??''} onChange={e=>setObjections(old=>({...old,[i]:e.target.value}))}/></label><button type="button" disabled={busy||!ready||!objections[i]?.trim()} onClick={()=>void appeal(i)}>预览本题复评</button></details>}
      {preview?.index===i&&<section className="e3-preview" data-testid="e3-appeal-preview"><h4>实际复评候选（未确认）</h4>
       <GradeView grade={preview.before} points={exam.paper.points} label="当前原判"/><GradeView grade={preview.proposed} points={exam.paper.points} label="候选修订"/>
       <p>{preview.reason}</p>{preview.receipt?.id&&<small>实际复评候选回执 · {preview.receipt.id}</small>}<p>仅确认实际误评修订；保留原判版本。普通遗忘不撤销历史成果。</p>
       <div className="e3-actions"><button type="button" disabled={busy} onClick={()=>void confirmAppeal()}>确认本次真实复评</button><button type="button" disabled={busy} onClick={()=>setPreview(undefined)}>取消预览</button></div>
      </section>}
    </>}
   </article>
  })}
  <datalist id="e3-cause-types">{causesList.map(c=><option key={c} value={c}/>)}</datalist>
  {!exam.submitted&&<div className="e3-actions">
   <button type="button" disabled={saving||busy||!!recovery||!dirty} onClick={()=>void persist(false)}>保存当前作答</button>
   <button type="button" className="e3-primary" disabled={saving||busy||!!recovery} onClick={()=>void persist(true)}>{left===0?'确认到期交卷':'确认交卷'}</button>
  </div>}
  {exam.submitted&&grades.some(g=>g!==null)&&<E6ExamReviewBridge access={pin} examId={exam.id} revision={exam.revision} onChanged={onChanged}/>}
  {exam.submitted&&grades.some(g=>g!==null&&g.score<exam.paper.points)&&<section className="e3-diagnosis">
   <h4>错因与真实下一步</h4>
   <button type="button" disabled={busy||blockedDiagnosis} onClick={()=>void diagnose(false)}>保存错因</button>
   <button type="button" disabled={busy||blockedDiagnosis} onClick={()=>void diagnose(true)}>查看专项学习建议</button>
   {exam.diagnosisAction&&<div><p>{exam.diagnosisAction.reason}</p><p>实际关联 {exam.diagnosisAction.knowledgeIds?.length??0} 个知识、{exam.diagnosisAction.unitIds?.length??0} 项复习。</p>{onOpenDiagnosis&&<button type="button" onClick={()=>onOpenDiagnosis(exam.diagnosisAction!)}>前往真实目标与评估入口</button>}</div>}
  </section>}
  {error&&<div role="alert" className="e3-error">{error}<div className="e3-actions"><button type="button" disabled={busy||saving} onClick={()=>void reload()}>重新读取实际试卷</button>{retryFresh&&<button type="button" disabled={busy||saving||!ready} onClick={retryFresh}>重新发起本次评估（可能计费）</button>}{!exam.submitted&&<button type="button" disabled={busy||saving} onClick={()=>{store(latest.current);onExit()}}>返回并保留本地草稿</button>}</div></div>}
 </section>
}
function GradeView({grade,points,label}:{grade:E3Grade;points:number;label:string}){return <article className="e3-grade-version"><strong>{label} · {grade.score}/{points} 分</strong>
 <p>判分依据：{grade.basis}</p>{grade.advice&&<p>建议：{grade.advice}</p>}{(grade.receiptId||rec(grade.receipt)&&identifier(grade.receipt.id??grade.receipt.receiptId))&&<small>实际评估回执 · {grade.receiptId??String((grade.receipt as {id?:string;receiptId?:string}).id??(grade.receipt as {receiptId?:string}).receiptId)}{rec(grade.receipt)&&rec(grade.receipt.provider)&&grade.receipt.provider.mode==='cli'?' · 实际外部 CLI · 费用未知':''}</small>}</article>}
