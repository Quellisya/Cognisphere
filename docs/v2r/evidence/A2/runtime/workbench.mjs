// Explicit, reversible reviewer controls. These states cannot enter the formal store.
import {createSession,SYNTHETIC_EPOCH} from '../../A9/runtime/session.mjs';
import {planetPoint,planetLocal,tangentAt} from '../../A8/runtime/world.mjs';
export function stageSequence(template){
 const make=()=>{const mem=new Map();return createSession({scope:'main',clock:()=>SYNTHETIC_EPOCH,
   storage:{getItem:k=>mem.get(k)??null,setItem:(k,v)=>mem.set(k,v),removeItem:k=>mem.delete(k)}})};
 const s=make(),run=(...ids)=>{for(const id of ids){const r=s.intent(id);if(!r?.ok)throw Error(id+': '+r?.reason)}return s.view()};
 run(template==='generic'?'build.generic':'build.ai');
 const natural=s.view(),collected=run('build.collect'),first=run('build.verify');
 const mature=run('time.20s','build.review'),rich=run('build.review','build.practice','time.20s');
 return [natural,collected,first,mature,rich];
}
export function fixedPose(T,world,value,template='ai'){
 const presets={orbit:[[-125,46000,215],[0,12,0]],cloud:[[-145,805,415],[0,72,0]],
   terrain:[[-385,480,665],[35,44,-10]],street:[[-133,42,123],[24,31,-3]],
   walk:[[222,17,-48],[225,4.7,-75]],generic:[[266,17,-46],[254,4.5,-72]]};
 if(value==='street'&&template==='generic')value='generic';
 if(value==='walk'&&template==='generic')value='generic';
 const close={
  door:['math.matrix-multiplication.research-center',[-.65,3.03,11.38],[0,3.05,7.08],4.281578],
  research:['math.matrix-multiplication.research-center',[5.05,3.49,11.63],[7.02,3.54,7.41],4.60307],
  landmark:['landmark.ai.core',[30.4550915,16.3863449,5.4759998],[30.4550915,16.3863449,4.4759998],1]};
 let position,target,meters=null,subject=null,hit=null;
 if(close[value]){
  const [name,eye,look,d]=close[value], subjectObject=world.city.root.getObjectByName(name);if(!subjectObject)return null;
  subjectObject.updateWorldMatrix(true,true);position=subjectObject.localToWorld(new T.Vector3(...eye));target=subjectObject.localToWorld(new T.Vector3(...look));
  meters=d;subject=name;
  const ray=new T.Raycaster(position,target.clone().sub(position).normalize());
  // Only actual near, visible triangle intersections count; reference distance separately retained.
  hit=ray.intersectObject(subjectObject,true).find(x=>{for(let p=x.object;p;p=p.parent)if(!p.visible)return false;return !!x.object.isMesh;})??null;
 }else{
  const pair=presets[value];if(!pair)return null;
  position=new T.Vector3(...planetPoint(...pair[0]));target=new T.Vector3(...planetPoint(...pair[1]));
 }
 const coordinate=planetLocal(position),{up}=tangentAt(coordinate[0],coordinate[2]);
 return {position:position.toArray(),target:target.toArray(),up,coordinate,altitude:coordinate[1],phase:'review-fixed-pose',
   inspection:{name:value,subject,referenceMeters:meters,actualMetres:hit?.distance??null,mesh:hit?.object.name??null,face:hit?.faceIndex??null}};
}
export function makeProbes(T,{parent,ground,placeAt}){
 const ranges=[100,1000,10000],max=10000;
 const geometry=new T.OctahedronGeometry(1,0),material=new T.MeshStandardMaterial({color:0xffffff,roughness:.65,metalness:.28,emissive:0x244a57,emissiveIntensity:.23});
 const mesh=new T.InstancedMesh(geometry,material,max);mesh.name='A2 synthetic logical knowledge probes (not full buildings)';
 const dummy=new T.Object3D(), color=new T.Color();let drawn=0;
 for(let i=0;i<max;i++){
  const j=Math.floor(i/100),k=i%100,angle=(k/100+j*.381966)*Math.PI*2,r=22+(j%25)*2.1+k*.6,e=197+Math.cos(angle)*r,z=-67+Math.sin(angle)*r;
  placeAt(T,dummy,e,ground(e,z).height+3.6+(j%8)*.8,z,j*.17);dummy.scale.setScalar(.15+(k%7)*.035);dummy.updateMatrix();mesh.setMatrixAt(i,dummy.matrix);
  mesh.setColorAt(i,color.setHex([0x6cbbcb,0xacd5e5,0xd2aa72][i%3]));
 }
 mesh.count=0;mesh.visible=false;mesh.instanceMatrix.needsUpdate=true;mesh.instanceColor.needsUpdate=true;mesh.computeBoundingSphere();
 // Single batch, no billboard replacement, colored per-instance and measured on submission.
 mesh.frustumCulled=false;mesh.onBeforeRender=()=>{drawn=mesh.count};parent.add(mesh);
 return {mesh,set(n){if(!ranges.includes(n))return false;mesh.count=n;mesh.visible=true;drawn=0;return true;},beforeDraw(){drawn=0},
   describe(){return {logicalCount:mesh.count,instancedCount:mesh.count,drawnInstances:drawn,drawnMeansSubmittedInBatch:true,type:'octahedron, not a full asset or formal knowledge'}},
   dispose(){mesh.dispose();geometry.dispose();material.dispose();mesh.removeFromParent();}};
}
export function mountGuideModel(T,{atlas,loadGLB,createGuideView}){
 const pivot=new T.Group();pivot.name='A2 guide (separate stable profile)';pivot.position.set(-6.8,.4,3);atlas.universe.scene.add(pivot);
 const binding=Object.freeze({workspaceId:'a2.isolated-review',guideId:'guide-a2',profileId:'profile-a2'});
 const state=createGuideView(binding,'solid'),models={},names=['solid','hologram','icon'];
 const reduce=()=>window.matchMedia('(prefers-reduced-motion: reduce)').matches;
 const pending=Promise.all(names.map(async id=>{
  const g=await loadGLB(new URL('../../A7/guide/guide-'+id+'.glb',import.meta.url).href);
  const model=g.scene;const box=new T.Box3().setFromObject(model),size=box.getSize(new T.Vector3()),center=box.getCenter(new T.Vector3());
  const shell=new T.Group();shell.add(model);model.position.sub(center);shell.scale.setScalar(1.7/Math.max(.1,size.x,size.y,size.z));
  shell.visible=id==='solid';pivot.add(shell);models[id]=shell;
 }));
 let last=null,requested='solid';
 return {pending,show(form){requested=names.includes(form)?form:'solid';state.select(requested,{reducedMotion:reduce()})},
   frame(dt,sec){last=state.frame(dt);for(const [id,o] of Object.entries(models))o.visible=last.form===id;
    pivot.scale.setScalar(last.scale);pivot.position.y=.4+(reduce()?0:Math.sin(sec*1.9)*.084);pivot.rotation.y=reduce()?0:sec*.12;},
   describe:()=>({last,requested,models:Object.keys(models),identity:binding})};
}
