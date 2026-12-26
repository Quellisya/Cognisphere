import * as T from 'three'
import {it,expect,describe} from 'vitest'
import {protectedFlowStatus,watershed} from './V2RHydrology'
import {stableValue} from './V2RSceneModel'
import {visualTypes,type C4Recipe} from './C4DomainClient'
import {makeFlightTerrain,terrainSampler,PLANET_RADIUS} from './V2RFlightTerrain'
const ids=['temperate-coast','rocky-highland','wetland-archipelago'] as const
const recipe=(visualType:C4Recipe['visualType']):C4Recipe=>({version:1,visualType,seed:729184})
const at=(e:number,s:number)=>{
 const r=Math.hypot(e,s),a=r/PLANET_RADIUS
 return new T.Vector3(r?e/r*Math.sin(a):0,Math.cos(a),r?s/r*Math.sin(a):0)
}
describe('D1 linked actual globe recipes',()=>{
 it('makes six genuinely distinct land/water outlines and preserves deterministic altitude after reopening',()=>{
  const masks=visualTypes.map(k=>{const a=terrainSampler('actual:d1',recipe(k)),b=terrainSampler('actual:d1',recipe(k))
   const mask=[],heights=[]
   for(let e=-1440;e<=1440;e+=120)for(let s=-1440;s<=1440;s+=120){
    const d=at(e,s),q=a(d),r=b(d)
    expect(q).toEqual(r);mask.push(q.water?'~':'+');heights.push(q.height)
   }
   expect(Math.max(...heights)-Math.min(...heights)).toBeGreaterThan(100)
   expect(a(at(0,0)).water).toBe(false)
   return mask.join('')
  })
  expect(new Set(masks).size).toBe(6)
  for(let i=0;i<3;i++)for(let j=i+1;j<3;j++){
   expect(Array.from(masks[i]).filter((x,n)=>x!==masks[j][n]).length).toBeGreaterThan(55)
  }
 })
 it('first durable district and 24m reserves remain continuous natural land for three priority families',()=>{
  for(const k of ids)for(const seed of [0,1,729184,0xfffffff0,0xffffffff]){
   const sample=terrainSampler('actual:d1:'+seed,{...recipe(k),seed})
   for(let e=-72;e<=72;e+=4)for(let s=-148;s<=-52;s+=4){
    const q=sample(at(e,s));expect(q.water,k+':'+seed+':'+e+':'+s).toBe(false);expect(q.groundHeight).toBeGreaterThan(2);expect(Math.abs(sample(at(e+4,s)).height-q.height)).toBeLessThan(.3)
   }
  }
 })
 it('natural spring, tributaries, river and basin paths descend continuously outside the fixed city',()=>{
  for(const k of ids)for(const seed of [729184,0,0xffffffff]){
   const id='actual:d1',r={...recipe(k),seed},sample=terrainSampler(id,r),atlas=watershed(k,stableValue(id+':'+seed)*5000)!
   expect(atlas.flows.length).toBeGreaterThan(1)
   for(const flow of atlas.flows){
    let prev=Infinity,bankSamples=0
    for(let j=1;j<flow.nodes.length;j++){
     const a=flow.nodes[j-1],b=flow.nodes[j]
     for(let i=0;i<=8;i++){const f=i/8,q=sample(at(a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f))
      expect(q.water,flow.id+':'+j+':'+i).toBe(true);expect(q.waterDepth).toBeGreaterThan(.1)
      expect(q.groundHeight).toBeCloseTo(q.waterSurface,5)
      expect(q.waterSurface).toBeLessThanOrEqual(prev+1);prev=q.waterSurface
      if(i===2||i===4||i===6){
       const dx=b[0]-a[0],dz=b[1]-a[1],len=Math.hypot(dx,dz)
       const e=a[0]+dx*f,z=a[1]+dz*f,w=(a[3]+(b[3]-a[3])*f)*1.6
       for(const side of [-1,1]){
        const dry=sample(at(e+side*w*dz/len,z-side*w*dx/len))
        // A confluence, another lake, ocean mouth or protected district
        // can legitimately intersect the shoulder of this branch.
        if(dry.hydrologyId!==flow.id||q.waterSurface<5)continue
        expect(dry.water).toBe(false);expect(dry.groundHeight).toBeGreaterThanOrEqual(q.waterSurface+1)
        bankSamples++
       }
      }
     }
    }
    expect(bankSamples).toBeGreaterThan(0)
   }
   const crossing=atlas.flows[0].nodes[k==='wetland-archipelago'?2:4]
   const q=sample(at(crossing[0],crossing[1]))
   for(const side of [-1,1]){
    const bank=sample(at(crossing[0]+side*crossing[3]*1.6,crossing[1]))
    expect(bank.water).toBe(false);expect(bank.groundHeight).toBeGreaterThanOrEqual(q.waterSurface+2)
   }
   for(const basin of atlas.basins){const q=sample(at(basin.x,basin.z));expect(q.water).toBe(true);expect(q.waterSurface).toBeCloseTo(basin.level,2)}
  }
 })
 it('preserves legal historical outer plots on visible dry foundations with connected real water around them',()=>{
  const centers=[[415,-280],[445,-260],[430,-130]]
  for(const [index,k] of ids.entries()){
   const [x,z]=centers[index],r=recipe(k),plain=terrainSampler('actual:d1',r),protection=[{x,z}]
   const before=plain(at(x,z));expect(before.water,k).toBe(true)
   const after=terrainSampler('actual:d1',r,protection)
   const t=makeFlightTerrain('actual:d1',r,protection)
   for(let dx=-12;dx<=12;dx+=4)for(let dz=-12;dz<=12;dz+=4){
    const v=at(x+dx,z+dz),q=after(v)
    expect(q.water,k).toBe(false);expect(q.groundHeight).toBeGreaterThan(before.waterSurface+4)
    expect(t.meshGroundHeight(v)).toBeGreaterThan(before.waterSurface+2)
   }
   // Probe both real water side passages around the plot, not an invented
   // dry interruption. Walk along the actual flow axis at several sections.
   const [ux,uz]=before.flowDirection
   for(const side of [-1,1]){
    for(let d=-32;d<=32;d+=16){
     const connected=[66,76,86].some(offset=>after(at(x+ux*d+side*uz*offset,z+uz*d-side*ux*offset)).water)
     expect(connected,k+':'+side+':'+d).toBe(true)
    }
   }
   expect(t.hydrologyStations().length).toBe(3)
   expect(t.hydrologyProtectionStatus.status).toBe('witnessed')
   for(const station of t.hydrologyStations())expect(t.sampler(station.direction).water).toBe(true)
   t.dispose()
  }
 })
 it('protection history order and duplicate coordinates do not alter the physical world',()=>{
  const recipeCoast=recipe('temperate-coast')
  const one=[{x:415,z:-280},{x:439,z:-280},{x:415,z:-304}]
  const shuffled=[one[2],one[0],one[1],one[0]]
  const a=terrainSampler('actual:d1',recipeCoast,one),b=terrainSampler('actual:d1',recipeCoast,shuffled)
  for(let x=300;x<=560;x+=10)for(let z=-400;z<=-180;z+=10)expect(a(at(x,z))).toEqual(b(at(x,z)))
  const t=makeFlightTerrain('actual:d1',recipeCoast,shuffled)
  for(const {x,z} of one)for(const dx of [-12,0,12])for(const dz of [-12,0,12]){
   const direction=at(x+dx,z+dz)
   expect(t.sampler(direction).water).toBe(false)
   expect(t.meshGroundHeight(direction)).toBeGreaterThan(t.sampler(direction).waterSurface+2)
  }
  expect(t.hydrologyProtectionStatus.status).toBe('witnessed')
  t.dispose()
 })
 it('dense historical obstruction never reports an invented complete water route',()=>{
  const r=recipe('temperate-coast'),id='actual:d1'
  const protection=[]
  for(let x=172;x<=700;x+=24)for(let z=-304;z<=-256;z+=24)protection.push({x,z})
  const sample=terrainSampler(id,r,protection)
  for(const {x,z} of protection)for(const dx of [-12,0,12])for(const dz of [-12,0,12])expect(sample(at(x+dx,z+dz)).water).toBe(false)
  const atlas=watershed(r.visualType,stableValue(id+':'+r.seed)*5000,protection)
  const status=protectedFlowStatus(atlas,(x,z)=>sample(at(x,z)).water)
  expect(status.status).toBe('blocked')
  expect(status.blocked).toContain('mountain-spring-to-tidebay')
 })
 it('preserves rendered radial height, family-seeded habitat, and exact cloud containment on the production terrain path',()=>{
  for(const k of ids){
   const t=makeFlightTerrain('actual:d1',recipe(k)),ground=t.root.children[0],belt=t.root.getObjectByName('peripheral-biome-belt')!
   expect(t.root.userData.environmentRecipe).toEqual(recipe(k));expect(belt.children.length).toBeGreaterThan(0)
   const mesh=ground as T.Mesh<T.BufferGeometry,T.MeshStandardMaterial>
   const bed=t.root.getObjectByName('freshwater-submerged-bed') as T.Mesh
   expect(bed.geometry.getAttribute('position').count).toBeGreaterThan(0)
   const atlas=watershed(k,stableValue('actual:d1:'+recipe(k).seed)*5000)!
   const stations=t.hydrologyStations()
   expect(stations.length).toBe(3)
   expect(stations.map(x=>x.waterSurface)).toEqual([...stations.map(x=>x.waterSurface)].sort((a,b)=>b-a))
   for(const station of stations){const actual=t.sampler(station.direction);expect(actual.water).toBe(true);expect(actual.waterSurface).toBe(station.waterSurface);expect(actual.hydrologyId).toBe(station.hydrologyId)}
   const route=atlas.flows[0].nodes
   const mid=route[Math.floor(route.length/2)],target=at(mid[0],mid[1]),expected=t.sampler(target)
   expect(expected.water).toBe(true)
   expect(Math.abs(t.meshGroundHeight(target)-expected.waterSurface)).toBeLessThan(12)
   const bedRay=new T.Raycaster(target.clone().multiplyScalar(PLANET_RADIUS+5000),target.clone().negate())
   const bottom=bedRay.intersectObject(bed)[0]
   expect(bottom).toBeDefined()
   expect(bottom.point.length()-PLANET_RADIUS).toBeLessThan(t.meshGroundHeight(target))
   expect(mesh.material.map?.name).toBe('A8-land-albedo')
   expect(mesh.material.normalMap?.name).toBe('A8-land-normal')
   expect(mesh.geometry.getAttribute('uv').count).toBe(mesh.geometry.getAttribute('position').count)
   const colors=mesh.geometry.getAttribute('landWeight')
   expect(Array.from(colors.array).some(n=>n===0)).toBe(true)
   expect(Array.from(colors.array).some(n=>n===1)).toBe(true)
   expect(mesh.material.map).toBeInstanceOf(T.DataTexture)
   const data=(mesh.material.map!.image as {data:Uint8Array}).data
   expect(new Set(data).size).toBeGreaterThan(20)
   for(let e=-60;e<=60;e+=24)for(let s=-136;s<=-64;s+=24){
    for(const [dx,dz] of [[0,0],[-12,-12],[12,-12],[-12,12],[12,12]]){
     const dir=at(e+dx,s+dz),h=t.meshGroundHeight(dir)
     expect(h).toBeGreaterThan(2)
     expect(Math.abs(t.meshGroundHeight(at(e+dx+4,s+dz))-h)).toBeLessThan(.4)
    }
   }
   expect(belt.children.length).toBeLessThanOrEqual(2)
   for(const dir of [at(0,0),at(610,430),at(-780,-410),at(-920,1210),at(640,390),at(2040,2200)]){
    const ray=new T.Raycaster(dir.clone().multiplyScalar(PLANET_RADIUS+5000),dir.clone().negate())
    expect(t.meshGroundHeight(dir)).toBeCloseTo(ray.intersectObject(ground)[0].point.length()-PLANET_RADIUS,2)
    expect(t.collisionHeight(dir)).toBeGreaterThanOrEqual(t.meshGroundHeight(dir))
   }
   const cloud=t.root.getObjectByName('curved-cloud-banks') as T.InstancedMesh,m=new T.Matrix4()
   cloud.getMatrixAt(12,m);expect(t.cloudAt(new T.Vector3().setFromMatrixPosition(m)).instanceIds).toContain(12)
   // Real centreline cloud encounter persists after the bank shape change.
   expect([1050,1250,1450,1650,1850,1950].some(h=>t.cloudAt(new T.Vector3(0,PLANET_RADIUS+h,0)).inside)).toBe(true)
   cloud.getMatrixAt(0,m);const a=new T.Vector3().setFromMatrixPosition(m)
   cloud.getMatrixAt(1,m);const b=new T.Vector3().setFromMatrixPosition(m)
   expect(a.distanceTo(b)).toBeGreaterThan(100);expect(a.distanceTo(b)).toBeLessThan(1500)
   expect(t.root.userData.cloudAltitudeBandMeters).toEqual([850,2400])
   for(let i=0;i<cloud.count;i++){
    cloud.getMatrixAt(i,m);const center=new T.Vector3().setFromMatrixPosition(m),scale=new T.Vector3().setFromMatrixScale(m)
    expect(center.length()-PLANET_RADIUS-scale.y).toBeGreaterThanOrEqual(850)
    expect(Math.hypot(center.length()+scale.y,Math.max(scale.x,scale.z))-PLANET_RADIUS).toBeLessThanOrEqual(2400)
    expect(t.cloudAt(center).instanceIds).toContain(i)
   }
   t.update(new T.Vector3(0,PLANET_RADIUS+45000,0));expect(belt.visible).toBe(false)
   t.update(new T.Vector3(0,PLANET_RADIUS+75,0));expect(belt.visible).toBe(true)
   t.dispose()
  }
 },30000)
})
