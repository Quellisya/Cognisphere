import {memo} from 'react'

// A fixed backdrop in camera coordinates. Dust is decorative, not knowledge,
// a navigation destination or a sampled relation. Never put it in scene data.
const W=720,H=460
function random(seed:number) {
 return ()=>{seed^=seed<<13;seed^=seed>>>17;seed^=seed<<5;return (seed>>>0)/0x100000000}
}
const SAMPLE=random(0x87ad3a41)
const STARS=Array.from({length:144},(_,i)=>{
 const x=SAMPLE()*W,y=SAMPLE()*H,size=SAMPLE(),light=SAMPLE()
 return {x,y,r:.38+size*.68,opacity:.18+light*.55,fill:i%7===0?'#ffe1ad':i%3===0?'#a8d0f7':'#d1e6f9'}
})
// Two asymmetric veils and an obscuring lane. Separate, overlapping, soft
// lobes give the bank a changing cross-section instead of a uniform ribbon.
const grain=random(0xa7215183)
const ridge=(x:number)=>166-.35*x+28*Math.sin(x/86)+13*Math.sin(x/35)
const CLOUDS=Array.from({length:94},(_,i)=>{
 const x=-85+grain()*860
 const far=i>=65
 const w=20+grain()*(far?49:67),h=8+grain()*25
 const center=far?436+.10*(x-565)+25*Math.sin(x/91):ridge(x)
 return {x,y:center+(grain()-.5)*(far?62:52),w,h,a:-18+grain()*30,
  color:far?(i%4===0?'violet':'indigo'):i%9===0?'ochre':i%4===0?'mist':'teal',
  opacity:(far?.15:.27)+grain()*.40}
})
// Starlight sifts into the edges of the upper bank; rounded sub-pixel dashes
// batch the distant grains into three paths rather than hundreds of DOM nodes.
const GRAINS=Array.from({length:3},(_,n)=>Array.from({length:210},()=>{
 const x=grain()*W,y=grain() < .6 ? ridge(x)+(grain()+grain()+grain()-1.5)*81:grain()*H
 return 'M'+x.toFixed(1)+' '+y.toFixed(1)+'h'+(.12+n*.09).toFixed(2)
}).join(''))
const DARK=Array.from({length:22},(_,i)=>{
 const x=i*38-44
 return {x,y:ridge(x)+11+6*Math.sin(x/24),w:24+grain()*38,h:5+grain()*11}
})
const SPECTRA={teal:'#326f79',mist:'#71969b',ochre:'#8f785f',indigo:'#464d76',violet:'#765771',dust:'#070f19',glint:'#8cb7c4'}
const REGISTER=Array.from({length:15},(_,i)=>{
 const x=301+i*8.4,l=i===7?5:i%3===1?3.2:1.7
 return 'M'+x.toFixed(1)+' 9v'+l+' M'+x.toFixed(1)+' 451v-'+l
}).join(' ')
const PALE=[[57,208,2.3],[245,61,2.0],[619,92,2.5],[539,373,2.0],[671,328,1.6],[138,386,1.8]]
export const MacroBackdrop=memo(function MacroBackdrop({gid}:{gid:string}) {
 const paint=(key:string)=>'url(#'+gid+'-atlas-'+key+')'
 return <g data-atlas-backdrop="" aria-hidden="true" pointerEvents="none">
  <defs>
   <linearGradient id={gid+'-atlas-ink'} x2=".85" y2="1"><stop stopColor="#122835"/><stop offset=".47" stopColor="#091321"/><stop offset=".76" stopColor="#101727"/><stop offset="1" stopColor="#1c2637"/></linearGradient>
   {Object.entries(SPECTRA).map(([k,c])=><radialGradient key={k} id={gid+'-atlas-'+k}><stop stopColor={c} stopOpacity=".79"/><stop offset=".47" stopColor={c} stopOpacity=".39"/><stop offset=".78" stopColor={c} stopOpacity=".12"/><stop offset="1" stopColor={c} stopOpacity="0"/></radialGradient>)}
   <radialGradient id={gid+'-atlas-vignette'} cx="49%" cy="47%" r="70%"><stop offset=".48" stopColor="#030916" stopOpacity="0"/><stop offset="1" stopColor="#020916" stopOpacity=".53"/></radialGradient>
  </defs>
  <rect width={W} height={H} fill={paint('ink')}/>
  <ellipse cx="151" cy="113" rx="336" ry="94" transform="rotate(-18 151 113)" fill={paint('teal')} opacity=".38"/>
  <ellipse cx="549" cy="435" rx="216" ry="89" fill={paint('violet')} opacity=".22"/>
  {CLOUDS.map((s,i)=><ellipse key={i} cx={s.x} cy={s.y} rx={s.w} ry={s.h} transform={'rotate('+s.a+' '+s.x+' '+s.y+')'} fill={paint(s.color)} opacity={s.opacity}/>)}
  {DARK.map((s,i)=><ellipse key={i} cx={s.x} cy={s.y} rx={s.w} ry={s.h} transform={'rotate(-16 '+s.x+' '+s.y+')'} fill={paint('dust')} opacity=".72"/>)}
  {GRAINS.map((d,i)=><path key={i} d={d} stroke={i===1?'#b6cdc8':'#a2becf'} strokeWidth={.44+i*.09} opacity={.26+i*.055} fill="none" strokeLinecap="round"/>)}
  <g data-macro-dust="" aria-hidden="true" pointerEvents="none">
   {STARS.map((s,i)=><circle key={i} cx={s.x} cy={s.y} r={s.r} fill={s.fill} opacity={s.opacity}/>)}
  </g>
  {PALE.map(([x,y,r],i)=><g key={i} transform={'translate('+x+' '+y+')'}><circle r={r*2.8} fill={paint('glint')} opacity=".42"/><path d={'M0 -'+r+' Q.22 -.25 '+r*.76+' 0 Q.24 .21 0 '+r+' Q-.24 .2 -'+r*.76+' 0 Q-.22 -.2 0 -'+r+'Z'} fill="#d2e2e4" opacity=".82"/></g>)}
  <rect width={W} height={H} fill={paint('vignette')}/>
  <g fill="none" stroke="#abc4cd" strokeWidth=".57" opacity=".48">
   <path d="M10 28V15l5-5h28 M677 10h28l5 5v13 M710 432v13l-5 5h-28 M43 450H15l-5-5v-13"/>
   <path d={REGISTER} opacity=".8"/>
  </g>
 </g>
})
