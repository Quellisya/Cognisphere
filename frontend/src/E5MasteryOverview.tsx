import {useEffect,useRef,useState} from 'react'
import {readMastery,readKnowledgeMastery,type E5Snapshot,type E5Knowledge,type E5Access} from './E5MasteryClient'
import {E5RuleEditor} from './E5RuleEditor'
import {E5StageExploration} from './E5StageExploration'
import {e5Error,percent,exactText,stageNames,E5StageIcon,E5StageSummary,E5StageEvents,type E5ActionProps} from './E5MasteryPresentation'
import './e5-mastery.css'
export {E5StageIcon} from './E5MasteryPresentation'
type Props=E5ActionProps&{access:E5Access;scopeId?:string;scopeName?:string;revision?:number|string}
export function E5MasteryOverview(props:Props){return <Overview key={JSON.stringify([props.access.path,props.access.workspaceId,props.access.profileInstanceId,props.scopeId??'universe'])} {...props}/>}
function Overview({access,scopeId='universe',scopeName,revision,onOpenVerification,onOpenReview,onLocate,onChanged}:Props){
 const [snapshot,setSnapshot]=useState<E5Snapshot>(),[error,setError]=useState(''),[loading,setLoading]=useState(true),[reload,setReload]=useState(0)
 const [tab,setTab]=useState<'knowledge'|'rules'|'stages'>('knowledge'),[selected,setSelected]=useState<string>(),dialog=useRef<HTMLDialogElement>(null)
 useEffect(()=>{const ctrl=new AbortController();setLoading(true);setError('')
  void readMastery({...access,signal:ctrl.signal},scopeId).then(v=>{if(!ctrl.signal.aborted)setSnapshot(v)}).catch(e=>{if(!ctrl.signal.aborted){setSnapshot(undefined);setError(e5Error(e))}}).finally(()=>{if(!ctrl.signal.aborted)setLoading(false)})
  return()=>ctrl.abort()
 },[access.path,access.token,access.workspaceId,access.profileInstanceId,scopeId,revision,reload])
 useEffect(()=>{const change=()=>setReload(v=>v+1);window.addEventListener('memory-change',change);return()=>window.removeEventListener('memory-change',change)},[])
 const s=snapshot,pinned:E5Access={...access,...(s?{workspaceId:s.workspaceId,profileInstanceId:s.profileInstanceId}:{})},stage=s?.exploration.stages.find(r=>r.id===s.exploration.currentStageId)
 function open(which:'knowledge'|'rules'|'stages'='knowledge',id?:string){setTab(which);setSelected(id);if(!dialog.current?.open)dialog.current?.showModal()}
 function applied(next:E5Snapshot){setSnapshot(next);onChanged?.();window.dispatchEvent(new Event('memory-change'))}
 function locate(planet:string,plot:string){dialog.current?.close();onLocate?.(planet,plot)}
 function verify(target:Parameters<NonNullable<E5ActionProps['onOpenVerification']>>[0]){dialog.current?.close();onOpenVerification?.(target)}
 function review(target:Parameters<NonNullable<E5ActionProps['onOpenReview']>>[0]){dialog.current?.close();onOpenReview?.(target)}
 return <section className="v2rw-card e5-mastery-overview" data-testid="e5-mastery-overview" data-scope-id={scopeId}>
  <div className="e5-head"><div><div className="v2rw-kicker">KNOWLEDGE OUTCOMES</div><h2>知识建设与掌握</h2><p>{scopeName??(scopeId==='universe'?'全宇宙':'当前知识范围')} · 三项真实指标独立计算</p></div><button type="button" disabled={loading} onClick={()=>open()}>查看掌握与探索详情</button></div>
  {loading&&<p role="status" className="e5-muted">正在读取真实评分规则与阶段…</p>}{error&&<p role="alert">{error} <button type="button" onClick={()=>setReload(v=>v+1)}>重新读取</button></p>}
  <div className="e5-three-metrics">
   <article className="e5-metric e5-master" data-testid="e5-weighted-mastery"><h3>正式加权掌握度</h3><strong>{s?.mastery.value==null?(s?.mastery.missingWeightIds?.length?'待确认权重':'待核验'):percent(s.mastery.value)}</strong>
    <p>仅汇总已有正式结果的规范知识及其批准权重；未核验知识不按零分处理。</p><small>规则 {s?.ruleVersion??'待确认'} · 权重 {s?.weightVersion??'待确认'}</small>
    {s?.mastery.missingWeightIds?.length? <button type="button" onClick={()=>open('rules')}>确认缺失的汇总权重</button>:null}</article>
   <article className="e5-metric e5-coverage" data-testid="e5-verification-coverage"><h3>核验覆盖率</h3><strong>{s?percent(s.coverage.percent):'—'}</strong>
    <p>{s?s.coverage.verified+' / '+s.coverage.total+' 个已正式核验；'+s.coverage.pending+' 个待核验':'待实际记录'}</p>{s?.coverage.percent!=null&&<progress value={s.coverage.percent} max={100} aria-label="实际核验覆盖率"/>}<small>收录规模与当前核验覆盖独立于加权掌握度。</small></article>
   <article className="e5-metric e5-exploration" data-testid="e5-stage-exploration"><h3>当前阶段探索</h3><strong>{stage?percent(stage.percent):'待规划'}</strong><p>{stage?stage.title+' · '+stage.collectedCount+' / '+stage.plannedCount+' 个范围内知识已收录':'尚无已确认的当前阶段规划'}</p>
    {stage?.percent!=null&&<progress value={stage.percent} max={100} aria-label="当前阶段探索度"/>}<button type="button" onClick={()=>open('stages')}>阶段规划与历史</button></article>
  </div>
  {!!s?.stageEvents?.length&&<E5StageEvents events={s.stageEvents} rows={s.knowledgeRows}/>}
  {s&&<div className="e5-knowledge-strip"><h3>近期需要关注的知识</h3>{s.knowledgeRows.slice(0,5).map(row=><button className="e5-knowledge-chip" type="button" key={row.knowledgeId} data-knowledge-id={row.knowledgeId} onClick={()=>open('knowledge',row.knowledgeId)}><E5StageIcon stage={row.stage} small/><span>{row.title}<small>{row.value==null?(row.ruleVersion==null&&row.availableCriteria.length?'规则待确认':'待核验'):percent(row.value)}{row.currentState==='needs-evidence'?' · 待补证':''}</small></span></button>)}</div>}
  <dialog ref={dialog} className="e5-mastery-dialog" data-testid="e5-mastery-dialog" aria-label="掌握与探索详情"><div className="e5-dialog-inner">
   <header className="e5-head"><div><h2>掌握与探索详情</h2><p>正式分、核验范围、阶段探索、风险与历史均为独立事实。</p></div><button type="button" onClick={()=>dialog.current?.close()}>关闭</button></header>
   <nav className="e5-tabs" aria-label="掌握与探索工具"><button type="button" aria-pressed={tab==='knowledge'} onClick={()=>setTab('knowledge')}>知识掌握明细</button><button type="button" aria-pressed={tab==='rules'} onClick={()=>setTab('rules')}>评分与权重规则</button><button type="button" aria-pressed={tab==='stages'} onClick={()=>setTab('stages')}>阶段探索规划</button></nav>
   {!s?<p role="status">实际范围暂不可用。</p>:tab==='knowledge'?<KnowledgeArchive snapshot={s} selected={selected} onSelected={setSelected} onOpenVerification={onOpenVerification?verify:undefined} onOpenReview={onOpenReview?review:undefined} onLocate={onLocate?locate:undefined}/>:tab==='rules'?<E5RuleEditor key={s.scopeId+'|'+s.ruleRevision} access={pinned} snapshot={s} onApplied={applied}/>:<E5StageExploration key={s.scopeId+'|'+s.exploration.revision} access={pinned} snapshot={s} onApplied={applied}/>}
  </div></dialog>
 </section>
}
export function E5KnowledgeMasteryPanel({access,knowledgeId,scopeId='universe',scopeName,revision,onOpenVerification,onOpenReview,onLocate}:Props&{knowledgeId:string}){
 const [row,setRow]=useState<E5Knowledge>(),[context,setContext]=useState<E5Snapshot>(),[error,setError]=useState(''),[reload,setReload]=useState(0)
 useEffect(()=>{const ctrl=new AbortController();setRow(undefined);setContext(undefined);setError('')
  void readKnowledgeMastery({...access,signal:ctrl.signal},knowledgeId,scopeId).then(v=>{if(!ctrl.signal.aborted){setRow(v.knowledge);setContext(v.context)}}).catch(e=>{if(!ctrl.signal.aborted)setError(e5Error(e))})
  return()=>ctrl.abort()
 },[access.path,access.token,access.workspaceId,access.profileInstanceId,knowledgeId,scopeId,revision,reload])
 useEffect(()=>{const change=()=>setReload(v=>v+1);window.addEventListener('memory-change',change);return()=>window.removeEventListener('memory-change',change)},[])
 return <section className="e5-knowledge-panel" data-testid="e5-knowledge-mastery" data-knowledge-id={knowledgeId}><h3>知识建设证据</h3>{row?<>{context&&<ScopeMetrics snapshot={context} name={scopeName}/>}<KnowledgeDetail row={row} onOpenVerification={onOpenVerification} onOpenReview={onOpenReview} onLocate={onLocate}/></>:error?<p role="alert">{error} <button type="button" onClick={()=>setReload(v=>v+1)}>重新读取</button></p>:<p role="status">正在读取实际评分…</p>}</section>
}
function ScopeMetrics({snapshot:s,name}:{snapshot:E5Snapshot;name?:string}){
 const stage=s.exploration.stages.find(x=>x.id===s.exploration.currentStageId)
 return <div className="e5-context-metrics" data-testid="e5-knowledge-scope-metrics"><p>所属范围 · {name??s.planetOptions.find(p=>p.planetId===s.scopeId)?.title??(s.scopeId==='universe'?'全宇宙':'当前范围')}（不是该知识的单项分数）</p>
  <dl className="e5-evidence-stats"><div><dt>加权掌握</dt><dd>{s.mastery.value==null?'待核验':percent(s.mastery.value)}</dd></div><div><dt>核验覆盖</dt><dd>{s.coverage.verified}/{s.coverage.total} · {percent(s.coverage.percent)}</dd></div><div><dt>阶段探索</dt><dd>{stage?stage.collectedCount+'/'+stage.plannedCount+' · '+percent(stage.percent):'待规划'}</dd></div></dl>
 </div>
}
function KnowledgeArchive({snapshot:s,selected,onSelected,onOpenVerification,onOpenReview,onLocate}:{snapshot:E5Snapshot;selected?:string;onSelected:(id:string)=>void}&E5ActionProps){
 const [query,setQuery]=useState(''),[page,setPage]=useState(0)
 const rows=s.knowledgeRows.filter(r=>!query||r.title.toLowerCase().includes(query.toLowerCase())),row=s.knowledgeRows.find(r=>r.knowledgeId===selected)??rows[0],shown=rows.slice(page*12,(page+1)*12)
 return <section className="e5-archive" data-testid="e5-knowledge-archive">
  <div className="e5-card"><h3>加权汇总依据</h3><p>正式掌握度 = Σ(已核验知识的权重 × 正式掌握度) / Σ(已核验知识的权重)。新收录待核验项不进入分母。</p><p>正式加权：{s.mastery.value==null?'待核验或规则未确认':percent(s.mastery.value)} · 核验覆盖 {s.coverage.verified}/{s.coverage.total} · 规则版本 {s.ruleVersion??'待确认'}</p><ScopeMetrics snapshot={s}/>
   {exactText(s.mastery.exact)&&<p>实际未舍入结果：{exactText(s.mastery.exact)}</p>}{s.mastery.ordinary!=null&&<p className="e5-muted">仅供对照的未加权平均：{percent(s.mastery.ordinary)}；不是另一正式掌握分。</p>}
  </div>
  <div className="e5-archive-grid"><div className="e5-card"><label>搜索知识点<input value={query} onChange={e=>{setQuery(e.target.value);setPage(0)}}/></label>
   {shown.map(k=><button type="button" key={k.knowledgeId} aria-pressed={row?.knowledgeId===k.knowledgeId} className="e5-archive-row" onClick={()=>onSelected(k.knowledgeId)}><E5StageIcon stage={k.stage} small/><span>{k.title}<small>{k.value==null?(k.ruleVersion==null&&k.availableCriteria.length?'规则待确认':'待核验'):percent(k.value)} · 权重 {k.weight??'待确认'} · {stageNames[k.stage]}</small></span></button>)}
   {!rows.length&&<p>没有匹配的正式知识。</p>}<div className="e5-actions"><button type="button" disabled={page===0} onClick={()=>setPage(p=>p-1)}>上一页</button><span>{rows.length?(page*12+1)+'–'+Math.min((page+1)*12,rows.length)+' / '+rows.length:'0'}</span><button type="button" disabled={(page+1)*12>=rows.length} onClick={()=>setPage(p=>p+1)}>下一页</button></div>
  </div><div className="e5-card">{row?<KnowledgeDetail key={row.knowledgeId} row={row} onOpenVerification={onOpenVerification} onOpenReview={onOpenReview} onLocate={onLocate}/>:<p>暂无可追溯知识。</p>}</div></div>
 </section>
}
function KnowledgeDetail({row,onOpenVerification,onOpenReview,onLocate}:{row:E5Knowledge}&E5ActionProps){
 const projectMissing=row.currentState==='needs-evidence'||row.currentState==='source-missing'
 const evidenceRows=row.criteria.length?row.criteria:row.availableCriteria
 return <article className="e5-knowledge-detail" data-testid="e5-knowledge-detail" data-knowledge-id={row.knowledgeId} data-plot-id={row.plotId}>
  <h3>{row.title}</h3><div className="e5-knowledge-score"><strong>{row.value==null?(row.ruleVersion==null&&row.availableCriteria.length?'规则待确认':'待核验'):percent(row.value)}</strong><span>规则 {row.ruleVersion??'待确认'} · 汇总权重 {row.weight??'待确认'}</span></div>
  {projectMissing&&<p role="status" className="e5-warning">当前依据待补证，保留历史核验与建设记录。</p>}{row.historicalScore!=null&&<p>历史正式分：{percent(row.historicalScore)}（不等同当前有效结果）</p>}
  <E5StageSummary row={row}/>
  <dl className="e5-evidence-stats"><div><dt>独立实践</dt><dd>{row.practiceCount??'尚未记录'}{row.practiceCount!=null?' 项':''}</dd></div><div><dt>复习与成熟</dt><dd>{typeof row.review?.knownUnits==='number'?row.review.knownUnits+' 项复习单元 · '+String(row.review.overdue??0)+' 项逾期':'仅据实际复习记录'}</dd></div><div><dt>风险</dt><dd>{row.risk==='overdue'?'复习逾期':row.risk==='due'?'当前到期':row.risk==='current'?'当前未逾期':row.risk==='not-recorded'?'尚无复习记录':typeof row.risk==='number'?String(row.risk):'按实际复习状态'}</dd></div></dl>
  <h4>真实核验项目与权重</h4>{!evidenceRows.length&&<p>尚无实际核验判据。先通过独立成果核验，再形成正式结果。</p>}
  {evidenceRows.map(c=><article className="e5-criterion" key={c.criterionId} data-criterion-id={c.criterionId}><div><strong>{c.dimension||"判据来源待复核"}</strong> · {c.score==null?'未取得正式分':c.score+'/4'} · 权重 {c.weight??'待确认'}</div><p>{c.standard||"冻结判据："+c.criterionId}</p>{c.reason&&<small>权重依据：{c.reason}</small>}{c.receiptId&&<small>实际核验回执 · {c.receiptId}</small>}<p className="e5-muted">{c.state==='verified'?'有效核验':c.state==='pending'?'待核验/补证':c.state}</p>
    {onOpenVerification&&c.taskId&&<button type="button" onClick={()=>onOpenVerification({plotId:row.plotId,knowledgeId:row.knowledgeId,noteId:row.noteId,taskId:c.taskId!,criterionIndex:c.criterionIndex})}>{c.receiptId?'查看实际核验':'继续独立核验'}</button>}
  </article>)}
  {!!row.localPractices?.length&&<details><summary>当地独立实践证据（不跨投影重复计分）</summary>{row.localPractices.map((p,i)=><p key={p.receiptId??p.taskId??i}>{p.title??'实际实践'} {p.receiptId?' · '+p.receiptId:''}</p>)}</details>}
  <div className="e5-actions">{onOpenVerification&&!evidenceRows.length&&<button className="e5-primary" type="button" onClick={()=>onOpenVerification({plotId:row.plotId,knowledgeId:row.knowledgeId,noteId:row.noteId})}>发起独立成果核验</button>}{onOpenReview&&Number(row.review?.knownUnits??0)>0&&<button type="button" onClick={()=>onOpenReview({plotId:row.plotId,knowledgeId:row.knowledgeId,noteId:row.noteId})}>复习这个知识点</button>}{onLocate&&<button type="button" onClick={()=>onLocate(row.planetId,row.plotId)}>在三维中定位</button>}</div>
 </article>
}