import * as T from 'three'
import {it,expect,describe} from 'vitest'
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
 it('preserves rendered radial height, family-seeded habitat, and exact cloud containment on the production terrain path',()=>{
  for(const k of ids){
   const t=makeFlightTerrain('actual:d1',recipe(k)),ground=t.root.children[0],belt=t.root.getObjectByName('peripheral-biome-belt')!
   expect(t.root.userData.environmentRecipe).toEqual(recipe(k));expect(belt.children.length).toBeGreaterThan(0)
   const mesh=ground as T.Mesh<T.BufferGeometry,T.MeshStandardMaterial>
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
