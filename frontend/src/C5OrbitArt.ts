import * as T from 'three'
import {stableValue,type VisibleBody,type SceneBody} from './V2RSceneModel'
import type {C4VisualType} from './C4DomainClient'
const palettes:Record<C4VisualType,[number,number,number]>={
 'temperate-coast':[0x285866,0x64815e,0xd8cdb6],
 'rocky-highland':[0x455465,0x998575,0xd1b7a0],
 'wetland-archipelago':[0x235b68,0x51918b,0xb2c7a0],
 'arid-sandstone':[0x8d593a,0xc59365,0xe0cf9e],
 'polar-ice':[0x496f90,0x99c1d7,0xe0e8ef],
 'volcanic-geothermal':[0x353443,0x785052,0xea7851],
}
export const oldPlanetModelURL=new URL('../../docs/v2r/evidence/A7/celestial/ml-planet.glb',import.meta.url).href
export const canReuseCoastalModel=(b?:SceneBody)=>!b?.environmentRecipe||b.environmentRecipe.visualType==='temperate-coast'
// Orbit concept sphere is only a temporary view for the unbuilt C4 families.
// D1 owns real ecology/flight worlds; the original A7 coastal GLB remains preferred.
export function createOrbitPlanetPreview(body:SceneBody|undefined,radius=.91,suppliedColor='#8dbbdc'){
 const family=body?.environmentRecipe?.visualType??body?.visualType??'temperate-coast'
 const pal=palettes[family]??palettes['temperate-coast']
 const object=new T.Group();object.name='c5-concept-orbit-surface'
 const seed=body?.environmentRecipe?.seed??Math.floor(stableValue(body?.id??suppliedColor)*4294967296)
 const phase=seed/4294967296*Math.PI*2,g=new T.SphereGeometry(radius,48,32),xyz=g.attributes.position,colors:number[]=[]
 const a=new T.Color(pal[0]),b=new T.Color(pal[1]),c=new T.Color(pal[2]),color=new T.Color()
 for(let i=0;i<xyz.count;i++){
  const x=xyz.getX(i)/radius,y=xyz.getY(i)/radius,z=xyz.getZ(i)/radius
  const wave=Math.sin(x*7+z*4+phase)*Math.cos(y*8+z*6-phase)+.44*Math.sin(z*15+y*4+phase)+.22*Math.cos(x*27+y*19+z*7)
  let v=wave
  if(family==='arid-sandstone')v=.78*Math.sin(y*19+Math.sin(x*7+phase)*1.6)+wave*.38
  if(family==='polar-ice')v=.48+Math.abs(y)*1.07+wave*.62
  if(family==='wetland-archipelago')v=wave-.32
  if(family==='rocky-highland')v=Math.abs(wave)*1.26-.26
  if(family==='volcanic-geothermal')v=wave*.70+.28*Math.sin(Math.atan2(z,x)*18+Math.abs(y)*5)
  color.copy(a).lerp(b,T.MathUtils.smoothstep(v,-.25,.33))
  color.lerp(c,T.MathUtils.smoothstep(v,.38,1.15))
  colors.push(color.r,color.g,color.b)
  const lift=family==='rocky-highland'?.027:family==='wetland-archipelago'?.007:.014
  const k=1+Math.max(0,v)*lift;xyz.setXYZ(i,x*radius*k,y*radius*k,z*radius*k)
 }
 g.setAttribute('color',new T.Float32BufferAttribute(colors,3));g.computeVertexNormals()
 object.add(new T.Mesh(g,new T.MeshStandardMaterial({vertexColors:true,roughness:.82,metalness:.04})))
 const atmosphere=new T.Mesh(new T.SphereGeometry(radius*1.025,44,28),new T.MeshBasicMaterial({color:pal[1],transparent:true,opacity:.13,depthWrite:false,side:T.FrontSide}))
 atmosphere.name='thin-concept-atmosphere';atmosphere.raycast=()=>{};object.add(atmosphere)
 return object
}
// Orbits are calculated from the actual existing display coordinate at each
// body's fixed local height. They do not create graph edges or alter positions.
export function createOrbitalRails(items:readonly VisibleBody[],scopeId:string){
 const root=new T.Group();root.name='c5-physical-orbital-rails';root.userData.decorativeOnly=true
 if(!scopeId)return root
 for(const item of items){
  if(item.role!=='planet'&&item.role!=='moon'||item.id===scopeId)continue
  const [x,y,z]=item.xyz,r=Math.hypot(x,z);if(r<.001)continue
  const points=Array.from({length:160},(_,i)=>new T.Vector3(r*Math.cos(i/160*Math.PI*2),y,r*Math.sin(i/160*Math.PI*2)))
  const line=new T.LineLoop(new T.BufferGeometry().setFromPoints(points),new T.LineBasicMaterial({color:0x8ba6ba,transparent:true,opacity:.28,depthWrite:false}));line.name='orbit:'+item.id;line.raycast=()=>{};root.add(line)
  const band=new T.Mesh(new T.RingGeometry(Math.max(.001,r-.034),r+.034,160),new T.MeshBasicMaterial({color:0x6b95b3,side:T.DoubleSide,transparent:true,opacity:.15,depthWrite:false}))
  band.rotation.x=-Math.PI/2;band.position.y=y;band.name='orbit-luminous-rail:'+item.id;band.raycast=()=>{};root.add(band)
  const ticks:T.Vector3[]=[]
  for(let j=0;j<32;j++){const a=j/32*Math.PI*2;const n=new T.Vector3(Math.cos(a),0,Math.sin(a));ticks.push(n.clone().multiplyScalar(r-.06).setY(y),n.clone().multiplyScalar(r+(j%4===0?.13:.06)).setY(y))}
  const mark=new T.LineSegments(new T.BufferGeometry().setFromPoints(ticks),new T.LineBasicMaterial({color:0xabc3d2,transparent:true,opacity:.4,depthWrite:false}));mark.name='orbit-ticks:'+item.id;mark.raycast=()=>{};root.add(mark)
 }
 return root
}
export function createTransferCraft(){
 const root=new T.Group();root.name='c5-transit-beacon'
 const gold=new T.MeshStandardMaterial({color:0xd2b779,metalness:.8,roughness:.24,emissive:0x7f5018,emissiveIntensity:.24})
 const blue=new T.MeshBasicMaterial({color:0x9dddf6})
 const hull=new T.Mesh(new T.CapsuleGeometry(.062,.30,5,12),gold);hull.scale.set(.95,1,.85);root.add(hull)
 for(const x of [-.105,.105]){
  const fin=new T.Mesh(new T.CapsuleGeometry(.025,.22,3,8),gold);fin.position.set(x,-.045,0);fin.rotation.z=x*2.1;root.add(fin)
  const engine=new T.Mesh(new T.SphereGeometry(.03,8,8),blue);engine.position.set(x,-.21,0);root.add(engine)
 }
 const ring=new T.Mesh(new T.TorusGeometry(.115,.012,6,28),blue);ring.rotation.x=Math.PI/2;ring.position.y=-.105;root.add(ring)
 const light=new T.Mesh(new T.SphereGeometry(.043,12,8),blue);light.position.y=.208;root.add(light)
 return root
}
export function disposeC5Visuals(...objects:T.Object3D[]){
 const geos=new Set<T.BufferGeometry>(),mats=new Set<T.Material>(),tex=new Set<T.Texture>()
 objects.forEach(root=>root.traverse(o=>{
  if(o instanceof T.InstancedMesh)o.dispose()
  const mesh=o as T.Mesh;if(mesh.geometry)geos.add(mesh.geometry)
  if(mesh.material)for(const mat of Array.isArray(mesh.material)?mesh.material:[mesh.material])mats.add(mat)
 }))
 for(const mat of mats)for(const v of Object.values(mat))if(v instanceof T.Texture)tex.add(v)
 for(const g of geos)g.dispose();for(const m of mats)m.dispose()
 for(const t of tex){const d=t.source?.data;if(typeof ImageBitmap!=='undefined'&&d instanceof ImageBitmap)d.close();t.dispose()}
}
