// A2 isolated graph projection. Frozen A10 IDs remain canonical for its known template.
// Dynamic jobs use distinct scene identities; generated building bytes come from A9/A7.
export function createWorkspace(T,atlas,world){
 const fixed=new Set(['G-AI','G-MATH','G-SYSTEMS']),generated=new Map(),admitted=new Map(),scaleFixtures=new Set();
 let mode='personal', active=null;
 const root=atlas.universe.scene, first=atlas.galaxy.targets.find(x=>x.id==='P-ML-01');
 const preview=atlas.preview;
 const aiId='G-AI',cell=atlas.universe.targets.find(x=>x.id===aiId);
 function shouldShow(row){
  if(row.id==='CORE')return true;
  if(fixed.has(row.id))return mode==='sample'||(row.id===aiId&&[...admitted.values()].some(a=>a.template==='ai'));
  return generated.has(row.id)&&!scaleFixtures.has(row.id);
 }
 function filter(rows){return rows.filter(x=>x.object.visible);}
 function sync(){
  for(const r of atlas.universe.targets)r.object.visible=shouldShow(r);
  const branch=[...admitted.values()].find(a=>a.template==='ai'), has=mode==='sample'||!!branch;
  for(const r of atlas.galaxy.targets){
   r.object.visible=has&&(mode==='sample'||r.id==='P-ML-01'||r.role==='management-star');
   if(r===first)r.label=branch?.name??'机器学习';
  }
  root.updateMatrixWorld(true);
 }
 function frozenRows(){
  return {mode,active:active?.planetId??null,
   admitted:[...admitted.values()].map(a=>({...a})),
   generated:[...generated.values()].map(a=>({id:a.galaxyId,planetId:a.planetId,name:a.name,seed:a.seed,synthetic:true})),
   visibleGalaxies:filter(atlas.universe.targets).filter(x=>x.id!=='CORE').map(x=>x.id)};
 }
 function celestialTarget(id,label,object,position,parent,arr,radius,role){
  object.name=id;object.position.fromArray(position);object.userData.entityId=id;parent.add(object);
  const proxy=new T.Mesh(new T.SphereGeometry(radius,18,12),new T.MeshBasicMaterial({transparent:true,opacity:0,colorWrite:false,depthWrite:false}));
  proxy.name=id+'__hit';proxy.userData.entityId=id;object.add(proxy);
  const row={id,label,object,proxy,role};arr.push(row);return row;
 }
 function dynamic(id,planetId,starId,name,seed){
  const slot=generated.size;
  // Render an actual 2.5D pass with each new procedural galaxy, not a placeholder button.
  const disc=new T.Group(), tone=new T.Color().setHSL(((seed>>>0)%360)/360,.41,.53);
  const cloudGeo=new T.IcosahedronGeometry(.095,0);
  const fog=new T.InstancedMesh(cloudGeo,new T.MeshBasicMaterial({color:0xffffff,toneMapped:false}),360);
  const m=new T.Matrix4(),color=new T.Color();let n=seed>>>0;
  const rand=()=>((n=(Math.imul(n,1664525)+1013904223)>>>0)/4294967296);
  for(let i=0;i<fog.count;i++){const f=rand(),a=f*7+(i%2)*Math.PI+(rand()-.5)*.62;
   m.makeScale(.26+rand()*.8,.26+rand()*.8,.26+rand()*.8);
   m.setPosition(Math.cos(a)*4*f,Math.sin(a)*f*2,(rand()-.5)*.34);
   fog.setMatrixAt(i,m);fog.setColorAt(i,color.copy(tone).lerp(new T.Color(0xffe7bd),1-f).multiplyScalar(.55+rand()*.45));
  }fog.instanceMatrix.needsUpdate=true;fog.instanceColor.needsUpdate=true;fog.computeBoundingSphere();disc.add(fog);
  disc.add(new T.Mesh(new T.SphereGeometry(.47,24,16),new T.MeshBasicMaterial({color:0xffcf9c})));
  const positions=[[16,5,1],[-17,-5,0],[12,-10,0],[-15,9,1],[4,9,1],[-3,-10,0]];
  const chart=celestialTarget(id,name+'星系',disc,positions[slot%positions.length],root,atlas.universe.targets,3.7,'generated-galaxy');
  const scene=atlas.galaxy.scene.clone(false), camera=atlas.galaxy.camera.clone(),targets=[];
  scene.name='A2.generated.'+id;
  const source=atlas.galaxy.targets.find(x=>x.role==='management-star').object,star=source.clone(true);
  // Clone only non-interactive art/directional light; no previous planet or knowledge object.
  for(const o of atlas.galaxy.scene.children){if(o.isLight||(o.isInstancedMesh&&!o.userData.entityId))scene.add(o.clone(true));}
  celestialTarget(starId,name+'管理恒星',star,[0,0,0],scene,targets,3.7,'management-star');
  const branch=new T.Group();
  const p=celestialTarget(planetId,name+'星球',branch,atlas.planet.center,scene,targets,atlas.planet.radius,'generated-planet');
  // True shared geodetic data; generic assembly uses its own A7 seed, not new named terrain.
  const patch=world.previewInto(branch,atlas.planet.radius,{includeCity:false});
  const ring=new T.Mesh(new T.RingGeometry(14.96,15.005,144),new T.MeshBasicMaterial({color:tone,transparent:true,opacity:.46,side:T.DoubleSide}));
  ring.rotation.x=-Math.PI/2;scene.add(ring);
  const data={galaxyId:id,planetId,starId,name,seed,template:'generic',chart,scene,camera,targets,planet:{...atlas.planet,id:planetId,object:p.object,asset:null},preview:patch};
  atlas.galaxies[id]=data;generated.set(id,data);return data;
 }
 async function accept(result){
  const d=result?.domain;
  if(!d)return null;
  if(!result.created?.some(x=>x.kind==='planet')){
   const existing=admitted.get(String(d.id??''));if(!existing)return null;
   for(const x of result.created.filter(x=>x.kind==='knowledge'&&x.parentId===existing.id)){
    if(!existing.authorizedKnowledge.some(y=>y.id===x.id))existing.authorizedKnowledge.push({id:x.id,name:x.name??x.label});
   }
   return existing;
  }
  const name=String(d.name||'新领域').slice(0,32),seed=Number(d.seed)>>>0;
  const canonical=String(d.id??'').slice(0,96);
  if(!canonical||admitted.has(canonical))return admitted.get(canonical)??null;
  const known=/机器学习|人工智能|machine learning/iu.test(name);
  const galaxyId=known?aiId:(d.parentId??'A2-G'+seed);
  const planetId=known?'P-ML-01':canonical;
  const next={id:canonical,galaxyId,planetId,starId:known?'S-AI-00':(d.starId??'A2-S'+seed),name,seed,template:known?'ai':'generic',scope:result.scope??'personal',authorizedKnowledge:result.created.filter(x=>x.kind==='knowledge').map(x=>({id:x.id,name:x.name??x.label}))};
  if(!known){
   if(generated.has(galaxyId))throw Error('该隔离星系已有行星；本次 A2 只验收每个现场领域一个生成星球。');
   dynamic(galaxyId,planetId,next.starId,name,seed);
  }
  if(result.scaleFixture===true)scaleFixtures.add(galaxyId);
  admitted.set(canonical,next);if(result.reviewerSample===true)generated.get(galaxyId).reviewerSample=true;else if(result.scope!=='sample')mode='personal';sync();return next;
 }
 function sample(){
  mode='sample';sync();return frozenRows();
 }
 function planetFor(id,pid){
  const x=generated.get(id);
  if(x&&(!pid||pid===x.planetId))return {planet:x.planet,preview:x.preview,template:'generic',name:x.name,seed:x.seed,planetId:x.planetId,domainId:id,reviewerSample:x.reviewerSample===true,authorizedKnowledge:[...admitted.values()].find(a=>a.planetId===x.planetId)?.authorizedKnowledge??[]};
  if(id===aiId&&(!pid||pid===first.id)&&first.object.visible)return {planet:atlas.planet,preview,template:'ai',name:first.label,seed:41,planetId:first.id,domainId:id,authorizedKnowledge:[...admitted.values()].find(x=>x.template==='ai')?.authorizedKnowledge??[]};
  return null;
 }
 function activate(info){active=info;return active;}
 function scaleKnownPlanet(){
  return {planet:atlas.planet,preview,template:'ai',name:'机器学习',seed:41,planetId:first.id,domainId:aiId,reviewerSample:true,
   authorizedKnowledge:[...admitted.values()].find(x=>x.template==='ai')?.authorizedKnowledge??[]};
 }
 sync();return {sync,sample,scaleKnownPlanet,describe:frozenRows,accept,activate,planetFor,filter,hasPlanet:(id,pid)=>!!planetFor(id,pid),isVisible:(id)=>filter(atlas.universe.targets).some(x=>x.id===id),get mode(){return mode},get active(){return active}};
}
