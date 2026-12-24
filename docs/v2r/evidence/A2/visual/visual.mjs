import {planCity,sites,hash} from '../../A8/city/layout.mjs';
import {sampleTerrain,shore} from '../../A8/terrain/terrain.mjs';
import {placeAt} from '../../A8/runtime/world.mjs';
const palette={kerb:0xb0aba1,stripe:0xe3d5a9,slate:0x596e72,oak:0x987352,iron:0x41585d,fern:0x667d57,reed:0x96a363,stone:0x87918a,glow:0xffbd70,tile:0xc1b298};
const excluded=(x,z,pad)=>Object.values(sites).some(s=>Math.abs(s.x-x)<s.w/2+pad&&Math.abs(s.z-z)<s.d/2+pad);
export function makeVisualPlan(){
 const p=planCity(),r=[],ground=(x,z)=>sampleTerrain(x,z).height;
 function part(kind,shape,x,z,dy,sx,sy,sz,color,rot=0){if(excluded(x,z,Math.max(sx,sz)*.5+1)||z>shore(x)-5)return;r.push({kind,shape,x,z,y:ground(x,z)+dy,sx,sy,sz,color,rot});}
 const ix=(x,n)=>Math.abs(x/n-Math.round(x/n))*n;
 for(const {x,z,axis,len} of p.arteries){
 const horizontal=axis==='x',junc=horizontal?ix(x,56):ix(z,48);
 if(junc<5)continue;
 for(const side of [-1,1]){
 const a=x+(horizontal?0:side*3.36),b=z+(horizontal?side*3.36:0);
 part('kerb','box',a,b,.16,horizontal?len-.10:.29,.29,horizontal?.29:len-.10,'kerb');
 }
 if((horizontal&&ix(z,96)<.1)||(!horizontal&&ix(x,112)<.1)){
 if(junc===12)for(const k of [-2,-1,0,1,2])part('crossing','box',x+(horizontal?0:k*.9),z+(horizontal?k*.9:0),.225,horizontal?2.1:.42,.042,horizontal?.42:2.1,'stripe');
 else if(junc>13)part('lane dash','box',x,z,.225,horizontal?2.2:.12,.04,horizontal?.12:2.2,'stripe');
 }
 }
 for(const {x,z} of p.parks){
 for(const side of [-1,1]){
 const bx=x+side*8,bz=z+side*2.8;
 part('bench','box',bx,bz,.57,2.8,.22,.7,'oak');
 part('bench back','box',bx,bz+side*.37,.90,2.8,.52,.12,'oak');
 for(const j of [-.92,.92])part('bench foot','box',bx+j,bz,.29,.19,.53,.55,'iron');
 part('courtyard light','box',bx+3,bz,.83,.31,1.6,.31,'iron');
 part('courtyard light cap','box',bx+3,bz,1.62,.38,.23,.38,'glow');
 for(let j=0;j<7;j++)part('paving','box',x+side*(2+j*1.9),z+side*5,.235,1.7,.14,1.3,'tile');
 }
 }
 for(let i=0;i<110;i++){
 let x=(hash(i,90,58)>.5?1:-1)*(330+460*hash(i,12,77)),z=-430+780*hash(i,8,22);
 for(let j=0;j<4;j++){let a=x+11*hash(i,j,882),b=z+9*hash(i,j,452),s=.65+2.8*hash(i,j,8);if(b>shore(a)-8)continue;
 part(j===0?'rock seam':'heath','ico',a,b,s*.27,s*(j===0?2.9:1.55),s*.85,s*1.3,j===0?'stone':j%2?'fern':'reed',6*hash(i,j,80));}
 }
 return r;
}
export function createVisualLayer(T,{parent}={}){
 const root=new T.Group();root.name='A2.visual.Tidebay.decorative';root.userData.decorativeOnly=true;
 const rows=makeVisualPlan(),g={box:new T.BoxGeometry(1,1,1),ico:new T.IcosahedronGeometry(.58,0)};
 const mats=[],parts=[],tmp=new T.Object3D();let active=true;
 for(const type of ['box','ico','lamp']){
 const rr=rows.filter(v=>type==='lamp'?v.color==='glow':v.shape===type&&v.color!=='glow');if(!rr.length)continue;
 const m=type==='lamp'?new T.MeshBasicMaterial({color:0xffffff}):new T.MeshStandardMaterial({roughness:.89,metalness:.05});mats.push(m);
 const mesh=new T.InstancedMesh(g[type==='lamp'?'box':type],m,rr.length);mesh.name='Decorative '+type;
 rr.forEach((v,i)=>{placeAt(T,tmp,v.x,v.y,v.z,v.rot);tmp.scale.set(v.sx,v.sy,v.sz);tmp.updateMatrix();mesh.setMatrixAt(i,tmp.matrix);mesh.setColorAt(i,new T.Color(palette[v.color]));});
 mesh.raycast=()=>{};mesh.computeBoundingSphere();mesh.receiveShadow=type!=='lamp';root.add(mesh);parts.push(mesh);
 }
 parent?.add(root);return {root,update({distance=0,nightFraction=0}={}){root.visible=distance<(active?2100:1800);active=root.visible;const lamp=parts.at(-1);if(lamp?.name==='Decorative lamp')lamp.material.color.setScalar(.67+.33*Math.max(0,Math.min(1,nightFraction)));},dispose(){root.removeFromParent();parts.forEach(v=>v.dispose());Object.values(g).forEach(v=>v.dispose());mats.forEach(v=>v.dispose());}};
}
// Far celestial dust; no invented planets, labels or graph edges. Keep actual targets closer and unobstructed.
export function createOrbitBackdrop(T,{parent}={}){
 const pts=[],colors=[];for(let i=0;i<440;i++){const a=hash(i,44,9)*Math.PI*2,rad=108+68*hash(i,51,17),spread=2*hash(i,72,6)-1,h=spread*spread*spread*.31+.21*Math.sin(a+.6),k=Math.sqrt(1-h*h);pts.push(rad*k*Math.cos(a),rad*h,rad*k*Math.sin(a));const c=new T.Color(i%5===0?0xc8a58b:0x8098ba);colors.push(c.r,c.g,c.b);}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pts,3));g.setAttribute('color',new T.Float32BufferAttribute(colors,3));
 const m=new T.PointsMaterial({vertexColors:true,size:.2,opacity:.46,transparent:true,depthWrite:false});const root=new T.Points(g,m);root.name='A2 distant dust / decorative sky';root.raycast=()=>{};parent?.add(root);return {root,update({strength=1}={}){m.opacity=.46*Math.min(1,Math.max(0,strength));root.visible=m.opacity>.01;},dispose(){root.removeFromParent();g.dispose();m.dispose();}};
}