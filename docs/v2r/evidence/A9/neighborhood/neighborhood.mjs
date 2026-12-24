// Two growth projections and architectural replacements; no clock-derived learning, writes, networking, or A8 file mutations.
import {parcel,palette} from './district-kit.mjs';
import {buildGeneric} from '../../A7/generic/generate.mjs';
import {worldAPI} from '../../A8/runtime/world.mjs';
import {sampleTerrain} from '../../A8/terrain/terrain.mjs';
export const plotSpec=Object.freeze([
 {siteId:'P-ML-01|E17',knowledgeId:'K-ATTN',template:'ai',position:[225,-75]},
 {siteId:'P-GENERIC-A9|E17',knowledgeId:'K-GENERIC',template:'generic',position:[254,-72]}
]);
export const phaseNames=['natural','collected','foundation','established','thriving'];
export const slotPhase=id=>['plot.base','street.apron','frame.primary'].includes(id)?2:
 ['service.rear','annex.east','exhaust.twins'].includes(id)?4:3;
const validEnv=r=>Number.isFinite(r.phase)&&Number.isInteger(r.phase)&&r.phase>=0&&r.phase<=4;
const threeV=a=>Array.isArray(a)||ArrayBuffer.isView(a)?a:[a.x,a.y,a.z];
export async function createNeighborhood({THREE:T,loadGLB,parseGLB,world=worldAPI,terrain={sampleTerrain},city,seed=41,domain='潮汐声学',profile={purpose:'instrument'}}){
 const root=new T.Group();root.name='A9.ArchitecturalDistrict';const materials={},geos={},bins=new Map(),detailMeshes=[],restores=[],plotRows=[],lotLedger=[];
 for(const [name,[color,roughness,metalness]] of Object.entries(palette))materials[name]=new T.MeshStandardMaterial({color,roughness,metalness,emissive:name==='lamp'?color:0,emissiveIntensity:.22});
 geos.box=new T.BoxGeometry(1,1,1);geos.drum=new T.CylinderGeometry(.5,.5,1,12);
 geos.dome=new T.SphereGeometry(.5,12,5,0,Math.PI*2,0,Math.PI*.5);geos.dome.scale(1,2,1).translate(0,-.5,0);
 const points=[[-.5,-.5,.5],[.5,-.5,.5],[0,.5,.5],[-.5,-.5,-.5],[.5,-.5,-.5],[0,.5,-.5]];
 const indices=[0,1,2,5,4,3,3,4,1,3,1,0,2,1,4,2,4,5,0,2,5,0,5,3];geos.gable=new T.BufferGeometry();geos.gable.setAttribute('position',new T.Float32BufferAttribute(indices.flatMap(i=>points[i]),3));geos.gable.computeVertexNormals();
 const tmp=new T.Object3D(),m4=new T.Matrix4(),pos=new T.Vector3();let lastNight=-1;
 function strip(){
 const lots=city.layout.lots;const eligible=/^bay\.(limestone|brick|harborWall|verdigris|slate|window|wood|glass|rail|quay)\|/;
 let total=0,site=0;
 for(const mesh of city.root.children){if(!mesh.isInstancedMesh||!eligible.test(mesh.name))continue;
 const backup=mesh.instanceMatrix.array.slice(),prior=mesh.count;let dst=0;
 for(let i=0;i<prior;i++){mesh.getMatrixAt(i,m4);pos.setFromMatrixPosition(m4);let [x,y,z]=world.planetLocal(pos);
 const e=Math.abs(x-225)<.05&&Math.abs(z+75)<=1.5&&['bay.quay|box','bay.limestone|box','bay.glass|box','bay.verdigris|box'].includes(mesh.name);
 // A8 street lamps/woodland are not centered on these rectangle interiors; original plinths and street paving remain.
 const q=mesh.name!=='bay.quay|box'&&lots.some(l=>Math.abs(x-l.x)<l.w*.51+.12&&Math.abs(z-l.z)<l.d*.56+.15);
 if(e||q){if(e)site++;else total++;continue;}if(dst!==i)mesh.setMatrixAt(dst,m4);dst++;}
 if(dst!==prior){restores.push(()=>{mesh.instanceMatrix.array.set(backup);mesh.count=prior;mesh.instanceMatrix.needsUpdate=true;mesh.computeBoundingSphere()});mesh.count=dst;mesh.instanceMatrix.needsUpdate=true;mesh.computeBoundingSphere();}
 }
 return {removedDistrictParts:total,removedE17Parts:site};}
 const counts=strip();let linkedPaths=0,localApproachParts=0;
 function base(l){let hh=[];for(const x of [-1,1])for(const z of [-1,1])hh.push(terrain.sampleTerrain(l.x+x*l.w/2,l.z+z*l.d/2).height);return Math.max(...hh)+.22;}
 for(const lot of city.layout.lots){const {type,rows}=parcel(lot),y=base(lot);
   // Connect the front porch to the edge of a genuine A8 road segment (never add a new through-street).
   const {x,z,w,d}=lot,front=z+d*.47,street=city.layout.arteries.find(r=>r.axis==='x'&&Math.abs(r.z-(z+24))<.01&&Math.abs(r.x-x)<=r.len/2+.02);
   if(street){const end=street.z-3.19,len=end-front;const width=type==='market'||type==='forum'?3.8:2.65;
    if(len>.2){const p=(mat,dx,dy,dz,wx,hy,dzlen)=>{rows.push([0,mat,'box',dx,dy,dz,wx,hy,dzlen,0,0,0]);localApproachParts++;};
     p('tile',0,.015,(front+end)/2-z,width,.17,len);
     for(const side of [-1,1]){p('copper',side*(width/2-.08),.106,(front+end)/2-z,.10,.028,len);
        p('stone',side*(width/2+.53),.4,end-z-.95,.48,.83,.48);p('lamp',side*(width/2+.53),.91,end-z-.95,.40,.20,.40);}
     for(const k of [.25,.50,.75])p('stone',0,.105,front-z+len*k,width-.24,.026,.09);
     linkedPaths++;}}
   lotLedger.push({id:lot.id,type,position:[lot.x,lot.z],parts:rows.length,hasFrontRoad:!!street,baseY:y});
   for(const [dt,mat,sh,dx,dy,dz,w,h,d,yaw,pitch,roll] of rows){const tile=dt?Math.floor((lot.x+280)/112)+','+Math.floor((lot.z+240)/96):'all';
     const k=[tile,mat,sh].join('|');if(!bins.has(k))bins.set(k,[]);world.placeAt(T,tmp,lot.x+dx,y+dy,lot.z+dz,yaw);
     if(pitch)tmp.rotateX(pitch);if(roll)tmp.rotateZ(roll);tmp.scale.set(w,h,d);tmp.updateMatrix();bins.get(k).push(tmp.matrix.clone());}
 }
 let baseParts=0,smallParts=0;
 for(const [key,rows] of bins){const [tile,mat,sh]=key.split('|'),mesh=new T.InstancedMesh(geos[sh],materials[mat],rows.length);mesh.name='neighborhood.'+key;rows.forEach((m,i)=>mesh.setMatrixAt(i,m));mesh.computeBoundingSphere();
 mesh.castShadow=tile==='all'&&mat!=='lamp';mesh.receiveShadow=true;root.add(mesh);
 if(tile!=='all'){const [i,j]=tile.split(',').map(Number);detailMeshes.push([mesh,i*112-224,j*96-192]);smallParts+=rows.length;}else baseParts+=rows.length;}
 const mt=(n)=>materials[n], set=(row,phase,name)=>{const g=new T.Group();g.name=name;g.userData.minPhase=phase;row.holder.add(g);row.layers.push(g);return g;};
 function part(g,shape,mat,p,s,rotation=0){const m=new T.Mesh(geos[shape],mt(mat));m.position.fromArray(p);m.scale.fromArray(s);m.rotation.z=rotation;m.castShadow=true;m.receiveShadow=true;g.add(m);return m;}
 function groundKit(r){const beacon=new T.Group();beacon.name='site.readout-beacons';r.holder.add(beacon);
 r.readout=mt('lamp').clone();for(const x of [-3.55,3.55]){const lamp=part(beacon,'box','lamp',[x,1.66,4.45],[.22,.65,.22]);lamp.material=r.readout;part(beacon,'box','metal',[x,.71,4.45],[.28,1.42,.28]);}
 r.beacon=beacon;r.response=new T.Group();r.response.name='site.neighbor-response';r.holder.add(r.response);
 for(let k=-1;k<=1;k++)part(r.response,'box','waterglass',[k*1.3,.17,4.83],[1,.22,.22]);r.response.visible=false;
 const scaffold=new T.Group();scaffold.name='construction.authorized-physical-work';r.holder.add(scaffold);r.scaffold=scaffold;r.work=[];
 for(const side of [-1,1]){let m=part(scaffold,'box','copper',[side*5.0,1.55,-3],[.18,3.1,.22]);r.work.push(m);m=part(scaffold,'box','tile',[side*4.93,.3,-.3],[1.3,.6,2.55]);r.work.push(m);}
 r.work.push(part(scaffold,'box','metal',[0,2.97,-3],[10,.18,.25]));r.work.push(part(scaffold,'box','tile',[0,1.95,-3],[10,.17,.7]));scaffold.visible=false;
 const g=set(r,0,'natural.landmark-rocks');for(const [x,z,a] of [[-7,4,.9],[7,-5,1.3],[-6,-4,.60],[6,3,.5]])part(g,'dome','stone',[x,.18,z],[a,.48,a*.74]);
 const tag=set(r,1,'survey.waiting-stakes');for(const [x,z] of [[-5,-4],[5,-4],[-5,4],[5,4]]){part(tag,'drum','copper',[x,.43,z],[.18,.86,.18]);part(tag,'box','waterglass',[x,.90,z],[.28,.09,.28]);}
 }
 for(const cfg of plotSpec){const holder=new T.Group(),[x,z]=cfg.position;holder.name=cfg.siteId;world.placeAt(T,holder,x,terrain.sampleTerrain(x,z).height,z);root.add(holder);const row={...cfg,holder,layers:[],phase:-1,practiceCount:0,practiceLayers:[],modules:false};plotRows.push(row);groundKit(row);}
 const ai=plotRows[0],gen=plotRows[1];
 // AI attention laboratory: modular physical three-head sampling rail, court, canopy and service wing.
 const f=set(ai,2,'attention.footings-and-uprights');
 part(f,'box','tile',[0,.18,0],[14,.36,11]);part(f,'box','metal',[0,.47,-.7],[8,.22,5.2]);
 for(const x of [-3.55,3.55])for(const z of [-2.9,1.6])part(f,'box','ceramic',[x,2.15,z],[.38,3.7,.43]);
 for(const x of [-3.52,3.52])part(f,'box','copper',[x,4.03,-.64],[.44,.25,5.0]);
 const ap=set(ai,2,'attention.terrace-access-path');part(ap,'box','tile',[0,.06,8.7],[3.2,.15,7.35]);
 const gp=set(gen,2,'foldleaf.public-access-path');part(gp,'box','tile',[0,.06,15.4],[3.4,.15,10.95]);for(const k of [11,14,17,20])part(gp,'box','stone',[0,.142,k],[3.08,.034,.09]);
 const g=set(ai,3,'attention.lab-window-and-reading-rail');
 part(g,'box','chalk',[0,2.15,-2.9],[7.4,3.28,.40]);part(g,'box','roof',[0,4.10,-1.54],[8.1,.38,3.72]);
 for(const side of [-1,1]){part(g,'box','stone',[side*3.58,1.31,-.65],[.36,1.55,4.7]);part(g,'box','waterglass',[side*3.58,2.64,-1.32],[.18,1.09,2.45]);}
 part(g,'box','metal',[0,1.28,.38],[5.1,.25,1.3]);for(const x of [-2.2,2.2])part(g,'box','metal',[x,.87,.38],[.3,.9,.7]);
 for(const x of [-1.65,0,1.65]){part(g,'drum','copper',[x,1.66,.4],[.79,.52,.79]);part(g,'dome','waterglass',[x,2.03,.4],[.72,.42,.72]);}
 for(const k of [0,1,2])part(g,'box','tile',[0,.10+k*.09,3.1-k*.25],[4.3,.20+k*.14,.7]);
 const prosper=set(ai,4,'attention.review-courtyard');for(const x of [-5.7,5.7]){part(prosper,'box','ceramic',[x,.4,1.5],[1.7,.55,4.9]);part(prosper,'dome','leaf',[x,.94,1.5],[1.5,.82,4.4]);}
 const practice=set(ai,4,'attention.practice-calibration-rack');ai.practiceLayers.push(practice);
 part(practice,'box','metal',[-4.95,.55,-2.2],[2.4,.45,2.25]);for(const x of [-5.65,-4.25])part(practice,'box','copper',[x,1.57,-2.2],[.22,1.8,.30]);part(practice,'box','roof',[-4.95,2.39,-2.2],[1.80,.27,.55]);
 // Actual editable A7 named mechanical subassembly, mounted as a reduced instrumentation cartridge.
 const gl=await loadGLB(new URL('../../A7/research/research-center.glb',import.meta.url).href);
 let service=null;gl.scene.traverse(o=>{if(o.name==='R05_Service'||o.userData?.stable_id==='R05_Service')service=o;});
 if(!service)throw Error('A7 research service module missing');
 const copy=service.clone(true),sub=new T.Group();sub.name='A7.R05_Service.cartridge';sub.add(copy);const bounds=new T.Box3().setFromObject(copy),center=bounds.getCenter(new T.Vector3()),size=bounds.getSize(new T.Vector3());
 copy.position.sub(new T.Vector3(center.x,bounds.min.y,center.z));sub.scale.setScalar(Math.min(3/size.x,2.8/size.z,2.55/size.y));sub.position.set(4.50,.43,-1.90);prosper.add(sub);ai.modules=true;
 let generation=0,genericInfo,kitGroup=null,genSources=[],rebuildCounter=0;
 async function regenerate(nextSeed=seed,nextDomain=domain,nextProfile=profile){const n=++generation;
 const data=buildGeneric(nextDomain,nextSeed,{profile:nextProfile});const parsed=await parseGLB(data.glb.buffer);
 if(n!==generation)return false;
 const parent=new T.Group();parent.name='generic.live-generated.A7';parent.add(parsed.scene);gen.holder.add(parent);
 const attached=[];parsed.scene.traverse(o=>{let id=o.userData?.stableSlot;if(!id)return;o.userData.minPhase=slotPhase(id);o.name=id;attached.push(o);});
 if(attached.length!==data.manifest.slots.length)throw Error('A7 slot metadata missing '+attached.length);
 if(kitGroup){kitGroup.removeFromParent();for(const o of genSources){let i=gen.layers.indexOf(o);if(i!==-1)gen.layers.splice(i,1);}disposeUnique(kitGroup);}
 kitGroup=parent;genSources=attached;gen.layers.push(...attached);gen.practiceLayers=attached.filter(o=>o.name==='annex.east');
 gen.modules=true;genericInfo={seed:String(nextSeed),domain:nextDomain,choices:data.manifest.choices,purpose:data.manifest.profile.purpose,triangles:data.manifest.triangles,bytes:data.glb.byteLength,slots:data.manifest.slots.length,generated:true};rebuildCounter++;
 apply(gen,gen.phase<0?0:gen.phase,gen.practiceCount);return true;}
 function disposeUnique(o){const gs=new Set(),ms=new Set();o?.traverse(n=>{if(n.geometry)gs.add(n.geometry);if(n.material)for(const m of Array.isArray(n.material)?n.material:[n.material])ms.add(m);});for(const g of gs)g.dispose();for(const m of ms)m.dispose();}
 function apply(r,phase,practiceCount){r.phase=phase;r.practiceCount=practiceCount;for(const o of r.layers)o.visible=phase>=o.userData.minPhase&&(!r.practiceLayers.includes(o)||practiceCount>0);}
 await regenerate(seed,domain,profile);for(const row of plotRows){apply(row,0,0);row.beacon.visible=false;}
 function update({cameraLocal,environment,plots=[]}={}){if(cameraLocal){const [x,y,z]=threeV(cameraLocal);for(const [m,cx,cz] of detailMeshes)m.visible=Math.hypot(x-cx,z-cz,y)<225;}
 const night=environment?.nightFraction??(environment?.daylight!=null?1-environment.daylight:0);if(night!==lastNight){mt('lamp').emissiveIntensity=.2+night;lastNight=night;}
 for(const r of plotRows){const p=plots.find(q=>q.siteId===r.siteId&&q.knowledgeId===r.knowledgeId);if(!p)continue;if(!validEnv(p))throw Error('Invalid plot phase '+p.phase);
 const facilities=p.practice?.facilities??p.facilities??[];const pc=facilities.filter(f=>typeof f==='string'?f===r.siteId+'|practice-lab':f.siteId===r.siteId&&f.classification==='functional'&&f.completedAtMs!=null).length;
 if(r.phase!==p.phase||pc!==r.practiceCount)apply(r,p.phase,pc);
 r.dormant=!!p.dormant;r.respond=!!p.neighborResponse;r.beacon.visible=r.phase>=2;
 r.readout.color.setHex(r.respond?0x91dace:r.dormant?0x596e71:0xffd396);r.readout.emissive.setHex(r.respond?0x84c5c3:r.dormant?0x536269:0xffcf87);r.readout.emissiveIntensity=r.respond?1.35:r.dormant?.08:.36+night*.45;
 r.response.visible=r.phase>=2&&r.respond;r.scaffold.visible=p.constructionStatus==='authorized';
 const prog=Math.min(1,Math.max(0,p.constructionProgress??0));r.work.forEach((m,i)=>{m.visible=i<2||prog>=(i-1)/6;});
 r.construction=p.constructionStatus??'not-provided';r.progress=prog;}
 }
 function describe(){return {...counts,linkedPaths,localApproachParts,replacedLots:lotLedger.length,types:Object.fromEntries([...new Set(lotLedger.map(l=>l.type))].map(k=>[k,lotLedger.filter(l=>l.type===k).length])),lotLedger,baseParts,smallParts,geometryBins:bins.size,generic:genericInfo,genericGenerations:rebuildCounter,plots:plotRows.map(r=>({siteId:r.siteId,knowledgeId:r.knowledgeId,template:r.template,position:r.position.slice(),phase:r.phase,phaseName:phaseNames[r.phase],visibleLayers:r.layers.filter(o=>o.visible).map(o=>o.name),practiceVisible:r.practiceLayers.some(o=>o.visible),dormant:r.dormant??false,neighborResponse:r.response.visible,constructionStatus:r.construction??'natural',constructionProgress:r.progress??0,visibleScaffold:r.scaffold.visible?r.work.filter(m=>m.visible).length:0,modules:r.modules})),learningWrites:0,rewards:0};}
 return {root,update,describe,regenerateGeneric:regenerate,dispose(){generation++;root.removeFromParent();plotRows.forEach(r=>r.readout.dispose());restores.forEach(fn=>fn());for(const a of Object.values(geos))a.dispose();for(const a of Object.values(materials))a.dispose();for(const m of root.children)if(m.isInstancedMesh)m.dispose();disposeUnique(kitGroup);}};
}