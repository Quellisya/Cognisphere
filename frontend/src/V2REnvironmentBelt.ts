import * as T from 'three'
import type {C4Recipe} from './C4DomainClient'
import {stableValue} from './V2RSceneModel'
/** Small peripheral groves, exposed scree and littoral reed clusters. They
 * are scenery, have no knowledge IDs, hit handling, or mastery semantics. */
export function makeEnvironmentBelt(planetId:string,recipe:C4Recipe,radius:number,
 sample:(direction:T.Vector3)=>{height:number;water:boolean},ground:(direction:T.Vector3)=>number){
 const family=recipe.visualType,root=new T.Group();root.name='peripheral-biome-belt'
 const seed=stableValue(planetId+':env:'+recipe.seed)
 let state=Math.floor(seed*4294967296)>>>0
 const rand=()=>{state=(Math.imul(1664525,state)+1013904223)>>>0;return state/4294967296}
 const strata:T.Matrix4[][]=[[],[]],tints:T.Color[][]=[[],[]],o=new T.Object3D(),up=new T.Vector3(0,1,0)
 const kind=family==='temperate-coast'?'grove':family==='wetland-archipelago'?'reeds':'scree'
 const band=kind==='grove'?[0x284d41,0x607d50]:kind==='reeds'?[0x708346,0x477763]:
  family==='polar-ice'?[0x93b8c9,0xd1e2e6]:family==='volcanic-geothermal'?[0x4e4847,0x686059]:
  family==='arid-sandstone'?[0xb67a55,0xc68d63]:[0x6c6b6c,0x8f8180]
 for(let cluster=0;cluster<48;cluster++){
  const a=rand()*Math.PI*2,r=kind==='reeds'?430+rand()*1000:1550+rand()*2200,e0=Math.cos(a)*r,s0=Math.sin(a)*r
  for(let j=0;j<13;j++){
   const e=e0+(rand()-.5)*180,s=s0+(rand()-.5)*160,dist=Math.hypot(e,s),arc=dist/radius
   const v=new T.Vector3(e/dist*Math.sin(arc),Math.cos(arc),s/dist*Math.sin(arc)),q=sample(v)
   if(q.water || kind==='reeds'&&q.height>75)continue
   const h=ground(v),which=rand()>.48?1:0
   const scale=.65+rand()*.8,wide=(kind==='scree'?8:kind==='grove'?4:2)*scale,tall=(kind==='scree'?10:kind==='grove'?14:5)*scale
   o.position.copy(v).multiplyScalar(radius+h+tall*.37);o.quaternion.setFromUnitVectors(up,v);o.rotateY(rand()*6.28)
   o.scale.set(wide,tall,wide*(kind==='scree'?.68:1));o.updateMatrix()
   strata[which].push(o.matrix.clone());tints[which].push(new T.Color(band[which]).multiplyScalar(.84+rand()*.26))
  }
 }
 for(let i=0;i<2;i++){
  if(!strata[i].length)continue
  const geometry=kind==='scree'?new T.DodecahedronGeometry(.67,0):kind==='grove'&&i===1?new T.IcosahedronGeometry(.72,1):new T.ConeGeometry(.86,1.1,i===0?6:5)
  const mesh=new T.InstancedMesh(geometry,new T.MeshStandardMaterial({roughness:1}),strata[i].length)
  mesh.name=kind+'-habitat-'+i
  strata[i].forEach((m,n)=>{mesh.setMatrixAt(n,m);mesh.setColorAt(n,tints[i][n])});mesh.computeBoundingSphere();root.add(mesh)
 }
 return {root,dispose(){for(const child of root.children){const m=child as T.InstancedMesh<T.BufferGeometry,T.MeshStandardMaterial>;m.geometry.dispose();m.material.dispose();m.dispose()}root.removeFromParent()}}
}
