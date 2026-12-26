import {useState} from 'react'
import {previewStageChange,confirmStageChange,previewStageBind,confirmStageBind,type E5Access,type E5Snapshot,type E5Stage,type E5StageMember,type E5StageAction,type E5MemberInput,type E5StagePreview,type E5BindPreview} from './E5MasteryClient'
import {e5Error,percent,StageNumbers} from './E5MasteryPresentation'
type Proposed={key:string;title:string;input:E5MemberInput}
const candidatesKey=(graph:string,id:string)=>graph+'|'+id
const knowledgeKey=(id:string)=>'formal:'+id
const name=(s:E5Snapshot,id:string|null|undefined)=>s.exploration.stages.find(x=>x.id===id)?.title??(id?'已预览的新阶段':'未设定')
function History({stage}:{stage:E5Stage}){return <details><summary>已确认的阶段范围修订历史</summary>{stage.history.length?stage.history.map((h,i)=><article key={i} className="e5-history-row"><strong>版本 {String(h.revision??h.version??i+1)}</strong>{typeof h.plannedCount==='number'&&typeof h.collectedCount==='number'&&<p>{h.collectedCount} / {h.plannedCount}{typeof h.percent==='number'?' · '+percent(h.percent):''}</p>}{typeof h.at==='string'&&<small>{h.at}</small>}{typeof h.action==='string'&&<p>{h.action}</p>}</article>):<p>暂无更早的阶段修订。</p>}</details>}
export function E5StageExploration({access,snapshot:s,onApplied}:{access:E5Access;snapshot:E5Snapshot;onApplied:(v:E5Snapshot)=>void}){
 const current=s.exploration.stages.find(v=>v.id===s.exploration.currentStageId)
 const [viewId,setView]=useState(current?.id??s.exploration.stages[0]?.id??''),[memberPage,setMemberPage]=useState(0),[memberQuery,setMemberQuery]=useState(''),[action,setAction]=useState<E5StageAction>(current?'add-current':'new-stage')
 const [title,setTitle]=useState(''),[memberKind,setKind]=useState<'formal'|'candidate'|'manual'>('formal'),[knowledgeId,setKnowledge]=useState(''),[candidateKey,setCandidate]=useState(''),[manualTitle,setManual]=useState(''),[planetId,setPlanet]=useState('')
 const [proposed,setProposed]=useState<Proposed[]>([]),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[preview,setPreview]=useState<E5StagePreview>(),[bind,setBind]=useState<E5BindPreview>(),[bindChoices,setBindChoices]=useState<Record<string,string>>({})
 const selectedStage=s.exploration.stages.find(v=>v.id===viewId)??current
 const candidate=s.candidateOptions.find(c=>candidatesKey(c.graphId,c.candidateId)===candidateKey)
 const planets=memberKind==='candidate'&&candidate?s.planetOptions.filter(p=>candidate.planetIds.includes(p.planetId)||candidate.planetId===p.planetId):s.planetOptions
 const actualPlanet=planets.some(p=>p.planetId===planetId)?planetId:candidate?.planetId&&planets.some(p=>p.planetId===candidate.planetId)?candidate.planetId:''
 function chosen():Proposed|undefined{
  if(memberKind==='formal'){const k=s.knowledgeRows.find(x=>x.knowledgeId===knowledgeId);if(k)return {key:knowledgeKey(k.knowledgeId),title:k.title,input:{kind:'formal',knowledgeId:k.knowledgeId}}}
  if(memberKind==='candidate'&&candidate&&actualPlanet)return {key:'candidate:'+candidateKey+'|'+actualPlanet,title:candidate.title,input:{kind:'candidate',graphId:candidate.graphId,graphVersion:candidate.graphVersion,candidateId:candidate.candidateId,planetId:actualPlanet}}
  if(memberKind==='manual'&&manualTitle.trim()&&actualPlanet)return {key:'manual:'+actualPlanet+'|'+manualTitle.trim(),title:manualTitle.trim(),input:{kind:'manual',title:manualTitle.trim(),planetId:actualPlanet}}
 }
 function add(){const x=chosen();if(x&&!proposed.some(p=>p.key===x.key)){setProposed(old=>[...old,x]);setPreview(undefined);if(memberKind==='manual')setManual('')}}
 const batchCandidate=s.candidateOptions.filter(c=>actualPlanet&&c.planetIds.includes(actualPlanet)).map(c=>({key:"candidate:"+candidatesKey(c.graphId,c.candidateId)+"|"+actualPlanet,title:c.title,input:{kind:"candidate" as const,graphId:c.graphId,graphVersion:c.graphVersion,candidateId:c.candidateId,planetId:actualPlanet}}))
 function bulk(rows:Proposed[]){const next=[...proposed,...rows.filter(r=>!proposed.some(x=>x.key===r.key))];if(next.length<=10000){setProposed(next);setPreview(undefined)}}
 const valid=action==='activate'?!!selectedStage&&selectedStage.id!==current?.id:proposed.length>0&&(action==='new-stage'?!!title.trim():!!current&&current.status!=='completed')
 async function prepare(){if(!valid||busy)return;setBusy(true);setError('');setNotice('')
  try{
   const input={action,stageId:action==='add-current'?current!.id:action==='activate'?selectedStage!.id:undefined,title:action==='new-stage'?title.trim():undefined,members:action==='activate'?[]:proposed.map(p=>p.input)}
   setPreview(await previewStageChange(access,s,input))
  }catch(e){setError(e5Error(e))}finally{setBusy(false)}
 }
 async function confirm(){if(!preview||busy)return;setBusy(true);setError('')
  try{const v=await confirmStageChange(access,s,preview);setProposed([]);setPreview(undefined);setNotice('已确认真实阶段规划变更。掌握分、知识归属及贡献不会因此变化。');onApplied(v)}catch(e){setError(e5Error(e))}finally{setBusy(false)}
 }
 async function prepareBind(stage:E5Stage,m:E5StageMember){
  const knowledge=bindChoices[m.id];if(!knowledge||busy)return;setBusy(true);setError('')
  try{setBind(await previewStageBind(access,s,stage.id,m.id,knowledge))}catch(e){setError(e5Error(e))}finally{setBusy(false)}
 }
 async function commitBind(){if(!bind||busy)return;setBusy(true);setError('')
  try{const v=await confirmStageBind(access,s,bind);setBind(undefined);setNotice('已明确绑定实际正式知识到原规划成员，不新增知识或评分。');onApplied(v)}catch(e){setError(e5Error(e))}finally{setBusy(false)}
 }
 return <section className="e5-stage-editor" data-testid="e5-stage-editor">
  <div className="e5-card"><h3>阶段规划和探索范围</h3><p>探索度 = 当前阶段中已正式收录的知识点数 / 创造者已确认的规划成员数。AI 候选和其他阶段不改变当前阶段的分母。</p>
   <p>当前阶段：<strong>{current?.title??'待规划'}</strong>{current&&<> · {current.collectedCount}/{current.plannedCount} · {percent(current.percent)}</>}</p>
   {s.exploration.stages.length>0&&<label>查看阶段<select value={selectedStage?.id??''} onChange={e=>{setView(e.target.value);setMemberPage(0);setPreview(undefined);setBind(undefined)}}>{s.exploration.stages.map(v=><option key={v.id} value={v.id}>{v.title}{v.id===current?.id?' · 当前':''}</option>)}</select></label>}
   {selectedStage&&<article data-testid="e5-stage-detail" data-stage-id={selectedStage.id}>
    <h4>{selectedStage.title} · 版本 {selectedStage.revision}</h4><StageNumbers stage={selectedStage}/>
    <p>{selectedStage.status==='completed'?'已完成；保留历史结果，不能无声追加。':'真实已确认规划；尚未收录的候选不计入分子。'}</p>
    <details><summary>已确认成员与收录状态（{selectedStage.plannedCount} 项）</summary>{selectedStage.members?.slice(memberPage*20,(memberPage+1)*20).map(m=><div key={m.id} className="e5-member-row" data-stage-member-id={m.id}><div><strong>{m.title}</strong><p>{m.collected?'已收录':'规划内 · 未收录'} · {m.kind==='formal'?'正式知识':m.kind==='candidate'?'AI 候选来源':'手动规划范围'}{m.actualKnowledgeId?' · '+m.actualKnowledgeId:''}</p></div>
      {!m.collected&&m.kind==='manual'&&<div><label>绑定已收录知识<select value={bindChoices[m.id]??''} onChange={e=>setBindChoices(old=>({...old,[m.id]:e.target.value}))}><option value="">选择实际知识</option>{s.knowledgeRows.filter(k=>k.planetId===m.planetId).map(k=><option key={k.knowledgeId} value={k.knowledgeId}>{k.title}</option>)}</select></label><button type="button" disabled={!bindChoices[m.id]||busy} onClick={()=>void prepareBind(selectedStage,m)}>预览规划成员绑定</button></div>}</div>)}
      {!selectedStage.members&&selectedStage.memberIds.slice(memberPage*20,(memberPage+1)*20).map(id=><p key={id}>已确认成员 {id}</p>)}<div className="e5-actions"><button type="button" disabled={memberPage===0} onClick={()=>setMemberPage(p=>p-1)}>上一页成员</button><span>{selectedStage.plannedCount?memberPage*20+1:0}–{Math.min((memberPage+1)*20,selectedStage.plannedCount)} / {selectedStage.plannedCount}</span><button type="button" disabled={(memberPage+1)*20>=selectedStage.plannedCount} onClick={()=>setMemberPage(p=>p+1)}>下一页成员</button></div></details>
    <History stage={selectedStage}/>
   </article>}
   {!s.exploration.stages.length&&<p>尚无确认阶段。新增阶段的规划成员须经明确确认才计入探索范围。</p>}
  </div>
  <section className="e5-card"><h3>明确变更阶段规划</h3><fieldset disabled={busy}>
   <label>规划操作<select value={action} onChange={e=>{setAction(e.target.value as E5StageAction);setPreview(undefined)}}><option value="new-stage">创建另一个阶段</option><option value="add-current" disabled={!current||current.status==='completed'}>增加当前阶段范围</option><option value="activate" disabled={!selectedStage||selectedStage.id===current?.id}>将已选阶段设为当前</option></select></label>
   {action==='new-stage'&&<><label>新阶段名称<input value={title} maxLength={200} onChange={e=>{setTitle(e.target.value);setPreview(undefined)}}/></label><p>若已有当前阶段，创建新阶段不会替换或增加原阶段分母。</p></>}
   {action==='add-current'&&<p>只会将确认选择的计划成员明确加入当前阶段；不会因此收录或建立任何知识。</p>}
   {action==='activate'?<p>将查看中的 {selectedStage?.title??'阶段尚未选择'} 设为当前。不会重写已完成阶段历史。</p>:<>
    <label>搜索可选规划成员<input value={memberQuery} onChange={e=>setMemberQuery(e.target.value)}/></label><div className="e5-form-grid"><label>规划成员来源<select value={memberKind} onChange={e=>{setKind(e.target.value as 'formal'|'candidate'|'manual');setPlanet('')}}><option value="formal">已收录正式知识</option><option value="candidate">实际 AI 候选知识</option><option value="manual">手动规划（未收录）</option></select></label>
    {memberKind==='formal'?<label>正式知识<select value={knowledgeId} onChange={e=>setKnowledge(e.target.value)}><option value="">选择实际知识</option>{s.knowledgeRows.filter(k=>k.knowledgeId===knowledgeId||k.title.toLowerCase().includes(memberQuery.toLowerCase())).slice(0,200).map(k=><option key={k.knowledgeId} value={k.knowledgeId}>{k.title}</option>)}</select></label>:memberKind==='candidate'?<label>AI 候选知识<select value={candidateKey} onChange={e=>{setCandidate(e.target.value);setPlanet('')}}><option value="">选择实际候选</option>{s.candidateOptions.filter(c=>candidatesKey(c.graphId,c.candidateId)===candidateKey||c.title.toLowerCase().includes(memberQuery.toLowerCase())).slice(0,200).map(c=><option key={candidatesKey(c.graphId,c.candidateId)} value={candidatesKey(c.graphId,c.candidateId)}>{c.title}</option>)}</select></label>:<label>待规划知识名称<input value={manualTitle} maxLength={160} onChange={e=>setManual(e.target.value)}/></label>}</div>
    {memberKind!=='formal'&&<label>目标星球<select value={actualPlanet} onChange={e=>setPlanet(e.target.value)}><option value="">选择实际星球</option>{planets.map(p=><option key={p.planetId} value={p.planetId}>{p.title}</option>)}</select></label>}
    <div className="e5-actions"><button type="button" disabled={!chosen()||!!chosen()&&proposed.some(p=>p.key===chosen()?.key)||proposed.length>=10000} onClick={add}>加入规划草稿</button>{memberKind==="candidate"&&<button type="button" disabled={!actualPlanet||!batchCandidate.length||proposed.length+batchCandidate.filter(c=>!proposed.some(p=>p.key===c.key)).length>10000} onClick={()=>bulk(batchCandidate)}>加入目标星球全部可选候选（仅草稿）</button>}{memberKind==="formal"&&<button type="button" disabled={!s.knowledgeRows.length||proposed.length+s.knowledgeRows.filter(c=>!proposed.some(p=>p.key===knowledgeKey(c.knowledgeId))).length>10000} onClick={()=>bulk(s.knowledgeRows.map(k=>({key:knowledgeKey(k.knowledgeId),title:k.title,input:{kind:"formal",knowledgeId:k.knowledgeId}})))}>加入当前范围全部正式知识（仅草稿）</button>}</div>
    <p>待预览的成员 {proposed.length} 项；尚未计入任何阶段。{proposed.length>50?"以下仅展示前 50 项。":""}</p>{proposed.length>0&&<button type="button" onClick={()=>{setProposed([]);setPreview(undefined)}}>清空规划草稿</button>}{proposed.slice(0,50).map(p=><div className="e5-member-row" key={p.key}><span>{p.title} · {p.input.kind==='formal'?'实际正式知识':p.input.kind==='candidate'?'AI 候选':'手动计划'}</span><button type="button" onClick={()=>{setProposed(old=>old.filter(r=>r.key!==p.key));setPreview(undefined)}}>移除</button></div>)}
   </>}
   <button type="button" className="e5-primary" disabled={!valid} onClick={()=>void prepare()}>预览阶段变更</button>
  </fieldset></section>
  {preview&&<aside className="e5-preview" data-testid="e5-stage-preview"><h3>实际阶段变更预览（尚未生效）</h3>
   <p>原阶段范围：{preview.before?preview.before.collectedCount+' / '+preview.before.plannedCount+' · '+percent(preview.before.percent):'新增阶段，无原规划范围'}</p>
   <p>确认后的目标阶段：{preview.after.title} · {preview.after.collectedCount} / {preview.after.plannedCount} · {percent(preview.after.percent)}</p>
   <p>当前阶段：{name(s,preview.currentStageIdBefore)} → {preview.currentStageIdAfter===preview.after.id?preview.after.title:name(s,preview.currentStageIdAfter)}</p>
   {preview.currentStageIdBefore===preview.currentStageIdAfter&&preview.action==='new-stage'&&<p>原当前阶段及其探索度不改变。</p>}
   <div className="e5-actions"><button type="button" className="e5-primary" disabled={busy} onClick={()=>void confirm()}>确认阶段变更</button><button type="button" disabled={busy} onClick={()=>setPreview(undefined)}>取消预览</button></div></aside>}
  {bind&&<aside className="e5-preview" data-testid="e5-bind-preview"><h3>实际规划成员绑定预览</h3><p>只将已有正式知识绑定到已确认规划成员，不创建或核验知识。</p>{bind.after&&<StageNumbers stage={bind.after}/>}<div className="e5-actions"><button type="button" className="e5-primary" disabled={busy} onClick={()=>void commitBind()}>确认规划成员绑定</button><button type="button" disabled={busy} onClick={()=>setBind(undefined)}>取消预览</button></div></aside>}
  {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
 </section>
}