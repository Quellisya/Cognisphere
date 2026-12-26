import {useId,useMemo,useState} from 'react'
import {projectBodies,stableValue,type SceneBody,type VisibleBody} from './V2RSceneModel'
import {projectFormalRoutes,type OrbitPlot} from './V2ROrbitRouteModel'
import type {NavigationEdge} from './V2RNavigationLayers'
import './v2r-macro-map.css'
type Props={
 bodies:readonly SceneBody[];scopeId?:string;selectedId?:string
 onSelect?:(id:string)=>void;onScope?:(id:string)=>void;onCore?:()=>void;onManagementStar?:(galaxyId:string)=>void
 links?:readonly NavigationEdge[];plots?:readonly OrbitPlot[];language?:'zh-CN'|'en'
}
const W=720,H=460,CX=W/2,CY=H/2,PI=Math.PI
// Decorative background only: a fixed-seed generator avoids correlated
// hashes of adjacent decimal suffixes forming diagonal bands. These 144
// points never enter projection, label, relationship, or selection data.
const MACRO_DUST=(()=>{
 let seed=0x87ad3a41
 const next=()=>{seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;return (seed>>>0)/0x100000000}
 return Array.from({length:144},(_,i)=>{
  const x=next()*W,y=next()*H,size=next(),light=next()
  return {x,y,r:.38+size*.68,opacity:.18+light*.55,fill:i%7===0?'#ffe1ad':i%3===0?'#a8d0f7':'#d1e6f9'}
 })
})()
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
export function macroLabelLayout(bodies:readonly VisibleBody[],scopeId:string){
 const anchors=bodies.map(b=>({b,p:macroPoint(b.xyz,scopeId),r:glyphRadius(b)}))
 const obstacles=anchors.map(({p,r})=>({x:p.x-r-3,y:p.y-r-3,w:2*r+6,h:2*r+6}))
 const out=new Map<string,LabelBox>()
 // Stable order independent of API ordering and names; own core always gets
 // its default position first. Only label coordinates change, never the glyphs.
 const sorted=[...anchors].sort((a,b)=>Number(a.b.role!=='core')-Number(b.b.role!=='core')||a.b.id.localeCompare(b.b.id))
 for(const {b,p,r} of sorted){
  const key=b.role+':'+b.id,w=Math.min(176,Math.max(66,b.name.length*13.2)),h=24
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
  out.set(key,best)
 }
 return out
}
const tone=(s:string)=>/^#[0-9a-f]{6}$/i.test(s)?s:'#85aaca'
function Spiral({body,gid}:{body:VisibleBody;gid:string}){
 const seed=stableValue(body.id),arms=seed>.66?3:2
 const tilt=seed*85-42,elliptic=seed<.25
 const tint=tone(body.color)
 // Filled luminance fields and individually shaped dust filaments, with a
 // deterministic stable shape per actual ID. Decorative particles aren't entities.
 const armsPath=Array.from({length:arms},(_,j)=>{
  const pts=Array.from({length:36},(_,i)=>{
   const t=i/35,r=4+31*t,a=j*2*PI/arms+t*4.8
   return [Math.cos(a)*r,Math.sin(a)*r*.67]
  })
  return pts.map(([x,y],i)=>(i?'L':'M')+x.toFixed(2)+' '+y.toFixed(2)).join(' ')
 })
 return <g transform={'rotate('+tilt+')'}>
  <ellipse rx="41" ry="28" fill={`url(#${gid}-halo)`} opacity=".66"/>
  <ellipse rx="31" ry="19" fill={tint} opacity=".14" filter={`url(#${gid}-mist)`}/>
  {!elliptic&&armsPath.map((d,i)=><g key={i}>
   <path d={d} fill="none" stroke={tint} strokeWidth="11" opacity=".26" strokeLinecap="round" filter={`url(#${gid}-mist)`}/>
   <path d={d} fill="none" stroke={tint} strokeWidth="4.2" opacity=".60" strokeLinecap="round"/>
   <path d={d} fill="none" stroke="#f9dfb3" strokeWidth="1.15" opacity=".6" strokeDasharray="1.8 3.4"/>
  </g>)}
  {elliptic&&<><ellipse rx="29" ry="15" fill="none" stroke={tint} opacity=".46" strokeWidth="7" filter={`url(#${gid}-mist)`}/><ellipse rx="24" ry="11" fill="none" stroke="#e7cfac" opacity=".38" strokeWidth="1.4"/></>}
  {Array.from({length:43},(_,i)=>{
   const a=stableValue(body.id+'-a'+i)*2*PI,r=5+stableValue(body.id+'-r'+i)*33
   return <circle key={i} cx={Math.cos(a)*r} cy={Math.sin(a)*r*.59} r={.45+stableValue(body.id+'-s'+i)*.7} fill={i%3?tint:'#ffebc4'} opacity=".65"/>
  })}
  <ellipse rx="13" ry="7" fill={`url(#${gid}-sun)`}/>
  <ellipse rx="4.7" ry="2.8" fill="#fff5d8"/>
 </g>
}
function Core({gid}:{gid:string}){
 return <g>
  <circle r="64" fill={`url(#${gid}-goldHalo)`} opacity=".86"/>
  <circle r="31" fill={`url(#${gid}-coreGlass)`} stroke="#b7d6e7" strokeWidth="1.4"/>
  <circle r="24" fill="#142b46" stroke="#788fa8" strokeWidth="1.8"/>
  <path d="M0 -21 17 -11 17 11 0 21 -17 11 -17 -11Z" fill={`url(#${gid}-coreInner)`} stroke="#fff5ce" strokeWidth="1.2"/>
  <path d="M0 -21V21M-17 -11 17 11M17 -11 -17 11" fill="none" stroke="#b2e7ef" strokeWidth=".9" opacity=".85"/>
  {[[-30,1],[38,.73]].map(([angle,opacity],i)=><g key={i} transform={'rotate('+angle+')'} opacity={opacity}>
   <ellipse rx="47" ry="18" fill="none" stroke="#6a7283" strokeWidth="8"/>
   <ellipse rx="47" ry="18" fill="none" stroke={`url(#${gid}-metal)`} strokeWidth="5.4" strokeDasharray="42 5 20 5"/>
   <ellipse rx="47" ry="18" fill="none" stroke="#e7c98f" strokeWidth="1" strokeDasharray="2 4"/>
   {[0,180].map(a=><g key={a} transform={'rotate('+a+') translate(47 0)'}><rect x="-5" y="-5" width="10" height="10" rx="2" fill="#b79a67" stroke="#eee3c8"/><rect x="-2" y="-2" width="4" height="4" fill="#e4f9ff"/></g>)}
  </g>)}
  <circle r="6" fill="#fff6d7" opacity=".8"/>
 </g>
}
function Planet({body,gid}:{body:VisibleBody;gid:string}){
 const moon=body.role==='moon',sun=body.role==='management-star',r=sun?26:moon?10:18
 const tint=tone(body.color),seed=stableValue(body.id)
 const uid=gid+'-planet-'+body.id.replace(/[^a-zA-Z0-9_-]/g,'_')+'-'+Math.round(seed*1e9)
 return <g>
  <defs>
   <radialGradient id={uid} cx="31%" cy="29%" r="75%"><stop stopColor={sun?'#fff9d9':'#e7f0ed'} offset="0"/><stop stopColor={sun?'#f9ca70':tint} offset=".37"/><stop stopColor={sun?'#cd642d':'#263c61'} offset=".75"/><stop stopColor={sun?'#b64e22':'#081227'} offset="1"/></radialGradient>
   <clipPath id={uid+'clip'}><circle r={r}/></clipPath>
  </defs>
  <circle r={r*(sun?1.8:1.32)} fill={`url(#${gid}-${sun?'goldHalo':'halo'})`}/>
  {sun&&[0,71,149,235].map((a,i)=><path key={a} transform={'rotate('+a+')'} d={`M-${r*.54} -${r*.81} Q0 -${r*(1.42+i*.035)} ${r*.54} -${r*.81}`} fill="none" stroke="#f6a85a" opacity=".7" strokeWidth="1.6"/>)}
  <circle r={r} fill={`url(#${uid})`} stroke={sun?'#ffd897':'#a6c4df'} strokeWidth=".7"/>
  <g clipPath={`url(#${uid}clip)`} transform={'rotate('+(seed*48-24)+')'}>
   {Array.from({length:5},(_,i)=>{
    const y=(i-2)*r*.36,drift=(stableValue(body.id+i)-.5)*r
    return <path key={i} d={`M-${r} ${y}Q-${r*.36} ${y+drift} ${r*.15} ${y-r*.17}T${r} ${y+r*.1}`} fill="none" stroke={sun?'#ffedbb':i%2?'#9ac8ce':'#d7e6ee'} opacity={sun?.35:.23} strokeWidth={r*.11}/>
   })}
  </g>
  {!sun&&!moon&&seed>.48&&<g transform={'rotate('+(seed*40-20)+')'}><path d={`M-${r*1.55} 0A${r*1.55} ${r*.46} 0 0 0 ${r*1.55} 0`} stroke="#aec3b4" strokeWidth="2.3" opacity=".73" fill="none"/><path d={`M-${r*1.55} 0A${r*1.55} ${r*.46} 0 0 1 ${r*1.55} 0`} stroke="#8799b6" strokeWidth="1" opacity=".4" fill="none"/></g>}
 </g>
}
export function V2RMacroMap({bodies,scopeId='',selectedId='',onSelect,onScope,onCore,onManagementStar,links=EMPTY_EDGES,plots=EMPTY_PLOTS,language='zh-CN'}:Props){
 const en=language==='en',gid='macro'+useId().replace(/[^a-zA-Z0-9_-]/g,'')
 const [zoom,setZoom]=useState(1),[page,setPage]=useState(0)
 const projected=useMemo(()=>projectBodies(bodies,scopeId),[bodies,scopeId])
 const pageCount=Math.max(1,Math.ceil((projected.length-1)/14)),actualPage=Math.min(page,pageCount-1)
 const visible=[projected[0],...projected.slice(1+actualPage*14,15+actualPage*14)]
 const visibleIds=visible.map(b=>b.id)
 const labelLayout=macroLabelLayout(visible,scopeId)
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
    <linearGradient id={gid+'-space'} x2="1" y2="1"><stop stopColor="#0c1c32"/><stop offset=".5" stopColor="#0c1630"/><stop offset="1" stopColor="#14182c"/></linearGradient>
    <radialGradient id={gid+'-nebula'}><stop stopColor="#456b91" stopOpacity=".35"/><stop offset=".5" stopColor="#446181" stopOpacity=".13"/><stop offset="1" stopColor="#354d74" stopOpacity="0"/></radialGradient>
    <radialGradient id={gid+'-halo'}><stop stopColor="#b1dafa" stopOpacity=".42"/><stop offset="1" stopColor="#b1dafa" stopOpacity="0"/></radialGradient>
    <radialGradient id={gid+'-goldHalo'}><stop stopColor="#e5b975" stopOpacity=".44"/><stop offset=".55" stopColor="#b07b45" stopOpacity=".17"/><stop offset="1" stopColor="#b07b45" stopOpacity="0"/></radialGradient>
    <radialGradient id={gid+'-sun'}><stop stopColor="#fff2cd"/><stop offset=".5" stopColor="#ffdaa2"/><stop offset="1" stopColor="#efb876" stopOpacity="0"/></radialGradient>
    <radialGradient id={gid+'-coreGlass'} cx=".3" cy=".25" r=".8"><stop stopColor="#adc6d9"/><stop offset=".45" stopColor="#395c78"/><stop offset="1" stopColor="#121e35"/></radialGradient>
    <linearGradient id={gid+'-metal'} x2="0" y2="1"><stop stopColor="#ffecba"/><stop offset=".43" stopColor="#c1a574"/><stop offset="1" stopColor="#61768e"/></linearGradient>
    <linearGradient id={gid+'-coreInner'} x2="1" y2="1"><stop stopColor="#f8ebc2"/><stop offset=".47" stopColor="#7cb4c8"/><stop offset="1" stopColor="#4c678b"/></linearGradient>
    <filter id={gid+'-mist'} x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="3.2"/></filter>
    <marker id={gid+'-arrow'} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0L10 5 0 10Z" fill="#e9d1a0"/></marker>
   </defs>
   <rect width={W} height={H} rx="15" fill={`url(#${gid}-space)`}/>
   <ellipse cx="180" cy="80" rx="360" ry="170" fill={`url(#${gid}-nebula)`} transform="rotate(-18 180 80)"/>
   <ellipse cx="580" cy="380" rx="320" ry="160" fill={`url(#${gid}-nebula)`} opacity=".5"/>
   <g data-macro-dust="" aria-hidden="true" pointerEvents="none">
    {MACRO_DUST.map((star,i)=><circle key={i} cx={star.x} cy={star.y} r={star.r} fill={star.fill} opacity={star.opacity}/>)}
   </g>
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
     const R=glyphRadius(b),label=labelLayout.get(b.role+':'+b.id)!
     const lx=label.x-p.x,ly=label.y-p.y,dx=lx+label.w/2,dy=ly+label.h/2,dist=Math.hypot(dx,dy)
     const moved=Math.abs(dx)>2||Math.abs(ly-R-5)>2
     const leadX=dx*(R+1)/Math.max(1,dist),leadY=dy*(R+1)/Math.max(1,dist)
     const endX=Math.max(lx,Math.min(lx+label.w,leadX)),endY=Math.max(ly,Math.min(ly+label.h,leadY))
     const action=b.role==='core'?!!onCore:b.role==='management-star'?!!(onManagementStar||onSelect):!!onSelect
     return <g key={b.role+':'+b.id} data-macro-body-id={b.ownerId??undefined} data-role={b.role} data-selected={selected} transform={`translate(${p.x} ${p.y})`} className="v2r-macro-node" role={action?'button':undefined} tabIndex={action?0:undefined} aria-label={b.role==='core'?roleName(b):b.name+' · '+roleName(b)} onClick={()=>select(b)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select(b)}}} onDoubleClick={()=>{if(b.ownerId)onScope?.(b.ownerId)}}>
      <title>{b.name}</title>
      <circle r={R+4} fill="transparent" stroke={selected?'#f3cb87':'transparent'} strokeWidth="1.5" strokeDasharray="3 5" className="v2r-macro-focus-ring"/>
      {b.role==='core'?<Core gid={gid}/>:b.role==='galaxy'?<Spiral body={b} gid={gid}/>:<Planet body={b} gid={gid}/>}
      {moved&&<path d={`M${leadX} ${leadY}L${endX} ${endY}`} stroke="#a9bad0" strokeWidth=".85" opacity=".76" pointerEvents="none" fill="none"/>}
      <rect x={lx} y={ly} width={label.w} height={label.h} data-macro-label-for={b.id||'core'} rx="5" fill="#111e34" opacity=".9"/>
      <text x={dx} y={ly+16} textAnchor="middle" className="v2r-macro-label">{(b.role==='core'?roleName(b):b.name).slice(0,14)}</text>
     </g>
    })}
   </g>
   {visible.length===1&&<text x={CX} y={H-23} className="v2r-macro-empty" textAnchor="middle">{en?'Begin with your first galaxy or planet':'从创建自己的星系与星球开始探索'}</text>}
  </svg>
  <div className="v2r-macro-caption"><span>{en?'Only your existing celestial bodies are shown.':'显示当前范围内真实天体 · 正式航道来自已确认关系'}</span>{pageCount>1&&<span><button type="button" disabled={actualPage===0} onClick={()=>setPage(actualPage-1)}>‹</button> {actualPage+1}/{pageCount} <button type="button" disabled={actualPage+1>=pageCount} onClick={()=>setPage(actualPage+1)}>›</button></span>}</div>
 </div>
}
export default V2RMacroMap

