import {useEffect,useId,useMemo,useRef,useState} from 'react'
import {readNavigation,previewReference,confirmReference,type NavigationSnapshot,type ReferenceRequest,type NavReference} from './V2RNavigationClient'
import type {KnowledgePlot,SurfacePreview,SurfaceLink} from './V2RSurfaceClient'
import {referenceLabels} from './V2RReferenceLabel'
import './v2r-navigation-desk.css'
type Mode='tree'|'network'|'list'
type Frame={mode:Mode,selected:string,query:string,route:string,scroll:number,listScroll?:number[]}
const modes:Record<Mode,string>={tree:'知识树',network:'关系网络',list:'列表'}
type Props={path:string,token:string,workspaceId?:string,revision?:number,initialPlotId?:string,active:boolean,
  notes:readonly {id:string,title:string,source?:string}[],onRead:(noteId:string,plotId?:string)=>void,onLocate:(planetId:string,plotId:string)=>void,onChanged?:()=>void}
const label=(p?:KnowledgePlot)=>p?.name??'目标已失效'
function RelationNetwork({plots,allPlots,links,selected,onSelect}:{plots:KnowledgePlot[],allPlots:KnowledgePlot[],links:SurfaceLink[],selected?:KnowledgePlot,onSelect:(plot:KnowledgePlot)=>void}){
  const arrow=useId().replace(/[^a-zA-Z0-9_-]/g,'')
  const ids=new Set<string>()
  if(selected){ids.add(selected.knowledgeId);for(const e of links){if(e.node===selected.knowledgeId)ids.add(e.target);if(e.target===selected.knowledgeId)ids.add(e.node)}}
  const byId=new Map(allPlots.map(p=>[p.knowledgeId,p]))
  const matches=new Set(plots.map(p=>p.knowledgeId))
  const adjacent=[...ids].flatMap(id=>byId.get(id)?[byId.get(id)!]:[])
  const shown=selected?[selected,...adjacent.filter(p=>p.id!==selected.id)].slice(0,17):plots.slice(0,16)
  const positions=new Map(shown.map((p,i)=>{const center=selected&&i===0;const ordinal=selected?i-1:i,n=Math.max(1,shown.length-(selected?1:0));const angle=ordinal*2*Math.PI/n-Math.PI/2
    return [p.knowledgeId,{x:center?280:280+205*Math.cos(angle),y:center?180:180+126*Math.sin(angle)}]}))
  return <svg role="img" aria-label="正式知识关系网络" viewBox="0 0 560 360" className="v2r-light-network">
    <defs><marker id={arrow} markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8z" fill="#f3ca8b"/></marker></defs>
    {links.flatMap(e=>{const a=positions.get(e.node),b=positions.get(e.target);if(!a||!b)return [];const dx=b.x-a.x,dy=b.y-a.y,len=Math.hypot(dx,dy);if(len<.1)return []
      const start={x:a.x+dx/len*20,y:a.y+dy/len*20},end={x:b.x-dx/len*24,y:b.y-dy/len*24}
      return [<line key={e.id} data-relation-id={e.id} data-source-knowledge={e.node} data-target-knowledge={e.target} x1={start.x} y1={start.y} x2={end.x} y2={end.y} stroke="#f3ca8b" strokeWidth="1.8" markerEnd={'url(#'+arrow+')'}><title>{byId.get(e.node)?.name} → {byId.get(e.target)?.name} · {e.kind}</title></line>]
    })}
    {shown.map(p=>{const at=positions.get(p.knowledgeId)!;const active=p.id===selected?.id,contextual=!matches.has(p.knowledgeId);return <g key={p.id} role="button" tabIndex={0} aria-label={'网络节点 · '+p.name+(contextual?' · 关系上下文':'')} aria-pressed={active} data-context-only={contextual?'true':undefined} data-knowledge-id={p.knowledgeId} data-plot-id={p.id} onClick={()=>onSelect(p)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(p)}}}>
      <circle cx={at.x} cy={at.y} r={19} fill={active?'#a67739':'#26425f'} stroke={active?'#ffdc94':'#9eccf1'} strokeWidth={active?3:1.5} strokeDasharray={contextual?'4 3':undefined}/><text x={at.x} y={at.y+31} textAnchor="middle" fontSize="12" fill="#e9f1ff">{p.name.length>15?p.name.slice(0,14)+'…':p.name}</text><title>{p.name}{contextual?'（直接关系上下文，不匹配当前筛选）':''}</title></g>})}
  </svg>
}
export function NavigationDesk({path,token,workspaceId,revision,initialPlotId,active,notes,onRead,onLocate,onChanged}:Props){
  const [data,setData]=useState<NavigationSnapshot>(),[error,fail]=useState(''),[retry,reload]=useState(0)
  const [frame,setFrame]=useState<Frame>(()=>({mode:'tree',selected:initialPlotId??'',query:'',route:'',scroll:0}))
  const [history,setHistory]=useState<Frame[]>([])
  const [attach,setAttach]=useState(''),[preview,setPreview]=useState<{body:ReferenceRequest,receipt:SurfacePreview}>()
  const [busy,working]=useState(false)
  const body=useRef<HTMLElement>(null)
  useEffect(()=>{if(!active)return;const controller=new AbortController();fail('');setPreview(undefined)
    readNavigation(path,controller.signal).then(snapshot=>{
      if(controller.signal.aborted)return
      if(workspaceId&&snapshot.workspaceId!==workspaceId)throw Error('工作区已切换，未读取其他工作区。')
      setData(snapshot)
    }).catch(e=>{if(!controller.signal.aborted){setData(undefined);fail(e instanceof Error?e.message:'读取导航失败。')}})
    return()=>controller.abort()
  },[path,workspaceId,revision,retry,active])
  const selected=data?.plots.find(p=>p.id===frame.selected)
  const query=frame.query.trim().toLowerCase()
  const filtered=data?.plots.filter(p=>!query||p.name.toLowerCase().includes(query)||p.knowledgeId.toLowerCase().includes(query))??[]
  const plan=data?.routes.find(r=>r.id===frame.route)
  const activeStagePlot=(step:NonNullable<typeof plan>['steps'][number])=>!step.missing&&!step.done&&Number.isInteger(step.number)&&step.number>0?
    data?.plots.find(p=>p.id===step.plotId&&p.knowledgeId===step.knowledgeId&&p.planetId===step.planetId):undefined
  const outgoing=selected?data?.links.filter(e=>e.node===selected.knowledgeId)??[]:[]
  const incoming=selected?data?.links.filter(e=>e.target===selected.knowledgeId)??[]:[]
  const byKnowledge=useMemo(()=>new Map(data?.plots.map(p=>[p.knowledgeId,p])),[data])
  const refs=selected?data?.references.filter(r=>r.plotIds.includes(selected.id))??[]:[]
  // One canonical note is read from the same original regardless of plot projection.
  const attached=new Set(refs.map(r=>r.noteId))
  const refLabels=referenceLabels(refs,data)
  const candidates=notes.filter(n=>!attached.has(n.id)&&n.id!==selected?.noteId)
  const knownRefs=new Map(data?.references.map(r=>[r.noteId,r]))
  const candidateLabels=referenceLabels(candidates.map(n=>knownRefs.get(n.id)??{noteId:n.id,name:n.title,source:n.source,ownerKnowledgeId:null,plotIds:[],missing:false}),data)
  function go(next:Partial<Frame>){
    if(busy)return
    const updated={...frame,...next}
    if(updated.mode===frame.mode&&updated.selected===frame.selected&&updated.query===frame.query&&updated.route===frame.route)return
    setHistory(h=>[...h,{...frame,scroll:window.scrollY,listScroll:Array.from(body.current?.querySelectorAll('ul')??[],el=>el.scrollTop)}]);setPreview(undefined);setAttach('');setFrame(updated)
  }
  function back(){const previous=history.at(-1);if(!previous)return;setHistory(h=>h.slice(0,-1));setFrame(previous);setPreview(undefined);setAttach('');requestAnimationFrame(()=>{if(window.scrollY!==previous.scroll)window.scrollTo(0,previous.scroll);body.current?.querySelectorAll('ul').forEach((el,i)=>{el.scrollTop=previous.listScroll?.[i]??0})})}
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
  function refRow(ref:NavReference){const owner=ref.ownerKnowledgeId===selected?.knowledgeId,source=refLabels.get(ref.noteId)!;return <li key={ref.noteId} data-reference-id={ref.noteId}>
    <button type="button" title={source.title} aria-label={source.accessibleName.replace(/^阅读引用/,'打开原始笔记')} disabled={ref.missing} onClick={()=>onRead(ref.noteId,selected?.id)}>打开原始笔记 · {ref.name}</button>
    <span>{owner?'主归属':'引用'} · {ref.plotIds.length} 处建筑{ref.missing?' · 原文已失效':''}</span>
    <small className="v2r-nav-reference-source" data-reference-source={source.source} data-reference-owner={source.owner}>{source.detail}</small>
    {!owner&&<button title={source.title} aria-label={source.accessibleName.replace(/^阅读引用/,'预览解除引用')} disabled={busy} onClick={()=>void check(ref.noteId,'detach')}>预览解除引用 · {ref.name}</button>}
  </li>}
  return <section ref={body} data-testid="v2r-navigation-desk" data-selected-plot={selected?.id??''} data-selected-knowledge={selected?.knowledgeId??''} data-selected-note={selected?.noteId??''} data-nav-mode={frame.mode} className="v2r-navigation-desk">
    <h2>导航与路径</h2><p>三种视图使用同一份知识身份。正式关系、自由定位与学习顺序相互独立。</p>
    <nav aria-label="导航投影模式">{Object.entries(modes).map(([id,name])=><button type="button" key={id} aria-pressed={frame.mode===id} onClick={()=>go({mode:id as Mode})}>{name}</button>)}
      {!!history.length&&<button onClick={back}>返回上一处</button>}</nav>
    <label>筛选知识<input type="search" value={frame.query} onChange={e=>{setFrame(f=>({...f,query:e.target.value}));setPreview(undefined)}}/></label>
    {error&&<p role="alert">{error}<button onClick={()=>reload(x=>x+1)}>重试导航</button></p>}
    {!data&&!error&&<p role="status">正在读取真实导航关系…</p>}
    {data&&<div className="v2r-navigation-columns">
      <div>
        {frame.mode==='tree'?<div aria-label="知识树">{data.planets.map(planet=>{const items=filtered.filter(p=>p.planetId===planet.id);return items.length?<details key={planet.id} open><summary>{planet.name}</summary><ul>{items.slice(0,100).map(row)}</ul>{items.length>100&&<p>请按名称筛选剩余知识。</p>}</details>:null})}</div>:
          frame.mode==='network'?<div aria-label="关系网络"><p>选择知识查看明确方向的正式关系。虚线轮廓是筛选之外的直接关联上下文，不改变筛选结果。</p><RelationNetwork plots={filtered} allPlots={data.plots} links={data.links} selected={selected} onSelect={choose}/><ul>{filtered.slice(0,100).map(row)}</ul>{selected&&<ul>{[...outgoing,...incoming].map(e=>{const other=byKnowledge.get(e.node===selected.knowledgeId?e.target:e.node);return <li key={e.id}>{label(byKnowledge.get(e.node))} → {label(byKnowledge.get(e.target))} · {e.kind} {other&&<button onClick={()=>choose(other)}>查看 · {other.name}</button>}</li>})}</ul>}</div>:
          <ul aria-label="知识列表">{filtered.slice(0,100).map(row)}</ul>}
        {!filtered.length&&<p>当前没有匹配的正式知识。</p>}
      </div>
      <div>
        {selected?<article aria-label="所选知识" data-testid="v2r-nav-selection"><h3>{selected.name}</h3><p>{data.planets.find(p=>p.id===selected.planetId)?.name} · {selected.status==='unlocked'?'已解锁建设':'待建'}</p>
          <button onClick={()=>onLocate(selected.planetId,selected.id)}>星图定位 · {selected.name}</button>
          <ul aria-label="正式有向关系">{outgoing.map(e=>{const target=byKnowledge.get(e.target);return target?<li key={e.id}><button onClick={()=>choose(target)}>沿正式关系查看 · {target.name}</button> · {e.kind}</li>:null})}</ul>
          <h4>共享原文</h4><p>主归属和引用共享同一原始笔记，不复制认知或学习记录。</p>
          <ul>{refs.map(refRow)}</ul>
          {selected.noteId&&!refs.some(r=>r.noteId===selected.noteId)&&<button onClick={()=>onRead(selected.noteId,selected.id)}>打开原始笔记 · {selected.name}</button>}
          <label>添加已有笔记引用<select value={attach} disabled={busy} onChange={e=>{setAttach(e.target.value);setPreview(undefined)}}><option value="">选择原文</option>{candidates.map(n=><option value={n.id} key={n.id}>{n.title} · {candidateLabels.get(n.id)?.detail}</option>)}</select></label>
          <button disabled={busy||!attach} onClick={()=>void check(attach,'attach')}>预览添加引用</button>
          {preview&&<section data-testid="v2r-reference-preview"><p>{preview.body.action==='attach'?'添加引用':'解除引用'}，原文与其他建筑不变。</p><p>引用前 {preview.receipt.before?.noteIds.length??0} → 引用后 {preview.receipt.after.noteIds.length} 个笔记关联，不修改掌握度或资源。</p>
            <button disabled={busy} onClick={()=>void save()}>{preview.body.action==='attach'?'确认添加引用':'确认解除引用'}</button><button disabled={busy} onClick={()=>setPreview(undefined)}>取消预览</button></section>}
        </article>:<p>{frame.selected?'原知识地块已失效。':'请选择真实知识。'}</p>}
        <section aria-label="学习顺序"><h3>学习顺序</h3><label>活跃学习目标<select value={frame.route} onChange={e=>go({route:e.target.value})}><option value="">不显示学习路径</option>{data.routes.map(r=><option key={r.id} value={r.id}>{r.scope}</option>)}</select></label>
          {plan&&<><p>{plan.scope} · {plan.deadline} · {plan.scheduled?'已排入计划':'尚未排入日程'}</p><ol>{plan.steps.map(step=><li key={step.nodeId+':'+step.number} value={step.number} data-stage-number={step.number} data-stage-node={step.nodeId}>{step.name} · {step.done?'已完成':step.missing?'失效目标':'待学习'}{step.skipped?' · 上一阶段的先修已跳过':''} {activeStagePlot(step)?<button onClick={()=>go({selected:activeStagePlot(step)!.id})}>查看阶段 {step.number}</button>:null}</li>)}</ol><button onClick={()=>go({route:''})}>退出学习聚焦</button></>}
        </section>
      </div>
    </div>}
  </section>
}
