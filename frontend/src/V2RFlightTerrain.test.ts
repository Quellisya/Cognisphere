import {describe,it,expect} from 'vitest'
import * as T from 'three'
import {PLANET_RADIUS,makeTerrainGeometry,sampleTerrain,makeFlightTerrain} from './V2RFlightTerrain'
describe('B2 personal continuous terrain',()=>{
 it('uses the stable real ID as seed, continuous across longitude seam and both poles',()=>{
  const p=sampleTerrain('actual-alpha',[.3,.7,.1])
  expect(sampleTerrain('actual-alpha',[3,7,1])).toEqual(p)
  expect(sampleTerrain('actual-beta',[.3,.7,.1]).height).not.toBe(p.height)
  for(const y of [-1,-.4,0,.4,1]) {
    const r=Math.sqrt(1-y*y)
    const a=sampleTerrain('actual-alpha',[-r,y,1e-9]),b=sampleTerrain('actual-alpha',[-r,y,-1e-9])
    expect(Math.abs(a.height-b.height)).toBeLessThan(.002)
    expect(a.groundHeight).toBeGreaterThanOrEqual(0)
  }
 })
 it('builds a watertight outward triangle sphere from the exact common terrain sampler',()=>{
  const geom=makeTerrainGeometry('planet:one',24),pos=geom.getAttribute('position'),idx=geom.index!
  const edges=new Map<string,number>()
  const a=new T.Vector3(),b=new T.Vector3(),c=new T.Vector3(),normal=new T.Vector3(),tmp=new T.Vector3()
  for(let i=0;i<idx.count;i+=3){
    const x=idx.getX(i),y=idx.getX(i+1),z=idx.getX(i+2)
    for(const [u,v] of [[x,y],[y,z],[z,x]]){const key=[Math.min(u,v),Math.max(u,v)].join(':');edges.set(key,(edges.get(key)||0)+1)}
    a.fromBufferAttribute(pos,x);b.fromBufferAttribute(pos,y);c.fromBufferAttribute(pos,z)
    normal.subVectors(b,a).cross(tmp.subVectors(c,a))
    expect(normal.dot(a)).toBeGreaterThan(0)
  }
  expect([...edges.values()].every(n=>n===2)).toBe(true)
  for(let i=0;i<pos.count;i+=17){
    a.fromBufferAttribute(pos,i)
    expect(Math.abs(a.length()-PLANET_RADIUS-sampleTerrain('planet:one',a).groundHeight)).toBeLessThan(.01)
  }
  geom.dispose()
 })
 it('one unchanged world contains geometry at every altitude and no fixture identity',()=>{
  const t=makeFlightTerrain('planet:actual'),ground=t.root.children[0]
  t.update(new T.Vector3(0,PLANET_RADIUS+45000,0));t.update(new T.Vector3(0,PLANET_RADIUS+55,0))
  expect(t.root.children[0]).toBe(ground);expect(t.root.children.length).toBe(3)
  t.root.updateMatrixWorld(true)
  for(const normal of [[0,1,0],[0,-1,0],[.5,.2,.7],[-.4,.7,1e-8],[-.4,.7,-1e-8],[.2,-.5,-.7]] as [number,number,number][]){
    const v=new T.Vector3(...normal).normalize()
    const ray=new T.Raycaster(v.clone().multiplyScalar(PLANET_RADIUS+2000),v.clone().negate())
    const hit=ray.intersectObject(ground)[0]
    expect(hit).toBeDefined()
    const expected=Math.max(sampleTerrain('planet:actual',v).groundHeight,hit.point.length()-PLANET_RADIUS)
    expect(Math.abs(t.meshGroundHeight(v)-(hit.point.length()-PLANET_RADIUS))).toBeLessThan(.01)
    expect(Math.abs(t.collisionHeight(v)-expected)).toBeLessThan(.01)
  }
  expect(t.root.userData.planetId).toBe('planet:actual')
  expect(t.root.children.map(c=>c.name)).toEqual(['continuous-radial-terrain','atmospheric-envelope','curved-cloud-banks'])
  const clouds=t.root.children[2] as T.InstancedMesh
  const transform=new T.Matrix4(),center=new T.Vector3()
  for(let i=0;i<clouds.count;i+=63){
    clouds.getMatrixAt(i,transform);center.setFromMatrixPosition(transform)
    const q=t.cloudAt(center)
    expect(q.inside).toBe(true);expect(q.instanceIds).toContain(i);expect(q.density).toBeGreaterThan(.9)
  }
  // Actual region classification across arbitrary radial descents (not only
  // the A8 starting area). Intersections in real convex instances must exist.
  for(let i=0;i<120;i++){
    const y=1-2*(i+.5)/120,a=i*2.399963229728653,st=Math.sqrt(1-y*y)
    const dir=new T.Vector3(st*Math.cos(a),y,st*Math.sin(a))
    expect([480,540,600,660,720,780,840,900,960].some(h=>t.cloudAt(dir.clone().multiplyScalar(PLANET_RADIUS+h)).inside)).toBe(true)
  }
  expect(t.cloudAt(new T.Vector3(0,PLANET_RADIUS+3000,0)).inside).toBe(false)
  t.dispose()
 })
})

