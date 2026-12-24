// A10 plate: all art geometry, stellar densities and material palettes editable here.
import {CENTER,RADIUS,planetPoint} from '../../A8/runtime/world.mjs';
export const PLANET_RADIUS=2.45, PLANET_CENTER=Object.freeze([13.6,0.32,6.5]);
const TAU=Math.PI*2;
export const chartPoint=p=>p.map((v,i)=>PLANET_CENTER[i]+(v-CENTER[i])*PLANET_RADIUS/RADIUS);
export const worldPoint=p=>p.map((v,i)=>CENTER[i]+(v-PLANET_CENTER[i])*RADIUS/PLANET_RADIUS);
export const bayPoint=(e,h,s)=>chartPoint(planetPoint(e,h,s));
export const ART_IDS={core:'CORE',galaxy:'G-AI',star:'S-AI-00',planet:'P-ML-01'};
const url=name=>new URL('../../A7/celestial/'+name,import.meta.url).href;
function seed(n){return ()=>((n=(Math.imul(n,1664525)+1013904223)>>>0)/4294967296)}
const pointResources=new WeakMap();
function particleCloud(T,pts,col,size,alpha){
 let res=pointResources.get(T);
 if(!res){const pix=new Uint8Array(32*32*4);for(let y=0;y<32;y++)for(let x=0;x<32;x++){
 let r=((x+.5)/16-1)**2+((y+.5)/16-1)**2,i=(y*32+x)*4;pix[i]=pix[i+1]=pix[i+2]=255;pix[i+3]=Math.round(255*Math.max(0,1-r)*Math.exp(-4*r))}
 const tex=new T.DataTexture(pix,32,32,T.RGBAFormat);tex.magFilter=T.LinearFilter;tex.minFilter=T.LinearFilter;tex.needsUpdate=true;
 // Crossed pairs remain visible on orbital rotation. No point-size/GLSL/WebGL-only facilities.
 const vertex=[],uv=[],ind=[]; for(let axis=0;axis<3;axis++){for(const[x,y] of [[-1,-1],[1,-1],[1,1],[-1,1]]){vertex.push(...(axis===0?[x,y,0]:axis===1?[0,x,y]:[y,0,x]));uv.push((x+1)/2,(y+1)/2)}let n=axis*4;ind.push(n,n+1,n+2,n,n+2,n+3)}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(vertex,3));g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));g.setIndex(ind);res={tex,g};pointResources.set(T,res)}
 const m=new T.MeshBasicMaterial({map:res.tex,transparent:true,opacity:alpha,depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending,toneMapped:false});m.forceSinglePass=true;
 const count=pts.length/3,o=new T.InstancedMesh(res.g,m,count),matrix=new T.Matrix4(),color=new T.Color(),half=size/2600;
 for(let i=0;i<count;i++){matrix.makeScale(half,half,half).setPosition(pts[i*3],pts[i*3+1],pts[i*3+2]);o.setMatrixAt(i,matrix);color.setRGB(col[i*3],col[i*3+1],col[i*3+2]);o.setColorAt(i,color)}
 o.instanceMatrix.needsUpdate=true;if(o.instanceColor)o.instanceColor.needsUpdate=true;o.computeBoundingSphere();return o
}
function background(T,scene,n,overview){
 const rand=seed(n),colors=[0x95b6f3,0xb9d6f7,0xf3c588,0xc1a5e2],c=new T.Color();
 for(let layer=0;layer<3;layer++){
  const p=[],rgb=[];for(let i=0;i<(layer===2?95:1300);i++){
   let x,y,z;if(overview){x=(rand()-.5)*225;y=(rand()-.5)*140;z=-90+layer*16-rand()*14}
   else{const a=rand()*TAU,b=rand()*2-1,r=110+22*rand();x=r*Math.sqrt(1-b*b)*Math.cos(a);y=b*r;z=r*Math.sqrt(1-b*b)*Math.sin(a)}
   p.push(x,y,z);c.setHex(colors[Math.floor(rand()*4)]).multiplyScalar(.32+.68*rand());rgb.push(c.r,c.g,c.b);
  }scene.add(particleCloud(T,p,rgb,[255,335,590][layer],.85))
 }
 // Several additive filaments with a discontinuous central dark lane; no raster backdrop.
 const p=[],rgb=[];for(let i=0;i<4900;i++){
  const x=(rand()-.5)*173,k=rand(),side=rand()<.53?-1:1;
  const y=.19*x+6*Math.sin(.058*x)+side*(2.6+9*rand()*rand())+(rand()-.5)*3;
  p.push(x,y,-39-17*k); c.setHex(side<0?0x647db2:0x866eaf).lerp(new T.Color(0x609eaa),.42+.35*Math.sin(x*.066));rgb.push(c.r,c.g,c.b)
 }scene.add(particleCloud(T,p,rgb,1700,.049))
}
function line(T,pts,color,alpha,closed=true){const g=new T.BufferGeometry().setFromPoints(closed?[...pts,pts[0]]:pts);const m=new T.LineBasicMaterial({color,transparent:true,opacity:alpha,depthWrite:false});return new T.Line(g,m)}
function spiral(T,r,style=0){
 const root=new T.Group(),p=[],rgb=[],rand=seed(3024+style*652),c=new T.Color();
 for(let i=0;i<2400;i++){const t=rand()**.73,k=rand()<.5?0:Math.PI,a=k+(4.6+style*.71)*t+(rand()-.5)*(.65+.45*t),rr=r*t; p.push(rr*Math.cos(a),rr*Math.sin(a)*(.48+style*.10),.4*(rand()-.5)); c.setHex([0xffd79c,0xffd9cd,0xe6ffdc][style]).lerp(new T.Color([0x70b1e8,0xc28ac6,0x59a8a7][style]),t);rgb.push(c.r,c.g,c.b)}
 root.add(particleCloud(T,p,rgb,290,.75));root.rotation.z=.23;return root
}
export async function createUniverse({THREE:T,loadGLB,width=2560,height=1600}){
 if(!T||!loadGLB) throw Error('createUniverse requires THREE and real GLB loader');
 const V=(...a)=>new T.Vector3(...a),scene=()=>{const s=new T.Scene();s.background=new T.Color(0x040815);return s};
 const overview=scene(),system=scene(), projection=(pos,target,fov)=>{const c=new T.PerspectiveCamera(fov,width/height,.02,600);c.position.set(...pos);c.lookAt(...target);c.updateMatrixWorld();return c};
 const uc=projection([0,0,64],[0,0,0],36),gc=projection([14,23,43],[1,0,0],43);
 const solids=(geometry,properties)=>new T.Mesh(geometry,new T.MeshStandardMaterial(properties));
 const glow=(geometry,color)=>new T.Mesh(geometry,new T.MeshBasicMaterial({color}));
 function lamps(s){s.add(new T.HemisphereLight(0xc6d8f9,0x26334c,1.4));let l=new T.DirectionalLight(0xffe0b9,2.5);l.position.set(-8,13,11);s.add(l)}
 lamps(overview);lamps(system);background(T,overview,80127,true);background(T,system,65091,false);
 function target(id,label,object,position,parent,arr,r,role){object.position.fromArray(position);object.name=id; parent.add(object);
  const proxy=new T.Mesh(new T.SphereGeometry(r,18,12),new T.MeshBasicMaterial({transparent:true,opacity:0,depthWrite:false,colorWrite:false}));proxy.name=id+'__hit';object.add(proxy);
  object.userData.entityId=id;proxy.userData.entityId=id;arr.push({id,label,object,proxy,role});return object}
 const ut=[],gt=[],core=new T.Group();core.add(solids(new T.IcosahedronGeometry(1.35,0),{color:0xefd1a0,metalness:.73,roughness:.25,emissive:0xb16e1a,emissiveIntensity:.6}));
 const rings=[];for(let i=0;i<3;i++){let ring=glow(new T.TorusGeometry(1.66+i*.34,.025,6,120),[0xffdc99,0x7eb8c2,0xb68d64][i]);ring.rotation.set(.7+i*.43,.35+i*.62,i*.55);core.add(ring);rings.push(ring)}
 target(ART_IDS.core,'认知核心',core,[-10,1.8,2],overview,ut,2.45,'cognition-core');
 const cluster=spiral(T,5.4);cluster.add(glow(new T.SphereGeometry(.47,24,16),0xffead1));target(ART_IDS.galaxy,'人工智能星系',cluster,[9.7,-1.8,1],overview,ut,4.45,'admitted-galaxy');
 const [starAsset,planetAsset]=await Promise.all(['management-star.glb','ml-planet.glb'].map(async n=>{const gl=await loadGLB(url(n));const g=gl?.scene??gl;if(!g?.isObject3D)throw Error('missing GLB '+n);return g}));
 let star=new T.Group();starAsset.scale.setScalar(.52);star.add(starAsset);
 target(ART_IDS.star,'管理恒星',star,[0,0,0],system,gt,3.75,'management-star');
 const light=new T.PointLight(0xffc57c,400,100,2);system.add(light);
 const proot=new T.Group(),tilt=new T.Group(),lat=17*Math.PI/180,lon=24*Math.PI/180;
 const east=V(-Math.sin(lon),0,-Math.cos(lon)),up=V(Math.cos(lat)*Math.cos(lon),Math.sin(lat),-Math.cos(lat)*Math.sin(lon)),south=V().crossVectors(east,up);
 tilt.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(east,up,south)).invert();planetAsset.scale.setScalar(PLANET_RADIUS/5);tilt.add(planetAsset);proot.add(tilt);
 target(ART_IDS.planet,'机器学习',proot,PLANET_CENTER,system,gt,PLANET_RADIUS,'primary-branch');
 function path(pos,col){const a=Math.hypot(pos[0],pos[2]),h=pos[1],points=[];for(let i=0;i<240;i++){let t=i/240*TAU;points.push(V(a*Math.cos(t),h,a*Math.sin(t)))}system.add(line(T,points,col,.34))}
 path(PLANET_CENTER,0x749ab0);
 for(const [id,title,pos,r,col,ring] of [
  ['DEMO-P-REASON','推理与搜索',[-7.5,-.4,-4.1],1.23,0xb38972,false],
  ['DEMO-P-LANGUAGE','自然语言处理',[-16.4,.55,8.4],1.5,0x6988c8,true],
  ['DEMO-P-EMBRYO','孵化中的分支',[5,-.17,-19.3],.85,0x70afa2,false]]){
  const g=new T.Group(),geom=new T.IcosahedronGeometry(r,3),att=geom.attributes.position,colors=[],cc=new T.Color(),base=new T.Color(col);
  for(let i=0;i<att.count;i++){let x=att.getX(i)/r,y=att.getY(i)/r,z=att.getZ(i)/r;let f=ring?Math.sin(y*23+.8*Math.sin(z*7)):Math.sin(x*8+y*2)*Math.cos(y*7+z*3)+.4*Math.sin(z*17+x*2);cc.copy(base).multiplyScalar(.79+f*.17);colors.push(cc.r,cc.g,cc.b)}
  geom.setAttribute('color',new T.Float32BufferAttribute(colors,3));g.add(solids(geom,{vertexColors:true,roughness:.83}));
  if(ring){for(let k=0;k<3;k++){const m=new T.Mesh(new T.RingGeometry(1.92+k*.24,2.09+k*.24,112),new T.MeshBasicMaterial({color:k===1?0x64788c:0xb9c5cd,side:T.DoubleSide,transparent:true,opacity:.54}));m.rotation.set(1.12,.2,.15);g.add(m)}}
  target(id,title,g,pos,system,gt,r, id.endsWith('EMBRYO')?'incubating-planet':'sample-planet');path(pos,0x66758d)
 }
 // Two admitted test galaxies: they have their own stable star identity, not copies of P-ML-01.
 const galaxies={'G-AI':{scene:system,camera:gc,targets:gt}};let extraIndex=0;
 for(const [gid,label,pos,starID,pid,pname,tint,style] of [
   ['G-MATH','数学星系',[-16,-8.2,-1.5],'DEMO-S-MATH','DEMO-P-GEOMETRY','几何',0xb28bb9,1],
   ['G-SYSTEMS','计算机系统星系',[16,8.0,-1],'DEMO-S-SYSTEMS','DEMO-P-SYSTEMS','计算机系统基础',0x63a6a0,2]]){
   let disc=spiral(T,3.6,style);disc.rotation.z=style===1?-.56:.87;disc.add(glow(new T.SphereGeometry(.38,16,12),tint));target(gid,label,disc,pos,overview,ut,3.5,'admitted-galaxy');
   const s=scene(),cam=projection([8,15,31],[0,0,0],43),targets=[];
   lamps(s);background(T,s,81270+extraIndex++,false);const central=new T.Group();const a=starAsset.clone(true);a.scale.setScalar(.36);central.add(a);
   target(starID,label+'管理恒星',central,[0,0,0],s,targets,2.7,'management-star');
   const g=new T.Group();g.add(solids(new T.IcosahedronGeometry(1.28,3),{color:tint,roughness:.8}));
   const p=style===1?[-8,.1,3.2]:[7.4,.15,-5.2];target(pid,pname,g,p,s,targets,1.28,'sample-planet');
   const orbitR=Math.hypot(p[0],p[2]),pts=[];for(let k=0;k<180;k++){let t=k/180*TAU;pts.push(V(orbitR*Math.cos(t),p[1],orbitR*Math.sin(t)))}s.add(line(T,pts,tint,.4));
   s.updateMatrixWorld(true);galaxies[gid]={scene:s,camera:cam,targets}
 }
 overview.updateMatrixWorld(true);system.updateMatrixWorld(true);
 const rotations=[['P01_cloud_deck',planetAsset,.009],['S00_coronal_arc',starAsset,.015],['S00_high_corona',starAsset,.011]].map(([n,a,s])=>[a.getObjectByName(n),s]).filter(a=>a[0]).map(([o,v])=>[o,v,o.rotation.y]);
 return {universe:{scene:overview,camera:uc,targets:ut},galaxy:galaxies['G-AI'],galaxies,planet:{id:ART_IDS.planet,object:proot,asset:tilt,center:[...PLANET_CENTER],radius:PLANET_RADIUS,quaternion:[0,0,0,1],surfacePoint:chartPoint,inverse:worldPoint},update(seconds){for(const[o,v,b]of rotations)o.rotation.y=b+v*seconds;rings[0].rotation.z=seconds*.034}};
}