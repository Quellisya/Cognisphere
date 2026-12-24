import {sampleActors} from './motion.mjs';
import {placeAt} from '../../A8/runtime/world.mjs';
import {sampleTerrain} from '../../A8/terrain/terrain.mjs';
const colors={steel:0x304c5c,ivory:0xe8d5ae,glass:0x80d6d6,copper:0xb06b48,gold:0xffbd5b,teal:0x318a88};
export function createCivilization({THREE:T,seed=41717}){
 const root=new T.Group();root.name='P-ML-01/civic-motion';const anchor=new T.Object3D(),part=new T.Object3D(),matrix=new T.Matrix4(),bins=new Map();
 const geo={box:new T.BoxGeometry(1,1,1),tube:new T.CylinderGeometry(.5,.5,1,8),head:new T.SphereGeometry(.5,8,6)};
 const mats=Object.fromEntries(Object.entries(colors).map(([k,c])=>[k,new T.MeshStandardMaterial({color:c,metalness:k==='steel'?.44:.12,roughness:.62,emissive:k==='gold'||k==='glass'?c:0,emissiveIntensity:.18})]));
 const cap=220;
 function put(shape,mat,x,y,z,w,h,d,rx=0,rz=0){const key=shape+mat;let b=bins.get(key);if(!b){let mesh=new T.InstancedMesh(geo[shape],mats[mat],cap);mesh.name='civic.'+key;mesh.frustumCulled=false;mesh.count=0;mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);root.add(mesh);bins.set(key,b={mesh,n:0});}
 if(b.n>=cap)throw Error('Civic batch overflow '+key);part.position.set(x,y,z);part.rotation.set(rx,0,rz);part.scale.set(w,h,d);part.updateMatrix();matrix.multiplyMatrices(anchor.matrix,part.matrix);b.mesh.setMatrixAt(b.n++,matrix);}
 const B=(...a)=>put('box',...a),C=(...a)=>put('tube',...a),S=(...a)=>put('head',...a);
 let last={},lastT=0; const poses=[];
 function update({cameraLocal=[0,60,0],environment={},plots=[],timeSec=0,view,verifiedGrowthStage}={}){
 const t=Number.isFinite(environment.scenicTimeSec)?environment.scenicTimeSec:environment.paused?lastT:timeSec;lastT=t;
 const stage=Number.isFinite(verifiedGrowthStage)?verifiedGrowthStage:Math.max(0,...(Array.isArray(plots)?plots:[]).map(p=>Number(p.phase)||0));
 const camera=Array.isArray(cameraLocal)?cameraLocal:[cameraLocal.x,cameraLocal.y,cameraLocal.z];const distance=(a)=>Math.hypot(a.x-camera[0],a.y-camera[1],a.z-camera[2]);poses.length=0;
 for(const b of bins.values())b.n=0;
 for(const a of sampleActors({stage,seed,t})){
 const dist=distance(a), near=dist<280,mid=dist<1250;if(!mid&&Number(a.id.split('.')[1])%3!==0)continue;placeAt(T,anchor,a.x,a.y,a.z,a.yaw);anchor.updateMatrix();
 if(!poses.some(p=>p.role===a.role))poses.push({id:a.id,role:a.role,local:[a.x,a.y,a.z],detail:near?'near':mid?'mid':'far'});
 const gait=Math.sin(a.beat)*.34;
 if(a.role==='resident'){B('teal',0,1.05,0,.42,.62,.29);S('ivory',0,1.59,0,.3,.34,.31);if(near){for(const s of [-1,1]){B('steel',s*.12,.42,s*gait*.2,.16,.77,.17,s*gait);B('copper',s*.29,1.02,-s*gait*.2,.13,.5,.15,-s*gait);}B('gold',0,1.12,-.19,.27,.35,.14);}}
 else if(a.role==='shuttle'||a.role==='freight'){let f=a.role==='freight';B('steel',0,.65,0,1.8,.62,f?3.8:4.4);B('glass',0,1.35,f?1.12:0,1.55,.83,f?1.1:3.65);B(f?'copper':'ivory',0,f?1.3:1.86,f?-.60:0,1.67,f?1.25:.15,f?2.05:3.85);if(near){for(const s of [-1,1]){for(const z of [-1.25,1.25])C('steel',s*.9,.42,z,.74,.22,.74,0,Math.PI/2);B('gold',s*.61,.87,f?1.92:2.22,.27,.14,.12);}for(const z of [-.96,0,.96])B(f?'steel':'teal',0,1.4,z,1.69,.92,.09);}}
 else if(a.role==='ferry'){S('ivory',0,0,0,4.0,2.1,9);B('teal',0,-.18,-.55,9,.32,2.75);S('glass',0,.62,1.7,2.7,1.12,3.65);for(const s of [-1,1]){C('steel',s*3.3,0,-.7,1.5,2.7,1.5,Math.PI/2);if(near)C('gold',s*3.3,0,-2.04,1.05,.12,1.05,Math.PI/2);}}
 else {S('steel',0,.45,0,4.4,2.4,12);B('ivory',0,1.55,-1.4,3.3,1.4,3.2);B('glass',0,2.4,-1.3,3.42,.55,2.85);if(near){for(const s of [-1,1])B('copper',s*.86,1.45,2,.94,1,2.45);C('gold',0,3.3,-2,.2,1.7,.2);}}
 }
 // Energy is visual infrastructure, not the learning resource pool.
 const ex=-161,ez=-103,ey=sampleTerrain(ex,ez).height;placeAt(T,anchor,ex,ey,ez,0);anchor.updateMatrix();B('steel',0,.15,0,2.7,.3,3.2);for(const x of [-.8,.8]){C('ivory',x,1.5,0,.59,2.7,.59);C('copper',x,2.9,0,.75,.21,.75);}B('teal',0,2.9,0,1.8,.17,.18);S('gold',.78*Math.sin(t*2.4),2.93,0,.25,.25,.25);
 const construction=[];
 for(const p of Array.isArray(plots)?plots:[]){const job=p.projects?.find(j=>j.status==='authorized'&&j.evidenceId&&j.siteId===p.siteId&&j.knowledgeId===p.knowledgeId&&j.stageProgress>0&&j.stageProgress<1);if(!job||p.constructionStatus!=='authorized'||!p.position?.every(Number.isFinite))continue;
 const progress=Math.max(0,Math.min(1,job.stageProgress));const x=p.position[0]+7-7*progress,z=p.position[1],y=sampleTerrain(x,z).height+7+3*Math.sin(progress*Math.PI);placeAt(T,anchor,x,y,z,0);anchor.updateMatrix();B('ivory',0,0,0,1.9,.55,1.35);for(const s of [-1,1]){B('copper',0,.05,s*.66,3.3,.14,.16);for(const k of [-1,1])C('steel',k*1.48,.1,s*.66,.86,.15,.86);}B('steel',0,-.84,0,.1,1.3,.1);B('gold',0,-1.56,0,1.6,.28,.36);B('teal',0,-1.87,0,2.2,.38,.9);construction.push({plot:p.siteId,project:job.id,local:[x,y,z],progress});}
 for(const b of bins.values()){b.mesh.count=b.n;b.mesh.instanceMatrix.needsUpdate=true;b.mesh.visible=b.n>0;}
 last={schema:1,seed,scenicTimeSec:t,verifiedGrowthStage:stage,renderedInstances:[...bins.values()].reduce((n,b)=>n+b.n,0),samples:poses.map(p=>({...p})),construction,energyPulseX:.78*Math.sin(t*2.4),formalEntitiesCreated:0};return last;}
 function dispose(){root.clear();for(const b of bins.values())b.mesh.dispose();Object.values(geo).forEach(g=>g.dispose());Object.values(mats).forEach(m=>m.dispose());}
 update();return {root,update,describe:()=>last,dispose};}
