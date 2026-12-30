import {useEffect,useMemo,useRef,useState} from 'react'
import type {Body} from './BodyEditor'
import {F1LifecycleImpact,type F1LearningImpact} from './F1LifecycleImpact'
import './d1-planet-lifecycle.css'

export type LifecycleBody=Body&{archived?:true}
type Operation='archive'|'restore'|'delete'
type Point={x:number;z:number}
type Identity={id:string;name:string}
type Migration={
  knowledgeId:string;plotId:string;noteId:string;fromPlanetId:string;toPlanetId:string
  oldPosition:Point;position:Point
}
type PrimaryPlot={knowledgeId:string;plotId:string;noteId:string;name:string;destinations:Identity[]}
type Impact={
  children:Identity[];primaryPlots:PrimaryPlot[];projections:{id:string;noteId:string;planetId:string}[]
  notes:{noteId:string;version:string|null;missing:boolean;references:{plotId:string;planetId:string;name:string}[]}[]
  relationships:{id:string;node:string;target:string;kind:string}[]
  relationshipEvidence:{relationId:string;sources:string[]}[]
  plans:{id:string;affectedStages:number[]}[]
  projects:{id:string;entityId:string;source?:string;difficulty?:string}[]
  evidence:{taskId:string;entityId:string;hasVerification:boolean}[]
  deletesOriginalNotes:false;preservesHistory:true;learningImpact?:F1LearningImpact
}
type Preview={operation:Operation;planet:LifecycleBody;impact:Impact;migrations:Migration[];blocking:string[];previewToken:string;impactRevision?:string}
export type PlanetLifecycleReceipt={changeId:string;operation:Operation;bodies:LifecycleBody[];migrations:Migration[];impactRevision?:string}
type Props={workspacePath:string;token:string;bodies:LifecycleBody[];initialPlanetId?:string;onApplied?:(receipt:PlanetLifecycleReceipt)=>void}
type Destinations=Record<string,string>
const base='/api/v2/surface/lifecycle/'
const labels:Record<Operation,string>={archive:'归档',restore:'恢复',delete:'永久删除'}
const keyFor=(value:Destinations)=>JSON.stringify(Object.entries(value).sort(([a],[b])=>a.localeCompare(b)))

async function post<T>(suffix:string,token:string,data:object,signal:AbortSignal):Promise<T>{
 const response=await fetch(base+suffix,{method:'POST',signal,headers:{'Content-Type':'application/json','X-Session':token},body:JSON.stringify(data)})
 const result=await response.json()
 if(!response.ok)throw Error(typeof result.detail==='string'?result.detail:
   Array.isArray(result.detail?.blocking)?result.detail.blocking.join('；'):'操作未完成，请重新预览。')
 return result as T
}

export function V2RPlanetLifecycle(props:Props){
 return <PlanetLifecycle key={JSON.stringify([props.workspacePath,props.token])} {...props}/>
}

function PlanetLifecycle({workspacePath,token,bodies,initialPlanetId,onApplied}:Props){
 const [localBodies,setLocalBodies]=useState<LifecycleBody[]|null>(null)
 const all=localBodies??bodies
 const planets=useMemo(()=>all.filter(b=>b.kind==='天体'&&b.celestial!=='卫星'&&
   (b.celestial==='行星'||!b.parent||all.some(parent=>parent.id===b.parent&&parent.kind==='星系'))),[all])
 const [selected,select]=useState(initialPlanetId??'')
 const planet=(planets.find(p=>p.id===selected)??planets.find(p=>p.id===initialPlanetId)??planets[0])
 const [report,setReport]=useState<Preview>()
 const [destinations,setDestinations]=useState<Destinations>({})
 const [checkedDestinations,setCheckedDestinations]=useState<Destinations>({})
 const [affirm,affirmPermanent]=useState(false)
 const [busy,setBusy]=useState(false)
 const [failure,setFailure]=useState('')
 const [receipt,setReceipt]=useState<PlanetLifecycleReceipt>()
 const request=useRef<AbortController|null>(null)
 useEffect(()=>()=>request.current?.abort(),[])
 useEffect(()=>{setLocalBodies(null)},[bodies])
 const dirty=keyFor(destinations)!==keyFor(checkedDestinations)

 function reset(next?:string){
  if(request.current)return
  if(next!==undefined)select(next)
  setReport(undefined);setFailure('');setReceipt(undefined)
  setDestinations({});setCheckedDestinations({});affirmPermanent(false)
 }
 async function execute<T>(operation:(signal:AbortSignal)=>Promise<T>,complete:(value:T)=>void){
  if(request.current)return
  const controller=new AbortController()
  request.current=controller;setBusy(true);setFailure('')
  try{
   const result=await operation(controller.signal)
   if(!controller.signal.aborted)complete(result)
  }catch(error){
   if(!controller.signal.aborted)setFailure(error instanceof Error?error.message:'操作未完成。')
  }finally{
   if(!controller.signal.aborted){request.current=null;setBusy(false)}
  }
 }
 function begin(operation:Operation,map:Destinations={}){
  if(!planet||request.current)return
  setReceipt(undefined);setReport(undefined);setDestinations(map);affirmPermanent(false)
  const id=planet.id
  void execute(signal=>post<Preview>('preview',token,{path:workspacePath,planetId:id,operation,
    ...(operation==='delete'?{destinationByKnowledge:map}:{})},signal),value=>{
    if(value.operation!==operation||value.planet.id!==id||(value.impact.learningImpact&&!value.impactRevision))throw Error('预览不属于当前行星，或未取得实际影响版本。')
    setReport(value);setCheckedDestinations(map)
  })
 }
 function confirm(){
  if(!planet||!report||planet.id!==report.planet.id||dirty||report.blocking.length||request.current||
     (report.operation==='delete'&&!affirm))return
  const operation=report.operation
  void execute(signal=>post<PlanetLifecycleReceipt>('confirm',token,{
   path:workspacePath,planetId:report.planet.id,operation,previewToken:report.previewToken,
   ...(operation==='delete'?{destinationByKnowledge:checkedDestinations,confirmPermanent:true}:{})},signal),value=>{
   if(value.operation!==operation||!value.changeId||!Array.isArray(value.bodies)||(report.impactRevision&&value.impactRevision!==report.impactRevision))throw Error('未能核对本次操作回执及影响版本，请重新读取。')
   setLocalBodies(value.bodies);setReceipt(value);setReport(undefined)
   setDestinations({});setCheckedDestinations({});affirmPermanent(false);onApplied?.(value)
  })
 }
 const labelOf=(id:string)=>planets.find(p=>p.id===id)?.name??id
 const impact=report?.impact

 return <details className="d1-lifecycle" data-d1-planet-lifecycle>
  <summary>行星归档与恢复</summary>
  <p>归档可恢复并保留学习记录；永久删除只处理明确选择的行星，原始笔记不会随行星删除。</p>
  {planet?<label>行星
   <select aria-label="行星" data-d1-lifecycle-planet value={planet.id} disabled={busy}
    onChange={event=>reset(event.currentTarget.value)}>
    {planets.map(item=><option key={item.id} value={item.id}>{item.name}{item.archived?'（已归档）':''}</option>)}
   </select>
  </label>:<p>当前宇宙没有可处理的行星。</p>}
  {planet&&<div className="d1-lifecycle-actions">
   {planet.archived?<><button type="button" disabled={busy} onClick={()=>begin('restore')}>预览恢复</button>
    <button type="button" disabled={busy} onClick={()=>begin('delete')}>预览永久删除</button></>:
    <button type="button" disabled={busy} onClick={()=>begin('archive')}>预览归档</button>}
  </div>}
  {busy&&<p role="status">正在核对当前行星及影响…</p>}
  {failure&&<p role="alert">{failure}</p>}
  {receipt&&<p role="status" data-d1-lifecycle-receipt={receipt.changeId}>{labels[receipt.operation]}已确认。
   {receipt.migrations.length? `迁移 ${receipt.migrations.length} 项主归属，原文、证据与历史保留。`:''}</p>}
  {report&&impact&&planet?.id===report.planet.id&&<section data-d1-lifecycle-impact aria-label="行星操作影响">
   <h3>{labels[report.operation]}影响 · {report.planet.name}</h3>
   <p>此预览未写入数据。主归属 {impact.primaryPlots.length} · 投影 {impact.projections.length} · 原文 {impact.notes.length} ·
    关系 {impact.relationships.length} · 计划 {impact.plans.length} · 项目/任务 {impact.projects.length} · 证据 {impact.evidence.length+impact.relationshipEvidence.length}</p>
   {!!impact.children.length&&<p>子天体：{impact.children.map(item=>item.name).join('、')}</p>}
   {!!(impact.notes.length||impact.projections.length||impact.relationships.length||impact.plans.length||impact.projects.length||impact.evidence.length||impact.relationshipEvidence.length)&&
    <details className="d1-lifecycle-details"><summary>查看逐项影响</summary>
     <dl>
      {impact.notes.map(item=><div key={'note:'+item.noteId}><dt>原文 · {item.noteId}</dt>
       <dd>{item.missing?'来源已失效':'保留当前版本'}{item.references.length?` · ${item.references.map(ref=>ref.name).join('、')}`:''}</dd></div>)}
      {impact.projections.map(item=><div key={'projection:'+item.id}><dt>投影 · {item.id}</dt><dd>{item.noteId} → {labelOf(item.planetId)}</dd></div>)}
      {impact.relationships.map(item=><div key={'relation:'+item.id}><dt>{item.kind} · {item.id}</dt><dd>{item.node} → {item.target}</dd></div>)}
      {impact.plans.map(item=><div key={'plan:'+item.id}><dt>学习计划 · {item.id}</dt><dd>涉及第 {item.affectedStages.join('、')} 项</dd></div>)}
      {impact.projects.map(item=><div key={'project:'+item.id}><dt>{item.source??'项目/任务'} · {item.id}</dt><dd>{item.difficulty??'保留历史'}</dd></div>)}
      {impact.evidence.map(item=><div key={'evidence:'+item.taskId}><dt>核验证据 · {item.taskId}</dt><dd>{item.hasVerification?'已有核验记录':'尚无核验记录'}</dd></div>)}
      {impact.relationshipEvidence.map(item=><div key={'proof:'+item.relationId}><dt>关系证据 · {item.relationId}</dt><dd>{item.sources.join('、')}</dd></div>)}
     </dl>
    </details>}
   <F1LifecycleImpact impact={impact.learningImpact}/>
   {report.operation==='delete'&&<>
    <p>永久删除后此行星及其入口不能恢复；共享知识须先指明已共享的可写行星，保留同一原文、地块身份及证据。</p>
    {impact.primaryPlots.map(item=><label key={item.knowledgeId}>迁移「{item.name}」至
      <select data-d1-lifecycle-target={item.knowledgeId} value={destinations[item.knowledgeId]??''} disabled={busy||!item.destinations.length}
       onChange={event=>{const value=event.currentTarget.value;affirmPermanent(false);setDestinations(before=>{
        if(value)return {...before,[item.knowledgeId]:value}
        const updated={...before};delete updated[item.knowledgeId];return updated
       })}}>
       <option value="">{item.destinations.length?'选择现有共享目标':'没有可写的共享目标'}</option>
       {item.destinations.map(target=><option key={target.id} value={target.id}>{target.name}</option>)}
      </select>
     </label>)}
    {!!report.migrations.length&&<ul>{report.migrations.map(item=><li key={item.plotId}>{labelOf(item.fromPlanetId)} → {labelOf(item.toPlanetId)}
      ：{item.oldPosition.x} / {item.oldPosition.z} → {item.position.x} / {item.position.z}，原地块身份保留。</li>)}</ul>}
    {dirty&&<p role="status">目标已调整，确认前需重新预览。</p>}
    {dirty&&<button type="button" disabled={busy} onClick={()=>begin('delete',destinations)}>重新预览迁移影响</button>}
    <label className="d1-lifecycle-check"><input type="checkbox" checked={affirm} disabled={busy||dirty||!!report.blocking.length}
     onChange={event=>affirmPermanent(event.currentTarget.checked)}/>我确认永久移除此行星及其入口</label>
   </>}
   {!!report.blocking.length&&<ul aria-label="禁止原因">{report.blocking.map(message=><li key={message}>{message}</li>)}</ul>}
   <div className="d1-lifecycle-actions">
    <button type="button" disabled={busy} onClick={()=>reset()}>取消预览</button>
    <button type="button" disabled={busy||dirty||!!report.blocking.length||(report.operation==='delete'&&!affirm)} onClick={confirm}>
     确认{labels[report.operation]}
    </button>
   </div>
  </section>}
 </details>
}

