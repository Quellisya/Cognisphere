import * as T from 'three'
import {sampleHydrology,watershed,protectedFlowStatus,type HydrologyProtection} from './V2RHydrology'
import {addD1TerrainMaterial} from './V2RD1SurfaceMaterial'
import {makeEnvironmentBelt} from './V2REnvironmentBelt'
import type {C4Recipe} from './C4DomainClient'
import {environmentAtlas,localRelief,globalRelief} from './V2REnvironmentAtlas'
import {stableValue} from './V2RSceneModel'

/** A8 uses a 36km radial sphere and concentric shared rings; this production
 * adaptation uses stable real-planet seed and no A8 sample IDs or city. */
export const PLANET_RADIUS=36000
type Direction=T.Vector3|readonly [number,number,number]
type RGB=[number,number,number]
const R=PLANET_RADIUS, TAU=Math.PI*2
const clamp=(x:number)=>Math.max(0,Math.min(1,x))
const smooth=(x:number)=>{x=clamp(x);return x*x*(3-2*x)}
const lerp=(a:number,b:number,t:number)=>a+(b-a)*t
function blend(a:RGB,b:RGB,t:number):RGB {return [lerp(a[0],b[0],t),lerp(a[1],b[1],t),lerp(a[2],b[2],t)]}
function normalized(p:Direction):[number,number,number]{
 const [x,y,z]=p instanceof T.Vector3?p.toArray():p
 const len=Math.hypot(x,y,z)
 return len?[x/len,y/len,z/len]:[0,1,0]
}
// Smooth world-space lattice as in A8 atlas (no longitude seam).
function noise(x:number,y:number,z:number,seed:number,scale:number){
 x=x*scale+13.95;y=y*scale+19.45;z=z*scale+7.06
 const i=Math.floor(x),j=Math.floor(y),k=Math.floor(z)
 const a=smooth(x-i),b=smooth(y-j),c=smooth(z-k)
 let v=0
 for(let h=0;h<8;h++){
  const u=h&1,t=(h>>1)&1,w=(h>>2)&1
  const q=Math.sin((i+u)*127.1+(j+t)*311.7+(k+w)*93.9+seed*.181)*43758.5453
  v+=(q-Math.floor(q))*(u?a:1-a)*(t?b:1-b)*(w?c:1-c)
 }
 return v
}
export function terrainSampler(planetId:string,recipe?:C4Recipe,protection:HydrologyProtection=[]){
 const seed=stableValue(recipe?planetId+':'+recipe.seed:planetId)*5000
 const palette=recipe&&environmentAtlas(recipe.visualType)
 const hydro=recipe&&watershed(recipe.visualType,seed,protection)
 return (direction:Direction)=>{
  const [x,y,z]=normalized(direction)
  const f=.65*noise(x,y,z,seed+19,2.2)+.20*noise(x,y,z,seed+30,5.5)+.10*noise(x,y,z,seed+7,11)+.05*noise(x,y,z,seed+16,26)-.455
  // Preserve a broad sheltered starting valley just like the A8 local sheet;
  // near-pole seed offsets vary its coastline and ridges by actual planet.
  const r=Math.acos(Math.max(-1,Math.min(1,y)))*R
  const dist=Math.hypot(x,z)
  const e=dist?x/dist*r:0,s=dist?z/dist*r:0
  const shore=450+120*Math.sin(e*.002+seed)+67*Math.cos(e*.007+seed)
  const ga=(a:number,b:number,w:number,d:number)=>Math.exp(-(((e-a)/w)**2+((s-b)/d)**2))
  const ridge=250*ga(-820,-340,420,900)+310*ga(920,-550,440,880)+175*ga(0,-1700,680,520)
  const inland=1-smooth((s-shore+160)/240)
  const detail=(noise(x,y,z,seed+26,880)-.5)*21
  const local=recipe?localRelief(recipe.visualType,e,s,seed,detail):lerp(-68,12+ridge+detail,inland)
  const global=recipe?globalRelief(recipe.visualType,f,noise(x,y,z,seed+62,90)-.5,x,y,z,seed):f*2650+(noise(x,y,z,seed+62,90)-.5)*72
  const native=lerp(local,global,smooth((r-1800)/7600))
  const stream=r<2300&&hydro?sampleHydrology(hydro,e,s,native):null
  const height=stream?stream.bed:native
  const waterSurface=stream&&stream.waterDepth>0?stream.waterSurface:0
  const water=height<0||!!stream&&stream.waterDepth>0
  const waterDepth=water?Math.max(0,waterSurface-height,-height):0
  let color=water?blend([.09,.29,.26],[.025,.11,.18],smooth(-height/170)):
    blend([.20,.34,.21],[.33,.36,.30],smooth((height-35)/350))
  if(palette){
   color=water?blend(palette.shore,palette.deep,.38+.62*smooth(waterDepth/105)):
     blend(blend(palette.shore,palette.low,smooth(height/24)),blend(palette.rock,palette.high,smooth((height-250)/470)),smooth((height-65)/280))
  }
  if(stream&&stream.waterDepth>0)color=blend([.20,.39,.41],[.065,.18,.26],smooth(stream.waterDepth/9))
  if(!water)color=blend(color,[.8,.85,.89],smooth((Math.abs(y)-.87)/.1)*smooth((r-6500)/15000))
  const grain=.91+.16*noise(x,y,z,seed+45,260)
  return {height,groundHeight:Math.max(0,height,water?waterSurface:0),water,waterSurface,waterDepth,hydrologyId:stream?.id,flowDirection:stream?.flowDirection??[1,0],color:color.map(x=>x*grain) as RGB}
 }
}
export function sampleTerrain(planetId:string,direction:Direction,recipe?:C4Recipe,protection:HydrologyProtection=[]){return terrainSampler(planetId,recipe,protection)(direction)}
/** Read-only actual station locations, same seed and sampler as the world. */
export function terrainHydrologyStations(planetId:string,recipe?:C4Recipe,protection:HydrologyProtection=[]){
 if(!recipe)return []
 const atlas=watershed(recipe.visualType,stableValue(planetId+':'+recipe.seed)*5000,protection)
 if(!atlas)return []
 const route=atlas.flows[0].nodes,sampler=terrainSampler(planetId,recipe,protection)
 const mid=recipe.visualType==='wetland-archipelago'?2:4
 const ids=[recipe.visualType==='wetland-archipelago'?'lagoon-source':'spring','river','receiving-water']
 return [route[0],route[mid],route[route.length-1]].flatMap(([x,z,h],i)=>{
  const normal=(x:number,z:number):[number,number,number]=>{const r=Math.hypot(x,z),a=r/R;return [x/r*Math.sin(a),Math.cos(a),z/r*Math.sin(a)]}
  for(let radius=0;radius<=200;radius+=8)for(let j=0;j<(radius?24:1);j++){
   const phase=j*Math.PI/12,e=x+radius*Math.cos(phase),s=z+radius*Math.sin(phase),direction=normal(e,s),q=sampler(direction)
   if(q.hydrologyId&&q.waterDepth>1&&Math.abs(q.waterSurface-h)<16){
    return [{id:ids[i],labelKey:ids[i],x:e,z:s,direction,waterSurface:q.waterSurface,waterDepth:q.waterDepth,hydrologyId:q.hydrologyId,chartDistance:Math.hypot(e,s)}]
   }
  }
  return []
 })
}
function ringRadii(){
 const result=[0]
 for(const [end,step] of [[600,12],[1400,24],[3600,67],[11000,165],[40000,510],[Math.PI*R,880]]){
  const start=result[result.length-1],n=Math.ceil((end-start)/step)
  for(let i=1;i<=n;i++)result.push(start+(end-start)*i/n)
 }
 return result
}
// As with A8, one vertex per pole and a wrapped index per angular ring;
// no seam or duplicate face, no altitude-specific scene swap.
export function makeTerrainGeometry(planetId:string,segments=160,recipe?:C4Recipe,protection:HydrologyProtection=[]){
 if(segments<8||!Number.isInteger(segments))throw Error('invalid terrain segments')
 const sample=terrainSampler(planetId,recipe,protection),radii=ringRadii(),last=radii.length-1
 const positions:number[]=[],colors:number[]=[],indices:number[]=[],landWeights:number[]=[],waterDepths:number[]=[],hydroDepths:number[]=[],flowDirections:number[]=[]
 const id=(j:number,k:number)=>j===0?0:j===last?1+(last-1)*segments:1+(j-1)*segments+(k%segments)
 const vertex=(angle:number,r:number)=>{
  const a=r/R,st=Math.sin(a),v:[number,number,number]=[Math.cos(angle)*st,Math.cos(a),Math.sin(angle)*st]
  const q=sample(v), radius=R+q.groundHeight
  positions.push(...v.map(n=>n*radius));colors.push(...q.color);landWeights.push(q.water?0:1);waterDepths.push(q.waterDepth);hydroDepths.push(q.hydrologyId&&q.water?q.waterDepth:0);flowDirections.push(...q.flowDirection)
 }
 vertex(0,0)
 for(let j=1;j<last;j++)for(let k=0;k<segments;k++)vertex(k*TAU/segments,radii[j])
 vertex(0,Math.PI*R)
 for(let j=0;j<last;j++)for(let k=0;k<segments;k++){
  const a=id(j,k),b=id(j,k+1),c=id(j+1,k),d=id(j+1,k+1)
  if(j===0)indices.push(a,d,c)
  else if(j===last-1)indices.push(a,b,c)
  else indices.push(a,b,c,b,d,c)
 }
 const geometry=new T.BufferGeometry()
 geometry.setAttribute('position',new T.Float32BufferAttribute(positions,3))
 geometry.setAttribute('color',new T.Float32BufferAttribute(colors,3))
 if(recipe){geometry.setAttribute('landWeight',new T.Float32BufferAttribute(landWeights,1));geometry.setAttribute('waterDepth',new T.Float32BufferAttribute(waterDepths,1));geometry.setAttribute('hydroDepth',new T.Float32BufferAttribute(hydroDepths,1));geometry.setAttribute('flowDirection',new T.Float32BufferAttribute(flowDirections,2))}
 geometry.setIndex(indices);geometry.computeVertexNormals();geometry.computeBoundingSphere()
 return geometry
}
export function makeFlightTerrain(planetId:string,recipe?:C4Recipe,protection:HydrologyProtection=[]){
 if(!planetId)throw Error('real planet ID required')
 const root=new T.Group();root.name='real-terrain:'+planetId;root.userData.planetId=planetId
 root.userData.assetIds=['A8-nested-sphere-terrain-v2r-adapted','A8-cloud-banks-v2r-adapted']
 root.userData.terrainFamily=recipe?.visualType??'legacy-a8'
 const cloudBand=recipe?[850,2400]:[250,1800]
 root.userData.cloudAltitudeBandMeters=cloudBand
 if(recipe)root.userData.environmentRecipe={...recipe}
 const palette=recipe&&environmentAtlas(recipe.visualType)
 if(palette)root.userData.skyColor=palette.air
 const segments=160,ground=new T.Mesh(makeTerrainGeometry(planetId,segments,recipe,protection),new T.MeshStandardMaterial({vertexColors:true,roughness:.85}))
 const groundDetail=recipe?addD1TerrainMaterial(ground.geometry,ground.material,recipe.visualType):null
 ground.name='continuous-radial-terrain';root.add(ground)
 // The visible wet top is the actual navigable surface. A second compact
 // mesh beneath the freshwater cells records the physical submerged bed;
 // no duplicate spherical terrain or transparent flood sheet.
 const bedDepth=ground.geometry.getAttribute('hydroDepth'),bedPos:number[]=[]
 let bedMesh:T.Mesh<T.BufferGeometry,T.MeshStandardMaterial>|null=null
 if(bedDepth){
  const pos=ground.geometry.getAttribute('position'),idx=ground.geometry.index!,v=new T.Vector3()
  for(let i=0;i<idx.count;i+=3){
   const triangle=[idx.getX(i),idx.getX(i+1),idx.getX(i+2)]
   if(!triangle.every(n=>bedDepth.getX(n)>.05))continue
   for(const n of triangle){v.fromBufferAttribute(pos,n);v.setLength(v.length()-bedDepth.getX(n));bedPos.push(...v.toArray())}
  }
  if(bedPos.length){
   const geometry=new T.BufferGeometry();geometry.setAttribute('position',new T.Float32BufferAttribute(bedPos,3));geometry.computeVertexNormals();geometry.computeBoundingSphere()
   bedMesh=new T.Mesh(geometry,new T.MeshStandardMaterial({color:0x405747,roughness:1}));bedMesh.name='freshwater-submerged-bed';root.add(bedMesh)
  }
 }
 // A8 atmospheric envelope, scaled shell; fixed-seed cloud banks are actual
 // geometry distributed over the whole planet. Nothing is a screen overlay.
 const atmosphere=new T.Mesh(new T.SphereGeometry(R+1300,72,40),new T.MeshBasicMaterial({color:palette?.air??0x68a9de,transparent:true,opacity:.095,side:T.BackSide,depthWrite:false}))
 if(recipe){
  atmosphere.material.onBeforeCompile=shader=>{
   shader.vertexShader='varying vec3 vD1AirNormal;varying vec3 vD1AirEye;\n'+shader.vertexShader.replace('#include <project_vertex>','#include <project_vertex>\n vD1AirNormal=normalize(normalMatrix*normal);vD1AirEye=-mvPosition.xyz;')
   shader.fragmentShader='varying vec3 vD1AirNormal;varying vec3 vD1AirEye;\n'+shader.fragmentShader.replace('#include <alphamap_fragment>','#include <alphamap_fragment>\n float limb=1.0-abs(dot(normalize(vD1AirNormal),normalize(vD1AirEye)));diffuseColor.a*=.16+2.4*limb*limb;')
  }
 }
 atmosphere.name='atmospheric-envelope';root.add(atmosphere)
 const bankGeometry=new T.IcosahedronGeometry(1,1),bankMaterial=new T.MeshStandardMaterial({color:0xf0f4f8,transparent:true,opacity:.64,depthWrite:false,roughness:1})
 // Fibonacci sphere gives near-uniform coverage even for arbitrary directions.
 // The number/position and actual convex lobe geometry are fixed, never tied
 // to the camera or scripted route. A seed-random phase differentiates planets.
 if(recipe){
  // Dissolve the rim in local coordinates instead of showing intersecting
  // solid facets. No texture fetches, external images or extra draw passes.
  bankMaterial.fog=false
  bankMaterial.color.set(0xf5f9ff);bankMaterial.emissive.set(0xd5e2f1);bankMaterial.emissiveIntensity=.24;bankMaterial.opacity=.58
  bankMaterial.onBeforeCompile=(shader)=>{
   shader.vertexShader='varying vec3 vD1Cloud;\n'+shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\n vD1Cloud=position;')
   shader.fragmentShader='varying vec3 vD1Cloud;\n'+shader.fragmentShader.replace('#include <normal_fragment_begin>',`#include <normal_fragment_begin>
    float rim=abs(dot(normal,normalize(vViewPosition)));
    float w1=sin(vD1Cloud.x*5.7+vD1Cloud.y*4.3+vD1Cloud.z*4.5);
    float w2=sin(vD1Cloud.z*13.0-vD1Cloud.x*7.0+vD1Cloud.y*11.0+w1*1.4);
    float wisps=.80+.15*w1+.09*w2;
    float feather=smoothstep(-.18,.18,w1*.16+w2*.09+rim-.12);
    diffuseColor.a*=smoothstep(.02,.63,rim)*clamp(wisps,.25,.99)*feather;
    diffuseColor.rgb*=.91+.09*smoothstep(-.72,.75,vD1Cloud.y);
   `)
  }
 }
 const bankCount=768
 const clouds=new T.InstancedMesh(bankGeometry,bankMaterial,bankCount)
 const bankTransforms:T.Matrix4[]=[],bankCenters:T.Vector3[]=[]
 const normals:T.Vector3[]=[],faceLimits:number[]=[]
 const cloudVertices=bankGeometry.getAttribute('position')
 const ca=new T.Vector3(),cb=new T.Vector3(),cc=new T.Vector3()
 for(let i=0;i<cloudVertices.count;i+=3){
  ca.fromBufferAttribute(cloudVertices,i);cb.fromBufferAttribute(cloudVertices,i+1);cc.fromBufferAttribute(cloudVertices,i+2)
  const normal=cb.sub(ca).cross(cc.sub(ca)).normalize();if(normal.dot(ca)<0)normal.negate()
  normals.push(normal);faceLimits.push(normal.dot(ca))
 }
 const matrix=new T.Object3D()
 const seed=(n:number)=>stableValue(planetId+':cloud:'+n)
 for(let i=0;i<bankCount;i++){
  const y=1-2*(i+.5)/bankCount,a=i*Math.PI*(3-Math.sqrt(5))+seed(1)*TAU+(seed(6*i+1)-.5)*.025,st=Math.sqrt(1-y*y)
  const radial=new T.Vector3(st*Math.cos(a),y,st*Math.sin(a))
  matrix.position.copy(radial).multiplyScalar(R+590+seed(6*i+2)*80)
  matrix.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),radial)
  matrix.scale.set(4400+seed(6*i+3)*1600,190+seed(6*i+4)*100,4400+seed(6*i+5)*1600)
  if(palette){
   // 48 six-lobe banks + 96 five-lobe banks = unchanged 768 actual convex
   // instances. Bank shape/offset is deterministic, not camera dependent.
   const group=i<288?Math.floor(i/6):48+Math.floor((i-288)/5)
   const lobe=i<288?i%6:(i-288)%5
   const gy=group===0?1:1-2*(group+.5)/144
   const ga=group*Math.PI*(3-Math.sqrt(5))+seed(1)*TAU+(seed(group*9+31)-.5)*.28
   const gst=Math.sqrt(Math.max(0,1-gy*gy))
   const center=new T.Vector3(gst*Math.cos(ga),gy,gst*Math.sin(ga))
   const east=new T.Vector3(-Math.sin(ga),0,Math.cos(ga))
   const south=new T.Vector3().crossVectors(east,center).normalize()
   // A single north-pole cluster guarantees a real cloud on the ordinary
   // starting descent; its base remains safely above the city's terrain.
   const wind=seed(group*9+33)*TAU
   const extent=(group===0?1400:1550+seed(group*9+34)*400)*(.85+.25*palette.bank)
   const phase=wind+lobe*2.39996323+(seed(i*7+35)-.5)*.38
   const offset=lobe?extent*(.32+.25*seed(i*7+36)):0
   radial.copy(center).addScaledVector(east,Math.cos(phase)*offset/R).addScaledVector(south,Math.sin(phase)*offset/R).normalize()
   const base=group===0?1540:1420+seed(group*9+38)*100
   const altitude=base+(lobe?(seed(i*7+39)-.5)*160:0)
   const width=extent*(lobe?.54+.28*seed(i*7+40):1)
   const thickness=lobe?260+seed(i*7+41)*160:430+seed(i*7+41)*70
   matrix.position.copy(radial).multiplyScalar(R+altitude)
   matrix.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),radial)
   matrix.scale.set(width,thickness,width*(.69+.31*seed(i*7+42)))
   matrix.rotateY(wind+(seed(i*7+43)-.5)*.43)
  }
  matrix.updateMatrix();clouds.setMatrixAt(i,matrix.matrix);bankTransforms.push(matrix.matrix.clone().invert());bankCenters.push(matrix.position.clone())
 }
 clouds.instanceMatrix.needsUpdate=true;clouds.name='curved-cloud-banks';root.add(clouds)
 const rings=ringRadii(),last=rings.length-1,analytic=terrainSampler(planetId,recipe,protection)
 const protectionStatus=recipe?protectedFlowStatus(watershed(recipe.visualType,stableValue(planetId+':'+recipe.seed)*5000,protection),(e,s)=>{
  const r=Math.hypot(e,s),a=r/R
  const q=analytic(r?[e/r*Math.sin(a),Math.cos(a),s/r*Math.sin(a)]:[0,1,0])
  return q.water
 }):{status:'unchanged' as const,blocked:[] as string[]}
 root.userData.hydrologyProtectionStatus=protectionStatus
 const pos=ground.geometry.getAttribute('position'),ray=new T.Ray(),va=new T.Vector3(),vb=new T.Vector3(),vc=new T.Vector3(),hit=new T.Vector3()
 const vertex=(j:number,k:number)=>j===0?0:j===last?1+(last-1)*segments:1+(j-1)*segments+((k%segments+segments)%segments)
 function meshGroundHeight(direction:Direction){
  const [x,y,z]=normalized(direction),r=Math.acos(Math.max(-1,Math.min(1,y)))*R
  let lo=0,hi=last
  while(hi-lo>1){const mid=(lo+hi)>>1;if(rings[mid]<=r)lo=mid;else hi=mid}
  const k=Math.floor(((Math.atan2(z,x)+TAU)%TAU)*segments/TAU)
  ray.direction.set(x,y,z)
  let height=-Infinity
  const triangle=(a:number,b:number,c:number)=>{
   va.fromBufferAttribute(pos,a);vb.fromBufferAttribute(pos,b);vc.fromBufferAttribute(pos,c)
   if(ray.intersectTriangle(va,vb,vc,false,hit))height=Math.max(height,hit.length()-R)
  }
  // Spherical chord edges curve slightly in angular coordinates; check adjacent cells.
  for(let j=Math.max(0,lo-2);j<=Math.min(last-1,lo+2);j++)for(let q=k-1;q<=k+1;q++){
   const a=vertex(j,q),b=vertex(j,q+1),c=vertex(j+1,q),d=vertex(j+1,q+1)
   if(j===0)triangle(a,d,c);else if(j===last-1)triangle(a,b,c)
   else{triangle(a,b,c);triangle(b,d,c)}
  }
  if(!Number.isFinite(height))return analytic(direction).groundHeight
  return height
 }
 function collisionHeight(direction:Direction){return Math.max(analytic(direction).groundHeight,meshGroundHeight(direction))}
 const local=new T.Vector3()
 function cloudAt(position:T.Vector3){
  const altitude=position.length()-R,instanceIds:number[]=[];let density=0
  if(altitude<cloudBand[0]||altitude>cloudBand[1])return {inside:false,density,instances:0,instanceIds}
  for(let i=0;i<bankCount;i++){
   if(position.distanceToSquared(bankCenters[i])>6100*6100)continue
   local.copy(position).applyMatrix4(bankTransforms[i])
   if(local.lengthSq()>1)continue
   // exact point-in-convex rendered icosphere, not an enclosing volume.
   let inside=true,depth=1
   for(let j=0;j<normals.length;j++){
    const slack=faceLimits[j]-normals[j].dot(local)
    if(slack<0){inside=false;break}
    depth=Math.min(depth,slack)
   }
   if(inside){instanceIds.push(i);density=Math.max(density,clamp(depth/.6))}
  }
  return {inside:instanceIds.length>0,density,instances:instanceIds.length,instanceIds}
 }
 const belt=recipe?makeEnvironmentBelt(planetId,recipe,R,analytic,meshGroundHeight):null
 if(belt)root.add(belt.root)
 return {root,sampler:analytic,hydrologyProtectionStatus:protectionStatus,hydrologyStations:()=>terrainHydrologyStations(planetId,recipe,protection),collisionHeight,meshGroundHeight,cloudAt,update(cameraPosition:T.Vector3){
  const altitude=cameraPosition.length()-R
  if(belt)belt.root.visible=altitude<7500
  atmosphere.material.opacity=.04+.11*smooth((altitude-1300)/18000)
 },dispose(){
  belt?.dispose();groundDetail?.dispose();bedMesh?.geometry.dispose();bedMesh?.material.dispose();root.removeFromParent();ground.geometry.dispose();ground.material.dispose();atmosphere.geometry.dispose();atmosphere.material.dispose();clouds.dispose();bankGeometry.dispose();bankMaterial.dispose()
 }}
}

