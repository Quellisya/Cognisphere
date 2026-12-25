/**
 * Original C5 volumetric galaxy archetypes. A galaxy is a stable visual group
 * on one real business node: individual illustrative stars and dust are not
 * planets, links, selectable entities or discovered knowledge.
 */
import * as T from 'three'
import type {C5LOD} from './C5CognitionCore'

export type C5GalaxyForm='spiral'|'elliptical'|'ring'
const FORMS:readonly C5GalaxyForm[]=['spiral','elliptical','ring']
const TAU=Math.PI*2
function hash(id:string){
  let n=2166136261;for(let i=0;i<id.length;i++)n=Math.imul(n^id.charCodeAt(i),16777619)
  return n>>>0
}
function rng(seed:number){
  let state=seed||0x90a9ba5b
  return ()=>{state=(Math.imul(state,1664525)+1013904223)>>>0;return state/4294967296}
}
export const c5GalaxyForm=(id:string):C5GalaxyForm=>FORMS[hash(id+':c5-form-v1')%FORMS.length]
type ShapeSample={x:number;y:number;z:number;heat:number;brightness:number}
/** Deterministic sample distributions with actual depth; each form has a
 * different geometric distribution rather than changing the shader color. */
function sampler(form:C5GalaxyForm,seed:number){
  const r=rng(seed)
  const signed=()=>(r()+r()+r()-1.5)/1.5
  const radial=(radius:number)=>radius*Math.sqrt(r())
  return (i:number,layer:'stars'|'dust'|'core'):ShapeSample=>{
    let x=0,y=0,z=0,heat=0,brightness=.7
    if(layer==='core'){
      const a=r()*TAU,q=radial(form==='elliptical'?.73:.43)
      x=q*Math.cos(a)*1.13;y=q*Math.sin(a)*.68
      z=signed()*(form==='elliptical'?.46:.27);heat=1-q;brightness=.65+r()*.35
    }else if(form==='spiral'){
      const arms=3,arm=i%arms,p=Math.pow(r(),.63),radius=.28+p*1.78
      // Log-like winding, with sparse inter-arm dust and cluster gaps.
      const theta=arm*TAU/arms+5.4*Math.log(1+p*1.55)+(layer==='stars'?signed()*.44:signed()*.64)
      const localR=radius+signed()*.13
      x=localR*Math.cos(theta);y=localR*Math.sin(theta)*.61;z=signed()*(.12+.17*(1-p))
      heat=1-p;brightness=layer==='stars'?.55+r()*.45:.30+r()*.35
      if(i%13===0){x*=.70+r()*.26;y*=.70+r()*.26;z+=signed()*.18}
    }else if(form==='elliptical'){
      const a=r()*TAU,p=Math.pow(r(),1.34),radius=.08+p*1.92
      x=radius*Math.cos(a);y=radius*Math.sin(a)*.71
      z=signed()*(.28+.48*(1-p))
      heat=.82*(1-p)+.11;brightness=.35+r()*.55
    }else{
      // A star-forming annulus and separate small nucleus. Leave a visible,
      // genuinely sparse inter-ring gap (not an opaque disk recolored blue).
      const angle=r()*TAU,p=.6+r()*.4
      const radius=1.64+signed()*(layer==='dust'?.35:.22)+.08*Math.cos(3*angle)
      x=radius*Math.cos(angle);y=radius*Math.sin(angle)*.68
      z=signed()*.16;heat=.30+Math.sin(angle)*.12;brightness=.55+r()*.45
      if(i%21===0){x*=p*.55;y*=p*.55;z=signed()*.25;heat=.8}
    }
    // Bound actual star centres inside the previous visual footprint.
    const u=Math.hypot(x,y,z)
    if(u>2.08){const scale=2.08/u;x*=scale;y*=scale;z*=scale}
    return {x,y,z,heat,brightness}
  }
}
/** Soft radial particle sprite made from original numeric bytes. No DOM canvas,
 * downloads or hard-edged square point artifacts. Three consumes it as an
 * alpha map (green channel); independent material color comes from vertices. */
function softSprite(){
  const n=32,data=new Uint8Array(n*n*4)
  for(let y=0;y<n;y++)for(let x=0;x<n;x++){
    const d=Math.hypot((x+.5-n/2)/(n/2),(y+.5-n/2)/(n/2)),v=Math.round(255*Math.max(0,1-d*d)**2.0)
    const offset=4*(y*n+x);data[offset]=data[offset+1]=data[offset+2]=v;data[offset+3]=255
  }
  const texture=new T.DataTexture(data,n,n,T.RGBAFormat)
  texture.name='c5-original-soft-stellar-sprite'
  texture.needsUpdate=true;texture.magFilter=T.LinearFilter;texture.minFilter=T.LinearFilter;texture.generateMipmaps=false;return texture
}
const safeColor=(value:string)=>/^#[0-9a-f]{6}$/i.test(value)?value:'#9ebdd8'
function layer(id:string,form:C5GalaxyForm,color:string,kind:'stars'|'dust'|'core',lod:C5LOD,sprite:T.Texture){
  const count=(lod==='near'?{stars:1240,dust:500,core:310}:{stars:520,dust:190,core:130})[kind]
  const sample=sampler(form,hash(id+':c5-'+kind+'-v1')),xyz=new Float32Array(count*3),rgb=new Float32Array(count*3)
  const cool=new T.Color(safeColor(color)).lerp(new T.Color('#b8cce7'),.49)
  const warm=new T.Color(form==='elliptical'?'#f3ca95':'#ebd6ab'),white=new T.Color('#eff5f7')
  const c=new T.Color()
  for(let i=0;i<count;i++){
    const {x,y,z,heat,brightness}=sample(i,kind);const o=i*3
    xyz[o]=x;xyz[o+1]=y;xyz[o+2]=z
    c.copy(cool).lerp(warm,Math.min(1,Math.max(0,heat))).lerp(white,i%9===0?.45:.09).multiplyScalar(brightness)
    rgb[o]=c.r;rgb[o+1]=c.g;rgb[o+2]=c.b
  }
  const geometry=new T.BufferGeometry();geometry.setAttribute('position',new T.BufferAttribute(xyz,3));geometry.setAttribute('color',new T.BufferAttribute(rgb,3));geometry.computeBoundingSphere()
  const material=new T.PointsMaterial({
    name:'c5-'+kind+'-soft-emission',vertexColors:true,alphaMap:sprite,transparent:true,depthWrite:false,
    blending:T.AdditiveBlending,sizeAttenuation:true,
    opacity:kind==='stars'?.93:kind==='dust'?.30:.66,
    size:kind==='stars'?.144:kind==='dust'?.43:.24
  })
  const obj=new T.Points(geometry,material);obj.name='c5-'+form+'-'+kind;return obj
}
type GlowVertex={x:number;y:number;z:number;heat:number;alpha:number}
/** Actual curved triangle strips with four-channel vertex color. The soft
 * edge is continuous local 3D geometry rather than a screen-aligned bitmap.
 * Multiple warped depth slices produce visible thickness and retain the
 * silhouette when viewed obliquely. */
function glowMesh(id:string,form:C5GalaxyForm,color:string,lod:C5LOD,kind:'structure'|'nucleus'){
  const vertices:number[]=[],rgba:number[]=[],indices:number[]=[]
  const cool=new T.Color(safeColor(color)).lerp(new T.Color('#82bddf'),.64)
  const warm=new T.Color(form==='elliptical'?'#f7bf7d':'#ffe4bb')
  const mixed=new T.Color()
  const near=lod==='near',steps=near?88:44,phase=(hash(id+':glow-v2')/4294967296)*TAU
  function addGrid(columns:number,rows:number,sample:(u:number,v:number)=>GlowVertex){
    const base=vertices.length/3
    for(let i=0;i<=columns;i++)for(let j=0;j<=rows;j++){
      const {x,y,z,heat,alpha}=sample(i/columns,2*j/rows-1)
      const length=Math.hypot(x,y,z),scale=length>2.08?2.08/length:1
      vertices.push(x*scale,y*scale,z*scale)
      mixed.copy(cool).lerp(warm,Math.max(0,Math.min(1,heat)))
      rgba.push(mixed.r,mixed.g,mixed.b,Math.max(0,Math.min(1,alpha)))
    }
    for(let i=0;i<columns;i++)for(let j=0;j<rows;j++){
      const k=base+i*(rows+1)+j
      indices.push(k,k+rows+1,k+rows+2,k,k+rows+2,k+1)
    }
  }
  if(kind==='nucleus'){
    // A true small luminous ellipsoidal volume, with a tilted cross-slice
    // and smoothly fading warm centre. The ring's central gap stays clear.
    const r=form==='elliptical'?.70:form==='ring'?.40:.48
    for(let layer=0;layer<3;layer++)addGrid(near?48:24,8,(u,v)=>{
      const a=u*TAU,rho=(v+1)*.5
      const x=r*rho*Math.cos(a),y=r*.76*rho*Math.sin(a)
      const bend=.08*(1-rho*rho)*(layer-1)
      const tilt=(layer-1)*.60
      return {x,y:y*Math.cos(tilt)-bend*Math.sin(tilt),z:y*Math.sin(tilt)+bend*Math.cos(tilt),
        heat:.46+.54*(1-rho),alpha:(layer===1?.68:.30)*Math.pow(1-rho,1.4)}
    })
  }else if(form==='spiral'){
    // Three independently modulated, winding arms share the same centreline
    // equation as the actual star samples. Wider fading outer arms express
    // the spiral's shape even at overview scale.
    for(let arm=0;arm<3;arm++)for(let layer=0;layer<3;layer++){
      addGrid(steps,8,(u,v)=>{
        const radius=.28+u*1.78
        const theta=arm*TAU/3+5.4*Math.log(1+u*1.55)
        const spread=(.13+.21*u)*(.88+.12*Math.cos(theta*2+phase))
        const radial=radius+v*spread
        const edge=Math.pow(Math.max(0,1-v*v),1.65)
        const end=Math.min(1,Math.max(0,(1-u)*7)) * Math.min(1,u*9+.4)
        const density=.77+.23*Math.sin(6*u*TAU+arm+phase)**2
        return {x:radial*Math.cos(theta),y:radial*Math.sin(theta)*.61,
          z:(layer-1)*(.07+.05*(1-u))+.05*Math.cos(theta*1.4+phase)*Math.sin(u*Math.PI),
          heat:.18+.76*(1-u),alpha:(layer===1?.47:.155)*edge*end*density}
      })
    }
  }else if(form==='elliptical'){
    // Continuous 3D curved density volume, more compact at the centre and
    // fading out over a broad ellipse. Distinct from either ring or arm.
    for(let layer=0;layer<3;layer++)addGrid(steps,14,(u,v)=>{
      const a=u*TAU,rho=(v+1)*.5
      const height=(layer-1)*.27*Math.sqrt(Math.max(0,1-rho*rho))
      const spread=1.99*rho*(1+.025*Math.cos(a*3+phase)*rho)
      return {x:spread*Math.cos(a),y:spread*Math.sin(a)*.71,z:height+.025*Math.sin(a*2)*rho,
        heat:.20+.74*Math.pow(1-rho,1.2),alpha:(layer===1?.43:.20)*Math.pow(1-rho,1.55)}
    })
  }else{
    // The transparent annular band leaves a proper dark inter-ring gap. Its
    // variable radius, two structured edges, and warped depth slices make a
    // luminous volume, not an orbit line or a flat bright sphere.
    for(let layer=0;layer<3;layer++)addGrid(steps+12,10,(u,v)=>{
      const a=u*TAU
      const radius=1.64+.08*Math.cos(a*3)+v*(.25+.055*Math.sin(a*2+phase))
      const clumps=.72+.28*Math.cos(3*a+phase)**2
      return {x:radius*Math.cos(a),y:radius*Math.sin(a)*.68,z:(layer-1)*.09+.055*Math.sin(a*3+phase),
        heat:.16+.32*(.5+.5*Math.cos(a+phase)),alpha:(layer===1?.56:.19)*Math.pow(Math.max(0,1-v*v),1.4)*clumps}
    })
  }
  const geometry=new T.BufferGeometry()
  geometry.setAttribute('position',new T.Float32BufferAttribute(vertices,3))
  geometry.setAttribute('color',new T.Float32BufferAttribute(rgba,4));geometry.setIndex(indices);geometry.computeBoundingSphere()
  const mat=new T.MeshBasicMaterial({name:'c5-'+form+'-'+kind+'-soft-volume',vertexColors:true,transparent:true,
    depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending,toneMapped:false})
  const object=new T.Mesh(geometry,mat);object.name='c5-'+form+'-'+kind+'-actual-volume'
  return object
}

/** Real visual archetype group with stable id-derived form and seed. The
 * parent scene owns entityId and pick routing. Near and far contain the same
 * deterministic prefix distribution and bounded shape, with reduced density
 * for far. A tiny central sphere is a transparent picking surface, not art. */
export function createC5GalaxyArt(id:string,color:string,lod:C5LOD='near'){
  const form=c5GalaxyForm(id),root=new T.Group(),volume=new T.Group()
  root.name='c5-real-galaxy-'+form;root.userData.c5Art='galaxy-archetypes-v1';root.userData.c5GalaxyForm=form;root.userData.lod=lod
  volume.name='three-dimensional-stellar-volume'
  const seed=rng(hash(id+':inclination-v1'))
  volume.rotation.set(.17+(seed()-.5)*.24,(seed()-.5)*.35,(seed()-.5)*1.4)
  const initial=volume.rotation.clone(),sprite=softSprite()
  volume.add(glowMesh(id,form,color,lod,'structure'),glowMesh(id,form,color,lod,'nucleus'))
  for(const kind of ['dust','core','stars'] as const)volume.add(layer(id,form,color,kind,lod,sprite))
  root.add(volume)
  // Actual node picking remains available in deep dark gaps, without a
  // colored sphere, fake planet, duplicate icon or larger hit-area than before.
  const pick=new T.Mesh(new T.SphereGeometry(.54,16,10),new T.MeshBasicMaterial({name:'invisible-central-node-pick-surface',transparent:true,opacity:0,depthWrite:false,colorWrite:false}))
  pick.name='galaxy-business-node-pick-surface';root.add(pick)
  // Visual motion uses only local rotation; immutable parent position and
  // type remain untouched. Far may use reduced-motion or demand rendering.
  const update=(seconds:number,reducedMotion=false)=>{
    const t=reducedMotion?0:(Number.isFinite(seconds)?Math.max(0,seconds):0)
    volume.rotation.set(initial.x,initial.y,initial.z+(t*(form==='ring'?.009:form==='spiral'?.013:.004))%TAU)
  }
  return {root,update}
}
