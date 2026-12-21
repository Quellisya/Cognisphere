import { createContext, useContext, lazy, Suspense } from 'react'
import type { Body } from './BodyEditor'
import './planets.css'

export const StaticScene = createContext(false)
const Scene = lazy(() => import('./PlanetScene'))
const webgl = typeof WebGL2RenderingContext !== 'undefined' && !!document.createElement('canvas').getContext('webgl2')

export function appearance(body: Body, density: number, count = 0) {
  let seed = 0
  for (const char of body.id) seed = (31 * seed + char.charCodeAt(0)) % 4093
  const kind = seed % 3
  const scale = Math.min(1, Math.sqrt(3 / density)) * ([1,.82,.61][kind] + .08*Math.sqrt(Math.min(count,16)))
  return {id:body.id, label:body.name, x:body.x/100, y:body.y/100, color:body.color,
    type:['海洋行星','环状气态行星','岩石行星'][kind], seed, kind, scale}
}
export type Planet = ReturnType<typeof appearance> & {
  form?:string, title?:string, ring?:boolean, glow?:string, brightness?:number
}

export function Celestials<T extends Planet>({planets, selected, activate, low, pure, hover, dim, register}:{
  planets:readonly T[], selected?:string, activate:(p:T, trigger:HTMLButtonElement)=>void,
  low?:boolean, pure?:boolean, hover?:(p?:T)=>void, dim?:(p:T)=>boolean,
  register?:(p:T, node:HTMLButtonElement)=>void
}) {
  const reduced = useContext(StaticScene)
  return <>
    <ul inert={pure} aria-label="知识天体">
      {planets.map(p => (
        <li key={p.id} style={{left:p.x*100+'%',top:p.y*100+'%'}}>
          <button className="celestial" id={'body-'+p.id} title={p.title}
            ref={el=>{if(el) register?.(p,el)}} data-dim={dim?.(p)}
            onMouseEnter={()=>hover?.(p)} onMouseLeave={()=>hover?.()}
            onFocus={()=>hover?.(p)} onBlur={()=>hover?.()}
            aria-label={p.label} aria-pressed={selected===p.id}
            onClick={event=>activate(p,event.currentTarget)}>
            <i role="img" aria-label={p.label+' · '+p.type} className={p.form} data-kind={p.kind}
              style={{marginTop:'calc(var(--diameter) * '+(-p.scale/2)+')',
                width:'calc(var(--diameter) * '+p.scale+')', color:p.color,
                boxShadow:p.glow, filter:p.brightness ? 'brightness('+p.brightness+')' : undefined}}>
              {(p.ring || p.kind===1) && <b/>}
            </i>
            {p.label}
          </button>
        </li>
      ))}
    </ul>
    {webgl && !low && !reduced && planets.length>0 &&
      <Suspense fallback={null}><Scene planets={planets}/></Suspense>}
  </>
}
