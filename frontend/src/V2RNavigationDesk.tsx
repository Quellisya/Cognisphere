import {readE1Goals,stageVerification,type E1Goal} from "./E1LearningClient"
import {useEffect,useMemo,useRef,useState} from 'react'
import {readNavigation,routeStepStatus,previewReference,confirmReference,type NavigationSnapshot,type ReferenceRequest,type NavReference} from './V2RNavigationClient'
import type {KnowledgePlot,SurfacePreview} from './V2RSurfaceClient'
import {UserKnowledgeGraph,LearningRouteGraph} from './V2RNavigationGraph'
import {G3KnowledgeMapView} from './G3KnowledgeMapView'
import type {KnowledgeMapGraph} from './G3KnowledgeMapClient'
export type GlobalGraphState={status:'unconfigured'|'loading'|'error'|'ready';graphs?:readonly KnowledgeMapGraph[]}
function GlobalGraphDesk({state,target,onChoose,onExpand,onPreview}:{state?:GlobalGraphState;target?:string;onChoose:(id:string)=>void;onExpand?:(id?:string,focus?:string[])=>void;onPreview?:(id:string,version:number,selected:string[])=>void}) {
 const [selected,setSelected]=useState<string[]>([]),[focus,setFocus]=useState<string[]>([]),binding=useRef('')
 const graphs=state?.status==='ready'?state.graphs??[]:[],graph=target?graphs.find(g=>g.id===target):graphs[0],current=graph?graph.id+':'+graph.version:''
 useEffect(()=>{if(state?.status==='loading')return;if(binding.current!==current||state?.status!=='ready'){binding.current=current;setSelected([]);setFocus([])}},[current,state?.status])
 const chosen=binding.current===current?selected:[],focused=binding.current===current?focus:[]
 if(state?.status==='loading')return <div className="v2r-graph-empty" role="status">正在读取拓展知识图…</div>
 const picker=graphs.length>0&&<label>选择拓展目标 <select value={graph?.id??''} onChange={e=>onChoose(e.target.value)}>{!graph&&<option value="" disabled>请选择授权范围内的拓展图</option>}{graphs.map(g=><option key={g.id} value={g.id}>{g.goal} · v{g.version}</option>)}</select></label>
 if(!graph)return <div className="v2r-graph-empty" data-testid="v2r-global-graph-empty"><strong>AI 拓展全局图</strong><p>{state?.status==='error'?'当前授权或图数据无法读取，请重新检查范围。':state?.status==='ready'?target?'指定拓展图不在当前授权范围或已不可用。':'本授权范围尚无 AI 拓展图。':'请先通过 AI 向导显式授权拓展范围。'}</p>{picker}<small>不会把个人知识伪造成 AI 拓展候选，不会自动创建星球。</small>{onExpand&&<button type="button" onClick={()=>onExpand()}>打开 AI 拓展向导</button>}</div>
 const toggle=(ids:string[],id:string,cap:number)=>ids.includes(id)?ids.filter(x=>x!==id):ids.length<cap?[...ids,id]:ids
 return <div className="v2r-expansion-graph">{picker}<G3KnowledgeMapView key={current} graph={graph} selectedIds={chosen} focusIds={focused} onToggleSelected={id=>setSelected(p=>toggle(p,id,100))} onToggleFocus={id=>setFocus(p=>toggle(p,id,10))} disabled={!onExpand&&!onPreview}/><div className="v2r-expansion-controls">{onExpand&&<><button type="button" onClick={()=>onExpand()}>新拓展目标</button><button type="button" disabled={!focused.length} onClick={()=>onExpand(graph.id,focused)}>继续拓展所选焦点</button></>}{onPreview&&<button type="button" disabled={!chosen.length} onClick={()=>onPreview(graph.id,graph.version,chosen)}>预览导入所选知识（{chosen.length}）</button>}</div></div>
}
import {referenceLabels} from './V2RReferenceLabel'
import './v2r-navigation-desk.css'
import type {E1AssessmentTarget} from './E1GoalPanel'
import {E5KnowledgeMasteryPanel} from './E5MasteryOverview'
type Mode='tree'|'network'|'list'
type Frame={area:'knowledge'|'learning',graph:'personal'|'global',mode:Mode,selected:string,query:string,route:string,stage?:number,globalTarget?:string,scroll:number,listScroll?:number[]}
const modes:Record<Mode,string>={tree:'知识树',network:'关系网络',list:'列表'}
export type DeskRequest={view:Mode|'learning'|'global';query:string}
type Props={request?:DeskRequest;path:string,token:string,workspaceId?:string,profileInstanceId?:string|null,revision?:number,masteryRevision?:number|string,initialPlotId?:string,active:boolean,
  openGlobalRequest?:{graphId:string;serial:number},openLearningRequest?:{goalId:string;serial:number},onOpenAssessment?:(target:E1AssessmentTarget & {plotId?:string;criterionIndex?:number})=>void,globalGraphs?:GlobalGraphState,onExpandGraph?:(graphId?:string,focus?:string[])=>void,onPreviewGlobalImport?:(graphId:string,version:number,selected:string[])=>void,notes:readonly {id:string,title:string,source?:string}[],onRead:(noteId:string,plotId?:string)=>void,onLocate:(planetId:string,plotId:string)=>void,onChanged?:()=>void}
const label=(p?:KnowledgePlot)=>p?.name??'目标已失效'
export function NavigationDesk({request,path,token,workspaceId,profileInstanceId,revision,masteryRevision,initialPlotId,active,notes,onRead,onLocate,onChanged,openGlobalRequest,openLearningRequest,onOpenAssessment,globalGraphs,onExpandGraph,onPreviewGlobalImport}:Props){
  const [data,setData]=useState<NavigationSnapshot>(),[error,fail]=useState(''),[retry,reload]=useState(0)
  const [frame,setFrame]=useState<Frame>(()=>({area:'knowledge',graph:'personal',mode:'network',selected:initialPlotId??'',query:'',route:'',scroll:0}))
  const [history,setHistory]=useState<Frame[]>([])
  const [attach,setAttach]=useState(''),[attachQuery,setAttachQuery]=useState(''),[preview,setPreview]=useState<{body:ReferenceRequest,receipt:SurfacePreview}>()
  const [busy,working]=useState(false),[manage,setManage]=useState(false)
  const body=useRef<HTMLElement>(null),learningEntry=useRef<Frame|undefined>(undefined),lastGlobalRequest=useRef<number|undefined>(undefined),lastLearningRequest=useRef<number|undefined>(undefined)
  useEffect(()=>{if(!active||busy||!openGlobalRequest||openGlobalRequest.serial===lastGlobalRequest.current)return;lastGlobalRequest.current=openGlobalRequest.serial;go({area:'knowledge',graph:'global',globalTarget:openGlobalRequest.graphId})},[active,busy,openGlobalRequest?.serial])
  useEffect(()=>{if(!active)return;const controller=new AbortController();fail('');setPreview(undefined)
    readNavigation(path,controller.signal).then(snapshot=>{
      if(controller.signal.aborted)return
      if(workspaceId&&snapshot.workspaceId!==workspaceId)throw Error('工作区已切换，未读取其他工作区。')
      setData(snapshot)
    }).catch(e=>{if(!controller.signal.aborted){setData(undefined);fail(e instanceof Error?e.message:'读取导航失败。')}})
    return()=>controller.abort()
  },[path,workspaceId,revision,retry,active])
  useEffect(()=>{if(!active||busy||!data||!openLearningRequest||openLearningRequest.serial===lastLearningRequest.current)return
    lastLearningRequest.current=openLearningRequest.serial
    if(frame.area!=='learning')learningEntry.current=frame
    const route=data.routes.find(r=>r.id===openLearningRequest.goalId)
    go({area:'learning',route:openLearningRequest.goalId,stage:route?.steps.find(s=>!s.done&&!s.missing)?.number??route?.steps[0]?.number})
  },[active,busy,data,openLearningRequest?.serial])
  const selected=data?.plots.find(p=>p.id===frame.selected)
  const query=frame.query.trim().toLowerCase()
  const filtered=useMemo(()=>data?.plots.filter(p=>!query||p.name.toLowerCase().includes(query)||p.knowledgeId.toLowerCase().includes(query))??[],[data,query])
  const byPlanet=useMemo(()=>{const map=new Map<string,KnowledgePlot[]>();for(const p of filtered){if(!map.has(p.planetId))map.set(p.planetId,[]);map.get(p.planetId)!.push(p)}return map},[filtered])
  const treePlanets=data?.planets.filter(p=>byPlanet.has(p.id))??[]
  const basePlan=data?.routes.find(r=>r.id===frame.route)
  const [goalProof,setGoalProof]=useState<E1Goal>()
  useEffect(()=>{
    setGoalProof(undefined)
    if(!active||frame.area!=='learning'||!basePlan||basePlan.goalRevision===undefined)return
    const controller=new AbortController(),id=basePlan.id,expected=basePlan.goalRevision
    void readE1Goals({path,token,workspaceId,signal:controller.signal},id).then(({goals})=>{
      if(!controller.signal.aborted&&goals.length===1&&goals[0].id===id&&goals[0].revision===expected)setGoalProof(goals[0])
    }).catch(()=>{/* Keep pending rather than invent progress. */})
    return()=>controller.abort()
  },[active,frame.area,basePlan?.id,basePlan?.goalRevision,path,token,workspaceId,profileInstanceId,masteryRevision,revision])
  const proof=goalProof&&goalProof.id===basePlan?.id&&goalProof.revision===basePlan.goalRevision?goalProof:undefined
  const plan=useMemo(()=>{
    if(!basePlan||basePlan.goalRevision===undefined)return basePlan
    return {...basePlan,steps:basePlan.steps.map(step=>{
      const stage=proof?.stageRecords.find(s=>s.id===step.stageId&&s.knowledgeId===step.knowledgeId)
      return {...step,verification:stage&&proof?stageVerification(proof,stage):step.knowledgeId?'pending' as const:'unbound' as const}
    })}
  },[basePlan,proof])
  const currentStep=plan?.steps.find(s=>s.number===frame.stage)
  const routePlot=currentStep?.plotId?data?.plots.find(p=>p.id===currentStep.plotId&&p.knowledgeId===currentStep.knowledgeId):undefined
  const activeStagePlot=(step:NonNullable<typeof plan>['steps'][number])=>!step.missing&&!step.done&&Number.isInteger(step.number)&&step.number>0?
    data?.plots.find(p=>p.id===step.plotId&&p.knowledgeId===step.knowledgeId&&p.planetId===step.planetId):undefined
  const outgoing=selected?data?.links.filter(e=>e.node===selected.knowledgeId)??[]:[]
  const incoming=selected?data?.links.filter(e=>e.target===selected.knowledgeId)??[]:[]
  const byKnowledge=useMemo(()=>new Map(data?.plots.map(p=>[p.knowledgeId,p])),[data])
  const refs=selected?data?.references.filter(r=>r.plotIds.includes(selected.id))??[]:[]
  // One canonical note is read from the same original regardless of plot projection.
  const attached=new Set(refs.map(r=>r.noteId))
  const refLabels=referenceLabels(refs,data)
  const q=attachQuery.trim().toLowerCase()
  const allCandidates=manage?notes.filter(n=>!attached.has(n.id)&&n.id!==selected?.noteId&&(!q||n.title.toLowerCase().includes(q)||n.source?.toLowerCase().includes(q))):[]
  const candidates=allCandidates.slice(0,100)
  const knownRefs=new Map(manage?data?.references.map(r=>[r.noteId,r]):[])
  const candidateLabels=referenceLabels(candidates.map(n=>knownRefs.get(n.id)??{noteId:n.id,name:n.title,source:n.source,ownerKnowledgeId:null,plotIds:[],missing:false}),data)
  const handled=useRef<DeskRequest|undefined>(undefined)
  useEffect(()=>{
    if(!active||busy||!data||!request||handled.current===request)return
    handled.current=request
    if(request.view==='learning'){
      if(frame.area!=='learning')learningEntry.current=frame
      const route=data.routes.find(r=>r.scheduled)??data.routes[0]
      go({area:'learning',route:route?.id??'',stage:route?.steps.find(s=>!s.done&&!s.missing)?.number??route?.steps[0]?.number})
    }else if(request.view==='global'){go({area:'knowledge',graph:'global',query:'',selected:''})}
    else go({area:'knowledge',graph:'personal',mode:request.view,query:request.query,selected:''})
  },[active,busy,data,request])
  function go(next:Partial<Frame>){
    if(busy)return
    const updated={...frame,...next}
    if(updated.mode===frame.mode&&updated.selected===frame.selected&&updated.query===frame.query&&updated.route===frame.route&&updated.area===frame.area&&updated.graph===frame.graph&&updated.stage===frame.stage&&updated.globalTarget===frame.globalTarget)return
    setHistory(h=>[...h,{...frame,scroll:window.scrollY,listScroll:Array.from(body.current?.querySelectorAll('ul')??[],el=>el.scrollTop)}]);setPreview(undefined);setAttach('');setAttachQuery('');setManage(false);setFrame(updated)
  }
  function back(){const previous=history.at(-1);if(!previous)return;setHistory(h=>h.slice(0,-1));setFrame(previous);setPreview(undefined);setAttach('');setAttachQuery('');setManage(false);requestAnimationFrame(()=>{if(window.scrollY!==previous.scroll)window.scrollTo(0,previous.scroll);body.current?.querySelectorAll('ul').forEach((el,i)=>{el.scrollTop=previous.listScroll?.[i]??0})})}
  async function check(noteId:string,action:ReferenceRequest['action']){
    if(!selected||busy)return
    const req:ReferenceRequest={path,planetId:selected.planetId,plotId:selected.id,noteId,action}
    fail('');setPreview(undefined);working(true)
    try{setPreview({body:req,receipt:await previewReference(req,token)})}catch(e){fail(e instanceof Error?e.message:'无法预览引用。')}finally{working(false)}
  }
  async function save(){if(!preview||busy)return;working(true);fail('')
    try{await confirmReference(preview.body,token,preview.receipt.previewToken);setPreview(undefined);setAttach('');reload(x=>x+1);onChanged?.()}
    catch(e){fail(e instanceof Error?e.message:'保存引用失败。');setPreview(undefined)}finally{working(false)}
  }
  function choose(p:KnowledgePlot){go({selected:p.id})}
  function row(p:KnowledgePlot){return <li key={p.id}><button type="button" data-nav-plot-id={p.id} aria-pressed={p.id===frame.selected} onClick={()=>choose(p)}>{p.name}</button></li>}
  function refRow(ref:NavReference,management=false){const owner=ref.ownerKnowledgeId===selected?.knowledgeId,source=refLabels.get(ref.noteId)!;return <li key={ref.noteId} data-reference-id={ref.noteId}>
    <button type="button" title={source.title} aria-label={source.accessibleName.replace(/^阅读引用/,'打开原始笔记')} disabled={ref.missing} onClick={()=>onRead(ref.noteId,selected?.id)}>打开原始笔记 · {ref.name}</button>
    <span>{owner?'主归属':'引用'} · {ref.plotIds.length} 处建筑{ref.missing?' · 原文已失效':''}</span>
    <small className="v2r-nav-reference-source" data-reference-source={source.source} data-reference-owner={source.owner}>{source.detail}</small>
    {management&&!owner&&<button title={source.title} aria-label={source.accessibleName.replace(/^阅读引用/,'预览解除引用')} disabled={busy} onClick={()=>void check(ref.noteId,'detach')}>预览解除引用 · {ref.name}</button>}
  </li>}
  return <section ref={body} data-testid="v2r-navigation-desk" data-selected-plot={selected?.id??''} data-selected-knowledge={selected?.knowledgeId??''} data-selected-note={selected?.noteId??''} data-nav-mode={frame.mode} data-nav-area={frame.area} className="v2r-navigation-desk">
    <header className="v2r-nav-header"><div><h2>知识导航</h2><p>查找知识与执行学习路线是不同的操作。</p></div>{!!history.length&&<button onClick={back}>返回上一处</button>}</header>
    <nav className="v2r-nav-primary" aria-label="导航任务类型">
      <button aria-pressed={frame.area==='knowledge'} onClick={()=>go({area:'knowledge'})}>知识查找</button>
      <button aria-pressed={frame.area==='learning'} onClick={()=>{if(frame.area!=='learning')learningEntry.current=frame;const route=plan??data?.routes[0];go({area:'learning',route:route?.id??'',stage:route?.steps.find(s=>!s.done&&!s.missing)?.number??route?.steps[0]?.number})}}>学习路线</button>
    </nav>
    {error&&<p role="alert">{error}<button onClick={()=>reload(x=>x+1)}>重试导航</button></p>}
    {!data&&!error&&<p role="status">正在读取真实导航关系…</p>}
    {data&&frame.area==='knowledge'&&<>
      <div className="v2r-nav-subheader"><nav aria-label="知识图范围"><button aria-pressed={frame.graph==='personal'} onClick={()=>go({graph:'personal'})}>我的知识图</button><button aria-pressed={frame.graph==='global'} onClick={()=>go({graph:'global'})}>AI 拓展全局图</button></nav>
      {frame.graph==='personal'&&<nav aria-label="导航投影模式">{Object.entries(modes).map(([id,name])=><button type="button" key={id} aria-pressed={frame.mode===id} onClick={()=>go({mode:id as Mode})}>{name}</button>)}</nav>}</div>
      {frame.graph==='global'?<GlobalGraphDesk state={globalGraphs} target={frame.globalTarget} onChoose={id=>go({globalTarget:id})} onExpand={onExpandGraph} onPreview={onPreviewGlobalImport}/>:<>
      <div className="v2r-navigation-columns">
        <div className="v2r-nav-main">
          <label className="v2r-nav-search">筛选知识<input type="search" value={frame.query} placeholder="输入知识名称" onChange={e=>{setFrame(f=>({...f,query:e.target.value}));setPreview(undefined)}}/></label>
          {frame.mode==='tree'?<div aria-label="知识树">{treePlanets.slice(0,60).map(planet=>{const items=byPlanet.get(planet.id)??[];return items.length?<details key={planet.id} open><summary>{planet.name}</summary><ul>{items.slice(0,100).map(row)}</ul>{items.length>100&&<p>请按名称筛选剩余知识。</p>}</details>:null})}{treePlanets.length>60&&<p>显示前 60 个匹配星球，继续筛选可以定位其余知识。</p>}</div>:
            frame.mode==='network'?<div aria-label="关系网络"><UserKnowledgeGraph plots={filtered} allPlots={data.plots} planets={data.planets} links={data.links} pendingLinks={data.pendingLinks??[]} selected={selected} onSelect={choose}/>
            <div className="v2r-nav-results"><strong>匹配知识 · {filtered.length}</strong><ul>{filtered.slice(0,100).map(row)}</ul></div></div>:
            <ul aria-label="知识列表">{filtered.slice(0,100).map(row)}</ul>}
          {!filtered.length&&<p>当前没有匹配的正式知识。</p>}
        </div>
        <aside className="v2r-nav-inspector" aria-label="知识详情">
          {selected?<article aria-label="所选知识" data-testid="v2r-nav-selection"><small>当前知识</small><h3>{selected.name}</h3><p>{data.planets.find(p=>p.id===selected.planetId)?.name} · {selected.status==='unlocked'?selected.stage>1?'建设阶段 '+selected.stage+' / 4':'已解锁建设':'待建'}</p>
            {active&&workspaceId===data.workspaceId&&<E5KnowledgeMasteryPanel key={selected.knowledgeId} access={{path,token,workspaceId,profileInstanceId}} knowledgeId={selected.knowledgeId} scopeId={selected.planetId} revision={masteryRevision??revision} onOpenVerification={onOpenAssessment} onOpenReview={onOpenAssessment?target=>onOpenAssessment({...target,reviewKnowledgeId:target.knowledgeId}):undefined} onLocate={onLocate}/>}
            {onOpenAssessment&&<><button className="v2r-nav-action" onClick={()=>onOpenAssessment({knowledgeId:selected.knowledgeId,plotId:selected.id})}>查看学习成果与核验 · {selected.name}</button><small>成果评估中可按需查看可信外部资源及前置证据缺口。</small></>}
            {selected.noteId&&!selected.sourceMissing&&(onOpenAssessment?<details><summary>原始笔记佐证（可选）</summary><button onClick={()=>onRead(selected.noteId,selected.id)}>打开原始笔记 · {selected.name}</button></details>:<button className="v2r-nav-action" onClick={()=>onRead(selected.noteId,selected.id)}>打开原始笔记 · {selected.name}</button>)}
            <button onClick={()=>onLocate(selected.planetId,selected.id)}>星图定位 · {selected.name}</button>
            {!!outgoing.length&&<><h4>正式关系</h4><ul aria-label="正式有向关系">{outgoing.slice(0,12).map(e=>{const target=byKnowledge.get(e.target);return target?<li key={e.id}><button onClick={()=>choose(target)}>沿正式关系查看 · {target.name}</button> · {e.kind}</li>:null})}</ul></>}
            {!!incoming.length&&<details><summary>被引用的正式关系 · {incoming.length}</summary><ul>{incoming.slice(0,12).map(e=>{const other=byKnowledge.get(e.node);return other?<li key={e.id}><button onClick={()=>choose(other)}>{other.name}</button> · {e.kind}</li>:null})}</ul></details>}
            {!!refs.length&&!manage&&<details open><summary>关联笔记 · {refs.length}</summary><ul>{refs.filter(ref=>ref.noteId!==selected.noteId).slice(0,10).map(ref=>refRow(ref))}</ul></details>}
            <button aria-expanded={manage} onClick={()=>setManage(v=>!v)}>管理共享引用</button>
            {manage&&<section><p>引用共享同一原始笔记，不复制学习记录。</p><ul>{refs.map(ref=>refRow(ref,true))}</ul>
              <label>筛选可引用笔记<input type="search" value={attachQuery} onChange={e=>{setAttachQuery(e.target.value);setAttach('');setPreview(undefined)}} placeholder="按名称或来源"/></label>{allCandidates.length>100&&<p>匹配 {allCandidates.length} 篇，显示前 100 篇，请继续筛选。</p>}<label>添加已有笔记引用<select value={attach} disabled={busy} onChange={e=>{setAttach(e.target.value);setPreview(undefined)}}><option value="">选择原文</option>{candidates.map(n=><option value={n.id} key={n.id}>{n.title} · {candidateLabels.get(n.id)?.detail}</option>)}</select></label>
              <button disabled={busy||!attach} onClick={()=>void check(attach,'attach')}>预览添加引用</button>
              {preview&&<section data-testid="v2r-reference-preview"><p>{preview.body.action==='attach'?'添加引用':'解除引用'}，原文与其他建筑不变。</p><p>引用前 {preview.receipt.before?.noteIds.length??0} → 引用后 {preview.receipt.after.noteIds.length} 个笔记关联，不修改掌握度或资源。</p>
                <button disabled={busy} onClick={()=>void save()}>{preview.body.action==='attach'?'确认添加引用':'确认解除引用'}</button><button disabled={busy} onClick={()=>setPreview(undefined)}>取消预览</button></section>}
            </section>}
          </article>:<div className="v2r-nav-empty"><h3>选中一项知识</h3><p>{frame.selected?'原知识地块已失效。':'点击图中节点或在结果列表中查找，即可查看它的归属、状态与关系。'}</p></div>}
        </aside>
      </div></>}
    </>}
    {data&&frame.area==='learning'&&<>
      <section aria-label="学习顺序" className="v2r-route-header"><label>活跃学习目标<select value={frame.route} onChange={e=>{const next=data.routes.find(r=>r.id===e.target.value);go({route:e.target.value,stage:next?.steps.find(s=>!s.done&&!s.missing)?.number??next?.steps[0]?.number})}}><option value="">选择实际学习路径</option>{data.routes.map(r=><option key={r.id} value={r.id}>{r.scope}</option>)}</select></label>
        {plan&&<div><h3>{plan.scope}</h3><p>{plan.deadline} · {plan.scheduled?'已排入计划':'尚未排入日程'} · {plan.steps.length} 阶段{proof&&' · '+proof.stageRecords.filter(s=>stageVerification(proof,s)==='met').length+'/'+proof.stageRecords.length+' 已核验'}{proof?.currentStatus==='met'?' · 已满足约定条件':''}</p></div>}</section>
      {plan?<div className="v2r-navigation-columns v2r-route-columns"><div className="v2r-nav-main">
        <LearningRouteGraph route={plan} selected={frame.stage} onSelect={step=>{const plot=step.plotId&&data.plots.find(p=>p.id===step.plotId&&p.knowledgeId===step.knowledgeId);go({stage:step.number,...(plot?{selected:plot.id}:{})})}}/>
        <details><summary>按顺序查看全部阶段</summary><ol>{plan.steps.map(step=><li key={step.nodeId+':'+step.number} value={step.number} data-stage-list-number={step.number}>{step.name} · {routeStepStatus(step)} {step.skipped?' · 上一阶段的先修已跳过':''}<button onClick={()=>{const plot=activeStagePlot(step);go({stage:step.number,...(plot?{selected:plot.id}:{})})}}>选中阶段 {step.number}</button></li>)}</ol></details>
      </div><aside className="v2r-nav-inspector" aria-label="阶段详情">
        {currentStep?<article><small>学习阶段 {currentStep.number}</small><h3>{currentStep.name}</h3><p>{routeStepStatus(currentStep)}{currentStep.skipped?' · 上一阶段的先修已跳过':''}</p>
        {!currentStep.plotId&&!currentStep.planetId&&!currentStep.missing&&<p>这是路线中的计划阶段，尚未关联实际核验对象。</p>}
        {routePlot&&!currentStep.missing&&<><p>{data.planets.find(p=>p.id===routePlot.planetId)?.name}</p>{onOpenAssessment&&<button className="v2r-nav-action" onClick={()=>onOpenAssessment({goalId:plan.id,knowledgeId:routePlot.knowledgeId,plotId:routePlot.id})}>查看学习成果与核验 · {routePlot.name}</button>}<button onClick={()=>onLocate(routePlot.planetId,routePlot.id)}>星图定位 · {routePlot.name}</button><button onClick={()=>go({area:'knowledge',graph:'personal',selected:routePlot.id})}>查看知识关系</button></>}
        </article>:<div className="v2r-nav-empty"><h3>选择一个阶段</h3><p>点击路线中的编号节点查看真实学习目标。</p></div>}
        <button onClick={()=>{const original=learningEntry.current;go({...original,area:'knowledge',route:'',stage:undefined});learningEntry.current=undefined}}>退出学习聚焦</button>
      </aside></div>:<div className="v2r-graph-empty"><h3>暂无可展示的学习路线</h3><p>保存实际目标和阶段后，这里会按原编号展示学习顺序。不会自动构建新的知识关系。</p></div>}
    </>}
  </section>
}
