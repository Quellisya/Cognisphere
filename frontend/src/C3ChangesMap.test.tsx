// @vitest-environment jsdom
import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,within} from '@testing-library/react'
import {C3ChangesMap} from './C3ChangesMap'
import type {Body} from './BodyEditor'
import type {C3Item,C3Proposal} from './C3ApprovalClient'

afterEach(cleanup)
test('same-coordinate actual anchors retain unique, non-overlapping annotation hits and full accessible names across preview sides',()=>{
 const body=(id:string,name:string,x:number):Body=>({id,name,parent:'',kind:'星系',x,y:34,color:'#88ccff'})
 const bodies=[body('a','结构星系',50),body('b','非常长的知识天体名称必须在无障碍界面完整展示',50),body('c','独立星系',78)]
 const items:C3Item[]=bodies.map(after=>({id:'create-'+after.id,group:'天体结构',kind:'body',action:'create',reason:'真实操作',dependsOn:[],before:null,after,allowed:true}))
 const plan:C3Proposal={proposalId:'same-point',version:1,status:'preview',title:'三项',origin:'native',scopeId:'scope',expiresAt:Date.now()/1000+100,baseRevision:{star:'1'},selected:items.map(i=>i.id),items,blocking:[],bodiesBefore:[],bodiesAfter:bodies}
 const onFocus=vi.fn()
 const {container,rerender}=render(<C3ChangesMap plan={plan} focused="" onFocus={onFocus}/>)
 const node=(id:string)=>container.querySelector('[data-c3-map-node="'+id+'"]')!
 const caption=(id:string)=>container.querySelector('[data-c3-caption="'+id+'"]')!
 const rect=(id:string)=>{
  const [x,y]=node(id).getAttribute('transform')!.match(/-?\d+(?:\.\d+)?/g)!.map(Number)
  const box=caption(id)
  return {x:x+Number(box.getAttribute('x')),y:y+Number(box.getAttribute('y')),w:Number(box.getAttribute('width')),h:Number(box.getAttribute('height'))}
 }
 const positions=['a','b','c'].map(rect)
 expect(node('a').getAttribute('transform')).toBe(node('b').getAttribute('transform'))
 expect(node('a').getAttribute('data-coincident')).toBe('2')
 for(let i=0;i<positions.length;i++)for(let j=i+1;j<positions.length;j++){
  const a=positions[i],b=positions[j]
  expect(a.x<b.x+b.w&&b.x<a.x+a.w&&a.y<b.y+b.h&&b.y<a.y+a.h).toBe(false)
 }
 expect(node('b').getAttribute('aria-label')).toContain(bodies[1].name)
 expect(node('b').querySelector('text')?.textContent).toContain('…')
 fireEvent.click(caption('a'));expect(onFocus).toHaveBeenLastCalledWith('create-a')
 fireEvent.keyDown(node('b'),{key:'Enter'});expect(onFocus).toHaveBeenLastCalledWith('create-b')
 const map=container.querySelector('[data-c3-map]')!
 fireEvent.click(within(map as HTMLElement).getByRole('button',{name:'变更后'}))
 expect(['a','b','c'].map(rect)).toEqual(positions)
 const dense=container.querySelector('[data-c3-map-crowded="b"]')!
 fireEvent.click(dense);expect(onFocus).toHaveBeenLastCalledWith('create-b')
 rerender(<C3ChangesMap plan={plan} focused="create-b" onFocus={onFocus}/>)
 expect(node('b').getAttribute('data-active')).toBe('true')
 expect(node('a').getAttribute('data-active')).toBe('false')
 expect(dense.getAttribute('aria-pressed')).toBe('true')
 expect(['a','b','c'].map(rect)).toEqual(positions)
})
