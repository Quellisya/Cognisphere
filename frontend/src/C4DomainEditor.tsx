import {useText} from './Display'
import {useEffect,useRef,useState} from 'react'
import type {Body} from './BodyEditor'
import {searchLibrary,readLibraryNote,type LibraryHit,type LibraryDetail} from './V2RLibraryClient'
import type {C4Draft,C4Evidence,C4Knowledge,C4Relation,C4VisualType} from './C4DomainClient'
import {C4PlanetPicker} from './C4PlanetPicker'
const names=(row:C4Knowledge,i:number)=>row.name||`知识 ${i+1}`
const key=()=>crypto.randomUUID()
export function C4DomainEditor({path,token,bodies,busy,initial,onPreview,onCancel}:{path:string;token:string;bodies:Body[];busy:boolean;initial:C4Draft;onPreview:(draft:C4Draft)=>void;onCancel:()=>void}){
 const t=useText()
 const [draft,setDraft]=useState(initial),[error,setError]=useState(''),[hits,setHits]=useState<LibraryHit[]>([]),[query,setQuery]=useState(''),[searching,setSearching]=useState(false)
 const [evidenceFor,setEvidenceFor]=useState<string>(),[source,setSource]=useState<LibraryDetail>(),[claim,setClaim]=useState(''),[conditions,setConditions]=useState(''),[loading,setLoading]=useState(false)
 const selectedQuote=useRef<HTMLTextAreaElement>(null),request=useRef<AbortController|undefined>(undefined)
 useEffect(()=>()=>request.current?.abort(),[])
 const galaxies=bodies.filter(b=>b.kind==='星系'),planets=bodies.filter(b=>b.kind==='天体'&&b.parent===draft.galaxyId&&b.celestial!=='卫星')
 const update=<K extends keyof C4Draft>(attr:K,value:C4Draft[K])=>setDraft(old=>({...old,[attr]:value}))
 function selectGalaxy(id:string){const b=galaxies.find(g=>g.id===id);setDraft(old=>({...old,galaxyId:id||undefined,galaxyName:b?.name||old.galaxyName,planetId:undefined}))}
 function selectPlanet(id:string){const b=planets.find(p=>p.id===id) as (Body&{visualType?:C4VisualType})|undefined;setDraft(old=>({...old,planetId:id||undefined,planetName:b?.name||old.planetName,visualType:b?b.visualType??'temperate-coast':old.visualType}))}
 function editKnowledge(id:string,change:Partial<C4Knowledge>){setDraft(old=>({...old,knowledge:old.knowledge.map(row=>row.id===id?{...row,...change}:row)}))}
 function editRelation(id:string,change:Partial<C4Relation>){setDraft(old=>({...old,relations:old.relations.map(row=>row.id===id?{...row,...change}:row)}))}
 function removeKnowledge(id:string){setDraft(old=>({...old,knowledge:old.knowledge.filter(row=>row.id!==id)}));setError(t('移除候选后，请检查依赖或关联端点是否仍有效；不会代替你改选正式对象。'))}
 async function find(){request.current?.abort();const ctl=new AbortController();request.current=ctl;setSearching(true);setError('');try{const result=await searchLibrary(path,query,undefined,ctl.signal,token);if(!ctl.signal.aborted){setHits(prev=>{const all=new Map([...prev,...result.results].map(n=>[n.noteId,n]));return [...all.values()]})}}catch(e){if(!ctl.signal.aborted)setError(e instanceof Error?e.message:t('检索失败'))}finally{if(!ctl.signal.aborted)setSearching(false)}}
 async function openSource(id:string){request.current?.abort();setSource(undefined);if(!id)return;const ctl=new AbortController();request.current=ctl;setLoading(true);setError('');try{const v=await readLibraryNote(path,id,ctl.signal);if(!ctl.signal.aborted)setSource(v)}catch(e){if(!ctl.signal.aborted)setError(e instanceof Error?e.message:t('无法读取原文。'))}finally{if(!ctl.signal.aborted)setLoading(false)}}
 function saveEvidence(){const box=selectedQuote.current;if(!source||!box||!evidenceFor||box.selectionEnd<=box.selectionStart||!claim.trim()||!conditions.trim())return setError(t('请选中原文确切片段，并写明结论与适用条件。'));const quote=source.note.body.slice(box.selectionStart,box.selectionEnd), length=Array.from(quote).length;if(length>1000||!quote.trim())return setError(t('请选择 1–1000 字的实际原文。'));const evidence:C4Evidence={noteId:source.resolvedId,sourceVersion:source.note.expected_version,offset:Array.from(source.note.body.slice(0,box.selectionStart)).length,length,claim:claim.trim(),conditions:conditions.trim()};editRelation(evidenceFor,{evidence});setEvidenceFor(undefined);setSource(undefined);setClaim('');setConditions('');setError('')}
 const candidates=[...draft.knowledge.map((k,i)=>[k.id,names(k,i)] as const),...hits.map(n=>[n.noteId,n.title+' · '+n.noteId.slice(0,8)] as const)]
 function submit(){
  if(!draft.galaxyName.trim()||!draft.planetName.trim()||draft.knowledge.some(k=>!k.name.trim()))return setError(t('请明确星系、星球以及每个候选知识的名称。'))
  const originalIds=new Set(initial.knowledge.map(k=>k.id)),oldEndpoints=initial.relations.flatMap(r=>[r.source,r.target]).filter(id=>!originalIds.has(id))
  const ids=new Set([...candidates.map(x=>x[0]),...oldEndpoints]);for(const row of draft.relations)if(!row.source||!row.target||row.source===row.target||!ids.has(row.source)||!ids.has(row.target))return setError(t('关联需要两个不同且可识别的端点，请核对已移除项目。'))
  if(draft.knowledge.some(k=>(k.dependsOn??[]).some(dep=>!ids.has(dep))))return setError(t('候选依赖含未定义项目，请先修订。'))
  setError('');onPreview({...draft,title:draft.title?.trim()||draft.planetName,galaxyName:draft.galaxyName.trim(),planetName:draft.planetName.trim(),knowledge:draft.knowledge.map(k=>({...k,name:k.name.trim()}))})
 }
 return <form className="c4-compose" data-c4-domain-form aria-label={t("建星与建域方案")} onSubmit={e=>{e.preventDefault();submit()}}>
  <h3>{t("共同确定建设内容")}</h3><p>{t("先澄清定义、范围和路线，再确认实际星系归属、环境及知识候选。普通发送或修改草稿不会写入星图。")}</p>
  <fieldset className="c4-fields" disabled={busy}><legend>{t("操作范围")}</legend>
   <p>{t("下一步可直接勾选想收录的知识；不勾选则只建立星球。")}</p>
   <label>{t("方案主题")}<input value={draft.title??''} maxLength={120} onChange={e=>update('title',e.target.value)}/></label>
   <label>{t("定义")}<input value={draft.definition??''} maxLength={500} onChange={e=>update('definition',e.target.value)}/></label>
   <label>{t("覆盖范围")}<input value={draft.scope??''} maxLength={500} onChange={e=>update('scope',e.target.value)}/></label>
   <label>{t("学习路线")}<textarea rows={2} value={draft.route??''} maxLength={1000} onChange={e=>update('route',e.target.value)}/></label>
   <label>{t("选择已有星系")}<select value={draft.galaxyId??''} onChange={e=>selectGalaxy(e.target.value)}><option value="">{t("根据名称检索或新建")}</option>{galaxies.map(g=><option key={g.id} value={g.id}>{g.name} · {g.id.slice(0,8)}</option>)}</select></label>
   <label>{t("星系名称")}<input value={draft.galaxyName} disabled={!!draft.galaxyId} maxLength={80} onChange={e=>update('galaxyName',e.target.value)}/></label>
   <label>{t("选择已有星球")}<select value={draft.planetId??''} onChange={e=>selectPlanet(e.target.value)}><option value="">{t("根据名称检索或新建")}</option>{planets.map(p=><option key={p.id} value={p.id}>{p.name} · {p.id.slice(0,8)}</option>)}</select></label>
   <label>{t("星球名称")}<input value={draft.planetName} disabled={!!draft.planetId} maxLength={80} onChange={e=>update('planetName',e.target.value)}/></label>
  </fieldset>
  <C4PlanetPicker value={draft.visualType??'temperate-coast'} onChange={type=>update('visualType',type)} disabled={busy||!!draft.planetId}/>{draft.planetId&&<p>{t("复用已有星球保留原环境配方；明确迁移将在后续阶段独立审批。")}</p>}
  <section className="c4-fields" aria-label={t("知识候选草稿")}><h4>{t("知识候选")}</h4><p>{t("勾选及正式收录在下一步实际审批中进行。")}</p>
   <details><summary>{t("检索可复用的已有笔记")}</summary><label>{t("已有知识关键词")}<input type="search" value={query} onChange={e=>setQuery(e.target.value)}/></label><button type="button" disabled={busy||searching} onClick={()=>void find()}>{t("检索已有知识")}</button></details>
   {draft.knowledge.map((row,i)=><fieldset key={row.id} className="c4-fields c4-draft-row" data-c4-draft-id={row.id} disabled={busy}><legend>{t("第 {n} 项").replace("{n}",String(i+1))}</legend>
    <label>{t("第 {n} 项知识名称").replace("{n}",String(i+1))}<input maxLength={80} value={row.name} onChange={e=>editKnowledge(row.id,{name:e.target.value})}/></label>
    <label>{t("第 {n} 项知识说明").replace("{n}",String(i+1))}<input maxLength={500} value={row.definition??''} onChange={e=>editKnowledge(row.id,{definition:e.target.value})}/></label>
    <label>{t("第 {n} 项复用原笔记").replace("{n}",String(i+1))}<select value={row.noteId??''} onChange={e=>editKnowledge(row.id,{noteId:e.target.value||undefined})}><option value="">{t("按名称核对，不猜测同名对象")}</option>{hits.map(n=><option key={n.noteId} value={n.noteId}>{n.title} · {n.source||t("未注明来源")} · {n.noteId.slice(0,8)}</option>)}{row.noteId&&!hits.some(n=>n.noteId===row.noteId)&&<option value={row.noteId}>{t("已指定原笔记")+" "}{row.noteId.slice(0,8)}</option>}</select></label>
    {draft.knowledge.length>1&&<details><summary>{t("依赖的其他候选")}</summary>{draft.knowledge.filter(k=>k.id!==row.id).map(k=><label key={k.id}><input type="checkbox" checked={row.dependsOn?.includes(k.id)??false} onChange={e=>editKnowledge(row.id,{dependsOn:e.target.checked?[...row.dependsOn??[],k.id]:(row.dependsOn??[]).filter(id=>id!==k.id)})}/>{k.name||t("未命名")}</label>)}</details>}
    <button type="button" onClick={()=>removeKnowledge(row.id)}>{t("移除此候选")}</button></fieldset>)}
   <button type="button" disabled={busy||draft.knowledge.length>=100} onClick={()=>update('knowledge',[...draft.knowledge,{id:key(),name:'',definition:'',dependsOn:[]}])}>{t("添加知识项")}</button>
  </section>
  <details className="c4-fields" open={draft.relations.length?true:undefined}><summary>{t("关联候选（")}{draft.relations.length}{t("）")}</summary><p>{t("没有原始证据的关系仍为候选待证；不能因共同出现就写成正式航道。")}</p>
   {draft.relations.map((row,i)=><fieldset className="c4-fields" key={row.id} disabled={busy}><legend>{t("关联 {n}").replace("{n}",String(i+1))}</legend>
    <label>{t("关联 {n}").replace("{n}",String(i+1))}{" "+t("起点")}<select value={row.source} onChange={e=>editRelation(row.id,{source:e.target.value})}><option value="">{t("选择候选或已有知识")}</option>{candidates.map(([id,name])=><option key={id} value={id}>{name}</option>)}{row.source&&!candidates.some(([id])=>id===row.source)&&<option value={row.source}>{t("已指定端点")+" "}{row.source.slice(0,8)}</option>}</select></label>
    <label>{t("关联 {n}").replace("{n}",String(i+1))}{" "+t("终点")}<select value={row.target} onChange={e=>editRelation(row.id,{target:e.target.value})}><option value="">{t("选择候选或已有知识")}</option>{candidates.map(([id,name])=><option key={id} value={id}>{name}</option>)}{row.target&&!candidates.some(([id])=>id===row.target)&&<option value={row.target}>{t("已指定端点")+" "}{row.target.slice(0,8)}</option>}</select></label>
    <label>{t("关联 {n}").replace("{n}",String(i+1))}{" "+t("类型")}<select value={row.kind} onChange={e=>editRelation(row.id,{kind:e.target.value as C4Relation['kind']})}>{['依赖','应用','对比'].map(k=><option key={k} value={k}>{t(k)}</option>)}</select></label>
    {row.evidence&&<small>{t("已登记原文位置")+" "}{row.evidence.offset}{" "+t("· 版本")+" "}{row.evidence.sourceVersion.slice(0,10)}</small>}
    <button type="button" onClick={()=>{setEvidenceFor(row.id);setSource(undefined);setClaim('');setConditions('')}}>{t("选择原始依据")}</button>
    {evidenceFor===row.id&&<section><p>{t("使用上面已检索的本地原件。")}</p><label>{t("原始依据笔记")}<select onChange={e=>void openSource(e.target.value)} value={source?.note.id??''}><option value="">{t("选择笔记")}</option>{hits.map(n=><option key={n.noteId} value={n.noteId}>{n.title} · {n.noteId.slice(0,8)}</option>)}</select></label>{loading&&<p role="status">{t("正在读取原文…")}</p>}{source&&<label>{t("选择确切原文片段")}<textarea ref={selectedQuote} readOnly value={source.note.body} rows={5}/></label>}<label>{t("对应结论")}<input value={claim} maxLength={500} onChange={e=>setClaim(e.target.value)}/></label><label>{t("适用条件")}<input value={conditions} maxLength={500} onChange={e=>setConditions(e.target.value)}/></label><button type="button" onClick={saveEvidence}>{t("采用此依据候选")}</button><button type="button" onClick={()=>setEvidenceFor(undefined)}>{t("暂不登记")}</button></section>}
    <button type="button" onClick={()=>update('relations',draft.relations.filter(r=>r.id!==row.id))}>{t("移除此关联候选")}</button>
   </fieldset>)}
   <button type="button" disabled={busy||draft.relations.length>=100} onClick={()=>update('relations',[...draft.relations,{id:key(),source:'',target:'',kind:'依赖'}])}>{t("添加关联候选")}</button>
  </details>
  {error&&<p role="alert">{error}</p>}
  <div className="c4-actions"><button type="submit" className="cg-primary" disabled={busy}>{t("生成建域预览")}</button><button type="button" onClick={onCancel} disabled={busy}>{t("取消起草")}</button></div>
 </form>
}
