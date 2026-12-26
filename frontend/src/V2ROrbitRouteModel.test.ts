import {describe,it,expect} from 'vitest'
import {projectFormalRoutes,projectPendingRoutes,globalBodyPosition} from './V2ROrbitRouteModel'
import {projectBodies,type SceneBody} from './V2RSceneModel'
const g=(id:string,parent='',x=24,y=30):SceneBody=>({name:id,id,parent,kind:'星系',x,y,color:'#aabbcc'})
const p=(id:string,parent:string):SceneBody=>({...g(id,parent,72,64),kind:'天体',celestial:'行星'})
const bodies=[g('math'),g('nested','math'),p('p1','nested'),p('p2','math'),g('cs','',70,60),p('p3','cs'),g('extra','',95,20),p('p4','extra')]
const plots=[{knowledgeId:'k1',planetId:'p1'},{knowledgeId:'k2',planetId:'p2'},{knowledgeId:'k3',planetId:'p3'},{knowledgeId:'k4',planetId:'p4'}]
const edges=[{id:'e2',node:'k1',target:'k3',kind:'关联'},{id:'e1',node:'k2',target:'k3',kind:'前置'},{id:'e3',node:'k3',target:'k1',kind:'关联'},{id:'invalid',node:'k1',target:'k4',kind:'关联',status:'待复核'},{id:'projection',node:'k1',target:'k4',kind:'投影'},{id:'same',node:'k1',target:'k2',kind:'前置'}]
describe('B4 formal map routes use only persisted entities and links',()=>{
 it('at root aggregates count, keeps real representative and every real source ID direction',()=>{
  const before=JSON.stringify(edges),r=projectFormalRoutes(edges,plots,bodies,'')
  expect(r.rows.map(x=>[x.node,x.target,x.id,x.edgeIds,x.count])).toEqual([
   ['cs','math','e3',['e3'],1],['math','cs','e1',['e1','e2'],2]])
  expect(r.endpoints.get('math')?.position).toEqual(projectBodies(bodies,'').find(x=>x.id==='math')?.xyz)
  expect(JSON.stringify(edges)).toBe(before)
  const partial=projectFormalRoutes(edges,plots,bodies,'',['math','extra'])
  expect(partial.rows).toEqual([])
 })
 it('galaxy scope exposes local nested child and actual foreign portal without inventing edge',()=>{
  const r=projectFormalRoutes(edges,plots,bodies,'math')
  expect(r.rows.some(e=>e.node==='nested'&&e.target==='portal:cs'&&e.id==='e2')).toBe(true)
  expect(r.rows.some(e=>e.node==='nested'&&e.target==='p2'&&e.id==='same')).toBe(true)
  expect(r.endpoints.get('portal:cs')?.portal).toBe(true)
  expect(r.rows.some(x=>x.edgeIds.includes('invalid')||x.edgeIds.includes('projection'))).toBe(false)
  const inner=projectFormalRoutes(edges,plots,bodies,'nested')
  expect(inner.rows.some(e=>e.node==='p1'&&e.target==='portal:p2'&&e.id==='same')).toBe(true)
  expect(inner.rows.every(e=>!(e.node.startsWith('portal:')&&e.target.startsWith('portal:')))).toBe(true)
 })
 it('nested transfer keeps cumulative exact original local chart and refuses missing parent',()=>{
  const math=projectBodies(bodies,'').find(v=>v.id==='math')!.xyz
  const nested=projectBodies(bodies,'math').find(v=>v.id==='nested')!.xyz
  const p1=projectBodies(bodies,'nested').find(v=>v.id==='p1')!.xyz
  const expected=math.map((v,i)=>v+.23*nested[i]+(.23**2)*p1[i])
  expect(globalBodyPosition(bodies,'p1')).toEqual(expected)
  expect(globalBodyPosition(bodies,'nonexistent')).toBeUndefined()
  expect(globalBodyPosition([p('dangling','unknown')],'dangling')).toBeUndefined()
 })
})

it('D3 pending projection preserves actual cross-domain endpoints and relation identity independently of formal routes',()=>{
 const edge={id:'durable-edge-now-pending',node:'k1',target:'k3',kind:'应用',status:'pending'}
 const before=JSON.stringify(edge)
 expect(projectFormalRoutes([edge],plots,bodies,'').rows).toEqual([])
 const pending=projectPendingRoutes([edge],plots,bodies,'')
 expect(pending.rows).toMatchObject([{id:edge.id,node:'math',target:'cs',status:'pending',edgeIds:[edge.id]}])
 expect(projectPendingRoutes([{...edge,status:'candidate'}],plots,bodies,'').rows).toEqual([])
 expect(projectPendingRoutes([edge],plots,bodies,'',['math']).rows).toEqual([])
 expect(JSON.stringify(edge)).toBe(before)
})
