import {routeStepStatus} from "./V2RNavigationClient"
import {useEffect,useId,useMemo,useRef,useState,type PointerEvent,type ReactNode} from 'react'
import type {KnowledgePlot,SurfaceLink} from './V2RSurfaceClient'
import type {NavPlanet,NavRoute,NavStep} from './V2RNavigationClient'

type Position={x:number;y:number}
type EdgeStyle={color:string;dash?:string;label:string}
const relationStyle=(kind:string):EdgeStyle=>kind==='依赖'?{color:'#f4c677',label:'先修 / 依赖'}:
 kind==='应用'?{color:'#76c6e4',label:'应用'}:kind==='对比'?{color:'#bd9bea',label:'对比 / 类比'}:{color:'#a5b9d3',label:kind}
const cut=(s:string,max=14)=>Array.from(s).length>max?Array.from(s).slice(0,max-1).join('')+'…':s

export function Viewport({name,children,wide=820,high=480,focus,focusKey}:{name:string;children:ReactNode;wide?:number;high?:number;focus?:Position;focusKey?:string}){
 const [zoom,setZoom]=useState(1),[pan,setPan]=useState({x:0,y:0})
 const drag=useRef<{x:number;y:number;pan:Position;id:number}|undefined>(undefined),svg=useRef<SVGSVGElement>(null)
 useEffect(()=>{setPan({x:0,y:0});setZoom(1)},[focusKey])
 function pointerDown(e:PointerEvent<SVGSVGElement>){
  if(e.button!==0||((e.target as Element).closest('[role=button]')))return
  drag.current={x:e.clientX,y:e.clientY,pan,id:e.pointerId}
  e.currentTarget.setPointerCapture?.(e.pointerId)
 }
 function pointerMove(e:PointerEvent<SVGSVGElement>){
  const d=drag.current,rect=svg.current?.getBoundingClientRect();if(!d||!rect||rect.width===0)return
  const factor=wide/rect.width
  setPan({x:Math.max(-wide,Math.min(wide,d.pan.x+(e.clientX-d.x)*factor)),y:Math.max(-high,Math.min(high,d.pan.y+(e.clientY-d.y)*factor))})
 }
 function end(){drag.current=undefined}
 function highlight(){if(!focus)return;setZoom(1.55);setPan({x:(wide/2-focus.x)*1.55,y:(high/2-focus.y)*1.55})}
 return <div className="v2r-graph-shell"><div className="v2r-graph-tools" aria-label="图谱缩放与焦点">
  <button type="button" aria-label="缩小图谱" onClick={()=>setZoom(z=>Math.max(.65,z-.15))}>−</button>
  <span aria-live="polite">{Math.round(zoom*100)}%</span><button type="button" aria-label="放大图谱" onClick={()=>setZoom(z=>Math.min(2.6,z+.15))}>＋</button>
  <button type="button" onClick={()=>{setZoom(1);setPan({x:0,y:0})}}>适合窗口</button>
  <button type="button" disabled={!focus} onClick={highlight}>聚焦节点</button>
 </div><svg ref={svg} role="img" aria-label={name} viewBox={0+' '+0+' '+wide+' '+high} className="v2r-graph-canvas"
  onPointerDown={pointerDown} onPointerMove={pointerMove} onPointerUp={end} onPointerCancel={end} data-graph-zoom={zoom}>
   <g transform={'translate('+(wide/2+pan.x)+' '+(high/2+pan.y)+') scale('+zoom+') translate('+(-wide/2)+' '+(-high/2)+')'}>{children}</g>
 </svg><p className="v2r-graph-hint">拖动空白处平移 · 点击知识节点查看详情 · 右上方按钮缩放和聚焦</p></div>
}

export function UserKnowledgeGraph({plots,allPlots,planets,links,pendingLinks,selected,onSelect}:{plots:KnowledgePlot[];allPlots:KnowledgePlot[];planets:NavPlanet[];links:SurfaceLink[];pendingLinks:SurfaceLink[];selected?:KnowledgePlot;onSelect:(plot:KnowledgePlot)=>void}){
 const key=useId().replace(/[^a-zA-Z0-9_-]/g,'')
 const [layers,setLayers]=useState({membership:true,formal:true,pending:true})
 const byId=useMemo(()=>new Map(allPlots.map(p=>[p.knowledgeId,p])),[allPlots])
 const matches=useMemo(()=>new Set(plots.map(p=>p.knowledgeId)),[plots])
 const shown=useMemo(()=>{
  if(!selected)return plots.slice(0,18)
  const ids=new Set<string>([selected.knowledgeId])
  for(const e of [...links,...pendingLinks]){if(e.node===selected.knowledgeId)ids.add(e.target);if(e.target===selected.knowledgeId)ids.add(e.node)}
  return [...ids].slice(0,23).flatMap(id=>byId.get(id)?[byId.get(id)!]:[])
 },[selected,plots,links,pendingLinks,byId])
 const positions=new Map<string,Position>()
 for(const [i,p] of shown.entries()){
  const center=selected&&i===0,ordinal=selected?i-1:i,n=Math.max(1,shown.length-(selected?1:0))
  const angle=ordinal*2*Math.PI/n-Math.PI/2
  positions.set(p.knowledgeId,{x:center?410:410+277*Math.cos(angle),y:center?240:240+165*Math.sin(angle)})
 }
 const groupIds=[...new Set(shown.map(p=>p.planetId))].slice(0,12)
 const groups=groupIds.flatMap((id,i)=>{
  const node=planets.find(p=>p.id===id);if(!node)return []
  const angle=i*2*Math.PI/Math.max(1,groupIds.length)-Math.PI/2
  return [{node,at:{x:410+345*Math.cos(angle),y:240+208*Math.sin(angle)}}]
 })
 const visibleIds=new Set(shown.map(p=>p.knowledgeId))
 const formalEdges=links.filter(e=>visibleIds.has(e.node)&&visibleIds.has(e.target))
 const pendingEdges=pendingLinks.filter(e=>visibleIds.has(e.node)&&visibleIds.has(e.target))
 function edge(e:SurfaceLink,pending=false){
  const a=positions.get(e.node),b=positions.get(e.target);if(!a||!b)return null
  const dx=b.x-a.x,dy=b.y-a.y,len=Math.hypot(dx,dy);if(len<1)return null
  const style:EdgeStyle=pending?{color:'#9da5b4',dash:'7 7',label:'待证 · 不可航行'}:relationStyle(e.kind)
  const start={x:a.x+dx/len*24,y:a.y+dy/len*24},end={x:b.x-dx/len*28,y:b.y-dy/len*28}
  const bend=16*(e.node.localeCompare(e.target)>0?-1:1)
  return <path key={(pending?'pending:':'formal:')+e.id} data-relation-id={pending?undefined:e.id} data-pending-relation-id={pending?e.id:undefined}
    data-source-knowledge={e.node} data-target-knowledge={e.target} data-relation-kind={e.kind} d={'M'+start.x+' '+start.y+' Q'+((start.x+end.x)/2-dy/len*bend)+' '+((start.y+end.y)/2+dx/len*bend)+' '+end.x+' '+end.y}
    fill="none" stroke={style.color} strokeDasharray={style.dash} strokeWidth={pending?1.4:2} opacity=".84" markerEnd={pending?undefined:'url(#'+key+'-'+(e.kind==='依赖'?'pre':e.kind==='应用'?'app':'cmp')+')'}><title>{byId.get(e.node)?.name} → {byId.get(e.target)?.name} · {style.label}</title></path>
 }
 return <><div className="v2r-graph-layerbar" aria-label="图谱关系图层">
  <label><input type="checkbox" checked={layers.membership} onChange={e=>setLayers({...layers,membership:e.target.checked})}/>包含 / 归属</label>
  <label><input type="checkbox" checked={layers.formal} onChange={e=>setLayers({...layers,formal:e.target.checked})}/>正式知识关系</label>
  <label><input type="checkbox" checked={layers.pending} onChange={e=>setLayers({...layers,pending:e.target.checked})}/>待证</label>
 </div>
 <Viewport name="正式知识关系网络" focus={selected?positions.get(selected.knowledgeId):undefined} focusKey={selected?.id}>
  <defs>
   <radialGradient id={key+'glow'}><stop offset="0" stopColor="#1d4867" stopOpacity=".48"/><stop offset="1" stopColor="#091321" stopOpacity="0"/></radialGradient>
   {([['pre','#f4c677'],['app','#76c6e4'],['cmp','#bd9bea']] as const).map(([id,color])=><marker key={id} id={key+'-'+id} markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0 0 L7 3.5 L0 7z" fill={color}/></marker>)}
  </defs>
  <ellipse cx="410" cy="240" rx="380" ry="235" fill={'url(#'+key+'glow)'} pointerEvents="none"/>
  <ellipse cx="410" cy="240" rx="277" ry="165" stroke="#87a1ba" strokeOpacity=".12" fill="none" strokeDasharray="3 9" pointerEvents="none"/>
  {layers.membership&&groups.map(({node,at})=><g key={node.id} data-membership-planet={node.id}>
    {shown.filter(p=>p.planetId===node.id).map(p=>{const v=positions.get(p.knowledgeId)!;return <line key={p.id} x1={at.x} y1={at.y} x2={v.x} y2={v.y} stroke="#6f9db5" strokeWidth="1" strokeDasharray="2 6" opacity=".52"><title>{node.name} 包含 {p.name}（归属，不是正式关系）</title></line>})}
    <rect x={at.x-52} y={at.y-13} width="104" height="26" rx="13" fill="#163047" stroke="#557b91"/>
    <text x={at.x} y={at.y+4} textAnchor="middle" fill="#b3d6eb" fontSize="11">{cut(node.name,11)}</text>
  </g>)}
  {layers.pending&&pendingEdges.map(e=>edge(e,true))}
  {layers.formal&&formalEdges.map(e=>edge(e))}
  {shown.map(p=>{const at=positions.get(p.knowledgeId)!,active=p.id===selected?.id,contextual=!matches.has(p.knowledgeId)
   return <g key={p.id} role="button" tabIndex={0} aria-label={'网络节点 · '+p.name+(contextual?' · 关系上下文':'')} aria-pressed={active}
    data-context-only={contextual?'true':undefined} data-knowledge-id={p.knowledgeId} data-plot-id={p.id}
    onClick={()=>onSelect(p)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(p)}}}>
    {active&&<circle cx={at.x} cy={at.y} r="34" fill="#e6bb66" opacity=".12"/>}
    <circle cx={at.x} cy={at.y} r="23" fill={active?'#855e26':p.status==='unlocked'?'#29545a':'#283f59'} stroke={active?'#f8d18a':'#9ec5dc'} strokeWidth={active?2.6:1.2} strokeDasharray={contextual?'4 3':undefined}/>
    <circle cx={at.x} cy={at.y} r="5" fill={active?'#ffe6ad':p.status==='unlocked'?'#90d6c0':'#a8c9e6'}/>
    <text x={at.x} y={at.y+38} textAnchor="middle" fontSize="12" fill="#ecf3fd" stroke="#091725" strokeWidth="3" paintOrder="stroke">{cut(p.name,14)}</text><title>{p.name}{contextual?'（直接关系上下文，不匹配当前筛选）':''}</title>
   </g>})}
 </Viewport>
 <div className="v2r-graph-legend"><span className="membership">归属（虚点）</span><span className="prerequisite">先修 / 依赖</span><span className="application">应用</span><span className="analogy">对比 / 类比</span><span className="pending">待证（虚线）</span></div>
 {shown.length<(selected?new Set([selected.knowledgeId,...links.filter(e=>e.node===selected.knowledgeId||e.target===selected.knowledgeId).flatMap(e=>[e.node,e.target])]).size:plots.length)&&<p className="v2r-graph-hint">图中展示当前筛选或直接关联的局部节点；完整知识可从列表查找。</p>}
 </>
}

function useNarrow(){
 const [narrow,setNarrow]=useState(false)
 useEffect(()=>{
  if(!window.matchMedia)return
  const m=window.matchMedia('(max-width:740px)');setNarrow(m.matches)
  const change=()=>setNarrow(m.matches)
  m.addEventListener?.('change',change);return()=>m.removeEventListener?.('change',change)
 },[])
 return narrow
}
export function LearningRouteGraph({route,selected,onSelect}:{route:NavRoute;selected?:number;onSelect:(step:NavStep)=>void}){
 const narrow=useNarrow(),[page,setPage]=useState(0),size=narrow?6:16,cols=narrow?2:4,steps=route.steps
 const pageCount=Math.max(1,Math.ceil(steps.length/size))
 useEffect(()=>{const index=steps.findIndex(s=>s.number===selected);if(index>=0)setPage(Math.floor(index/size));else setPage(0)},[route.id,selected,steps,size])
 const visible=steps.slice(page*size,(page+1)*size)
 const positions=visible.map((_,i)=>({x:95+(i%cols)*210,y:92+Math.floor(i/cols)*112}))
 const width=narrow?410:820,height=Math.max(260,Math.ceil(visible.length/cols)*112+100)
 const focus=positions[visible.findIndex(s=>s.number===selected)]
 return <><Viewport name="真实编号学习路线" wide={width} high={height} focus={focus} focusKey={route.id+':'+page}>
 {visible.slice(1).map((step,i)=>{const a=positions[i],b=positions[i+1],same=a.y===b.y,mid=same?(a.x+b.x)/2:width-64
  return <path key={step.number} data-learning-edge-from={visible[i].number} data-learning-edge-to={step.number}
    d={'M'+a.x+' '+a.y+' C'+mid+' '+a.y+' '+mid+' '+b.y+' '+b.x+' '+b.y} stroke={step.skipped?'#b0a7ca':'#e5c17e'} strokeWidth="2" strokeDasharray={step.skipped?'3 7':undefined} opacity=".72" fill="none"/>})}
 {visible.map((step,i)=>{const at=positions[i],active=step.number===selected,status=routeStepStatus(step),verified=step.verification==='met'||step.verification===undefined&&step.done
  return <g role="button" tabIndex={0} key={step.nodeId+':'+step.number} aria-label={'查看阶段 '+step.number} aria-pressed={active} data-stage-number={step.number} data-stage-node={step.nodeId} onClick={()=>onSelect(step)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(step)}}}>
    <rect x={at.x-80} y={at.y-32} width="160" height="68" rx="14" fill={active?'#4c4028':'#172d42'} stroke={active?'#f7d183':step.missing?'#878b9a':verified?'#81c9b3':'#6b93b5'} strokeWidth={active?2.5:1.2} strokeDasharray={step.missing?'5 4':undefined}/>
    <circle cx={at.x-57} cy={at.y-8} r="13" fill={verified?'#285c59':active?'#b18c4f':'#31516e'}/>
    <text x={at.x-57} y={at.y-4} textAnchor="middle" fill="#ffebc8" fontSize="11">{step.number}</text>
    <text x={at.x+9} y={at.y-5} textAnchor="middle" fill="#edf5ff" fontSize="13">{cut(step.name,9)}</text>
    <text x={at.x} y={at.y+17} textAnchor="middle" fill="#b4c9df" fontSize="11">{status}{step.skipped?' · 已跳过前置':''}</text><title>阶段 {step.number} · {step.name} · {status}{step.skipped?' · 上一阶段的先修已跳过':''}</title>
  </g>})}
 </Viewport>
 {pageCount>1&&<nav aria-label="路线分页"><button disabled={page<=0} onClick={()=>setPage(p=>p-1)}>上一组</button><span>第 {page+1} / {pageCount} 组 · {steps.length} 阶段</span><button disabled={page+1>=pageCount} onClick={()=>setPage(p=>p+1)}>下一组</button></nav>}
 </>}
