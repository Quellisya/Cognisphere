import {lazy,Suspense,useId,useState} from 'react'
import './c6-guide-visual.css'

export type C6GuideForm='icon'|'hologram'|'solid'
export const C6_GUIDE_ID='guide.workspace' // exact A7 visual identity; never a permission/profile key
const Model=lazy(()=>import('./C6GuideModel'))
export const D2_GUIDE_ICON_URL='/d2-guide/guide-icon.svg'
const FORM_LABEL:Record<C6GuideForm,string>={icon:'简化图标',hologram:'全息投影',solid:'实体向导'}

type BadgeProps={form?:C6GuideForm;name?:string;decorative?:boolean;className?:string}
/** Production D2 SVG keeps the A7 visual identity; the original inline glyph is
 * the lightweight fallback. A compact
 * icon remains a single warm pupil, dark bezel, two asymmetric folded wings,
 * and one short tail. The light overlay uses the same eye and physical
 * silhouette of the A7 full-frame hologram. No raster image or 3D dependency. */
export function C6GuideBadge({form='icon',name='认知向导',decorative=false,className=''}:BadgeProps){
 const id=useId().replace(/[^a-zA-Z0-9_-]/g,'')
 const holo=form==='hologram'
 const [artStatus,setArtStatus]=useState<'loading'|'loaded'|'error'>('loading')
 return <svg viewBox="0 0 120 76" className={`c6-guide-glyph ${className}`} data-c6-guide-badge={holo?'hologram':'icon'} data-c6-guide-icon-state={artStatus} role={decorative?undefined:'img'} aria-hidden={decorative||undefined}
   aria-label={decorative?undefined:name+' · '+(holo?FORM_LABEL.hologram:FORM_LABEL.icon)} xmlns="http://www.w3.org/2000/svg">
   <defs>
    <linearGradient id={id+'rim'} x1=".1" y1="0" x2=".9" y2="1"><stop stopColor="#758e98"/><stop offset=".33" stopColor="#213b4b"/><stop offset="1" stopColor="#0b1d2d"/></linearGradient>
    <linearGradient id={id+'wing'} x1="0" y1=".1" x2="1" y2=".9"><stop stopColor="#e2f6ee"/><stop offset=".62" stopColor="#9bd9d7"/><stop offset="1" stopColor="#428f9e"/></linearGradient>
   </defs>
   {artStatus!=='loaded'&&(holo?<>
    <g fill="none" stroke="#7ed7df" strokeWidth="2.25" strokeLinecap="round" strokeLinejoin="round">
     <path d="M46 33 9 18 4 20 36 38 46 40M74 35l30-5 12 4-22 14-19-1"/>
     <path d="M14 23l6 9m6-8 5 12m8-7 4 10M88 33l-2 12m12-13-5 13m10-10-5 8" opacity=".7"/>
     <path d="M50 25 59 18 75 19 82 26 81 34M68 19l5-10M79 32l19-17"/>
     <path d="M72 57l8 7 12 4" opacity=".85"/>
     <ellipse cx="60" cy="42" rx="18" ry="18" stroke="#b4edf1" strokeWidth="3.2"/>
     <path d="M45 48a16 16 0 0 1 22-18" stroke="#64b6c7" opacity=".8"/>
     <path d="M43 31a22 22 0 0 1 25-11M77 45a21 21 0 0 1-5 11" strokeDasharray="6 3" opacity=".55"/>
    </g>
    <circle cx="73" cy="9" r="2.5" fill="#a9e5e9"/><circle cx="98" cy="15" r="3" fill="#ffdea0"/>
    <ellipse cx="60" cy="42" rx="11" ry="11.5" fill="#e1faf6"/><ellipse cx="60" cy="42" rx="4.9" ry="5.7" fill="#ffda90"/>
    <path d="M10 59q45 16 99 0M21 64q37 15 77 0" fill="none" stroke="#77ceda" strokeWidth="1.2" opacity=".34" strokeDasharray="5 4"/>
   </>:<>
    <path d="M46 30 28 21 7 8 18 32l22 13 9-5Z" fill="#386d79" stroke="#142f3e" strokeWidth="1.3" strokeLinejoin="round"/>
    <path d="m9 9 21 17 17 5-4 5-15-7-18-19Z" fill="#73b1b7"/>
    <path d="M73 34 88 32l25-17-16 27-18 9-10-6Z" fill={`url(#${id}wing)`} stroke="#326677" strokeWidth="1.3" strokeLinejoin="round"/>
    <path d="m77 36 18-3 16-16-19 21-15 4Z" fill="#e6f5ec" opacity=".88"/>
    <path d="m65 54 8 10 13 5-4 7-16-9-7-11Z" fill="#8fd5d9" stroke="#294f5e" strokeWidth="1.2" strokeLinejoin="round"/>
    <ellipse cx="60" cy="42" rx="19.5" ry="20.5" fill={`url(#${id}rim)`} stroke="#7ca4aa" strokeWidth="1.4"/>
    <path d="M45 31a17 17 0 0 1 23-7" fill="none" stroke="#96b9b9" strokeWidth="1.8" strokeLinecap="round"/>
    <ellipse cx="60" cy="42" rx="13" ry="13.5" fill="#d5f5ef" stroke="#659ba3" strokeWidth="1.1"/>
    <ellipse cx="60" cy="43" rx="5.3" ry="6.3" fill="#ffcf86" stroke="#edb869" strokeWidth=".8"/>
    <ellipse cx="58.2" cy="39.7" rx="1.4" ry="1.7" fill="#fff1c5"/>
   </>)}
   {artStatus!=='error'&&<image href={D2_GUIDE_ICON_URL} x="0" y="0" width="120" height="76" preserveAspectRatio="xMidYMid meet"
     aria-hidden="true" opacity={artStatus==='loaded'?(holo ? .84 : 1):0} pointerEvents="none"
     className={holo?'c6-guide-icon-hologram':undefined}
     onLoad={()=>setArtStatus('loaded')} onError={()=>setArtStatus('error')}/>}
 </svg>
}
export type C6GuideVisualProps={
 form?:C6GuideForm;name?:string;compact?:boolean;allow3D?:boolean;onFormChange?:(form:C6GuideForm)=>void;onOpen3D?:()=>void
}
/** Pure controlled appearance; it never reads or writes draft, memories,
 * identity, permissions, model settings or profile. The D2 3D assets are loaded
 * only behind an explicit host authorization for 3D and a selected form. */
export function C6GuideVisual({form='icon',name='认知向导',compact=false,allow3D=false,onFormChange,onOpen3D}:C6GuideVisualProps){
 const solidHint=useId()
 const displayed=form==='solid'&&!allow3D?'icon':form
 const actual3D=allow3D&&displayed!=='icon'
 const label=FORM_LABEL[displayed]
 return <section className={`c6-guide-visual${compact?' c6-guide-compact':''}${displayed==='hologram'?' c6-guide-holo':''}`} aria-label={name+' · 向导外观'}
  data-c6-guide-identity={C6_GUIDE_ID} data-c6-guide-form={displayed} data-c6-guide-requested-form={form} data-c6-guide-3d={actual3D?'requested':'off'}>
  <div className="c6-guide-art">
   {actual3D?<Suspense fallback={<div className="c6-guide-model-fallback" role="status"><C6GuideBadge form={displayed} decorative/>正在载入青穹向导模型…</div>}><Model form={displayed as 'solid'|'hologram'} name={name}/></Suspense>:<C6GuideBadge form={displayed} name={name}/>}
  </div>
  {!compact&&<div className="c6-guide-meta"><strong>{name}</strong><small>{label} · 同一向导</small>
  </div>}
  {onFormChange&&<div role="group" aria-label="切换向导外观" className="c6-guide-form-switch">
   {(['icon','hologram','solid'] as const).map(key=><button type="button" key={key} aria-pressed={form===key}
    aria-label={FORM_LABEL[key]} aria-describedby={key==='solid'&&!allow3D?solidHint:undefined} disabled={key==='solid'&&!allow3D} onClick={()=>{if(key!==form)onFormChange(key)}}>{FORM_LABEL[key]}</button>)}
  </div>}
  {onFormChange&&!allow3D&&<p className="c6-guide-availability" id={solidHint}>
   实体向导仅在个人宇宙的三维星图向导中可用；当前使用轻量外观。
   {onOpen3D?<><button type="button" className="c6-guide-3d-entry" onClick={onOpen3D}>进入三维探索</button>，再打开场景向导选择实体。</>:<>在三维星图中打开场景向导即可切换。</>}
  </p>}
 </section>
}
