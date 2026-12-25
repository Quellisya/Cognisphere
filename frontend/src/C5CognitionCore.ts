/**
 * Original C5 cognition instrument: editable real geometry, no texture network,
 * UI, identity, progress or discovery side effects. Local origin remains the
 * product's cognition-core anchor; this is NOT the domain star or A7 city ring.
 */
import * as T from 'three'

export type C5LOD='near'|'far'
type Art={root:T.Group;update:(seconds:number,reducedMotion?:boolean)=>void}
const TAU=Math.PI*2
const standard=(name:string,color:number,metalness:number,roughness:number,emissive=0,emissiveIntensity=0)=>
  new T.MeshStandardMaterial({name,color,metalness,roughness,emissive,emissiveIntensity})
const basic=(name:string,color:number)=>new T.MeshBasicMaterial({name,color})
const mesh=(geo:T.BufferGeometry,material:T.Material,name:string)=>{
  const m=new T.Mesh(geo,material);m.name=name;return m
}

/** One real bevelled annular piece, with depth and end caps.
 * The visible face and reverse are part of the same solid. */
function sector(inner:number,outer:number,span:number,depth:number,detail:C5LOD,bevel=.012){
  const start=-span/2,end=span/2
  const shape=new T.Shape()
  shape.moveTo(outer*Math.cos(start),outer*Math.sin(start))
  shape.absarc(0,0,outer,start,end,false)
  shape.lineTo(inner*Math.cos(end),inner*Math.sin(end))
  shape.absarc(0,0,inner,end,start,true)
  shape.closePath()
  const g=new T.ExtrudeGeometry(shape,{depth,steps:1,curveSegments:detail==='near'?3:2,
    bevelEnabled:bevel>0,bevelSegments:1,bevelSize:bevel,bevelThickness:bevel})
  g.translate(0,0,-depth*.5)
  return g
}
type RepeatPose={x?:number;y?:number;z?:number;angle:number;scale?:number}
function repeat(geo:T.BufferGeometry,mat:T.Material,name:string,poses:RepeatPose[]){
  const inst=new T.InstancedMesh(geo,mat,poses.length);inst.name=name
  const q=new T.Quaternion(),v=new T.Vector3(),s=new T.Vector3(),matrix=new T.Matrix4()
  poses.forEach((p,i)=>{
    const scale=p.scale??1;q.setFromAxisAngle(new T.Vector3(0,0,1),p.angle)
    matrix.compose(v.set(p.x??0,p.y??0,p.z??0),q,s.setScalar(scale));inst.setMatrixAt(i,matrix)
  })
  inst.instanceMatrix.needsUpdate=true;inst.computeBoundingSphere();return inst
}
const radial=(count:number,r:number,z:number,offset=0)=>Array.from({length:count},(_,i)=>{
  const angle=offset+i*TAU/count;return {x:r*Math.cos(angle),y:r*Math.sin(angle),z,angle}
})

/** A hollow gyroscopic frame built from a dark structural rim, two ceramic
 * faceplates, segmented luminous channels and mechanical bridge/fixing blocks.
 * Geometry is instanced by material, not one draw call per small bolt. */
function frame(name:string,inner:number,outer:number,count:number,phase:number,lod:C5LOD,
  mats:{metal:T.Material;plate:T.Material;trim:T.Material;energy:T.Material;fastener:T.Material}){
  const group=new T.Group(),rotor=new T.Group()
  group.name=name;rotor.name=name+'-rotor';group.add(rotor)
  const gap=.035,span=TAU/count,thickness=.071
  const angular=radial(count,0,0,phase)
  const mid=(outer+inner)*.5
  rotor.add(repeat(sector(inner,outer,span-gap,thickness,lod),mats.metal,name+'-load-bearing-sectors',angular))
  const facing=(z:number)=>radial(count,0,z,phase)
  // Distinct front and reverse ceramic faces with visible metal at outer edges.
  const faceGeo=sector(inner+.035,outer-.043,span*.71,.024,lod,.008)
  rotor.add(repeat(faceGeo,mats.plate,name+'-front-ceramic-insets',facing(.053)))
  rotor.add(repeat(faceGeo,mats.plate,name+'-reverse-ceramic-insets',facing(-.053)))
  // Inner structural bearing rim, complete circle. This reads as a mechanism,
  // not a floating line/fake UI ring.
  rotor.add(mesh(new T.TorusGeometry(inner+.008,.033,lod==='near'?8:6,lod==='near'?92:52),mats.trim,name+'-inner-bearing'))
  const energyPos=[...facing(.058),...facing(-.058)]
  rotor.add(repeat(sector(outer-.045,outer-.025,span*.56,.012,lod,.003),mats.energy,name+'-inlaid-power-conduits',energyPos))
  const mount=repeat(new T.BoxGeometry((outer-inner)*.83,.085,.15),mats.trim,name+'-solid-module-latches',radial(count,mid,0,phase+span*.5))
  rotor.add(mount)
  if(lod==='near'){
    const boltGeo=new T.CylinderGeometry(.016,.019,.016,6)
    boltGeo.rotateX(Math.PI/2)
    const poses=[...radial(count,mid,.078,phase+span*.44),...radial(count,mid,-.078,phase+span*.44)]
    rotor.add(repeat(boltGeo,mats.fastener,name+'-recessed-hex-fasteners',poses))
    rotor.add(repeat(new T.BoxGeometry(.047,.025,.014),mats.trim,name+'-inspection-recesses',[
      ...radial(count,mid,.075,phase),...radial(count,mid,-.075,phase)
    ]))
  }
  return {group,rotor}
}

/** Real all-angle cognition core. Far keeps main silhouette; near adds
 * fasteners, connector slots and finer tessellation. */
export function createC5CognitionCore(lod:C5LOD='near'):Art{
  const root=new T.Group();root.name='c5-original-cognition-instrument'
  root.userData.c5Art='cognition-instrument-v1';root.userData.lod=lod
  const metal=standard('obsidian-titanium-chassis',0x2f4254,.72,.36)
  const plate=standard('warm-porcelain-alloy',0xd9decf,.41,.31)
  const brass=standard('aged-gold-alloy',0xb88a4b,.77,.28)
  const steel=standard('recessed-steel',0x637982,.72,.4)
  const cyan=standard('protected-aqua-power-ribbon',0x73c8ca,.28,.36,0x41b7c9,1.35)
  const amber=standard('core-amber-photon-cell',0xffc477,.2,.28,0xf09a37,2.0)
  const crystal=standard('core-faceted-warm-cell',0xf6d9a6,.23,.25,0xa65a12,.84)
  const near=lod==='near'
  // Outer frame presents a clear face toward the usual overview camera while
  // the mid frame crosses it. The configuration is three-dimensional.
  const outer=frame('azimuth-frame',1.31,1.50,near?12:9,.04,lod,{metal,plate,trim:brass,energy:cyan,fastener:steel})
  outer.group.rotation.set(.27,.37,-.16);root.add(outer.group)
  const middle=frame('meridian-frame',1.02,1.19,near?10:8,.18,lod,{metal,plate,trim:steel,energy:amber,fastener:brass})
  middle.group.rotation.set(1.04,-.84,.54);root.add(middle.group)
  const inner=frame('inclined-field-frame',.72,.88,near?8:6,.12,lod,{metal,plate,trim:brass,energy:cyan,fastener:steel})
  inner.group.rotation.set(-.88,.30,.7);root.add(inner.group)

  // Central suspended cell, with a translucent protective dome separate from
  // both the dense central crystal and its real structural cage.
  const cell=new T.Group();cell.name='protected-central-energy-cell';root.add(cell)
  const shellMat=new T.MeshStandardMaterial({name:'tinted-protective-crystal-envelope',color:0x78adbc,metalness:.14,roughness:.34,transparent:true,opacity:.19,depthWrite:false,side:T.DoubleSide})
  const shell=mesh(new T.SphereGeometry(.49,near?32:20,near?20:12),shellMat,'actual-protective-spherical-envelope');cell.add(shell)
  const central=mesh(new T.IcosahedronGeometry(.335,near?2:1),crystal,'central-cut-energy-crystal')
  cell.add(central,mesh(new T.SphereGeometry(.225,near?20:12,near?14:8),amber,'internal-amber-energy-heart'))
  // Fine segmented supports extend toward the outer bearing without assuming
  // a floor or a fixed screen-space billboard.
  for(let i=0;i<3;i++){
    const cage=mesh(new T.TorusGeometry(.54,.025,near?8:6,near?64:36),brass,'structural-crystal-cage-'+i)
    cage.rotation.set(i*Math.PI/3,.29+i*.72,.16);cell.add(cage)
  }
  const terminalGeo=new T.CylinderGeometry(.06,.086,.15,near?10:6)
  const terminal=mesh(terminalGeo,metal,'north-terminal-housing');terminal.position.y=.57;cell.add(terminal)
  const terminal2=mesh(terminalGeo,metal,'south-terminal-housing');terminal2.position.y=-.57;terminal2.rotation.z=Math.PI;cell.add(terminal2)
  const capGeo=new T.CylinderGeometry(.028,.041,.06,near?10:6)
  const north=mesh(capGeo,cyan,'north-power-port');north.position.y=.67;cell.add(north)
  const south=mesh(capGeo,cyan,'south-power-port');south.position.y=-.67;cell.add(south)
  // Mechanical couplers on the exterior of the three frame axes are genuine
  // three-dimensional housings with contrasting inset joints.
  const brackets=new T.Group();brackets.name='service-couplers';root.add(brackets)
  for(const [k,assembly] of [outer,middle,inner].entries()){
    const pair=new T.Group();pair.name='axis-service-brackets-'+k;pair.quaternion.copy(assembly.group.quaternion)
    const r=[1.40,1.10,.80][k]
    pair.add(repeat(new T.BoxGeometry(.16,.12,.145),metal,'bearing-housing-pair-'+k,radial(2,r,0,.08+k*.18)))
    pair.add(repeat(new T.BoxGeometry(.09,.08,.18),brass,'bearing-inset-pair-'+k,radial(2,r,0,.08+k*.18)))
    brackets.add(pair)
  }
  root.add(mesh(new T.SphereGeometry(.10,12,8),basic('subtle-inner-lens',0xf9dca5),'inner-light-lens'))
  // Constrain animation to local art only. No simulated progression or data
  // writes, no autonomous animation while the user is reading elsewhere.
  const update=(seconds:number,reducedMotion=false)=>{
    const t=reducedMotion?0:(Number.isFinite(seconds)?Math.max(0,seconds):0)
    outer.rotor.rotation.z=(t*.036)%TAU
    middle.rotor.rotation.z=(-t*.061)%TAU
    inner.rotor.rotation.z=(t*.083)%TAU
    central.rotation.set(t*.043,t*.071,.12+t*.02)
    const pulse=.97+.03*Math.cos(t*.64);central.scale.setScalar(pulse)
  }
  update(0,true)
  return {root,update}
}
