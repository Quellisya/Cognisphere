import {useState} from 'react'
import {previewMasteryRules,confirmMasteryRules,weightValid,type E5Access,type E5Snapshot,type E5Knowledge,type E5KnowledgeRule,type E5MemberWeight,type E5RulePreview,type E5StageThreshold} from './E5MasteryClient'
import {e5Error,percent,exactText} from './E5MasteryPresentation'
import {rec} from './E3EvaluationClient'
type DraftCriterion={criterionId:string;weight:string;reason:string}
type Draft={memberWeight:string;memberReason:string;criteria:DraftCriterion[]}
const rowsFor=(k:E5Knowledge)=>k.availableCriteria
function initial(k:E5Knowledge):Draft{
 return {memberWeight:k.weight==null?'':String(k.weight),memberReason:typeof k.weightReason==='string'?k.weightReason:'',
  criteria:rowsFor(k).map(c=>{const actual=k.criteria.find(x=>x.criterionId===c.criterionId);return {criterionId:c.criterionId,weight:actual?.weight==null?'':String(actual.weight),reason:actual?.reason??''}})}
}
function proposal(s:E5Snapshot,k:E5Knowledge,d:Draft):Draft{
 const proposed=rec(s.defaultDimensionWeights)?s.defaultDimensionWeights:{}
 return {memberWeight:d.memberWeight||'1',memberReason:d.memberReason||'本次草稿采用等权汇总，可在确认前修改。',
  criteria:d.criteria.map(c=>{const dim=rowsFor(k).find(x=>x.criterionId===c.criterionId)?.dimension,weight=dim?proposed[dim]:undefined
   return {...c,weight:c.weight||(typeof weight==='number'||typeof weight==='string'?String(weight):''),reason:c.reason||(weight!==undefined?'采用已展示的建议维度权重，待用户确认。':'')}
  })}
}
function previewMetrics(v:unknown){
 if(!rec(v))return '暂无范围内可计算结果'
 const m=rec(v.mastery)?v.mastery.value:typeof v.mastery==='number'?v.mastery:v.value
 const coverage=rec(v.coverage)?v.coverage:undefined
 return '加权掌握 '+(typeof m==='number'?percent(m):'待核验')+(coverage&&typeof coverage.verified==='number'&&typeof coverage.total==='number'?' · 核验覆盖 '+coverage.verified+'/'+coverage.total:'')
}
export function E5RuleEditor({access,snapshot:s,onApplied}:{access:E5Access;snapshot:E5Snapshot;onApplied:(v:E5Snapshot)=>void}){
 const [selected,setSelected]=useState<string[]>([]),[draft,setDraft]=useState<Record<string,Draft>>({}),[query,setQuery]=useState(''),[page,setPage]=useState(0)
 const [useThresholds,setUseThresholds]=useState(false),[thresholds,setThresholds]=useState(()=> ([2,3,4] as const).map(stage=>{const t=s.stageRule?.thresholds.find(x=>x.stage===stage);return {stage,minimumMastery:t?String(t.minimumMastery):"",reason:t?.reason??""}}))
 const [preview,setPreview]=useState<E5RulePreview>(),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('')
 const selectedSet=new Set(selected),selectedRows=s.knowledgeRows.filter(k=>selectedSet.has(k.knowledgeId)),rows=s.knowledgeRows.filter(k=>!query||k.title.toLowerCase().includes(query.toLowerCase())),visible=rows.slice(page*10,(page+1)*10)
 function get(k:E5Knowledge){return draft[k.knowledgeId]??initial(k)}
 function edit(k:E5Knowledge,fn:(d:Draft)=>Draft){setDraft(old=>({...old,[k.knowledgeId]:fn(old[k.knowledgeId]??initial(k))}));setPreview(undefined)}
 function choose(id:string,checked:boolean){setSelected(old=>checked?[...new Set([...old,id])]:old.filter(x=>x!==id));setPreview(undefined)}
 function choosePending(){setSelected(s.knowledgeRows.filter(k=>k.weight==null||k.criteria.length===0&&k.availableCriteria.length>0||k.availableCriteria.some(c=>!k.criteria.some(x=>x.criterionId===c.criterionId&&x.weight!=null))).slice(0,1000).map(k=>k.knowledgeId));setPreview(undefined)}
 function fill(){setDraft(old=>{const next={...old};for(const k of selectedRows)next[k.knowledgeId]=proposal(s,k,next[k.knowledgeId]??initial(k));return next});setPreview(undefined)}
 const validThresholds=!useThresholds||thresholds.every((t,i)=>weightValid(t.minimumMastery)&&Number(t.minimumMastery)<=100&&(i===0||Number(t.minimumMastery)>Number(thresholds[i-1].minimumMastery))&&!!t.reason.trim())
 const valid=(selectedRows.length>0||useThresholds)&&selectedRows.filter(k=>rowsFor(k).length).length<=1000&&validThresholds&&selectedRows.every(k=>{const d=get(k);return weightValid(d.memberWeight)&&d.memberReason.trim()&&d.criteria.every(c=>weightValid(c.weight)&&c.reason.trim())})
 function payload(){
  const knowledgeRules:E5KnowledgeRule[]=selectedRows.flatMap(k=>{const d=get(k);return d.criteria.length?[{knowledgeId:k.knowledgeId,criteria:d.criteria.map(c=>({criterionId:c.criterionId,weight:c.weight,reason:c.reason.trim()}))}]:[]})
  const memberWeights:E5MemberWeight[]=selectedRows.map(k=>({knowledgeId:k.knowledgeId,weight:get(k).memberWeight,reason:get(k).memberReason.trim()}))
  return {knowledgeRules,memberWeights}
 }
 async function prepare(){if(!valid||busy)return;setBusy(true);setError('');setNotice('')
  try{const p=payload();setPreview(await previewMasteryRules(access,s,p.knowledgeRules,p.memberWeights,useThresholds?thresholds.map(t=>({...t,reason:t.reason.trim()})) as E5StageThreshold[]:undefined))}catch(e){setError(e5Error(e))}finally{setBusy(false)}
 }
 async function confirm(){if(!preview||busy)return;setBusy(true);setError('')
  try{const next=await confirmMasteryRules(access,s,preview);setNotice('实际批量规则已确认。新的分数只按真实核验证据重算。');setPreview(undefined);onApplied(next)}catch(e){setError(e5Error(e))}finally{setBusy(false)}
 }
 return <section className="e5-rules" data-testid="e5-rule-editor">
  <div className="e5-card"><h3>评分规则与汇总权重</h3><p>知识点正式分依据冻结的真实判据及其权重；星球、星系与宇宙汇总只计算有效正式分，并按规范知识去重。</p><p><strong>当前规则版本：</strong>{s.ruleVersion??'尚未确认'} · <strong>汇总权重版本：</strong>{s.weightVersion??'尚未确认'}</p>
   <details><summary>已展示的建议维度权重（尚未确认）</summary>{rec(s.defaultDimensionWeights)?Object.entries(s.defaultDimensionWeights).map(([dimension,weight])=><p key={dimension}>{dimension}：{String(weight)}</p>):<p>没有可读取的真实建议规则。</p>}<p>上述内容仅是规则草案。必须由你明确预览并确认，不会在后台自动评分。</p></details>
  </div>
  <section className="e5-card"><h3>建设阶段规则（可选）</h3><p>在未明确批准阶段阈值时，仅依据实际首次独立核验呈现待建/施工。阶段 2–4 不会自动解锁，也不决定资源或城镇。</p>{s.stageRule?<p>当前阶段规则版本 {s.stageRule.version} · {s.stageRule.thresholds.map(t=>"阶段 "+t.stage+"：≥"+t.minimumMastery+"%").join("；")}</p>:<p>当前未批准阶段 2–4 阈值。</p>}<label className="e5-check"><input type="checkbox" checked={useThresholds} disabled={busy} onChange={e=>{setUseThresholds(e.target.checked);setPreview(undefined)}}/>同时确认建设阶段规则（一次明确批准全部三个阈值）</label>{useThresholds&&<fieldset disabled={busy}>{thresholds.map(t=><div key={t.stage} className="e5-form-grid"><label>阶段 {t.stage} 最低实际掌握度（%）<input inputMode="decimal" value={t.minimumMastery} onChange={e=>{setThresholds(old=>old.map(x=>x.stage===t.stage?{...x,minimumMastery:e.target.value}:x));setPreview(undefined)}}/></label><label>阶段 {t.stage} 依据<input maxLength={500} value={t.reason} onChange={e=>{setThresholds(old=>old.map(x=>x.stage===t.stage?{...x,reason:e.target.value}:x));setPreview(undefined)}}/></label></div>)}<p>三个阈值须严格递增，最高不超过 100；真实首次核验及正式有效掌握仍为必要前提。</p></fieldset>}</section>
  <section className="e5-card"><h3>一次确认多项规则</h3><label>搜索规则目标<input value={query} onChange={e=>{setQuery(e.target.value);setPage(0)}}/></label>
   <div className="e5-actions"><button type="button" disabled={busy} onClick={choosePending}>选择当前范围待配置项</button><button type="button" disabled={busy} onClick={()=>{setSelected(s.knowledgeRows.slice(0,1000).map(k=>k.knowledgeId));setPreview(undefined)}}>{s.knowledgeRows.length>1000?"选择当前范围首批（最多1000项）":"选择当前范围所有知识"}</button><button type="button" disabled={busy||!selected.length} onClick={fill}>填入建议权重（仅草稿）</button><button type="button" disabled={busy||!selected.length} onClick={()=>{setSelected([]);setPreview(undefined)}}>清空选择</button></div>
   <p>已选择 {selectedRows.length} 个知识点；一次最多确认 1000 个知识评分规则。不会自动扩展其他工作区或改写任何原始作答。</p>
   {visible.map(k=>{const d=get(k),checked=selectedSet.has(k.knowledgeId);return <article key={k.knowledgeId} className="e5-rule-row" data-rule-knowledge-id={k.knowledgeId}>
    <label className="e5-check"><input type="checkbox" checked={checked} disabled={busy} onChange={e=>choose(k.knowledgeId,e.target.checked)}/><strong>{k.title}</strong> · {k.value==null?'待核验':percent(k.value)} · 当前汇总权重 {k.weight??'待确认'}</label>
    {checked&&<fieldset disabled={busy}><div className="e5-form-grid"><label>汇总权重：{k.title}<input value={d.memberWeight} inputMode="decimal" onChange={e=>edit(k,d=>({...d,memberWeight:e.target.value}))}/></label><label>汇总权重依据<input value={d.memberReason} maxLength={500} onChange={e=>edit(k,d=>({...d,memberReason:e.target.value}))}/></label></div>
     <details><summary>真实核验判据权重（{d.criteria.length} 项）</summary>{!d.criteria.length&&<p>暂无实际核验判据；此处仅可确认汇总权重，不编造评分项目。</p>}
      {d.criteria.map(item=>{const c=rowsFor(k).find(x=>x.criterionId===item.criterionId);return <div key={item.criterionId} className="e5-criterion"><p>{c?.dimension} · {c?.standard}</p><div className="e5-form-grid"><label>判据权重：{c?.dimension??item.criterionId}<input inputMode="decimal" value={item.weight} onChange={e=>edit(k,d=>({...d,criteria:d.criteria.map(x=>x.criterionId===item.criterionId?{...x,weight:e.target.value}:x)}))}/></label><label>判据权重依据<input value={item.reason} maxLength={500} onChange={e=>edit(k,d=>({...d,criteria:d.criteria.map(x=>x.criterionId===item.criterionId?{...x,reason:e.target.value}:x)}))}/></label></div>{c?.receiptId&&<small>实际核验回执 · {c.receiptId}</small>}</div>})}
     </details></fieldset>}
   </article>})}
   {rows.length===0&&<p>当前范围没有实际正式知识。</p>}
   <div className="e5-actions"><button type="button" disabled={page===0} onClick={()=>setPage(p=>p-1)}>上一页</button><span>{rows.length?(page*10+1)+'–'+Math.min(rows.length,(page+1)*10)+' / '+rows.length:'0'}</span><button type="button" disabled={(page+1)*10>=rows.length} onClick={()=>setPage(p=>p+1)}>下一页</button></div>
   <button type="button" className="e5-primary" disabled={!valid||busy} onClick={()=>void prepare()}>预览批量评分规则</button>
  </section>
  {preview&&<aside className="e5-preview" data-testid="e5-rule-preview"><h3>实际批量规则预览（尚未确认）</h3><p>全宇宙规则预览之前：{previewMetrics(preview.before)}</p><p>全宇宙规则预览之后：{previewMetrics(preview.after)}</p><p>本次确认 {preview.knowledgeRules.length} 项知识的真实评分规则、{preview.memberWeights.length} 项汇总权重。原始分数与历史回执保持不变。</p>{preview.stageRuleAfter&&<p>实际建设阈值预览：{preview.stageRuleAfter.thresholds.map(t=>"阶段 "+t.stage+" ≥ "+t.minimumMastery+"% · "+t.reason).join("；")}</p>}{!!preview.stageChanges?.length&&<details><summary>实际建设阶段变更预览（{preview.stageChanges.length} 项）</summary>{preview.stageChanges.map(c=><p key={c.knowledgeId}>{s.knowledgeRows.find(k=>k.knowledgeId===c.knowledgeId)?.title??c.knowledgeId}：阶段 {c.before} → {c.after}</p>)}</details>}
   <details><summary>实际变更明细</summary>{preview.memberWeights.map(w=><p key={w.knowledgeId}>{s.knowledgeRows.find(k=>k.knowledgeId===w.knowledgeId)?.title??w.knowledgeId} · 汇总权重 {w.weight} · {w.reason}</p>)}
    {preview.knowledgeRules.map(r=><div key={r.knowledgeId}><strong>{s.knowledgeRows.find(k=>k.knowledgeId===r.knowledgeId)?.title??r.knowledgeId}</strong>{r.criteria.map(c=><p key={c.criterionId}>{c.criterionId} · 权重 {c.weight} · {c.reason}</p>)}</div>)}</details>
   <div className="e5-actions"><button type="button" className="e5-primary" disabled={busy} onClick={()=>void confirm()}>确认批量评分规则</button><button type="button" disabled={busy} onClick={()=>setPreview(undefined)}>取消预览</button></div></aside>}
  {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
  {!!s.ruleHistory.length&&<details className="e5-card"><summary>已确认的规则修订历史</summary>{s.ruleHistory.map((h,i)=><p key={i}>版本 {String(h.version??h.ruleVersion??h.revision??'—')}{typeof h.at==='string'?' · '+h.at:''}{exactText(h.digest)?' · '+exactText(h.digest):''}</p>)}</details>}
 </section>
}