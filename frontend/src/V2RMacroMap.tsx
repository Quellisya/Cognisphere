import {useId,useMemo,useState} from 'react'
import {projectBodies,type SceneBody,type VisibleBody} from './V2RSceneModel'
import {projectFormalRoutes,type OrbitPlot} from './V2ROrbitRouteModel'
import type {NavigationEdge} from './V2RNavigationLayers'
import {MacroBackdrop} from './V2RMacroBackdrop'
import {MacroCoreArt,MacroGalaxyArt,MacroPlanetArt} from './V2RMacroCelestialArt'
import './v2r-macro-map.css'
type Props={
 bodies:readonly SceneBody[];scopeId?:string;selectedId?:string
 onSelect?:(id:string)=>void;onScope?:(id:string)=>void;onCore?:()=>void;onManagementStar?:(galaxyId:string)=>void
 links?:readonly NavigationEdge[];plots?:readonly OrbitPlot[];language?:'zh-CN'|'en'
}
const W=720,H=460,CX=W/2,CY=H/2
type Point={x:number;y:number}
const EMPTY_EDGES:readonly NavigationEdge[]=[],EMPTY_PLOTS:readonly OrbitPlot[]=[]
export function macroPoint(xyz:readonly [number,number,number],scopeId:string):Point{
 return {x:CX+xyz[0]*18.4,y:CY-(scopeId?xyz[2]*12.8:xyz[1]*16.9)}
}
type LabelBox={x:number;y:number;w:number;h:number}
function glyphRadius(b:VisibleBody){return b.role==='core'?50:b.role==='galaxy'?42:b.role==='management-star'?29:22}
function overlap(a:LabelBox,b:LabelBox){
 return Math.max(0,Math.min(a.x+a.w,b.x+b.w)-Math.max(a.x,b.x))*Math.max(0,Math.min(a.y+a.h,b.y+b.h)-Math.max(a.y,b.y))
}
export function macroLabelLayout(bodies:readonly VisibleBody[],scopeId:string,compact=false,selectedId="",language="zh-CN"){
 const anchors=bodies.map(b=>({b,p:macroPoint(b.xyz,scopeId),r:glyphRadius(b)}))
 const obstacles=anchors.map(({p,r})=>({x:p.x-r-3,y:p.y-r-3,w:2*r+6,h:2*r+6}))
 const out=new Map<string,LabelBox>()
 // Stable order independent of API ordering and names; own core always gets
 // its default position first. Only label coordinates change, never the glyphs.
 const priority=(b:VisibleBody)=>compact&&(b.id===selectedId||b.ownerId===selectedId)?0:b.role==='core'||b.role==='management-star'?1:2
 const sorted=[...anchors].sort((a,b)=>priority(a.b)-priority(b.b)||Number(a.b.role!=='core')-Number(b.b.role!=='core')||a.b.id.localeCompare(b.b.id))
 for(const {b,p,r} of sorted){
  const key=b.role+':'+b.id,w=compact?Math.min(284,Math.max(77,Array.from((b.role==="core"&&language==="en"?"Cognition Core":b.name).slice(0,14)).reduce((n,c)=>n+(c.charCodeAt(0)<128?12:21),0)+10)):Math.min(176,Math.max(66,b.name.length*13.2)),h=compact?33:24
  const candidates:LabelBox[]=[]
  for(const gap of [5,16,31,50,75]){
   const positions=[[p.x-w/2,p.y+r+gap],[p.x-w/2,p.y-r-gap-h],[p.x+r+gap,p.y-h/2],[p.x-r-gap-w,p.y-h/2],
    [p.x+r*.7+gap,p.y+r*.7+gap],[p.x-r*.7-gap-w,p.y+r*.7+gap],[p.x+r*.7+gap,p.y-r*.7-gap-h],[p.x-r*.7-gap-w,p.y-r*.7-gap-h]]
   for(const [x,y] of positions)candidates.push({x:Math.max(7,Math.min(W-w-7,x)),y:Math.max(7,Math.min(H-h-7,y)),w,h})
  }
  const taken=[...obstacles,...out.values()].map(a=>({x:a.x-2,y:a.y-2,w:a.w+4,h:a.h+4}))
  let best=candidates[0],bestCost=Infinity
  for(let i=0;i<candidates.length;i++){
   const c=candidates[i],cost=taken.reduce((sum,a)=>sum+overlap(c,a),0)*1000+i
   if(cost<bestCost){best=c;bestCost=cost}
   if(cost===i)break
  }
  if(!compact||bestCost<1000||priority(b)<2)out.set(key,best)
 }
 return out
}
export function V2RMacroMap({bodies,scopeId='',selectedId='',onSelect,onScope,onCore,onManagementStar,links=EMPTY_EDGES,plots=EMPTY_PLOTS,language='zh-CN'}:Props){
 const en=language==='en',gid='macro'+useId().replace(/[^a-zA-Z0-9_-]/g,'')
 const [zoom,setZoom]=useState(1),[page,setPage]=useState(0)
 const projected=useMemo(()=>projectBodies(bodies,scopeId),[bodies,scopeId])
 const pageCount=Math.max(1,Math.ceil((projected.length-1)/14)),actualPage=Math.min(page,pageCount-1)
 const visible=[projected[0],...projected.slice(1+actualPage*14,15+actualPage*14)]
 const visibleIds=visible.map(b=>b.id)
 const labelLayout=macroLabelLayout(visible,scopeId),compactLabels=macroLabelLayout(visible,scopeId,true,selectedId,language)
 const nav=projectFormalRoutes(links,plots,bodies,scopeId,visibleIds)
 const current=bodies.find(b=>b.id===scopeId)
 const roleName=(b:VisibleBody)=>b.role==='core'?(en?'Cognition Core':'认知核心'):b.role==='management-star'?(en?'Management star':'管理恒星'):b.role==='galaxy'?(en?'Galaxy':'星系'):b.role==='moon'?(en?'Moon':'卫星'):(en?'Planet':'行星')
 function select(b:VisibleBody){if(b.role==='core'){onCore?.();return}if(b.role==='management-star'&&b.ownerId&&onManagementStar){onManagementStar(b.ownerId);return}if(b.ownerId)onSelect?.(b.ownerId)}
 return <div className="v2r-macro-map" data-testid="v2r-macro-map" data-v2r-macro-map="" data-scope-id={scopeId}>
  <div className="v2r-macro-heading">
   <span><strong>{current?.name??(en?'Personal universe':'个人宇宙')}</strong><small>{en?'  ·  2D projection':' · 轻量星图'}</small></span>
   <div className="v2r-macro-zoom">
    <button type="button" aria-label={en?'Zoom out':'缩小星图'} onClick={()=>setZoom(z=>Math.max(.75,z-.25))} disabled={zoom<=.75}>−</button>
    <button type="button" aria-label={en?'Reset zoom':'还原星图缩放'} onClick={()=>setZoom(1)}>{Math.round(zoom*100)}%</button>
    <button type="button" aria-label={en?'Zoom in':'放大星图'} onClick={()=>setZoom(z=>Math.min(1.5,z+.25))} disabled={zoom>=1.5}>＋</button>
   </div>
  </div>
  <svg viewBox={`0 0 ${W} ${H}`} aria-label={en?'Interactive 2D universe map':'可交互的二维宇宙星图'} role="group">
   <defs>
    <marker id={gid+'-arrow'} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0L10 5 0 10Z" fill="#e9d1a0"/></marker>
   </defs>
   <MacroBackdrop gid={gid}/>
   <g transform={`translate(${CX} ${CY}) scale(${zoom}) translate(-${CX} -${CY})`}>
    {scopeId&&visible.slice(1).map(b=>{
      const {x,y}=macroPoint(b.xyz,scopeId),rx=Math.max(19,Math.hypot(x-CX,(y-CY)*1.44)),ry=rx*.61
      return <ellipse key={b.id} cx={CX} cy={CY} rx={rx} ry={ry} fill="none" stroke="#89a9c5" opacity=".16" strokeDasharray="2 5"/>
    })}
    {nav.rows.map(r=>{
     const a=nav.endpoints.get(r.node),b=nav.endpoints.get(r.target);if(!a||!b)return null
     const aa=macroPoint(a.position,scopeId),bb=macroPoint(b.position,scopeId)
     const dx=bb.x-aa.x,dy=bb.y-aa.y,len=Math.hypot(dx,dy)
     if(len<15)return null
     const trimA=Math.min(len*.26,a.portal?10:scopeId?23:42),trimB=Math.min(len*.30,b.portal?12:scopeId?24:44)
     const p={x:aa.x+dx/len*trimA,y:aa.y+dy/len*trimA},q={x:bb.x-dx/len*trimB,y:bb.y-dy/len*trimB}
     const mx=(p.x+q.x)/2,my=(p.y+q.y)/2-18
     return <g key={r.id} data-route-id={r.id} data-edge-count={r.count}><title>{r.sourceLabel} → {r.targetLabel} ({r.count})</title>
      <path d={`M${p.x} ${p.y}Q${mx} ${my} ${q.x} ${q.y}`} stroke="#f2c885" fill="none" strokeWidth="3.1" opacity=".3"/>
      <path d={`M${p.x} ${p.y}Q${mx} ${my} ${q.x} ${q.y}`} stroke="#f7dcad" fill="none" strokeWidth="1" markerEnd={`url(#${gid}-arrow)`}/>
      {r.count>1&&<text x={mx} y={my} textAnchor="middle" className="v2r-macro-route-count">{r.count}</text>}
     </g>
    })}
    {[...nav.endpoints].filter(([,a])=>a.portal&&nav.rows.some(r=>r.node===a.planetId||r.target===a.planetId||r.node==='portal:'+a.planetId||r.target==='portal:'+a.planetId)).map(([id,a])=>{const p=macroPoint(a.position,scopeId);return <g key={id} transform={`translate(${p.x} ${p.y})`}><path d="M0 -9 9 0 0 9 -9 0Z" fill="#afbddf" stroke="#f3e2ad"/><title>{a.label}</title></g>})}
    {visible.map(b=>{
     const p=macroPoint(b.xyz,scopeId),selected=(!!b.ownerId&&selectedId===b.ownerId)||(!selectedId&&b.role==='core')
     const R=glyphRadius(b)
     function labelMarkup(label:LabelBox|undefined,compact:boolean){
      if(!label)return null
      const lx=label.x-p.x,ly=label.y-p.y,dx=lx+label.w/2,dy=ly+label.h/2,dist=Math.hypot(dx,dy)
      const moved=Math.abs(dx)>2||Math.abs(ly-R-5)>2
      const leadX=dx*(R+1)/Math.max(1,dist),leadY=dy*(R+1)/Math.max(1,dist)
      const endX=Math.max(lx,Math.min(lx+label.w,leadX)),endY=Math.max(ly,Math.min(ly+label.h,leadY))
      return <g className={compact?'v2r-atlas-compact-label':'v2r-atlas-normal-label'}>
       {moved&&<path d={`M${leadX} ${leadY}L${endX} ${endY}`} stroke="#a9bad0" strokeWidth={compact?1.2:.85} opacity=".76" pointerEvents="none" fill="none"/>}
       <rect x={lx} y={ly} width={label.w} height={label.h} data-macro-label-for={compact?undefined:b.id||'core'} rx="3.5" fill="#091523" fillOpacity=".94" stroke={selected?"#cbb786":"#8ca7b8"} strokeOpacity={selected?".43":".22"} strokeWidth=".65"/>
       <text x={dx} y={ly+(compact?23:16)} textAnchor="middle" className="v2r-macro-label">{(b.role==='core'?roleName(b):b.name).slice(0,14)}</text>
      </g>
     }
     const action=b.role==='core'?!!onCore:b.role==='management-star'?!!(onManagementStar||onSelect):!!onSelect
     return <g key={b.role+':'+b.id} data-macro-body-id={b.ownerId??undefined} data-role={b.role} data-selected={selected} transform={`translate(${p.x} ${p.y})`} className="v2r-macro-node" role={action?'button':undefined} tabIndex={action?0:undefined} aria-label={b.role==='core'?roleName(b):b.name+' · '+roleName(b)} onClick={()=>select(b)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select(b)}}} onDoubleClick={()=>{if(b.ownerId)onScope?.(b.ownerId)}}>
      <title>{b.name}</title>
      {selected&&<g aria-hidden="true" pointerEvents="none" fill="none" stroke="#eccc91" strokeWidth=".85">{[45,135,225,315].map(angle=><path key={angle} transform={`rotate(${angle}) translate(0 ${-R-4})`} d="M-3 -1.5L0 -3.3 3 -1.5 M0 -3.1v-1.9"/>)}</g>}
      <circle r={R+4} fill="transparent" stroke={selected?'#f3cb87':'transparent'} strokeWidth=".85" strokeDasharray="1.2 3.4" className="v2r-macro-focus-ring"/>
      {b.role==='core'?<MacroCoreArt gid={gid}/>:b.role==='galaxy'?<MacroGalaxyArt body={b} gid={gid}/>:<MacroPlanetArt body={b} gid={gid}/>}
      {labelMarkup(labelLayout.get(b.role+':'+b.id),false)}
      {labelMarkup(compactLabels.get(b.role+':'+b.id),true)}
     </g>
    })}
   </g>
   {visible.length===1&&<text x={CX} y={H-23} className="v2r-macro-empty" textAnchor="middle">{en?'Begin with your first galaxy or planet':'从创建自己的星系与星球开始探索'}</text>}
  </svg>
  <div className="v2r-macro-caption"><span>{en?'Only your existing celestial bodies are shown.':'显示当前范围内真实天体 · 正式航道来自已确认关系'}</span>{pageCount>1&&<span><button type="button" disabled={actualPage===0} onClick={()=>setPage(actualPage-1)}>‹</button> {actualPage+1}/{pageCount} <button type="button" disabled={actualPage+1>=pageCount} onClick={()=>setPage(actualPage+1)}>›</button></span>}</div>
 </div>
}
export default V2RMacroMap

