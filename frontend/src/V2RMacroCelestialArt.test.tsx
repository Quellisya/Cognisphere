import {renderToStaticMarkup} from 'react-dom/server'
import {describe, expect, it} from 'vitest'
import {MacroCoreArt, MacroGalaxyArt, MacroPlanetArt} from './V2RMacroCelestialArt'
import type {VisibleBody} from './V2RSceneModel'
const body=(role:VisibleBody['role'],id:string):VisibleBody=>({role,id,name:'original',color:'#82acba',xyz:[0,0,0]})
const picture=()=>renderToStaticMarkup(<svg><MacroCoreArt gid="chart"/>{Array.from({length:9},(_,i)=><MacroGalaxyArt key={i} gid="chart" body={body('galaxy','field:'+i)}/>)}{(['planet','moon','management-star'] as const).map(role=><MacroPlanetArt key={role} gid="chart" body={body(role,'same id')}/>)}</svg>)
describe('original lightweight atlas miniatures',()=>{
 it('uses deterministic, local, collision-free paints even with repeated source ids',()=>{
  const s=picture(),ids=Array.from(s.matchAll(/ id="([^"]+)"/g),m=>m[1]),refs=Array.from(s.matchAll(/url\(#([^)]+)\)/g),m=>m[1])
  expect(s).toBe(picture());expect(new Set(ids).size).toBe(ids.length)
  expect(refs.length).toBeGreaterThan(40);for(const ref of refs)expect(ids).toContain(ref)
  expect(s).not.toMatch(/NaN|Infinity|https?:|<image|<filter|<animate|<script/i)
 })
 it('has no fake interactive entities and does not intercept pointer events',()=>{
  const s=picture();expect(s.match(/pointer-events="none"/g)).toHaveLength(13)
  expect(s).not.toMatch(/tabindex|role="button"|<text|onClick/i)
 })
})
