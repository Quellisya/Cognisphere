// @vitest-environment jsdom
import {describe,it,expect,vi} from 'vitest'
import {render,fireEvent,cleanup} from '@testing-library/react'
import {afterEach} from 'vitest'
import {V2RMacroMap,macroPoint,macroLabelLayout} from './V2RMacroMap'
import {projectBodies,type SceneBody} from './V2RSceneModel'
afterEach(cleanup)
const galaxy:SceneBody={id:'g1',name:'计算机系统',kind:'星系',parent:'',x:20,y:45,color:'#80b5e0'}
const other:SceneBody={...galaxy,id:'g2',name:'数学',x:80}
const p:SceneBody={...galaxy,id:'p1',name:'CSAPP',kind:'天体',celestial:'行星',parent:'g1'}
const q:SceneBody={...p,id:'p2',name:'线性代数',parent:'g2'}
describe('lightweight personal map',()=>{
 it('empty state shows only the real core, never invented entities or GPU canvas',()=>{
  const core=vi.fn(),r=render(<V2RMacroMap bodies={[]} onCore={core}/>)
  expect(r.container.querySelector('canvas')).toBeNull()
  expect(r.container.querySelectorAll('[data-macro-body-id]').length).toBe(0)
  expect(r.container.querySelectorAll('[data-role="core"]').length).toBe(1)
  fireEvent.keyDown(r.getByRole('button',{name:'认知核心'}),{key:'Enter'})
  expect(core).toHaveBeenCalledTimes(1)
 })
 it('keeps the atlas under the map, decorative and bounded independent of corpus size',()=>{
  const r=render(<V2RMacroMap bodies={[]} />)
  const bg=r.container.querySelector('[data-atlas-backdrop]')!
  expect(bg.getAttribute('pointer-events')).toBe('none')
  expect(bg.getAttribute('aria-hidden')).toBe('true')
  expect(bg.querySelectorAll('image,filter,foreignObject,script,a,animate,[tabindex],[data-route-id],[data-role]')).toHaveLength(0)
  expect(bg.querySelectorAll('*').length).toBeLessThan(420)
  const paint=bg.innerHTML
  r.rerender(<V2RMacroMap bodies={Array.from({length:40},(_,i)=>({...galaxy,id:'g'+i}))}/>)
  expect(bg.innerHTML).toBe(paint)
  expect(r.container.querySelectorAll('[data-role="galaxy"]')).toHaveLength(14)
 })
 it('keeps decorative dust distributed, stable and separate from canonical clickable bodies',()=>{
  const r=render(<V2RMacroMap bodies={[]}/>)
  const stars=()=>[...r.container.querySelectorAll('[data-macro-dust] circle')].map(el=>({
    x:Number(el.getAttribute('cx')),y:Number(el.getAttribute('cy')),r:Number(el.getAttribute('r'))}))
  const first=stars()
  expect(first).toHaveLength(144)
  const tiles=Array.from({length:12},()=>0)
  for(const {x,y,r:radius} of first){
   expect(x>=0&&x<720&&y>=0&&y<460&&radius>0).toBe(true)
   tiles[Math.floor(y/460*3)*4+Math.floor(x/720*4)]++
  }
  expect(Math.min(...tiles)).toBeGreaterThanOrEqual(3)
  expect(r.container.querySelector('[data-macro-dust]')?.getAttribute('aria-hidden')).toBe('true')
  expect(r.container.querySelector('[data-macro-dust]')?.getAttribute('pointer-events')).toBe('none')
  expect(r.container.querySelectorAll('[data-macro-dust] [role=button],[data-macro-dust] [data-macro-body-id]')).toHaveLength(0)
  r.rerender(<V2RMacroMap bodies={[galaxy,other,p,q]} scopeId="g1" selectedId="p1"/>)
  expect(stars()).toEqual(first)
 })
 it('same canonical bodies have stable projected positions and click/keyboard selection',()=>{
  const select=vi.fn(),r=render(<V2RMacroMap bodies={[galaxy,other,p,q]} onSelect={select}/>)
  const node=r.container.querySelector('[data-macro-body-id="g1"]')!
  const point=macroPoint(projectBodies([galaxy,other,p,q],'').find(b=>b.id==='g1')!.xyz,'')
  expect(node.getAttribute('transform')).toBe(`translate(${point.x} ${point.y})`)
  fireEvent.click(node);fireEvent.keyDown(node,{key:' '});expect(select.mock.calls).toEqual([['g1'],['g1']])
  r.rerender(<V2RMacroMap bodies={[other,{...galaxy,name:'改名'},p,q]} selectedId="g1" onSelect={select}/>)
  expect(r.container.querySelector('[data-macro-body-id="g1"]')!.getAttribute('transform')).toBe(node.getAttribute('transform'))
  expect(r.container.querySelector('[data-macro-body-id="g1"]')!.getAttribute('data-selected')).toBe('true')
  r.rerender(<V2RMacroMap bodies={[galaxy,other,p,q]} scopeId="g1" onSelect={select}/>)
  expect(r.container.querySelector('[data-role="management-star"]')).not.toBeNull()
  expect(r.container.querySelector('[data-macro-body-id="p1"]')).not.toBeNull()
  expect(r.container.querySelector('[data-macro-body-id="p2"]')).toBeNull()
 })
 it('draws only actual distinct formal relations, rejects invalid and nonexistent evidence',()=>{
  const r=render(<V2RMacroMap bodies={[galaxy,other,p,q]}
   plots={[{knowledgeId:'k1',planetId:'p1'},{knowledgeId:'k2',planetId:'p2'}]}
   links={[{id:'actual',node:'k1',target:'k2',kind:'关联'},{id:'invalid',node:'k2',target:'k1',kind:'关联',status:'待复核'},{id:'fake',node:'none',target:'k2',kind:'关联'}]}/>)
  expect([...r.container.querySelectorAll('[data-route-id]')].map(n=>n.getAttribute('data-route-id'))).toEqual(['actual'])
 })
})


describe('macro label readability',()=>{
 it('offsets nearby labels away from the core, without moving any canonical anchor',()=>{
  const bodies=projectBodies([galaxy,other],'')
  // Artificially narrow diagonal placement for pure label layout stress:
  // the underlying anchor is unchanged by layout.
  bodies[1].xyz=[3.6,3.2,0];bodies[2].xyz=[4.5,-3,0]
  const before=JSON.stringify(bodies),labels=macroLabelLayout(bodies,'')
  const center=macroPoint(bodies[0].xyz,''),coreBox={x:center.x-50,y:center.y-50,w:100,h:100}
  const overlaps=(a:{x:number;y:number;w:number;h:number},b:{x:number;y:number;w:number;h:number})=>a.x<b.x+b.w&&a.x+a.w>b.x&&a.y<b.y+b.h&&a.y+a.h>b.y
  const galaxyLabel=labels.get('galaxy:g1')!,otherLabel=labels.get('galaxy:g2')!
  expect(overlaps(galaxyLabel,coreBox)).toBe(false)
  expect(overlaps(otherLabel,coreBox)).toBe(false)
  expect(overlaps(galaxyLabel,otherLabel)).toBe(false)
  expect(JSON.stringify(bodies)).toBe(before)
  expect(macroLabelLayout([...bodies].reverse(),'').get('galaxy:g1')).toEqual(galaxyLabel)
 })
})
