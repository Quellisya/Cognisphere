import {expect,test} from 'vitest'
import * as T from 'three'
import {createC5CognitionCore} from './C5CognitionCore'
import {createC5GalaxyArt,c5GalaxyForm,type C5GalaxyForm} from './C5GalaxyArt'

const summarize=(root:T.Group)=>{
 let count=0,triangles=0,points=0,radius=0
 const vector=new T.Vector3(),matrix=new T.Matrix4(),world=new T.Matrix4()
 root.updateMatrixWorld(true)
 root.traverse(obj=>{
  if(!(obj instanceof T.Mesh)&&!(obj instanceof T.Points))return
  count++;const geo=obj.geometry,verts=geo.getAttribute('position'),instances=obj instanceof T.InstancedMesh?obj.count:1
  if(obj instanceof T.Points)points+=verts.count
  else triangles+=((geo.index?.count??verts.count)/3)*instances
  for(let n=0;n<instances;n++){
   if(obj instanceof T.InstancedMesh){obj.getMatrixAt(n,matrix);world.multiplyMatrices(obj.matrixWorld,matrix)}
   else world.copy(obj.matrixWorld)
   for(let i=0;i<verts.count;i++){
    vector.fromBufferAttribute(verts,i).applyMatrix4(world)
    radius=Math.max(radius,vector.length())
   }
  }
 })
 return {count,triangles,points,radius}
}
const groupState=(root:T.Group)=>{const a:number[][]=[];root.traverse(o=>a.push(o.matrix.toArray()));return a}
test('core uses real layered 3D structure with unique material semantics and reduced-motion LOD',()=>{
 const near=createC5CognitionCore(),far=createC5CognitionCore('far')
 const a=summarize(near.root),b=summarize(far.root)
 expect(a.radius).toBeLessThan(1.60);expect(a.radius).toBeGreaterThan(1.45)
 expect(b.radius).toBeLessThan(1.60);expect(b.radius).toBeGreaterThan(1.45)
 expect(a.count).toBeLessThan(50);expect(a.triangles).toBeLessThan(32000);expect(a.triangles).toBeGreaterThan(8000)
 expect(b.triangles).toBeLessThan(a.triangles);expect(b.count).toBeLessThan(a.count)
 const names:string[]=[],materials=new Set<string>()
 near.root.traverse(o=>{names.push(o.name);if(o instanceof T.Mesh)for(const m of (Array.isArray(o.material)?o.material:[o.material]))materials.add(m.name)})
 expect(names.filter(n=>n.endsWith('load-bearing-sectors'))).toHaveLength(3)
 expect(names.filter(n=>n.endsWith('reverse-ceramic-insets'))).toHaveLength(3)
 expect(names).toContain('actual-protective-spherical-envelope')
 expect(names).toContain('central-cut-energy-crystal')
 expect(materials.size).toBeGreaterThan(6)
 const center=new T.Vector3(),directions=[[4,1,2],[-3,2,-2],[0,-4,0],[0,4,0],[4,0,0],[0,0,4]]
 for(const direction of directions){
  const pos=new T.Vector3(...direction as [number,number,number])
  expect(new T.Raycaster(pos,center.clone().sub(pos).normalize()).intersectObject(near.root,true).length).toBeGreaterThan(0)
 }
 near.root.updateMatrixWorld(true);const initial=groupState(near.root)
 near.update(3);near.root.updateMatrixWorld(true);expect(groupState(near.root)).not.toEqual(initial)
 near.update(3,true);near.root.updateMatrixWorld(true);expect(groupState(near.root)).toEqual(initial)
 expect(near.root.position.toArray()).toEqual([0,0,0]);expect(near.root.userData).not.toHaveProperty('entityId')
})
const arrays=(root:T.Group)=>{
 const result:Float32Array[]=[]
 root.traverse(o=>{if(o instanceof T.Points)result.push(o.geometry.getAttribute('position').array as Float32Array)})
 return result
}
function testIds(){
 const found=new Map<C5GalaxyForm,string>()
 for(let i=0;i<100;i++){const id='galaxy-test-'+i;found.set(c5GalaxyForm(id),id);if(found.size===3)break}
 return found
}
test('three stable galaxy archetypes have different actual spatial distributions and depth, exact prefix LOD and local animation',()=>{
 const found=testIds();expect(found.size).toBe(3)
 const distinct=new Set<string>()
 for(const [form,id] of found){
  const near=createC5GalaxyArt(id,'#81b4d9'),same=createC5GalaxyArt(id,'#e1ad7a'),far=createC5GalaxyArt(id,'#81b4d9','far')
  expect(near.root.userData.c5GalaxyForm).toBe(form);expect(near.root.userData).not.toHaveProperty('entityId')
  const all=arrays(near.root),replay=arrays(same.root),low=arrays(far.root)
  expect(all).toEqual(replay);expect(all.length).toBe(3)
  expect(low.every((v,i)=>v.every((x,j)=>x===all[i][j]))).toBe(true)
  const stars=all[2],z:number[]=[],rings:number[]=[]
  for(let i=0;i<stars.length;i+=3){z.push(stars[i+2]);rings.push(Math.hypot(stars[i],stars[i+1]/.68))}
  expect(Math.max(...z)-Math.min(...z)).toBeGreaterThan(.25)
  if(form==='ring')expect(rings.filter(x=>x>1.3).length/rings.length).toBeGreaterThan(.85)
  if(form==='elliptical')expect(rings.filter(x=>x<1.3).length/rings.length).toBeGreaterThan(.60)
  if(form==='spiral')expect(rings.filter(x=>x<.65).length/rings.length).toBeLessThan(.25)
  distinct.add(JSON.stringify(Array.from(stars.slice(0,70))))
  const m=summarize(near.root),l=summarize(far.root)
  expect(m.points).toBeGreaterThan(l.points);expect(m.points).toBeLessThan(2300);expect(m.radius).toBeLessThan(2.09)
  expect(m.count).toBe(6)
  expect(m.triangles).toBeGreaterThan(1500);expect(m.triangles).toBeLessThan(16000)
  expect(m.triangles).toBeGreaterThan(l.triangles)
  const structures:T.Mesh[]=[]
  near.root.traverse(o=>{if(o instanceof T.Mesh&&o.name.endsWith('-actual-volume'))structures.push(o)})
  expect(structures).toHaveLength(2)
  for(const obj of structures){
   expect(obj.geometry.getAttribute('color').itemSize).toBe(4)
   const rgba=obj.geometry.getAttribute('color')
   const opacity=Array.from({length:rgba.count},(_,i)=>rgba.getW(i))
   expect(Math.min(...opacity)).toBe(0);expect(Math.max(...opacity)).toBeGreaterThan(.35)
  }
  const structurePos=structures[0].geometry.getAttribute('position')
  const radial=Array.from({length:structurePos.count},(_,i)=>Math.hypot(structurePos.getX(i),structurePos.getY(i)/(form==='spiral'?.61:form==='ring'?.68:.71)))
  if(form==='ring')expect(Math.min(...radial)).toBeGreaterThan(1.1)
  if(form==='elliptical')expect(Math.min(...radial)).toBeCloseTo(0,4)
  if(form==='spiral')expect(Math.min(...radial)).toBeLessThan(.35)
  near.root.updateMatrixWorld(true);const base=groupState(near.root)
  near.update(7);near.root.updateMatrixWorld(true);expect(groupState(near.root)).not.toEqual(base)
  near.update(7,true);near.root.updateMatrixWorld(true);expect(groupState(near.root)).toEqual(base)
 }
 expect(distinct.size).toBe(3)
})
