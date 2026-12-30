import {memo, useId} from 'react'
import type {VisibleBody} from './V2RSceneModel'

// Original miniatures, rendered in object-local coordinates. The parent owns all
// navigation, geometry and hit testing. Texture does not encode learning state.
type ObjectProps = {gid:string; body:VisibleBody}
const tau=Math.PI*2
const seq=(n:number)=>Array.from({length:n},(_,i)=>i)
const fmt=(v:number)=>v.toFixed(2)
function seedOf(key:string) {
 let h=2166136261
 for (const c of key) h=Math.imul(h^c.charCodeAt(0),16777619)
 return (h^(h>>>16))>>>0
}
function random(seed:number){
 let n=seed
 return ()=>{n=(n+0x6d2b79f5)|0;let v=Math.imul(n^(n>>>15),1|n);v=(v+Math.imul(v^(v>>>7),61|v))^v;return ((v^(v>>>14))>>>0)/4294967296}
}
function usePrefix(gid:string,kind:string){
 const instance=useId().replace(/[^a-zA-Z0-9_-]/g,'')
 return 'cel-'+gid.replace(/[^a-zA-Z0-9_-]/g,'')+'-'+kind+'-'+instance
}
const paint=(id:string,part:string)=>'url(#'+id+'-'+part+')'
const color=(s:string)=>/^#[0-9a-f]{6}$/i.test(s)?s:'#82afbf'

export const MacroCoreArt=memo(function MacroCoreArt({gid}:{gid:string}){
 const id=usePrefix(gid,'instrument'), p=(part:string)=>paint(id,part)
 // Looking down on a suspended orrery: bearing below, flanged bezel, an
 // inset crystal lens, then the near portion of the optical retainer.
 return <g pointerEvents="none" aria-hidden="true">
  <defs>
   <linearGradient id={id+'-brass'} x2=".85" y2="1" gradientUnits="objectBoundingBox"><stop stopColor="#ffedb4"/><stop offset=".21" stopColor="#e1bd82"/><stop offset=".42" stopColor="#77694e"/><stop offset=".58" stopColor="#ad8554"/><stop offset=".76" stopColor="#594b42"/><stop offset="1" stopColor="#2d343d"/></linearGradient>
   <radialGradient id={id+'-glass'} cx="31%" cy="24%" r="81%"><stop stopColor="#e6f5dd"/><stop offset=".19" stopColor="#a0c9c3"/><stop offset=".44" stopColor="#598a92"/><stop offset=".7" stopColor="#23505e"/><stop offset=".87" stopColor="#132d40"/><stop offset="1" stopColor="#091b29"/></radialGradient>
   <radialGradient id={id+'-glow'}><stop stopColor="#93b6a5" stopOpacity=".24"/><stop offset=".62" stopColor="#75b2ba" stopOpacity=".09"/><stop offset="1" stopColor="#79a9bb" stopOpacity="0"/></radialGradient>
   <clipPath id={id+'-lens'}><circle r="23"/></clipPath>
  </defs>
  <circle r="52" fill={p('glow')}/>
  <g transform="rotate(-18)">
   <path d="M-42 1C-43 16 -22 34 0 42 21 35 42 16 42 2L36 -5 0 14 -36 -6Z" fill="#0c1824" stroke="#63635b" strokeWidth=".8"/>
   <path d="M-38 8Q-26 31 0 39Q25 31 38 8Q19 24 0 28Q-21 22 -38 8Z" fill={p('brass')}/>
   <ellipse cy="2" rx="41" ry="32" fill="#292f35" stroke="#b79b70" strokeWidth="1.3"/>
   <ellipse rx="40" ry="32" fill="#1d2a35" stroke={p('brass')} strokeWidth="3.2"/>
   <ellipse rx="35.4" ry="27.7" fill="none" stroke="#8c8373" strokeWidth=".5"/>
   <path d={seq(64).map(i=>{const a=i*tau/64,c=Math.cos(a),s=Math.sin(a),l=i%8===0?4.3:i%2===0?2.6:1.5;return 'M'+fmt(c*39)+' '+fmt(s*31)+'l'+fmt(-c*l)+' '+fmt(-s*l*.8)}).join('')} fill="none" stroke="#e2cfa7" strokeWidth=".57"/>
   <path d="M-49 -1 -42 -5 -37 -2 -38 3 -44 4ZM49 -1 43 -5 37 -2 38 3 44 4Z" fill={p('brass')} stroke="#c7b493" strokeWidth=".55"/>
  </g>
  <circle r="25.7" cy="-2" fill="#091924" stroke={p('brass')} strokeWidth="2.2"/>
  <g transform="translate(0 -3)">
   <circle r="23.3" fill={p('glass')}/>
   <g clipPath={p('lens')} fill="none">
    <g transform="rotate(-28)" stroke="#d3f2ea" strokeWidth=".52" opacity=".47"><ellipse rx="11" ry="23.3"/><ellipse rx="20.4" ry="23.3"/><path d="M-24 -6Q1 -1 24 -6M-24 5Q0 13 24 5M-20 -16Q0 -9 20 -16"/></g>
    <path d="M-20 -9Q-9 -21 4 -20Q-4 -16 -9 -11Q-14 -8 -20 -9Z" fill="#e9ffef" opacity=".47"/>
    <path d="M9 -21Q24 -6 9 10Q4 16 -6 22Q19 19 23 2L24 -20Z" fill="#071926" opacity=".42"/>
    <path d="M-19 10Q-8 19 3 17" stroke="#9bd6d0" opacity=".6" strokeWidth=".65"/>
   </g>
   <path d="M-21 -8A22.5 22.5 0 0 1 5 -25" transform="translate(0 2)" fill="none" stroke="#e7f3dc" strokeWidth="1.25"/>
  </g>
  <g transform="rotate(-18)">
   <path d="M-37 3Q-35 21 -7 30L0 35 7 30Q33 21 37 4L33 6Q25 19 5 24L0 28 -5 24Q-25 19 -33 6Z" fill={p('brass')} stroke="#b99867" strokeWidth=".6"/>
   <path d="M-26 18Q-12 27 0 27Q13 26 24 20" fill="none" stroke="#fff0c3" strokeWidth=".72"/>
   <path d="m0 23 3 4 -3 4 -3 -4Z" fill="#e6d5a1"/>
  </g>
 </g>
})

export const MacroGalaxyArt=memo(function MacroGalaxyArt({body,gid}:ObjectProps){
 const id=usePrefix(gid,'disk'), p=(part:string)=>paint(id,part),rng=random(seedOf(body.id)),kind=Math.floor(rng()*3),slant=rng()*76-38,flat=.57+rng()*.2,tint=color(body.color),phase=rng()*tau
 // Particles are batched into four compound paths, not individual star nodes.
 const clouds=['','','','']
 for (let i=0;i<255;i++){
  const t=rng(),arm=i%3,scatter=(rng()+rng()+rng()-1.5),r=kind===2?25+scatter*7:2+35*Math.pow(t,.77)
  const a=phase+(kind===0?arm*tau/3+4.6*t+scatter*(.20+.32*t):rng()*tau)
  const x=r*Math.cos(a),y=r*Math.sin(a),s=.18+rng()*.42
  clouds[i%4]+='M'+fmt(x)+' '+fmt(y)+'h'+fmt(s)
 }
 function ribbon(arm:number,shift:number,width:number){
  const pts=seq(41).map(i=>{const t=i/40,r=2+36*t,a=phase+arm*tau/3+4.6*t+shift+.07*Math.sin(t*9+arm),w=width*(.18+Math.sin(Math.PI*t)**.8)*(1-.32*t);return [r,a,w]})
  const edge=(q:number[])=>fmt(q[0]*Math.cos(q[1]))+' '+fmt(q[0]*Math.sin(q[1]))
  return 'M'+pts.map(([r,a,w])=>edge([r+w,a])).join('L')+'L'+pts.reverse().map(([r,a,w])=>edge([r-w,a])).join('L')+'Z'
 }
 return <g aria-hidden="true" pointerEvents="none" transform={'rotate('+slant+') scale(1 '+flat+')'}>
  <defs>
   <radialGradient id={id+'-veil'}><stop stopColor="#f7e8cb" stopOpacity=".68"/><stop offset=".25" stopColor={tint} stopOpacity=".6"/><stop offset=".66" stopColor={tint} stopOpacity=".25"/><stop offset="1" stopColor={tint} stopOpacity="0"/></radialGradient>
   <radialGradient id={id+'-arm'}><stop stopColor="#fff0cd" stopOpacity=".82"/><stop offset=".47" stopColor={tint} stopOpacity=".71"/><stop offset=".84" stopColor={tint} stopOpacity=".38"/><stop offset="1" stopColor={tint} stopOpacity=".08"/></radialGradient>
   <radialGradient id={id+'-nucleus'}><stop stopColor="#fffae7"/><stop offset=".14" stopColor="#fff3d3"/><stop offset=".42" stopColor="#e7ccb1" stopOpacity=".78"/><stop offset="1" stopColor={tint} stopOpacity="0"/></radialGradient>
   <radialGradient id={id+'-torus'}><stop offset=".48" stopColor={tint} stopOpacity="0"/><stop offset=".63" stopColor={tint} stopOpacity=".17"/><stop offset=".72" stopColor="#c1d5dd" stopOpacity=".48"/><stop offset=".86" stopColor={tint} stopOpacity=".25"/><stop offset="1" stopColor={tint} stopOpacity="0"/></radialGradient>
  </defs>
  <circle r="43" fill={p('veil')} opacity={kind===1?'.94':'.68'}/>
  {kind===0&&seq(3).map(k=><g key={k}><path d={ribbon(k,0,3.05)} fill={p('arm')}/><path d={ribbon(k,.18,.93)} fill="#101c31" opacity=".49"/><path d={ribbon(k,-.13,.6)} fill={tint} opacity=".33"/></g>)}
  {kind===1&&<><ellipse rx="35" ry="21" fill={p('veil')}/><path d="M-36 1Q-6 -6 7 -1T34 0Q12 5 -2 2T-36 1Z" fill="#162433" opacity=".59"/></>}
  {kind===2&&<circle r="37" fill={p('torus')}/>}
  {clouds.map((d,i)=><path key={i} d={d} fill="none" stroke={[tint,'#d7e4e6','#edceb2','#f7f1db'][i]} opacity={[.61,.67,.59,.76][i]} strokeWidth={i===3?.77:.55} strokeLinecap="round"/>)}
  <ellipse rx={kind===1?20:13} ry={kind===1?16:10} fill={p('nucleus')}/>
 </g>
})

export const MacroPlanetArt=memo(function MacroPlanetArt({body,gid}:ObjectProps){
 const id=usePrefix(gid,'globe'),p=(part:string)=>paint(id,part),sun=body.role==='management-star',moon=body.role==='moon',r=sun?24:moon?10:18,tint=color(body.color)
 const rng=random(seedOf(body.id)),variant=moon?2:Math.floor(rng()*3),tilt=rng()*44-22
 // Coherent organic shapes, rather than large symbolic polka dots. The grain
 // and shoreline are ornamental (not surveyed topology or mastery data).
 const grain=['','','','']
 for(let i=0;i<(sun?230:moon?105:180);i++){
  const a=rng()*tau,rad=Math.sqrt(rng())*23,x=Math.cos(a)*rad,y=Math.sin(a)*rad
  const l=.12+rng()*(sun?.68:.54)
  grain[i%4]+='M'+fmt(x)+' '+fmt(y)+'l'+fmt(-l)+' '+fmt((rng()-.5)*l)
 }
 function patch(x:number,y:number,radius:number,aspect:number){
  const pts=seq(48).map(i=>{const a=i*tau/48,rad=radius*(.8+.17*Math.sin(a*3+.5)+.1*Math.cos(a*7)+.07*Math.sin(a*11)+rng()*.12);return [x+Math.cos(a)*rad,y+Math.sin(a)*rad*aspect]})
  return 'M'+pts.map(q=>q.map(fmt).join(' ')).join('L')+'Z'
 }
 const land=seq(3).map((i)=>patch([-13,8,-2][i]+rng()*3,[-9,-14,9][i]+rng()*3,[13,11,10][i],.7+rng()*.7))
 const plumes=seq(5).map(i=>{
  const y=-18+i*8+rng()*4
  return 'M-26 '+fmt(y+4)+'C-16 '+fmt(y-7)+' -10 '+fmt(y+4)+' -2 '+fmt(y)+'S14 '+fmt(y-7)+' 25 '+fmt(y-3)+'L25 '+fmt(y-2.2)+'C15 '+fmt(y-4)+' 10 '+fmt(y+6)+' -2 '+fmt(y+2)+'S-18 '+fmt(y+1)+' -26 '+fmt(y+6)+'Z'
 })
 const mineral=seq(8).map(i=>patch(rng()*42-21,rng()*42-21,1+rng()*4,.42+rng()*.7))
 const flares=seq(5).map(()=>{const a=rng()*tau,l=.8+rng()*2.4,c=Math.cos(a),s=Math.sin(a),w=.02+rng()*.08;return 'M'+fmt(21.4*Math.cos(a-w))+' '+fmt(21.4*Math.sin(a-w))+'Q'+fmt((22+l)*c)+' '+fmt((22+l)*s)+' '+fmt(21.7*Math.cos(a+w))+' '+fmt(21.7*Math.sin(a+w))})
 return <g aria-hidden="true" pointerEvents="none" transform={'scale('+fmt(r/22)+')'}>
  <defs>
   <clipPath id={id+'-mask'}><circle r="22"/></clipPath>
   <radialGradient id={id+'-body'} cx={sun?'45%':'26%'} cy={sun?'43%':'23%'} r="80%"><stop stopColor={sun?'#fffce1':'#dce7de'}/><stop offset=".34" stopColor={sun?'#fff1b6':tint}/><stop offset=".59" stopColor={sun?'#ffd183':tint}/><stop offset=".73" stopColor={sun?'#e8a051':'#6d8795'}/><stop offset="1" stopColor={sun?'#b7683e':'#344654'}/></radialGradient>
   <radialGradient id={id+'-mist'} cx="38%" cy="42%" r="61%"><stop stopColor="#eff3ec" stopOpacity=".41"/><stop offset=".5" stopColor="#d8e7df" stopOpacity=".19"/><stop offset="1" stopColor="#e4e8db" stopOpacity="0"/></radialGradient>
   <radialGradient id={id+'-mineral'} cx="36%" cy="34%" r="70%"><stop stopColor="#243948" stopOpacity=".49"/><stop offset=".69" stopColor="#365866" stopOpacity=".27"/><stop offset="1" stopColor="#304955" stopOpacity="0"/></radialGradient>
   <radialGradient id={id+'-night'} cx="13%" cy="26%" r="85%"><stop offset=".24" stopColor="#0b1724" stopOpacity="0"/><stop offset=".53" stopColor="#152638" stopOpacity=".15"/><stop offset=".65" stopColor="#101d31" stopOpacity=".53"/><stop offset=".76" stopColor="#0a1423" stopOpacity=".88"/><stop offset="1" stopColor="#09111f" stopOpacity=".97"/></radialGradient>
   <radialGradient id={id+'-corona'}><stop offset=".54" stopColor="#ffdaa0" stopOpacity=".53"/><stop offset=".73" stopColor="#ffba6c" stopOpacity=".29"/><stop offset="1" stopColor="#dba369" stopOpacity="0"/></radialGradient>
  </defs>
  {sun&&<><circle r="28" fill={p('corona')}/><path d={flares.join('')} fill="none" stroke="#f7bc75" strokeWidth=".72" opacity=".68"/></>}
  <circle r="22" fill={p('body')}/>
  <g clipPath={p('mask')}>
   <g transform={'rotate('+tilt+')'}>
    {sun?<g>{mineral.map((d,i)=><path key={i} d={d} fill="#d87c3c" opacity=".11"/>)}<circle cx="-3" cy="-4" r="18" fill={p('mist')}/></g>:variant===0?<g>{plumes.map((d,i)=><path key={i} d={d} fill={p('mist')}/>)}<ellipse cx="-11" cy="-4" rx="18" ry="9" fill={p('mist')}/></g>:variant===1?<g>{land.map((d,i)=><path key={i} d={d} fill="#284554" opacity=".5" stroke="#bcc6b8" strokeWidth=".35" strokeOpacity=".42"/>)}{plumes.filter((_,i)=>i%2===0).map((d,i)=><path key={i} d={d} fill={p('mist')}/>)}</g>:<g>{mineral.map((d,i)=><path key={i} d={d} fill={p('mineral')}/>)}<ellipse cx="-7" cy="-4" rx="15" ry="12" fill={p('mist')}/></g>}
    {grain.map((d,i)=><path key={i} d={d} fill="none" stroke={(sun?['#ffefd2','#e09a5b','#fffbe2','#ecb26a']:['#d9e5df','#294450','#c9d2d2','#416675'])[i]} strokeOpacity={sun?.49:.33} strokeWidth={sun?.53:.4} strokeLinecap="round"/>)}
   </g>
   {!sun&&<circle r="22.2" fill={p('night')}/>}
  </g>
  {sun?<circle r="21.8" fill="none" stroke="#ffe3a2" strokeWidth=".55" opacity=".75"/>:<path d="M-20.8 6.9A21.9 21.9 0 0 1 9.9 -19.6" fill="none" stroke="#d5edf2" strokeWidth={moon?'.7':'1.05'} opacity=".84"/>}
 </g>
})
