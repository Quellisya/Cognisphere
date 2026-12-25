import {useId,useMemo,useState} from 'react'
import type {Body} from './BodyEditor'
import {c3String,c3Value,type C3Item,type C3Proposal,type C3Relation} from './C3ApprovalClient'

const W=460,H=290
type Point={x:number;y:number}
type Node={id:string;name:string;point:Point;kind:'body'|'note';items:string[]}
type Edge={id:string;node:string;target:string;kind:string;status:string;items:string[]}
const limit=(v:number,lo:number,hi:number)=>Math.min(hi,Math.max(lo,v))
const compact=(v:string)=>Array.from(v).length>15?Array.from(v).slice(0,14).join('')+'…':v
const objectId=(item:C3Item,side:'before'|'after')=>c3String(c3Value(item,side).id)
const anchor=(body:Body):Point=>({x:29+limit(body.x,0,100)*(W-58)/100,y:38+limit(body.y,0,100)*148/100})

type Caption={x:number;y:number;width:number;height:number}
type PlottedNode={node:Node;point:Point;name:string;ghost:boolean;caption?:Caption;coincident:number}
const overlap=(a:Caption,b:Caption)=>a.x<b.x+b.width+2&&a.x+a.width+2>b.x&&a.y<b.y+b.height+2&&a.y+a.height+2>b.y
const samePoint=(a:Point,b:Point)=>a.x===b.x&&a.y===b.y

/** Position only annotation boxes, never the actual spatial anchors or edge endpoints.
 * Stable ID ordering makes the placement independent of the active selection. */
function placeCaptions(nodes:Iterable<Node>,bodies:Map<string,Body>):PlottedNode[]{
 const plotted=[...nodes].map(node=>{
  const actual=bodies.get(node.id),point=actual?anchor(actual):node.point
  return {node,point,name:actual?.name||node.name,ghost:node.kind==='body'&&!actual,coincident:0} as PlottedNode
 }).sort((a,b)=>a.node.id.localeCompare(b.node.id))
 const occupied:Caption[]=plotted.map(({point})=>({x:point.x-9,y:point.y-9,width:18,height:18}))
 for(const entry of plotted){
  const {point,node,name}=entry
  entry.coincident=plotted.filter(p=>samePoint(p.point,point)).length
  // Reserve worst-case space for the absence marker on both sides.
  const width=Math.min(172,Math.max(44,Array.from(compact(name)).length*10+22)),height=16
  const top=node.kind==='body'?4:196,bottom=node.kind==='body'?180:286
  const candidates:Caption[]=[]
  for(const dy of (node.kind==='body'?[-29,12,-49,32,-69,52]:[12,-29,32,-49]))
   for(const dx of [0,-width/2-10,width/2+10,-width-12,width+12])
    candidates.push({x:limit(point.x-width/2+dx,4,W-width-4),y:limit(point.y+dy,top,bottom-height),width,height})
  // A bounded fallback searches the remaining visible slots for dense or coincident anchors.
  const rest:Caption[]=[]
  for(let y=top;y<=bottom-height;y+=18)for(let x=4;x<=W-width-4;x+=12)rest.push({x,y,width,height})
  rest.sort((a,b)=>Math.hypot(a.x+width/2-point.x,a.y+height/2-point.y)-Math.hypot(b.x+width/2-point.x,b.y+height/2-point.y)||a.y-b.y||a.x-b.x)
  const caption=[...candidates,...rest].find(c=>!occupied.some(b=>overlap(c,b)))
  if(caption){entry.caption=caption;occupied.push(caption)}
 }
 return plotted
}

function scene(plan:C3Proposal){
 const bodies=new Map([...plan.bodiesAfter,...plan.bodiesBefore].map(body=>[body.id,body]))
 const nodes=new Map<string,Node>(), labelById=new Map((plan.targets??[]).map(x=>[x.id,x.title]))
 const noteIds=new Set<string>(), itemByTarget=new Map<string,string[]>(), itemByEdge=new Map<string,string[]>()
 const add=(map:Map<string,string[]>,key:string,id:string)=>{if(key&&!map.get(key)?.includes(id))map.set(key,[...map.get(key)??[],id])}
 const activeBodyIds=new Set<string>()
 const forBody=(id:string)=>{if(id&&bodies.has(id))activeBodyIds.add(id)}
 const dataRows={before:plan.relationsBefore??[],after:plan.relationsAfter??[]},unselected:C3Relation[]=[]
 for(const item of plan.items)if(item.kind==='body')for(const side of ['before','after'] as const){
  const row=c3Value(item,side),id=c3String(row.id)
  if(id&&!bodies.has(id)&&typeof row.name==='string'&&typeof row.x==='number'&&Number.isFinite(row.x)&&typeof row.y==='number'&&Number.isFinite(row.y))bodies.set(id,row as Body)
 }
 for(const item of plan.items){
  for(const side of ['before','after'] as const){
   const value=c3Value(item,side), id=objectId(item,side)
   if(item.kind==='body'){forBody(id);forBody(c3String(value.parent));add(itemByTarget,id,item.id)}
   if(item.kind==='relation'){
    add(itemByEdge,id,item.id)
    for(const target of [c3String(value.node),c3String(value.target)])if(target){noteIds.add(target);add(itemByTarget,target,item.id)}
    if(id&&c3String(value.node)&&c3String(value.target)&&!dataRows[side].some(row=>row.id===id)){
     const candidate:C3Relation={id,node:c3String(value.node),nodeTitle:c3String(value.nodeTitle),target:c3String(value.target),targetTitle:c3String(value.targetTitle),kind:c3String(value.kind) as C3Relation['kind'],status:side==='before'?'legacy':'pending',evidence:[]}
     if(side==='before'||plan.selected.includes(item.id))dataRows[side]=[...dataRows[side],candidate]
     else if(!dataRows.before.some(row=>row.id===id&&row.node===candidate.node&&row.target===candidate.target))unselected.push(candidate)
    }
   }
   if(item.kind==='evidence')add(itemByEdge,c3String(value.relationId),item.id)
  }
 }
 const mapEdge=(r:C3Relation):Edge=>{
  noteIds.add(r.node);noteIds.add(r.target)
  if(r.nodeTitle)labelById.set(r.node,r.nodeTitle);if(r.targetTitle)labelById.set(r.target,r.targetTitle)
  for(const itemId of itemByEdge.get(r.id)??[]){add(itemByTarget,r.node,itemId);add(itemByTarget,r.target,itemId)}
  return {id:r.id,node:r.node,target:r.target,kind:r.kind,status:r.status,items:itemByEdge.get(r.id)??[]}
 }
 const edgesBySide={before:dataRows.before.map(mapEdge),after:dataRows.after.map(mapEdge)},ghostEdges=unselected.map(mapEdge)
 for(const target of plan.targets??[]){if(noteIds.has(target.id))forBody(target.planetId??'')}
 for(const id of activeBodyIds){const b=bodies.get(id)!;nodes.set(id,{id,name:b.name,point:anchor(b),kind:'body',items:itemByTarget.get(id)??[]})}
 const ordered=[...noteIds].filter(id=>!nodes.has(id)).sort((a,b)=>a.localeCompare(b)), maxNotes=24
 ordered.slice(0,maxNotes).forEach((id,i)=>{
  const count=Math.min(6,ordered.length), column=i%6, row=Math.floor(i/6), first=ordered.length<6
  nodes.set(id,{id,name:labelById.get(id)||('知识 '+id.slice(0,8)),point:{x:first?(column+.5)*W/count:38+77*column,y:209+20*row},kind:'note',items:itemByTarget.get(id)??[]})
 })
 return {nodes,edgesBySide,ghostEdges,omitted:Math.max(0,ordered.length-maxNotes)}
}

/** Both sides use the same real-coordinate frame and a single viewport state.
 * Knowledge endpoints live on a labelled relation rail, not invented surface coordinates. */
export function C3ChangesMap({plan,focused,onFocus}:{plan:C3Proposal;focused:string;onFocus:(id:string)=>void}){
 const id=useId().replace(/[^a-z0-9_-]/gi,''), [side,setSide]=useState<'before'|'after'>('before')
 const [zoom,setZoom]=useState(1),[pan,setPan]=useState<Point>({x:0,y:0})
 const result=useMemo(()=>scene(plan),[plan])
 const bySide=new Map((side==='before'?plan.bodiesBefore:plan.bodiesAfter).map(body=>[body.id,body]))
 const plotted=placeCaptions(result.nodes.values(),bySide)
 const crowded=plotted.filter(p=>p.coincident>1||!p.caption)
 const otherSide=side==='before'?'after':'before'
 const focusedNode=[...result.nodes.values()].find(n=>n.items.includes(focused))
 const shownEdges=result.edgesBySide[side], absent=[...result.edgesBySide[otherSide].filter(edge=>!shownEdges.some(e=>e.id===edge.id&&e.node===edge.node&&e.target===edge.target)),...result.ghostEdges]
 const select=(items:string[])=>{const item=items.includes(focused)?focused:items[0];if(item)onFocus(item)}
 const move=(x:number,y:number)=>setPan(p=>({x:limit(p.x+x,-260,260),y:limit(p.y+y,-210,210)}))
 const home=()=>{setZoom(1);setPan({x:0,y:0})}
 const focusPoint=()=>{
  const node=focusedNode;if(!node)return
  const b=bySide.get(node.id),p=b?anchor(b):node.point;setPan({x:(W/2-p.x)*zoom,y:(H/2-p.y)*zoom})
 }
 if(!result.nodes.size)return <p className="c3-flow-caption">此次提案没有可在星图对照的天体或知识关系。可在差异列表核对实际变化。</p>
 return <section className="c3-change-map" aria-label="前后星图对照" data-c3-map data-c3-map-side={side} data-c3-map-view={`${zoom},${pan.x},${pan.y}`}>
  <header><div><h3>星图对照</h3><small>只预览所选差异，不移动正式星图。</small></div>
   <div className="c3-flow-switch" aria-label="星图预览侧"><button type="button" aria-pressed={side==='before'} onClick={()=>setSide('before')}>变更前</button><button type="button" aria-pressed={side==='after'} onClick={()=>setSide('after')}>变更后</button></div></header>
  <div className="c3-flow-map-actions" aria-label="星图查看控制">
   <button type="button" aria-label="缩小预览" disabled={zoom<=.75} onClick={()=>setZoom(x=>limit(x-.25,.75,2.25))}>−</button>
   <button type="button" aria-label="还原预览视角" onClick={home}>{Math.round(zoom*100)}%</button>
   <button type="button" aria-label="放大预览" disabled={zoom>=2.25} onClick={()=>setZoom(x=>limit(x+.25,.75,2.25))}>＋</button>
   <button type="button" disabled={!focusedNode} onClick={focusPoint}>居中选中项</button>
  </div>
  <svg viewBox={`0 0 ${W} ${H}`} role="group" tabIndex={0} aria-label="实际受影响对象与航道，可用方向键平移" onKeyDown={e=>{
   if(e.target!==e.currentTarget)return
   const shift:Record<string,[number,number]>={ArrowLeft:[22,0],ArrowRight:[-22,0],ArrowUp:[0,22],ArrowDown:[0,-22]}
   if(shift[e.key]){e.preventDefault();move(...shift[e.key])}
  }}>
   <defs><marker id={id+'-arrow'} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5 0 10Z" fill="currentColor"/></marker></defs>
   <g transform={`translate(${W/2+pan.x} ${H/2+pan.y}) scale(${zoom}) translate(${-W/2} ${-H/2})`}>
    <line x1="16" y1="194" x2={W-16} y2="194" className="c3-map-layer-line"/><text x="20" y="190" className="c3-map-layer-label">知识关系 · 拓扑示意</text>
    {[...absent,...shownEdges].map((edge,index)=>{
     const a=result.nodes.get(edge.node),b=result.nodes.get(edge.target);if(!a||!b)return null
     const ap=bySide.get(a.id),bp=bySide.get(b.id),p=ap?anchor(ap):a.point,q=bp?anchor(bp):b.point, ghost=index<absent.length
     const hit=edge.items.length>0,active=!!focused&&edge.items.includes(focused)
     const curve=`M${p.x} ${p.y} Q${(p.x+q.x)/2} ${Math.min(p.y,q.y)-18} ${q.x} ${q.y}`
     const caption=`${a.name}向${b.name}：${edge.kind}${ghost?'（此侧不存在）':edge.status==='pending'?'（待复核）':''}`
     return <g key={edge.id+':'+index} role={hit?'button':undefined} tabIndex={hit?0:undefined} aria-label={caption} aria-pressed={hit?active:undefined} data-c3-map-edge={edge.id}
      data-absent={ghost} data-active={active} className="c3-map-edge" onClick={()=>select(edge.items)} onKeyDown={e=>{if(hit&&(e.key==='Enter'||e.key===' ')){e.preventDefault();select(edge.items)}}}>
      <title>{caption}</title><path d={curve} stroke="transparent" strokeWidth="14" fill="none"/>
      <path d={curve} className="c3-map-edge-line" markerEnd={`url(#${id}-arrow)`}/></g>
    })}
    {plotted.map(({node,point:p,name,ghost,caption,coincident})=>{
     const active=!!focused&&node.items.includes(focused),hit=node.items.length>0
     const label=name+(ghost?' · 此侧不存在':'')+(coincident>1?' · 共点 '+coincident+' 个对象':'')
     const offset=caption?{x:caption.x-p.x,y:caption.y-p.y}:null
     return <g key={node.id} transform={`translate(${p.x} ${p.y})`} role={hit?'button':undefined} tabIndex={hit?0:undefined} aria-label={label} aria-pressed={hit?active:undefined} data-c3-map-node={node.id}
      data-absent={ghost} data-active={active} data-coincident={coincident} data-c3-anchor-x={p.x} data-c3-anchor-y={p.y} className="c3-map-node" onClick={()=>select(node.items)} onKeyDown={e=>{if(hit&&(e.key==='Enter'||e.key===' ')){e.preventDefault();select(node.items)}}}>
      <title>{label}</title><circle r="9" fill="transparent"/>{node.kind==='body'?<circle r="7" className="c3-map-node-shape"/>:<path d="M0 -6 6 0 0 6 -6 0Z" className="c3-map-node-shape"/>}
      {caption&&offset&&<g className="c3-map-annotation">
       <line x1="0" y1="0" x2={offset.x+caption.width/2} y2={offset.y+caption.height/2} className="c3-map-annotation-line"/>
       <rect x={offset.x} y={offset.y} width={caption.width} height={caption.height} rx="4" className="c3-map-caption-box" data-c3-caption={node.id} data-c3-map-label={node.id}/>
       <text x={offset.x+caption.width/2} y={offset.y+11.5} textAnchor="middle" className="c3-map-node-label">{ghost?'◇ ':''}{compact(name)}</text>
      </g>}
     </g>
    })}</g>
  </svg>
  {crowded.length>0&&<div className="c3-map-crowded">
   <p className="c3-flow-caption">同坐标对象保持原点，使用引线标签区分；空间不足的标签也可在此逐项查看。</p>
   <ul aria-label="共点与密集对象">{crowded.map(({node,name,ghost,coincident})=><li key={node.id}>
    {node.items.length>0?<button type="button" aria-pressed={node.items.includes(focused)} data-c3-map-crowded={node.id} onClick={()=>select(node.items)}>{name}{ghost?' · 此侧不存在':''}{coincident>1?` · 共点 ${coincident}`:''}</button>:<span>{name}{coincident>1?` · 共点 ${coincident}`:''}</span>}
   </li>)}</ul>
  </div>}
  <p className="c3-flow-caption">圆点：天体实际坐标 · 菱形：知识关系端点 · 虚线/空心：该侧不存在。切换前后不重置缩放和平移。{result.omitted?`其余 ${result.omitted} 个端点请在列表核对。`:''}
   {focused&&!focusedNode?'所选项目没有可在当前对照中定位的坐标，请查看差异详情。':''}</p>
 </section>
}
