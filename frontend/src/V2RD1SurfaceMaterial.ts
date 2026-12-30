import * as T from 'three'
import type {C4VisualType} from './C4DomainClient'
// @ts-expect-error original A8 authored procedural texture bytes
import {texturePixels} from '../../docs/v2r/evidence/A8/terrain/terrain.mjs'
const families:Record<C4VisualType,{tile:number;scale:number;contrast:number;detail:number;accent:T.Color}>={
 'temperate-coast':{tile:164,scale:.08,contrast:.32,detail:.22,accent:new T.Color(0x677f47)},
 'rocky-highland':{tile:126,scale:.12,contrast:.37,detail:.31,accent:new T.Color(0x7b6250)},
 'wetland-archipelago':{tile:184,scale:.065,contrast:.31,detail:.19,accent:new T.Color(0x56734b)},
 'arid-sandstone':{tile:180,scale:.07,contrast:.36,detail:.23,accent:new T.Color(0x9b6b50)},
 'polar-ice':{tile:150,scale:.09,contrast:.20,detail:.22,accent:new T.Color(0x729fb8)},
 'volcanic-geothermal':{tile:137,scale:.09,contrast:.36,detail:.28,accent:new T.Color(0x615251)}
}
function tex(data:Uint8Array,name:string){
 const t=new T.DataTexture(data,256,256,T.RGBAFormat,T.UnsignedByteType)
 t.name=name;t.wrapS=t.wrapT=T.RepeatWrapping;t.generateMipmaps=true;t.minFilter=T.LinearMipmapLinearFilter;t.magFilter=T.LinearFilter;t.needsUpdate=true
 return t
}
export function addD1TerrainMaterial(g:T.BufferGeometry,m:T.MeshStandardMaterial,family:C4VisualType){
 const f=families[family],land=texturePixels('land'),water=texturePixels('water')
 const a=tex(land.a,'A8-land-albedo'),n=tex(land.n,'A8-land-normal'),w=tex(water.a,'A8-water-albedo')
 const pos=g.getAttribute('position'),uv=new Float32Array(pos.count*2)
 for(let i=0;i<pos.count;i++){uv[2*i]=pos.getX(i)/f.tile;uv[2*i+1]=-pos.getZ(i)/f.tile}
 g.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
 m.map=a;m.normalMap=n;m.normalScale.set(f.detail+.2,f.detail+.2)
 m.onBeforeCompile=shader=>{
  shader.uniforms.d1Water={value:w}
  shader.uniforms.d1Accent={value:f.accent}
  shader.uniforms.d1Params={value:new T.Vector3(f.scale,f.contrast,f.detail)}
  shader.uniforms.d1LandKind={value:family==='rocky-highland'||family==='arid-sandstone'||family==='volcanic-geothermal'?1:family==='wetland-archipelago'?2:0}
  shader.vertexShader='attribute float landWeight;attribute float waterDepth;attribute vec2 flowDirection;varying vec2 vD1Flow;varying vec3 vD1Ground;varying float vD1Land;varying float vD1Depth;\n'+shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\n vD1Ground=position;vD1Land=landWeight;vD1Depth=waterDepth;vD1Flow=flowDirection;')
  shader.fragmentShader=`uniform sampler2D d1Water;uniform vec3 d1Accent;uniform vec3 d1Params;uniform float d1LandKind;varying vec3 vD1Ground;varying float vD1Land;varying float vD1Depth;varying vec2 vD1Flow;
  float d1hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
  float d1noise(vec2 p){
   vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
   return mix(mix(d1hash(i),d1hash(i+vec2(1.,0.)),f.x),mix(d1hash(i+vec2(0.,1.)),d1hash(i+1.),f.x),f.y);
  }
`+shader.fragmentShader.replace('#include <map_fragment>',`#include <map_fragment>
  vec2 p=vD1Ground.xz;float land=smoothstep(.36,.64,vD1Land);
  float fade=1.-smoothstep(1200.,7000.,length(vViewPosition));
  float macro=d1noise(p*d1Params.x);
  float d1PatchValue=d1noise(p*d1Params.x*.34+vec2(19.,7.));
  float grain=d1noise(p*.88);
  float stripe=abs(sin(p.x*.31+p.y*.12+macro*5.));
  float textureContrast=(macro-.5)*1.5+(d1PatchValue-.5)*.95+(grain-.5)*.55+(stripe-.5)*d1Params.z;
  vec3 sediment=mix(diffuseColor.rgb,d1Accent,.4*d1PatchValue*fade);
  float layers=sin(p.x*.17+p.y*.08+d1noise(p*.024)*5.);
  float moss=smoothstep(.28,.68,d1noise(p*.24+vec2(13.,4.)));
  if(d1LandKind>.5&&d1LandKind<1.5){
   sediment=mix(sediment,d1Accent,.30*fade*smoothstep(-.6,.4,layers));
   textureContrast+=.55*layers;
  }else if(d1LandKind>1.5){
   sediment=mix(sediment,d1Accent,fade*.40*moss);
   textureContrast+=(moss-.5)*.62;
  }
  vec3 colored=sediment*(1.+textureContrast*d1Params.y*fade);
  float wave=texture2D(d1Water,p/245.).r;
  vec2 along=vD1Flow/max(.01,length(vD1Flow));
  vec2 waterUV=vec2(dot(p,along),dot(p,vec2(-along.y,along.x)));
  float ripple=texture2D(d1Water,waterUV/vec2(54.,22.)).r;
  float shallows=1.-smoothstep(.3,7.,vD1Depth);
  vec3 sea=diffuseColor.rgb*(.80+.26*wave+.18*ripple*fade+.10*(macro-.5)*fade);
  sea=mix(sea,sea+vec3(.13,.16,.11),shallows*.55);
  sea+=vec3(.08,.10,.12)*pow(clamp((ripple-.7)*3.,0.,1.),4.)*fade;
  diffuseColor.rgb=mix(sea,colored,land);`)
 }
 // The family is embedded in shader uniforms (all variants compile identical programs).
 return {dispose(){a.dispose();n.dispose();w.dispose()}}
}
