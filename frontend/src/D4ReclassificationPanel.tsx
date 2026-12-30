import {useEffect,useMemo,useRef,useState} from 'react'
import {readNavigation,type NavigationSnapshot} from './V2RNavigationClient'
import type {Body} from './BodyEditor'
import {archivedBodyIds} from './V2RActiveCelestials'
import {visualTypes,type C4VisualType} from './C4DomainClient'
import {planetTypeLabel} from './C4PlanetPicker'
import {F1LifecycleImpact} from './F1LifecycleImpact'
import {
 D4Error,readD4History,previewD4Classification,confirmD4Classification,previewD4Environment,confirmD4Environment,
 previewD4Appearance,confirmD4Appearance,cancelD4Preview,
 type D4Access,type D4Mode,type D4Tab,type D4ReclassificationTarget,type D4History,type D4Receipt,
 type D4ClassificationRequest,type D4ClassificationPreview,type D4EnvironmentRequest,type D4EnvironmentPreview,
 type D4AppearanceRequest,type D4AppearancePreview
} from './D4ReclassificationClient'
import './d2-maintenance.css'
import './d4-reclassification.css'

export type D4ReclassificationProps={path:string;token:string;workspaceIdentity:string;bodies:Body[];target?:D4ReclassificationTarget
 visible?:boolean;refreshRevision?:number;onApplied?:(receipt:D4Receipt)=>void;onLocateHistory?:(historyId:string,target:'origin'|'current')=>void}
type Prepared={kind:'classification';request:D4ClassificationRequest;preview:D4ClassificationPreview}|
 {kind:'environment';request:D4EnvironmentRequest;preview:D4EnvironmentPreview}|
 {kind:'appearance';request:D4AppearanceRequest;preview:D4AppearancePreview}
const modeLabel:Record<D4Mode,string>={move:'迁移已有知识',split:'拆分知识归属组',merge:'合并知识归属组'}
const tabLabels:Record<D4Tab,string>={classification:'归类与迁移',environment:'行星配方',appearance:'外观历史',history:'原址导航'}
const impactLabels={notes:'原始笔记',references:'共享引用',relationships:'既有关系',plans:'学习计划',projects:'项目与任务',evidence:'学习核验',relationshipEvidence:'关系证据'} as const
const position=(v:{x:number;z:number}|undefined|null)=>v?('X '+v.x+' / Z '+v.z):'尚无位置'
const visual=(v:C4VisualType|null|undefined)=>v?planetTypeLabel(v):'旧版未记录配方'
const safeText=(value:unknown):string=>{
 if(typeof value==='string')return value
 if(value&&typeof value==='object'){
  const item=value as Record<string,unknown>
  return ['noteId','plotId','relationId','id','taskId','entityId','portId','planetId','name','kind','reason','source','difficulty'].flatMap(k=>typeof item[k]==='string'?[String(item[k])]:[]).join(' · ')
 }
 return ''
}
const fail=(e:unknown)=>e instanceof D4Error&&e.status===409?'当前预览已变化或不再有效，请重新检查影响。'+e.message:e instanceof Error?e.message:'未取得实际回执。'
const key=()=>globalThis.crypto?.randomUUID?.()??('d4-'+Date.now()+'-'+Math.random())
export function D4ReclassificationPanel(props:D4ReclassificationProps){
 return <Instance key={JSON.stringify([props.path,props.workspaceIdentity])} {...props}/>
}
function Instance({path,token,bodies,target,visible=true,refreshRevision=0,onApplied,onLocateHistory}:D4ReclassificationProps){
 const [tab,setTab]=useState<D4Tab>(target?.tab??'classification'),[snapshot,setSnapshot]=useState<NavigationSnapshot>(),[history,setHistory]=useState<D4History>()
 const [loading,setLoading]=useState(true),[readFresh,setReadFresh]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(''),[refresh,bump]=useState(0)
 const [mode,setMode]=useState<D4Mode>('move'),[sourceFilter,setSourceFilter]=useState(target?.planetId??''),[query,setQuery]=useState(''),[offset,setOffset]=useState(0)
 const [selected,setSelected]=useState<string[]>(target?.plotId?[target.plotId]:[]),[destination,setDestination]=useState(''),[reason,setReason]=useState('')
 const [x,setX]=useState(''),[z,setZ]=useState(''),[galaxy,setGalaxy]=useState(''),[newName,setNewName]=useState(''),[newType,setNewType]=useState<C4VisualType>('temperate-coast')
 const [envPlanet,setEnvPlanet]=useState(target?.planetId??''),[envType,setEnvType]=useState<C4VisualType|''>(''),[restoreEnv,setRestoreEnv]=useState(''),[seed,setSeed]=useState('')
 const [artSeq,setArtSeq]=useState(''),[artSide,setArtSide]=useState<'before'|'after'>('before'),[historyOffset,setHistoryOffset]=useState(0)
 const [prepared,setPrepared]=useState<Prepared>(),[dirty,setDirty]=useState(false)
 const action=useRef<AbortController|null>(null),read=useRef<AbortController|null>(null),targetSeen=useRef<string>('')
 const visibleRef=useRef(visible);visibleRef.current=visible
 const active=useMemo(()=>archivedBodyIds(bodies),[bodies])
 const galaxies=bodies.filter(b=>b.kind==='星系'&&!active.has(b.id))
 const planets=snapshot?.planets??[]
 const names=new Map(bodies.map(b=>[b.id,b.name]))
 const title=(id:string)=>names.get(id)||(snapshot?.planets.find(p=>p.id===id)?.name??id)
 const plotMap=new Map(snapshot?.plots.map(p=>[p.id,p])??[])
 const selectedPlots=selected.map(id=>plotMap.get(id)).filter(p=>!!p)
 const eligible=(snapshot?.plots??[]).filter(p=>(!sourceFilter||p.planetId===sourceFilter)&&(!query.trim()||p.name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())||p.id.includes(query.trim())))
 const sourceCount=new Set(selectedPlots.map(p=>p?.planetId)).size
 const targets=planets.filter(p=>!active.has(p.id))
 const envBody=bodies.find(b=>b.id===envPlanet)
 const envHistory=history?.environmentHistory.filter(h=>h.planetId===envPlanet)??[]
 const artHistory=history?.appearanceHistory.filter(h=>!target?.plotId||h.plotId===target.plotId)??[]
 const artRecord=artHistory.find(h=>String(h.historySeq)===artSeq)
 const coordinates=x.trim()!==''||z.trim()!==''
 const coordinateValid=!coordinates||(selected.length===1&&x.trim()!==''&&z.trim()!==''&&Number.isSafeInteger(Number(x))&&Number.isSafeInteger(Number(z)))
 const classificationValid=!!selected.length&&selected.length<=500&&selectedPlots.length===selected.length&&!!destination&&
  (mode!=='split'||sourceCount===1)&&(destination!=='new'||mode==='split'&&!!galaxy&&newName.trim().length>0)&&coordinateValid&&!!reason.trim()
 const envValid=!!envPlanet&&!!envBody&&!!reason.trim()&&(!!restoreEnv||!!envType)&&
  (restoreEnv?seed.trim()==='':seed.trim()===''||Number.isSafeInteger(Number(seed))&&Number(seed)>=0&&Number(seed)<=4294967295)
 const artValid=!!artRecord&&!!reason.trim()
 const locked=!visible||loading||!readFresh||!!busy||!snapshot||!history
 const access:D4Access={path,token}
 useEffect(()=>{
  if(!visible)return
  const controller=new AbortController();read.current?.abort();read.current=controller;setLoading(true);setReadFresh(false);setError('')
  Promise.all([readNavigation(path,controller.signal),readD4History({...access,signal:controller.signal})]).then(([nav,h])=>{
   if(controller.signal.aborted)return
   setSnapshot(nav);setHistory(h);setReadFresh(true)
   const marker=JSON.stringify(target??{})
   if(targetSeen.current!==marker){
    targetSeen.current=marker
    if(target?.tab)setTab(target.tab)
    if(target?.planetId){setSourceFilter(target.planetId);setEnvPlanet(target.planetId)}
    const plot=nav.plots.find(p=>p.id===target?.plotId)??nav.plots.find(p=>p.noteId===target?.noteId||p.sourceNoteId===target?.noteId)
    if(plot){setSelected([plot.id]);setSourceFilter(plot.planetId);setEnvPlanet(plot.planetId)}
   }
  }).catch(e=>{if(!controller.signal.aborted)setError(fail(e))}).finally(()=>{if(!controller.signal.aborted)setLoading(false)})
  return()=>controller.abort()
 },[path,token,visible,refresh,refreshRevision,target?.planetId,target?.plotId,target?.noteId,target?.tab])
 useEffect(()=>()=>{action.current?.abort();read.current?.abort()},[])
 function changed(fn:()=>void){fn();setDirty(!!prepared);setNotice('')}
 function toggle(id:string){changed(()=>setSelected(old=>old.includes(id)?old.filter(x=>x!==id):old.length<500?[...old,id]:old))}
 async function run(label:string,operation:(ctx:D4Access)=>Promise<void>){
  if(locked||action.current)return
  const c=new AbortController();action.current=c;setBusy(label);setError('')
  try{await operation({...access,signal:c.signal})}catch(e){if(!c.signal.aborted){setError(fail(e));if(e instanceof D4Error&&e.status===409)setDirty(true)}}
  finally{if(action.current===c)action.current=null;if(!c.signal.aborted)setBusy('')}
 }
 async function clearPreview(ctx:D4Access){
  if(!prepared)return
  await cancelD4Preview(ctx,prepared.request.requestKey,prepared.preview.previewToken)
  if(!ctx.signal?.aborted){setPrepared(undefined);setDirty(false)}
 }
 function askClassification(){
  if(!classificationValid)return
  const request:D4ClassificationRequest={mode,reason:reason.trim(),requestKey:key(),
   moves:selected.map(plotId=>({plotId,targetPlanetId:destination,...(coordinates?{targetX:Number(x),targetZ:Number(z)}:{})})),
   ...(destination==='new'?{newPlanet:{galaxyId:galaxy,name:newName.trim(),visualType:newType}}:{})}
  void run('生成归类预览',async ctx=>{await clearPreview(ctx);const preview=await previewD4Classification(ctx,request)
   if(!ctx.signal?.aborted){setPrepared({kind:'classification',request,preview});setDirty(false);setNotice('已读取实际影响，此时没有迁移或新增知识。')}})
 }
 function askEnvironment(){
  if(!envValid)return
  const request:D4EnvironmentRequest={planetId:envPlanet,reason:reason.trim(),requestKey:key(),
   ...(restoreEnv?{restoreChangeId:restoreEnv}:{targetVisualType:envType as C4VisualType,...(seed.trim()?{seed:Number(seed)}:{})})}
  void run('核查环境和历史地址',async ctx=>{await clearPreview(ctx);const preview=await previewD4Environment(ctx,request)
   if(!ctx.signal?.aborted){setPrepared({kind:'environment',request,preview});setDirty(false);setNotice('仅配方预览，没有改动行星、地块或历史地址。')}})
 }
 function askAppearance(){
  if(!artRecord||!artValid)return
  const request:D4AppearanceRequest={plotId:artRecord.plotId,historySeq:artRecord.historySeq,version:artSide,reason:reason.trim(),requestKey:key()}
  void run('核查历史外观',async ctx=>{await clearPreview(ctx);const preview=await previewD4Appearance(ctx,request)
   if(!ctx.signal?.aborted){setPrepared({kind:'appearance',request,preview});setDirty(false);setNotice('外观预览不改变知识状态或原坐标。')}})
 }
 function cancel(){if(prepared)void run('取消预览',async ctx=>{await clearPreview(ctx);if(!ctx.signal?.aborted)setNotice('已取消此预览，没有提交业务变更。')})}
 function confirm(){
  if(!prepared||dirty||prepared.preview.blocking.length||prepared.kind!==tab)return
  const actual=prepared
  void run('提交已确认方案',async ctx=>{
   const token=actual.preview.previewToken
   const receipt=actual.kind==='classification'?await confirmD4Classification(ctx,actual.request,token,actual.preview.impactRevision):actual.kind==='environment'?await confirmD4Environment(ctx,actual.request,token):await confirmD4Appearance(ctx,actual.request,token)
   if(ctx.signal?.aborted)return
   setPrepared(undefined);setDirty(false);setNotice('已取得正式回执 '+receipt.changeId+'。原文、学习记录及历史地址按已确认方案保留。')
   onApplied?.(receipt);bump(n=>n+1)
  })
 }
 const shown=prepared?.kind===tab?prepared:undefined
 const historySlice=history?.ports.slice(historyOffset,historyOffset+24)??[]
 return <section className="d2-maintenance d4-maintenance" data-testid="v2r-d4-reclassification" aria-label="归类、迁移与历史">
  <header className="d2-hero"><small>COGNITION CORE · RECLASSIFICATION</small><h2>归类、迁移与历史</h2>
   <p>原始笔记、稳定知识 ID、核验与学习历史不会因归类拆合而合并或复制。原址导航只是历史来路，不成为正式知识航道。</p></header>
  <nav className="d2-tabs" aria-label="归类与历史操作">{Object.entries(tabLabels).map(([key,label])=><button type="button" key={key} aria-pressed={key===tab} disabled={!!busy} onClick={()=>setTab(key as D4Tab)}>{label}</button>)}</nav>
  {loading&&<p role="status">正在读取当前星球、真实知识地块及历史记录…</p>}
  {error&&<p role="alert" className="d2-error">{error}<button type="button" onClick={()=>bump(n=>n+1)} disabled={!!busy}>重新读取</button></p>}
  {busy&&<p role="status">正在{busy}…</p>}{notice&&<p role="status" data-d4-notice>{notice}</p>}
  {tab==='classification'&&snapshot&&<section className="d2-section">
   <h3>选择归类方案</h3>
   <label>操作类型<select value={mode} disabled={locked} onChange={e=>changed(()=>{const v=e.currentTarget.value as D4Mode;setMode(v);if(v!=='split'&&destination==='new')setDestination('')})}>{Object.entries(modeLabel).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
   <p className="d2-muted">{mode==='split'?'拆分仅改变选中地块的主归属，可选择同一个源星球的部分知识。':mode==='merge'?'将所选地块迁入同一目标星球。旧星球、笔记及原址历史保留，不吞并笔记身份。':'迁移真实知识地块，默认尽量保留原有坐标；冲突应先预览。'}</p>
   <div className="d2-two"><label>来源星球筛选<select value={sourceFilter} disabled={locked} onChange={e=>{setSourceFilter(e.currentTarget.value);setOffset(0)}}><option value="">所有活跃星球</option>{targets.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
   <label>搜索待迁移地块<input type="search" value={query} disabled={locked} onChange={e=>{setQuery(e.currentTarget.value);setOffset(0)}} placeholder="知识名称或地块 ID"/></label></div>
   <small>匹配 {eligible.length} 项 · 已选择 {selected.length} 个真实地块（上限 500）</small>
   <ul className="d2-list d4-plot-list">{eligible.slice(offset,offset+30).map(p=><li key={p.id} data-d4-plot-id={p.id}><label className="d2-check"><input type="checkbox" checked={selected.includes(p.id)} disabled={locked||!selected.includes(p.id)&&selected.length>=500} onChange={()=>toggle(p.id)}/><span><strong>{p.name}</strong><small>{title(p.planetId)} · {position(p)}</small></span></label></li>)}</ul>
   {eligible.length>30&&<div className="d2-actions"><button type="button" disabled={offset===0} onClick={()=>setOffset(n=>Math.max(0,n-30))}>上一页地块</button><button type="button" disabled={offset+30>=eligible.length} onClick={()=>setOffset(n=>n+30)}>下一页地块</button></div>}
   {!!selected.length&&<details><summary>已选真实地块（{selected.length}）</summary><ul>{selected.map(id=><li key={id}>{plotMap.get(id)?.name??'当前地块不可读取'} · {id}<button type="button" disabled={locked} onClick={()=>toggle(id)}>移除选择</button></li>)}</ul></details>}
   {mode==='split'&&sourceCount>1&&<p role="alert">拆分需选自同一源星球。</p>}
   <label>目标星球<select value={destination} disabled={locked} onChange={e=>changed(()=>setDestination(e.currentTarget.value))}><option value="">选择真实目标</option>{targets.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}{mode==='split'&&<option value="new">拆分为新行星</option>}</select></label>
   {destination==='new'&&<><label>所属星系<select value={galaxy} disabled={locked} onChange={e=>changed(()=>setGalaxy(e.currentTarget.value))}><option value="">选择目标星系</option>{galaxies.map(g=><option key={g.id} value={g.id}>{g.name}</option>)}</select></label>
   <label>新行星名称<input maxLength={80} value={newName} disabled={locked} onChange={e=>changed(()=>setNewName(e.currentTarget.value))}/></label>
   <label>新行星环境<select value={newType} disabled={locked} onChange={e=>changed(()=>setNewType(e.currentTarget.value as C4VisualType))}>{visualTypes.map(type=><option key={type} value={type}>{planetTypeLabel(type)}</option>)}</select></label></>}
   <details><summary>手动指定坐标（仅单地块）</summary><p>不填写时优先保留旧坐标；显式坐标与地貌冲突会阻止提交。</p>
    <div className="d2-two"><label>目标 X<input type="number" step={1} value={x} disabled={locked||selected.length!==1} onChange={e=>changed(()=>setX(e.currentTarget.value))}/></label>
     <label>目标 Z<input type="number" step={1} value={z} disabled={locked||selected.length!==1} onChange={e=>changed(()=>setZ(e.currentTarget.value))}/></label></div></details>
   <label>归类原因<textarea maxLength={500} value={reason} disabled={locked} onChange={e=>changed(()=>setReason(e.currentTarget.value))}/></label>
   <button type="button" className="cg-primary" disabled={locked||!classificationValid} onClick={askClassification}>预览重新归类</button>
  </section>}
  {tab==='environment'&&snapshot&&<section className="d2-section"><h3>行星配方显式调整</h3><p className="d2-muted">新增知识、改名及学习成长不会改变自然环境。修改配方前核查真实地块和原址港口；未知地貌安全无法证明时阻止应用。</p>
   <label>行星<select value={envPlanet} disabled={locked} onChange={e=>changed(()=>{setEnvPlanet(e.currentTarget.value);setRestoreEnv('')})}><option value="">选择现有行星</option>{targets.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
   {envBody&&<p>当前 · {visual(envBody.environmentRecipe?.visualType??envBody.visualType)} · 种子 {envBody.environmentRecipe?.seed??'未记录'}</p>}
   <label>恢复历史配方<select value={restoreEnv} disabled={locked} onChange={e=>changed(()=>{setRestoreEnv(e.currentTarget.value);if(e.currentTarget.value){setEnvType('');setSeed('')}})}><option value="">不恢复，选择新类型</option>{envHistory.map(h=><option key={h.changeId} value={h.changeId}>{h.at} · {visual(h.before.visualType)} · {h.before.recipe?.seed??'无旧种子'}</option>)}</select></label>
   {!restoreEnv&&<><label>新环境类型<select value={envType} disabled={locked} onChange={e=>changed(()=>setEnvType(e.currentTarget.value as C4VisualType))}><option value="">选择新配方</option>{visualTypes.map(type=><option key={type} value={type}>{planetTypeLabel(type)}</option>)}</select></label>
   <label>指定种子（可选）<input type="number" min={0} max={4294967295} step={1} value={seed} disabled={locked} onChange={e=>changed(()=>setSeed(e.currentTarget.value))}/></label></>}
   <label>调整原因<textarea maxLength={500} value={reason} disabled={locked} onChange={e=>changed(()=>setReason(e.currentTarget.value))}/></label>
   <button type="button" className="cg-primary" disabled={locked||!envValid} onClick={askEnvironment}>预览行星配方</button>
  </section>}
  {tab==='appearance'&&history&&<section className="d2-section"><h3>恢复历史建筑造型</h3><p className="d2-muted">只恢复真实记录中的样式与比例。普通外观编辑仍在知识地块操作中；不会改变知识、学习进度或位置。</p>
   <label>历史外观记录<select value={artSeq} disabled={locked} onChange={e=>changed(()=>setArtSeq(e.currentTarget.value))}><option value="">选择历史版本</option>{artHistory.map(h=><option key={h.historySeq} value={h.historySeq}>{plotMap.get(h.plotId)?.name??h.plotId} · {h.at} · {h.before.style} → {h.after.style}</option>)}</select></label>
   {!artHistory.length&&<p>尚无可恢复的实际外观历史。</p>}
   {artRecord&&<><p>{artRecord.before.style} / {artRecord.before.scale} → {artRecord.after.style} / {artRecord.after.scale}</p>
    <label>目标版本<select value={artSide} disabled={locked} onChange={e=>changed(()=>setArtSide(e.currentTarget.value as 'before'|'after'))}><option value="before">恢复变更前外观</option><option value="after">恢复变更后外观</option></select></label></>}
   <label>恢复原因<textarea maxLength={500} value={reason} disabled={locked} onChange={e=>changed(()=>setReason(e.currentTarget.value))}/></label>
   <button type="button" className="cg-primary" disabled={locked||!artValid} onClick={askAppearance}>预览恢复历史外观</button>
  </section>}
  {shown&&<section className="d2-section" data-d4-preview-kind={shown.kind} aria-label="实际变更预览"><h3>实际影响 · 尚未提交</h3>
   {shown.kind==='classification'&&<>
    {shown.preview.newPlanet&&<p>拟建行星 {shown.preview.newPlanet.name} · {visual(shown.preview.newPlanet.visualType)}</p>}
    <ul className="d2-list">{shown.preview.migrations.map(m=><li key={m.plotId} data-d4-migration-plot={m.plotId}>
      <strong>{m.name}</strong><small>知识 ID {m.knowledgeId} · 地块 ID {m.plotId} · 原文 ID {m.noteId}</small>
      <dl className="d2-detail"><div><dt>原址</dt><dd>{title(m.fromPlanetId)} · {position(m.oldPosition)}</dd></div><div><dt>新址</dt><dd>{shown.preview.newPlanet?.id===m.toPlanetId?shown.preview.newPlanet.name:title(m.toPlanetId)} · {position(m.position)}</dd></div></dl>
      <small>{m.positionChanged?'实际位置有调整，确认后保留原址历史。':'保留原坐标。'} 课程与原文身份不复制。</small></li>)}</ul>
    <details open><summary>受影响记录（原始数据与历史保留）</summary><dl className="d2-metrics d4-impact">{Object.entries(impactLabels).map(([id,label])=><div key={id}><dt>{label}</dt><dd>{shown.preview.impact[id as keyof typeof impactLabels]?.length??'未报告'}</dd></div>)}</dl>
    {Object.entries(impactLabels).map(([id,label])=>{const items=shown.preview.impact[id as keyof typeof impactLabels];return !!items?.length&&<details key={id}><summary>{label} · {items.length} 项</summary><ul>{items.map((item,i)=><li key={i}>{safeText(item)||'已记录对象，未展开原文'}</li>)}</ul></details>})}</details>
    <F1LifecycleImpact impact={shown.preview.impact.learningImpact}/>
    {!!shown.preview.addsSharedReferences?.length&&<p>将保留共享来源另外登记 {shown.preview.addsSharedReferences.length} 个原文引用，不增加正式知识关系。</p>}
   </>}
   {shown.kind==='environment'&&<><dl className="d2-detail"><div><dt>当前配方</dt><dd>{visual(shown.preview.before.visualType)} · 种子 {shown.preview.before.recipe?.seed??'未记录'}</dd></div>
    <div><dt>目标配方</dt><dd>{visual(shown.preview.after.visualType)} · 种子 {shown.preview.after.recipe?.seed??'未记录'}</dd></div></dl>
    <p>保持 {shown.preview.positions.length} 个实际地块坐标及 {shown.preview.portPositions?.length??'未报告'} 个原址位置。</p>
    <details><summary>坐标与历史港口</summary><ul>{shown.preview.positions.map(p=><li key={p.plotId}>{p.plotId} · {position(p)}</li>)}{shown.preview.portPositions?.map(p=><li key={p.portId}>{p.portId} · 原址 {position(p)}</li>)}</ul></details>
    {!!shown.preview.conflicts?.length&&<ul className="d2-confirm">{shown.preview.conflicts.map((item,i)=><li key={i}>{safeText(item)||'实际地貌冲突'}</li>)}</ul>}</>}
   {shown.kind==='appearance'&&<><p>{shown.preview.before.style} / {shown.preview.before.scale} → {shown.preview.after.style} / {shown.preview.after.scale}</p>
    <p>地块 ID · {shown.preview.plotId} · 历史版本 {shown.preview.historySeq} · 坐标不变 {position(shown.preview.position)}</p></>}
   {!!shown.preview.blocking.length&&<ul className="d2-confirm" aria-label="阻止确认的真实原因">{shown.preview.blocking.map((b,i)=><li key={i}>{b}</li>)}</ul>}
   {dirty&&<p role="alert">方案或状态已变化，请重新生成预览。</p>}
   <div className="d2-actions"><button type="button" disabled={locked} onClick={cancel}>取消预览</button>
    <button type="button" className="cg-primary" data-testid="v2r-d4-confirm" disabled={locked||dirty||!!shown.preview.blocking.length} onClick={confirm}>{shown.kind==='classification'?'确认重新归类':shown.kind==='environment'?'确认行星配方':'确认恢复历史外观'}</button></div>
  </section>}
  {tab==='history'&&history&&<section className="d2-section"><h3>真实原址历史</h3><p className="d2-muted">旧址是迁移回执记录，不是新的知识建筑或正式关系。历史目的地依据实际当前身份重新校验。</p>
   {!history.ports.length&&!history.restrictedPortCount&&<p>尚无迁移历史。</p>}{!!history.restrictedPortCount&&<p role="status">有 {history.restrictedPortCount} 条历史因当前资料权限不可访问，原记录仍保留。</p>}
   <ul className="d2-list">{historySlice.map(port=><li key={port.id} data-d4-history-id={port.id} data-d4-history-status={port.status}>
    <strong>{plotMap.get(port.plotId)?.name??port.knowledgeId}</strong><small>{port.at} · {port.reason}</small><small>原地块 ID {port.plotId} · 变更回执 {port.changeId}</small>
    <dl className="d2-detail"><div><dt>历史原址</dt><dd>{title(port.fromPlanetId)} · {position(port.from)}{port.sourceGone?' · 已删除':port.sourceArchived?' · 已归档':''}</dd></div>
     <div><dt>当前地址</dt><dd>{port.current?title(port.current.planetId)+' · '+position(port.current):'当前目标不可用'}</dd></div></dl>
    {port.status!=='available'&&<small>{port.status==='at-current'?'原址已经是当前地点':port.status==='target-archived'?'当前目的地已归档':port.status==='source-missing'?'原文当前不可用':'当前目标不可用'}</small>}
    <div className="d2-actions">{onLocateHistory&&!port.sourceGone&&!port.sourceArchived&&<button type="button" disabled={locked} onClick={()=>onLocateHistory(port.id,'origin')}>查看历史原址</button>}
    {onLocateHistory&&port.current&&['available','at-current'].includes(port.status)&&<button type="button" disabled={locked} onClick={()=>onLocateHistory(port.id,'current')}>前往当前地块</button>}</div>
   </li>)}</ul>
   {history.ports.length>24&&<div className="d2-actions"><button disabled={!historyOffset} onClick={()=>setHistoryOffset(x=>Math.max(0,x-24))}>上一页历史</button><button disabled={historyOffset+24>=history.ports.length} onClick={()=>setHistoryOffset(x=>x+24)}>下一页历史</button></div>}
  </section>}
 </section>
}