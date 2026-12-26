import {describe,it,expect} from 'vitest'
import * as T from 'three'
import {makeNavigationLayers,routePoints,isFormal,isPending,type NavigationEndpoint,type NavigationEdge} from './V2RNavigationLayers'
const points:Record<string,NavigationEndpoint>={a:{position:[0,36020,0],normal:[0,1,0],planetId:'actual-home'},b:{position:[48,36020,0],normal:[.0013,1,0],planetId:'actual-home'},c:{position:[24,36025,60],normal:[0,1,0],planetId:'actual-home',portal:true,label:'跨域入口'}}
const edge:NavigationEdge={id:'edge-real',node:'a',target:'b',kind:'前置知识'}
const resolve=(id:string)=>points[id]
describe('B4 real navigation geometry',()=>{
 it('same-planet geometry maintains continuity/altitude and directed arrows from actual endpoints',()=>{
  const p=routePoints(points.a,points.b)
  expect(p.length).toBe(65)
  expect(p[0].x).toBeCloseTo(0);expect(p.at(-1)!.x).toBeCloseTo(48,1)
  for(let i=1;i<p.length;i++){
   expect(p[i].distanceTo(p[i-1])).toBeLessThan(2)
   expect(p[i].length()).toBeGreaterThanOrEqual(36020)
  }
  const nav=makeNavigationLayers({resolve});nav.setRelations([edge])
  const rel=nav.root.getObjectByName('relations-navigation-layer')!
  expect(rel.children.length).toBe(3)
  const arrow=rel.children[2];expect(new T.Vector3(0,1,0).applyQuaternion(arrow.quaternion).x).toBeGreaterThan(.85)
  nav.dispose()
 })
 it('formal graph is not modified by independent dashed jump/numbered plan toggles; missing and invalid edges omitted',()=>{
  const nav=makeNavigationLayers({resolve})
  const edges=[edge,{id:'invalid',node:'b',target:'a',kind:'关联',status:'待复核'},
   {id:'projection',node:'a',target:'b',kind:'投影'},{id:'absent',node:'a',target:'none',kind:'关联'}]
  const original=JSON.stringify(edges),plan=['a','missing','b','c'],planBefore=JSON.stringify(plan)
  nav.setRelations(edges);nav.setJump({from:'a',to:'c'});nav.setLearning(plan)
  const rel=nav.root.getObjectByName('relations-navigation-layer')!
  const jump=nav.root.getObjectByName('jump-navigation-layer')!
  const study=nav.root.getObjectByName('learning-navigation-layer')!
  expect(rel.children.map(x=>x.userData.navigationId)).toEqual(['edge-real','edge-real','edge-real'])
  expect(jump.children.some(x=>x.userData.portal===true)).toBe(true)
  const ordinals=study.children.filter(x=>x.name.startsWith('learning-ordinal:')).map(x=>x.userData.ordinal)
  expect(ordinals).toEqual([1,3,4])
  // Physically distinct dash gaps: compare vertex counts of actual LineSegments.
  expect((jump.children[0] as T.LineSegments).geometry.getAttribute('position').count).toBeLessThan((rel.children[0] as T.LineSegments).geometry.getAttribute('position').count)
  nav.setVisible({jump:false})
  expect(jump.visible).toBe(false);expect(rel.visible).toBe(true);expect(study.visible).toBe(true)
  nav.setJump(null);expect(jump.children.length).toBe(0);expect(rel.children.length).toBe(3)
  expect(JSON.stringify(edges)).toBe(original);expect(JSON.stringify(plan)).toBe(planBefore)
  expect(isFormal({node:'a',target:'b',kind:'关联'})).toBe(false)
  nav.dispose()
 })
 it('map route uses actual provided display space, off-world endpoint is clearly not a knowledge building',()=>{
  const a={position:[-5,0,-3] as const},b={position:[4,0,2] as const,portal:true,label:'远端星系'}
  const nav=makeNavigationLayers({resolve:(x)=>x==='g1'?a:x==='g2'?b:undefined,scale:.35})
  nav.setJump({from:'g1',to:'g2'})
  const jump=nav.root.getObjectByName('jump-navigation-layer')!
  const portal=jump.children.find(x=>x.name==='off-world-navigation-portal')!
  expect(portal.position.toArray()).toEqual([...b.position])
  expect(portal.userData.plotId).toBeUndefined()
  expect(portal.userData.portal).toBe(true)
  expect(nav.drawn()).toEqual({relations:[],jump:[],learning:[],candidates:[],pending:[]})
  nav.dispose()
 })
})


it('explicit learning travel uses actual saved stage ordinal, never relabels it as step 1 or 2',()=>{
 const nav=makeNavigationLayers({resolve});nav.setRelations([edge]);nav.setLearningTransfer({from:'a',to:'b',number:7})
 const study=nav.root.getObjectByName('learning-navigation-layer')!
 expect(study.children.filter(x=>x.name.startsWith('learning-ordinal:')).map(x=>x.userData.ordinal)).toEqual([7])
 expect(nav.root.getObjectByName('relations-navigation-layer')!.children.length).toBe(3)
 nav.dispose()
})

describe('B4 backend practice ordinals',()=>{
 it('preserves actual 3/5 numbers after earlier done steps were filtered; no invented bridge',()=>{
  const nav=makeNavigationLayers({resolve})
  const ongoing=[{id:'a',number:3},{id:'b',number:5}]
  nav.setLearning(ongoing)
  const layer=nav.root.getObjectByName('learning-navigation-layer')!
  expect(layer.children.map(x=>x.userData.ordinal)).toEqual([3,5])
  expect(layer.children.map(x=>x.userData.navigationId)).toEqual(['learning:3:a','learning:5:b'])
  nav.setLearning([{id:'a',number:3},{id:'missing',number:4},{id:'b',number:5}])
  expect(layer.children.map(x=>x.userData.ordinal)).toEqual([3,5])
  nav.setLearning([{id:'a',number:3},{id:'b',number:4}])
  expect(layer.children.length).toBeGreaterThan(2)
  nav.dispose()
 })
})

it('candidate overlay is a grey dotted line without navigable portal or direction marker; formal admission unchanged',()=>{
 const nav=makeNavigationLayers({resolve})
 nav.setRelations([edge,{id:'candidate-c',node:'b',target:'c',kind:'类比',status:'candidate'}])
 nav.setCandidates([{id:'candidate-c',node:'b',target:'c',kind:'类比',status:'candidate'},edge])
 const layer=nav.root.getObjectByName('candidates-navigation-layer')!
 expect(layer.visible).toBe(false)
 nav.setVisible({candidates:true})
 expect(layer.children.map(x=>x.userData.navigationId)).toEqual(['candidate-c'])
 expect(layer.getObjectByName('off-world-navigation-portal')).toBeUndefined()
 expect(layer.getObjectByName('slender-direction-chevron')).toBeUndefined()
 const dots=layer.getObjectByName('candidate-grey-open-dot-chain') as T.Points<T.BufferGeometry,T.PointsMaterial>
 const ends=layer.getObjectByName('candidate-grey-hollow-endpoints') as T.Points<T.BufferGeometry,T.PointsMaterial>
 expect(dots).toBeInstanceOf(T.Points);expect(dots.material.sizeAttenuation).toBe(false);expect(dots.material.size).toBe(5.2)
 expect(ends.geometry.attributes.position.count).toBe(2);expect(ends.material.size).toBe(13);expect(ends.material.sizeAttenuation).toBe(false)
 expect(nav.root.getObjectByName('relations-navigation-layer')?.children.length).toBe(3)
 nav.dispose()
})

it('D3 pending proof retains its actual identity in a separate interrupted nonnavigable lane',()=>{
 const nav=makeNavigationLayers({resolve})
 const pending={...edge,id:'actual-pending',status:'pending'}
 const candidate={...edge,id:'actual-candidate',status:'candidate'}
 nav.setRelations([edge,pending,candidate]);nav.setPending([pending,edge,candidate]);nav.setCandidates([candidate])
 expect(isFormal(pending)).toBe(false);expect(isPending(pending)).toBe(true);expect(isPending(candidate)).toBe(false)
 const layer=nav.root.getObjectByName('pending-navigation-layer')!
 expect(layer.children.map(x=>x.userData.navigationId)).toEqual(['actual-pending','actual-pending'])
 expect(layer.getObjectByName('pending-unverified-interruption')).toBeDefined()
 expect(layer.getObjectByName('off-world-navigation-portal')).toBeUndefined()
 expect(layer.getObjectByName('slender-direction-chevron')).toBeUndefined()
 expect(layer.getObjectByName('candidate-grey-open-dot-chain')).toBeUndefined()
 nav.setVisible({pending:false})
 expect(layer.visible).toBe(false)
 expect(nav.root.getObjectByName('relations-navigation-layer')!.children.length).toBe(3)
 nav.dispose()
})
