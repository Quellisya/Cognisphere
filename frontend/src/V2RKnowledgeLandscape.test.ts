import {describe,it,expect} from 'vitest'
import * as T from 'three'
import {makeKnowledgeLandscape,plotNormal,plotCoordinate,type LandscapePlot} from './V2RKnowledgeLandscape'
const base:LandscapePlot={id:'plot:k1',knowledgeId:'k1',planetId:'actual-personal',districtId:'d1',cityId:'c1',regionId:'r1',name:'缓存',x:0,z:-80,status:'pending',stage:0,recipe:{version:1,artRevision:2,seed:21,archetype:'arcade',style:'jade'}}
const other:LandscapePlot={...base,knowledgeId:'k2',id:'plot:k2',x:24,name:'虚拟内存',status:'unlocked',stage:1,recipe:{...base.recipe,seed:423,archetype:'terrace'}}
describe('B3 real personal landscape',()=>{
 it('canonical identities, no premature building, exact stable spherical coordinates',()=>{
  const original=JSON.stringify([base,other]),a=makeKnowledgeLandscape(base.planetId,[base,other,{...base,name:'reference'}],()=>12)
  expect(a.targets().length).toBe(2)
  const pending=a.coordinates(base.id)!,unlocked=a.coordinates(other.knowledgeId)!
  expect(pending.state).toBe('pending');expect(pending.buildingId).toBeUndefined()
  expect(unlocked.state).toBe('building');expect(unlocked.buildingId).toBe('building:k2')
  expect(unlocked.position).toEqual(plotCoordinate(24,-80,()=>12).position)
  expect(Math.abs(new T.Vector3(...pending.position).length()-36012.18)).toBeLessThan(1e-6)
  expect(JSON.stringify([base,other])).toEqual(original)
  const b=makeKnowledgeLandscape(base.planetId,[{...other,name:'renamed'},base,{...other,id:'plot:k3',knowledgeId:'k3',x:48},{...base,planetId:'unrelated',id:'p4',knowledgeId:'k4'}],()=>12)
  expect(b.coordinates(other.id)?.position).toEqual(unlocked.position)
  expect(b.coordinates(base.id)?.position).toEqual(pending.position)
  expect(b.targets().length).toBe(3)
  a.dispose();b.dispose()
 })
 it('actual ray hits original instanced terrain-model geometry, pending and unlocked target differ',()=>{
  const city=makeKnowledgeLandscape(base.planetId,[base,other],()=>7)
  for(const row of [base,other]){
   const t=city.coordinates(row.id)!
   const normal=new T.Vector3(...t.normal),center=new T.Vector3(...t.position)
   city.update(center.clone().addScaledVector(normal,35),true)
   const ray=new T.Raycaster(center.clone().addScaledVector(normal,50),normal.clone().negate())
   const hit=city.pick(ray)
   expect(hit?.plotId).toBe(row.id);expect(hit?.mesh).toContain('merged:')
   expect(hit?.instanceId).toBeTypeOf('number')
  }
  expect(city.root.getObjectByName('original-public-environment')?.children.length).toBe(0)
  city.dispose()
 })
 it('secondary style and size alter real kit geometry without moving or promoting knowledge',()=>{
  const a=makeKnowledgeLandscape(base.planetId,[other],()=>0)
  const changed={...other,scale:1.2,recipe:{...other.recipe,style:'copper'}}
  const b=makeKnowledgeLandscape(base.planetId,[changed],()=>0)
  const t=a.coordinates(other.id)!
  expect(b.coordinates(changed.id)).toEqual(t)
  const center=new T.Vector3(...t.position),normal=new T.Vector3(...t.normal)
  function receipt(city:ReturnType<typeof makeKnowledgeLandscape>){
   city.update(center.clone().addScaledVector(normal,30),true)
   const ray=new T.Raycaster(center.clone().addScaledVector(normal,50),normal.clone().negate())
   return city.pick(ray)!
  }
  const old=receipt(a),next=receipt(b)
  expect(old.plotId).toBe(next.plotId);expect(old.state).toBe(next.state)
  expect(old.geometryWorldScale?.[0]).toBeCloseTo(1)
  expect(next.geometryWorldScale?.[0]).toBeCloseTo(1.2)
  expect(old.geometryPalette).not.toEqual(next.geometryPalette)
  expect(next.geometryPalette).toContain('af875d')
  // Fit the full approved kit (including older and higher visual stages) at
  // maximum scale within the 24m registered lot spacing.
  let widest=0
  for(const artRevision of [1,2])for(const stage of [0,1,2,3,4])for(const archetype of ['arcade','terrace','rotunda']){
   for(const seed of [0,19,121,999,4294967295]){
    const c=makeKnowledgeLandscape(base.planetId,[{...other,x:0,z:0,scale:1.2,stage,status:stage===0?'pending':'unlocked',recipe:{...other.recipe,seed,artRevision,archetype}}],()=>0)
    const model=c.root.getObjectByName('knowledge-building-kit')!
    c.root.updateMatrixWorld(true)
    const box=new T.Box3().setFromObject(model),size=box.getSize(new T.Vector3())
    widest=Math.max(widest,size.x,size.z)
    expect(size.x).toBeLessThan(20);expect(size.z).toBeLessThan(20);c.dispose()
   }
  }
  console.log('maximum sampled 1.2x kit footprint',widest)
  a.dispose();b.dispose()
 })
 it('same old location stays fixed after manual plot movement and added neighbor; no fixture on empty planet',()=>{
  const moved={...base,x:48,z:-104}
  const a=makeKnowledgeLandscape(base.planetId,[moved],()=>0)
  const b=makeKnowledgeLandscape(base.planetId,[{...other,x:72,z:-104},moved],()=>0)
  expect(a.coordinates(moved.id)).toEqual(b.coordinates(moved.id))
  const empty=makeKnowledgeLandscape('untouched',[],()=>0)
  expect(empty.targets()).toEqual([])
  expect(plotNormal(0,0)).toEqual([0,1,0]);a.dispose();b.dispose();empty.dispose()
 })
})

