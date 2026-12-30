import {describe,it,expect} from 'vitest'
import * as T from 'three'
import {makeKnowledgeLandscape,type LandscapePlot} from './V2RKnowledgeLandscape'
import {townPlan} from './D1Town'
import {makeFlightTerrain} from './V2RFlightTerrain'
import {plotNormal} from './V2RKnowledgeLandscape'
import type {C4VisualType} from './C4DomainClient'
const base:LandscapePlot={id:'plot:real1',knowledgeId:'real1',planetId:'planet-1',districtId:'durable-district',cityId:'durable-city',regionId:'region',x:0,z:0,name:'test',status:'pending',stage:0,recipe:{version:1,seed:87,archetype:'arcade',style:'jade'}}
const families=['temperate-coast','rocky-highland','wetland-archipelago','arid-sandstone','polar-ice','volcanic-geothermal']
describe('D1 persistent personal-world settlement projection',()=>{
 it('six different street plans, linked branches and close-range architectural detail, every one repeatable',()=>{
  const stamps=new Set<string>();for(const f of families){
   const roads=townPlan(f,0,0,()=>false);const lanes=roads.filter(p=>p.shape==='lane')
   expect(lanes.length).toBeGreaterThan(50)
   expect(roads.some(p=>p.mat==='waterglass')).toBe(true);expect(roads.some(p=>p.level===2&&p.mat==='copper')).toBe(true)
   const key=JSON.stringify(lanes.map(p=>[p.x,p.z]));stamps.add(key)
   expect(townPlan(f,0,0,()=>false).map(p=>p.x)).toEqual(roads.map(p=>p.x))
   // Lane tiles form one traversable connected network (spine + all branches).
   const seen=new Set([0]);for(const i of seen)for(let j=0;j<lanes.length;j++)
    if(!seen.has(j)&&Math.hypot(lanes[i].x-lanes[j].x,lanes[i].z-lanes[j].z)<6.5)seen.add(j)
   expect(seen.size).toBe(lanes.length)
  }expect(stamps.size).toBe(6)
 })
 it('physically reroutes streets around protected plots, terrain-samples actual road mesh at both ends and emits measured budgets',()=>{
  for(const f of families.slice(0,3)){
   // Deliberately place a parcel on the primary road for each family.
   const coords:Record<string,[number,number]>={'temperate-coast':[0,-25],'rocky-highland':[-68,-12],'wetland-archipelago':[-19,-5]}
   const [x,z]=coords[f];const reserved=(a:number,b:number,r:number)=>Math.abs(a-x)<12+r&&Math.abs(b-z)<12+r
   const pieces=townPlan(f,0,0,reserved,[{x,z}]),roads=pieces.filter(p=>p.shape==='lane'),seen=new Set([0])
   for(const i of seen)for(let j=0;j<roads.length;j++)if(!seen.has(j)&&Math.hypot(roads[i].x-roads[j].x,roads[i].z-roads[j].z)<6.5)seen.add(j)
   expect(seen.size).toBe(roads.length)
   const widths=[...new Set(roads.map(p=>p.w))].sort();expect(widths).toEqual([2.5,4.8])
   for(const p of roads)expect(reserved(p.x,p.z,.5*Math.hypot(p.w,p.d))).toBe(false)
   const height=(n:readonly [number,number,number])=>70+n[0]*36000*.08-n[2]*36000*.12
   const c=makeKnowledgeLandscape(base.planetId,[{...base,x,z}],height,f);c.update(new T.Vector3(0,36075,0),true)
   const g=c.root.getObjectByName('public-settlement:0:0')!,lane=g.getObjectByName('public-town:lane') as T.InstancedMesh
   expect(g.userData.publicHallCount).toBeGreaterThanOrEqual(4);expect(g.userData.publicFacilities.length).toBe(2);c.root.updateMatrixWorld(true)
   const mat=new T.Matrix4();let error=0,delta=0
   for(let k=0;k<lane.count;k++){
    lane.getMatrixAt(k,mat);mat.premultiply(lane.matrixWorld)
    let first=0;for(const side of [-.5,.5]){const v=new T.Vector3(0,0,side).applyMatrix4(mat),r=v.length(),n=v.clone().normalize()
     error=Math.max(error,Math.abs(r-36000-height([n.x,n.y,n.z])-.18));if(side<0)first=r;else delta=Math.max(delta,Math.abs(r-first))}
   }
   expect(error).toBeLessThan(.06);expect(delta).toBeGreaterThan(.3)
   const geometryBudget=[5,800,2400].map(h=>{c.update(new T.Vector3(0,36070+h,0),true);const group=c.root.getObjectByName('public-settlement:0:0')!
    return {level:group.userData.lod,batches:group.children.length,instances:group.children.reduce((s,n)=>s+(n as T.InstancedMesh).count,0)}})
   console.log('D1 town CPU mesh audit',JSON.stringify({family:f,primarySecondaryWidths:widths,halls:g.userData.publicHallCount,facilities:g.userData.publicFacilities,lanes:lane.count,maxRoadEndpointErrorMetres:+error.toFixed(3),budget:geometryBudget}))
   c.dispose()
  }
 })
 it('uses the real planet terrain and all first 24 regular saved coordinates without changing or drowning parcels',()=>{
  for(const type of families.slice(0,3)){
   const f=type as C4VisualType,real=makeFlightTerrain(base.planetId,{version:1,visualType:f,seed:87})
   const rows=Array.from({length:24},(_,i)=>({...base,id:'plot-'+i,knowledgeId:'knowledge-'+i,x:-60+i%6*24,z:-64-Math.floor(i/6)*24}))
   const land=(n:readonly [number,number,number])=>!real.sampler(n).water
   for(const r of rows)for(const [dx,dz] of [[0,0],[-12,-12],[12,12],[12,-12],[-12,12]])expect(land(plotNormal(r.x+dx,r.z+dz))).toBe(true)
   const city=makeKnowledgeLandscape(base.planetId,rows,real.collisionHeight,f,land,real.meshGroundHeight)
   const group=city.root.getObjectByName('public-settlement:0:0')!
   expect(group.userData.publicHallCount).toBeGreaterThanOrEqual(3)
   expect(city.targets()).toHaveLength(24);expect(city.targets().every(t=>!t.buildingId)).toBe(true)
   const m=group.getObjectByName('public-town:lane') as T.InstancedMesh
   city.root.updateMatrixWorld(true);const matrix=new T.Matrix4(),samples: T.Vector3[]=[]
   let offset=0;for(let i=0;i<m.count;i++){
    m.getMatrixAt(i,matrix);matrix.premultiply(m.matrixWorld)
    for(const z of [-.5,0,.5]){const v=new T.Vector3(0,0,z).applyMatrix4(matrix),h=v.length()-36000-.18,n=v.clone().normalize()
     expect(real.sampler(n).water).toBe(false);offset=Math.max(offset,Math.abs(h-real.meshGroundHeight(n)))
     if(z===0)samples.push(v)}
   }
   const reached=new Set([0]);for(const i of reached)for(let j=0;j<samples.length;j++)if(!reached.has(j)&&samples[i].distanceTo(samples[j])<6.7)reached.add(j)
   if(reached.size!==samples.length){let gap=Infinity;for(const k of reached)for(let j=0;j<samples.length;j++)if(!reached.has(j))gap=Math.min(gap,samples[k].distanceTo(samples[j]));console.log('D1 road gap',f,reached.size,samples.length,gap,offset)}
   expect(reached.size).toBe(samples.length);expect(offset).toBeLessThan(.5)
   console.log('Real D1 terrain / 24 occupied plots',f,'halls',group.userData.publicHallCount,'facilities',group.userData.publicFacilities,'connected meshes',reached.size,'ground discrepancy metres',offset)
   city.dispose();real.dispose()
  }
 })
 it('actual sparse first-row plots now have public landscape within the focus frame, with physical bounds independent of camera',()=>{
  const rows=[-60,-36,-12].map((x,i)=>({...base,id:'p'+i,knowledgeId:'k'+i,x,z:-64}))
  for(const family of families.slice(0,3)){
   const reserved=(x:number,z:number,r:number)=>rows.some(p=>Math.abs(x-p.x)<12+r&&Math.abs(z-p.z)<12+r)
   const pieces=townPlan(family,0,0,reserved,rows)
   for(const p of rows){
    const neighbors=pieces.filter(q=>Math.hypot(q.x-p.x,q.z-p.z)<35)
    expect(neighbors.some(q=>q.mat==='leaf'||q.mat==='pine')).toBe(true)
    expect(neighbors.some(q=>q.mat==='wood')).toBe(true)
    expect(neighbors.some(q=>q.mat==='stone')).toBe(true)
   }
   expect(pieces.every(q=>!reserved(q.x,q.z,Math.hypot(q.w,q.d)/2))).toBe(true)
   const city=makeKnowledgeLandscape(base.planetId,rows,()=>0,family,undefined,undefined,new T.Vector3(0,82000,0))
   const a=city.settlementBounds('cityId',base.cityId)!
   expect(a.halfWidth).toBeGreaterThan(100);expect(a.halfDepth).toBeGreaterThan(65);expect(a.maxHeight).toBeGreaterThan(4)
   city.update(new T.Vector3(0,36050,0),true)
   expect(city.settlementBounds('cityId',base.cityId)).toEqual(a)
   expect(city.settlementBounds('public','')).toBeUndefined();expect(city.targets().map(t=>t.state)).toEqual(['pending','pending','pending']);city.dispose()
  }
  const legacy=makeKnowledgeLandscape(base.planetId,rows,()=>0);expect(legacy.settlementBounds('cityId',base.cityId)).toBeUndefined();legacy.dispose()
 })
 it('oversized real city overview resolves a deterministic local generated neighborhood without creating a district or moving any plot',()=>{
  const rows=Array.from({length:9},(_,i)=>({...base,id:'p'+i,knowledgeId:'k'+i,x:(i-4)*640,z:-64}))
  const create=(list:typeof rows)=>makeKnowledgeLandscape(base.planetId,list,()=>0,families[0],undefined,undefined,new T.Vector3(0,82000,0))
  const city=create(rows),reversed=create([...rows].reverse())
  expect(city.settlementBounds('cityId',base.cityId)).toBeUndefined()
  const local=city.settlementBounds('cityId',base.cityId,true)!
  expect(local).toMatchObject({anchorCount:9,includedAnchors:1,isPartial:true})
  expect(local.halfWidth).toBeLessThan(200);expect(local.halfDepth).toBeLessThan(200)
  expect(Math.abs(local.x)).toBeLessThan(200)
  expect(reversed.settlementBounds('cityId',base.cityId,true)).toEqual(local)
  expect(city.targets()).toHaveLength(rows.length)
  const small=create(rows.slice(3,6)),full=small.settlementBounds('districtId',base.districtId)!
  expect(full).toMatchObject({anchorCount:3,includedAnchors:3,isPartial:false})
  expect(small.settlementBounds('districtId',base.districtId,true)?.halfWidth).toBeLessThan(full.halfWidth)
  city.dispose();reversed.dispose();small.dispose()
 })
 it('five-metre view uses actual bounded public instances; no public stage, pick target or footprint; no fixture on empty planets',()=>{
  const taken=(x:number,z:number,r:number)=>Math.abs(x)<12+r&&Math.abs(z)<12+r
  for(const p of townPlan(families[2],0,0,taken,[base]))expect(taken(p.x,p.z,.5*Math.hypot(p.w,p.d))).toBe(false)
  const city=makeKnowledgeLandscape(base.planetId,[base],()=>0,families[2]),coord=city.coordinates(base.id)!
  city.update(new T.Vector3(...coord.position).add(new T.Vector3(0,5,0)),true)
  const group=city.root.getObjectByName('public-settlement:0:0')!;expect(group.userData).toMatchObject({family:families[2],lod:2,decorativeOnly:true})
  expect(group.children.every(m=>m instanceof T.InstancedMesh&&m.count>0&&!m.userData.target)).toBe(true)
  expect(group.children.length).toBeLessThanOrEqual(6)
  expect(city.targets()).toHaveLength(1);expect(coord.state).toBe('pending');expect(coord.buildingId).toBeUndefined()
  city.update(new T.Vector3(0,85000,0),true);expect(city.root.getObjectByName('district-streets')!.children).toHaveLength(0)
  city.dispose()
  const empty=makeKnowledgeLandscape('planet-1',[],()=>0,families[2]);expect(empty.root.getObjectByName('district-streets')!.children).toHaveLength(1);expect(empty.targets()).toHaveLength(0);expect(empty.settlementBounds('public','')?.halfWidth).toBeGreaterThan(90);expect(empty.settlementBounds('public','fake')).toBeUndefined();empty.dispose();const original=makeKnowledgeLandscape('planet-1',[],()=>0);expect(original.settlementBounds('public','')).toBeUndefined();original.dispose()
 })
})
