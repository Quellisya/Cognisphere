// G0 scale: an isolated render projection. Nothing here may write to knowledge or evidence.
import {describeBuilding as defaultDescribe,sampleAssembly as defaultAssembly} from '../generator/building.mjs';

export const DEFAULT_STREAM_CONFIG = Object.freeze({
  cellSize:48, tileSize:24, nearRadius:86, midRadius:202, farRadius:438,
  prefetchRadius:48, maxAltitude:1100, hysteresis:12, replanDistance:7,
  maxCandidateTiles:256, maxNearTiles:8, maxMidTiles:14, maxFarTiles:24,
  maxBuildSteps:4, maxSliceMs:3.5, maxRetirePerTick:2, maxRetired:48,
  farSamplesPerTile:12
});
const tiers = ['near','mid','far'];
const finite = Number.isFinite;
const nowDefault = () => performance.now();
const cellKey = (u,v) => u+','+v;
const idCmp = (a,b) => a===b?0:a<b?-1:1;
const own = (x,k) => Object.hasOwn(x,k);
const nonempty = x => typeof x==='string' && x.length>0;
const worldCoordinate = x => finite(x)&&Math.abs(x)<=1e8;

function configFor(options={}) {
  for (const k of Object.keys(options)) if (!own(DEFAULT_STREAM_CONFIG,k)) throw new TypeError('Unknown streamer config: '+k);
  const o={...DEFAULT_STREAM_CONFIG,...options};
  for (const k of Object.keys(o)) if (!finite(o[k])||o[k]<0) throw new TypeError('Invalid streamer config: '+k);
  for(const k of ['tileSize','maxCandidateTiles','maxNearTiles','maxMidTiles','maxFarTiles','maxBuildSteps','maxRetirePerTick','maxRetired','farSamplesPerTile']) {
    if(!Number.isInteger(o[k])) throw new TypeError('Expected integer: '+k);
  }
  if(!(o.cellSize>0&&o.tileSize>0&&o.tileSize<=64&&
      o.farRadius>=o.midRadius&&o.midRadius>=o.nearRadius&&o.nearRadius>0&&
      o.maxBuildSteps>0&&o.maxSliceMs>0&&o.maxCandidateTiles>0&&
      o.maxRetirePerTick>0&&o.maxRetired>=o.maxRetirePerTick&&o.farSamplesPerTile>0)) throw new RangeError('Invalid streamer limits');
  if ((o.farRadius+o.prefetchRadius+o.hysteresis)/o.cellSize>26) throw new RangeError('Cell query radius exceeds 26 cells');
  return Object.freeze(o);
}

// A stable descriptor signature, never an identity or a lookup by title. The generator
// consumes only the persisted recipe/stage/slot, so renaming does not rebuild geometry.
function canonical(value) {
  if (Array.isArray(value)) return '['+value.map(canonical).join(',')+']';
  if(value&&typeof value==='object') return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+canonical(value[k])).join(',')+'}';
  return JSON.stringify(value)??'null';
}
function rangeBounds(records) {
  let minX=Infinity,minZ=Infinity,maxX=-Infinity,maxZ=-Infinity;
  for(const r of records){
    minX=Math.min(minX,r.plot.x); minZ=Math.min(minZ,r.plot.z);
    maxX=Math.max(maxX,r.plot.x); maxZ=Math.max(maxZ,r.plot.z);
  }
  return {minX,maxX,minZ,maxZ};
}
function recordOK(r) {
  return r && nonempty(r.knowledgeId)&&nonempty(r.buildingId)&&nonempty(r.planetId)&&
    nonempty(r.districtId)&&worldCoordinate(r.plot?.x)&&worldCoordinate(r.plot?.z)&&r.recipe&&
    Number.isInteger(r.stage)&&r.stage>=0&&r.stage<=4;
}
function* indexSteps(records, cfg) {
  const planets=new Map(), byId=new Map(), buildingIds=new Set(), tiles=new Map();
  for (const source of records) {
    if (!recordOK(source)) throw new TypeError('Invalid scale building projection');
    if(byId.has(source.knowledgeId)||buildingIds.has(source.buildingId)) throw new Error('Duplicate primary knowledge or building identity');
    buildingIds.add(source.buildingId);
    // Snapshot renderer input. Never mutate or share positional/recipe writable state back to the store.
    const r=Object.freeze({...source,plot:Object.freeze({...source.plot}),
      recipe:Object.freeze(JSON.parse(canonical(source.recipe)))});
    const planet=planets.get(r.planetId)??{cells:new Map(),size:0};
    planets.set(r.planetId,planet); planet.size++;
    const u=Math.floor(r.plot.x/cfg.cellSize),v=Math.floor(r.plot.z/cfg.cellSize);
    const k=cellKey(u,v), cell=planet.cells.get(k)??{u,v,records:[],tiles:[]};
    planet.cells.set(k,cell); cell.records.push(r); byId.set(r.knowledgeId,{record:r,tile:null});
    yield;
  }
  for (const [planetId,p] of planets) {
    for (const {u,v,records:list,tiles:sub} of p.cells.values()) {
      list.sort((a,b)=>a.plot.x-b.plot.x||a.plot.z-b.plot.z||idCmp(a.knowledgeId,b.knowledgeId));
      for(let i=0;i<list.length;i+=cfg.tileSize) {
        const rows=list.slice(i,i+cfg.tileSize), key=JSON.stringify([planetId,u,v,i/cfg.tileSize]);
        const signature=canonical(rows.map(r=>[r.knowledgeId,r.buildingId,r.plot.x,r.plot.y??null,r.plot.z,r.stage,r.recipe]));
        const tile=Object.freeze({key,planetId,u,v,records:Object.freeze(rows), bounds:Object.freeze(rangeBounds(rows)),signature});
        tiles.set(key,tile); sub.push(tile);
        for(const r of rows) byId.get(r.knowledgeId).tile=tile;
        yield;
      }
      list.length=0;
    }
  }
  return {planets,byId,tiles};
}
function buildIndex(records,cfg){
  const iterator=indexSteps(records,cfg);let step;
  do{step=iterator.next()}while(!step.done);
  return step.value;
}
const defaultYield=()=>new Promise(resolve=>setTimeout(resolve,0));
function extentDistance(x,z,b) {
  const dx=x<b.minX?b.minX-x:x>b.maxX?x-b.maxX:0, dz=z<b.minZ?b.minZ-z:z>b.maxZ?z-b.maxZ:0;
  return Math.hypot(dx,dz);
}
function cellBounds(u,v,m) {
  return {minX:u*m,maxX:(u+1)*m,minZ:v*m,maxZ:(v+1)*m};
}
function orderedRecords(tile, camera, pin, lod, limit) {
  const records=tile.records;
  if(lod==='far'&&records.length>limit){
    // Sample each far tile evenly. Each sample is the silhouette of its real
    // persisted recipe, not a glyph or fabricated completed building.
    return Array.from({length:limit},(_,i)=>records[Math.floor((i+.5)*records.length/limit)]);
  }
  if(!camera&&!pin)return records;
  const x=camera?.x??0,z=camera?.z??0;
  return [...records].sort((a,b)=>Number(b.knowledgeId===pin)-Number(a.knowledgeId===pin)||
    Math.hypot(a.plot.x-x,a.plot.z-z)-Math.hypot(b.plot.x-x,b.plot.z-z)||idCmp(a.knowledgeId,b.knowledgeId));
}

// Adapter protocol: begin(job), append(draft,record), finish(draft)->handle,
// show(handle,boolean), release(handle), abort(draft), dispose?(). An append is
// one recipe's bounded unit; mid/far upload is one bounded tile at finish.
export function createScaleStreamer({records=[],planetId=null, adapter,config={}, now=nowDefault}={}) {
  if(!adapter||['begin','append','finish','show','release','abort'].some(k=>typeof adapter[k]!=='function')||typeof now!=='function') {
    throw new TypeError('A complete scale scene adapter is required');
  }
  const cfg=configFor(config);
  let index=buildIndex(records,cfg), planet=planetId, pinned=null, at=null, plannedAt=null,
      disposed=false, dirty=true, creationSerial=0, indexingSerial=0;
  let desired=new Map(), queue=[], active=new Map(), inFlight=null, retiring=[], failed=new Set();
  const totals={plans:0, scannedCells:0, scannedTiles:0, buildSteps:0,
    buildsFinished:0, cancelled:0,released:0,failed:0,lodReplacements:0,
    budgetSliceExceeded:0,retireHighWater:0,lastError:null};
  let frame={planned:false,scannedCells:0,scannedTiles:0,buildSteps:0,released:0,sliceMs:0};

  const live=()=>{if(disposed)throw new Error('Scale streamer disposed')};
  const same=(a,b)=>a&&b&&a.tier===b.tier&&a.tile.signature===b.tile.signature;
  const goalKey=job=>JSON.stringify([job.tile.key,job.tier]);
  function recordError(error) {totals.failed++;totals.lastError=String(error?.message??error).slice(0,300);}
  function releaseOne() {
    if(retiring.length===0)return false;
    const h=retiring.shift();
    try{adapter.release(h)}catch(error){recordError(error)}
    totals.released++;frame.released++;
    return true;
  }
  function retire(entry) {
    try{adapter.show(entry.handle,false)}catch(error){recordError(error)}
    retiring.push(entry.handle);
    while(retiring.length>cfg.maxRetired)releaseOne();
    totals.retireHighWater=Math.max(totals.retireHighWater,retiring.length);
  }
  function abortDraft() {
    if(!inFlight)return;
    const old=inFlight;inFlight=null;
    try{if(old.draft)adapter.abort(old.draft)}catch(error){recordError(error)}
    totals.cancelled++;
  }
  function cancelScope() {
    abortDraft();totals.cancelled+=queue.length;queue=[];
    for(const entry of active.values())retire(entry);
    active.clear();desired.clear();failed.clear();plannedAt=null;dirty=true;
  }
  function setPlanet(next){live();if(next!==planet){cancelScope();planet=next;}return planet}
  function setTarget(id) {
    live();const r=id==null?null:index.byId.get(id)?.record??null;
    const next=r?.knowledgeId??null;
    if(pinned!==next){pinned=next;dirty=true}
    return r;
  }
  function applyIndex(next) {
    index=next;
    if(pinned&&!index.byId.has(pinned))pinned=null;
    // A genuine data replacement may invalidate an old tile, unlike mere LOD.
    // Do not leave a moved/deleted/changed plot in view while it is being rebuilt.
    for(const [k,entry] of active) {
      if(next.tiles.get(k)?.signature!==entry.tile.signature){retire(entry);active.delete(k)}
    }
    if(inFlight&&next.tiles.get(inFlight.goal.tile.key)?.signature!==inFlight.goal.tile.signature)abortDraft();
    failed.clear();dirty=true;
    return index.byId.size;
  }
  function setRecords(rows) {
    live();++indexingSerial;
    return applyIndex(buildIndex(rows,cfg));
  }
  async function setRecordsAsync(rows,{signal,schedule=defaultYield,yieldEvery=128,maxSliceMs=3}={}) {
    live();
    if(typeof schedule!=='function'||!Number.isInteger(yieldEvery)||yieldEvery<1||!finite(maxSliceMs)||maxSliceMs<=0)throw new TypeError('Invalid index slice policy');
    const serial=++indexingSerial,iterator=indexSteps(rows,cfg);
    try{
      for(;;){
        if(disposed||signal?.aborted||serial!==indexingSerial)return null;
        const start=now();
        for(let i=0;i<yieldEvery&&(i===0||now()-start<maxSliceMs);i++){
          const step=iterator.next();
          if(step.done)return applyIndex(step.value);
        }
        await schedule();
      }
    }finally{iterator.return()}
  }
  function retryFailed(){live();failed.clear();dirty=true}

  function buildPlan() {
    const p=index.planets.get(planet), c=at, goals=new Map(), chosenKeys=new Set();
    totals.plans++;frame.planned=true;dirty=false;plannedAt={...c};
    const slots={near:cfg.maxNearTiles,mid:cfg.maxMidTiles,far:cfg.maxFarTiles};
    const target=pinned?index.byId.get(pinned):null;
    const pinnedTile=target?.record?.planetId===planet?target.tile:null;
    const maxR=cfg.farRadius+cfg.prefetchRadius+cfg.hysteresis;
    const altitude=Math.max(0,c.altitude);
    if(pinnedTile){
      const d=Math.hypot(extentDistance(c.x,c.z,pinnedTile.bounds),altitude);
      const goal={tile:pinnedTile,tier:'near',visible:altitude<=cfg.maxAltitude&&d<=cfg.farRadius,priority:-1e9,
        representative:orderedRecords(pinnedTile,c,pinned,'near',cfg.farSamplesPerTile)};
      goals.set(pinnedTile.key,goal);chosenKeys.add(pinnedTile.key);slots.near=Math.max(0,slots.near-1);
    }
    if(p && altitude<=cfg.maxAltitude) {
      // The far skyline may still be visible from cloud height. Horizontal span
      // limits the search; full altitude contributes to the detail tier only.
      const span=maxR, bins=[];
      for(let u=Math.floor((c.x-span)/cfg.cellSize);u<=Math.floor((c.x+span)/cfg.cellSize);u++){
        for(let v=Math.floor((c.z-span)/cfg.cellSize);v<=Math.floor((c.z+span)/cfg.cellSize);v++){
          frame.scannedCells++;
          const bin=p.cells.get(cellKey(u,v));if(!bin)continue;
          const d=extentDistance(c.x,c.z,cellBounds(u,v,cfg.cellSize));
          if(d<=maxR)bins.push({bin,d});
        }
      }
      bins.sort((a,b)=>a.d-b.d||a.bin.u-b.bin.u||a.bin.v-b.bin.v);
      const candidates=[];
      scan: for(const {bin} of bins) {
        for(const tile of bin.tiles) {
          if(frame.scannedTiles>=cfg.maxCandidateTiles)break scan;
          if(chosenKeys.has(tile.key)) continue;
          frame.scannedTiles++;
          const flat=extentDistance(c.x,c.z,tile.bounds);
          if(flat>maxR)continue;
          const d=Math.hypot(flat,altitude);
          const old=desired.get(tile.key)?.tier??active.get(tile.key)?.tier;
          const near=d<=cfg.nearRadius+(old==='near'?cfg.hysteresis:0);
          const mid=d<=cfg.midRadius+(['near','mid'].includes(old)?cfg.hysteresis:0);
          const visible=flat<=cfg.farRadius+(old?cfg.hysteresis:0);
          const next=c.prefetch;
          // The adjacent path gets first refusal, but never steps ahead of visible work.
          const ahead=next?extentDistance(next.x,next.z,tile.bounds):d;
          candidates.push({tile,d,ahead,rank:near?0:mid?1:2,visible});
        }
      }
      candidates.sort((a,b)=>Number(b.visible)-Number(a.visible)||a.rank-b.rank||
        (a.visible?a.d-b.d:a.ahead-b.ahead)||idCmp(a.tile.key,b.tile.key));
      for(const {tile,d,ahead,rank,visible} of candidates) {
        let j=rank;while(j<tiers.length&&!slots[tiers[j]])j++;
        if(j===tiers.length)continue;
        const tier=tiers[j]; slots[tier]--;
        const priority=(visible?0:1e6)+j*10000+(visible?d:ahead);
        const goal={tile,tier,visible,priority,representative:orderedRecords(tile,c,null,tier,cfg.farSamplesPerTile)};
        goals.set(tile.key,goal);
      }
    }
    totals.scannedCells+=frame.scannedCells;totals.scannedTiles+=frame.scannedTiles;
    if(inFlight) {
      const next=goals.get(inFlight.goal.tile.key);
      if(!same(inFlight.goal,next)) abortDraft();
      else inFlight.goal={...inFlight.goal,visible:next.visible,priority:next.priority};
    }
    for(const [k,entry] of active) {
      const next=goals.get(k);
      if(!next){retire(entry);active.delete(k);continue}
      if(entry.visible!==next.visible){
        adapter.show(entry.handle,next.visible);entry.visible=next.visible;
      }
    }
    totals.cancelled+=queue.filter(old=>!same(old,goals.get(old.tile.key))).length;
    desired=goals;
    queue=[...goals.values()].filter(goal=>!same(goal,inFlight?.goal)&&
      !same(goal,active.get(goal.tile.key))&&!failed.has(goalKey(goal))).sort((a,b)=>a.priority-b.priority||idCmp(a.tile.key,b.tile.key));
    if(inFlight&&queue.length&&queue[0].priority<inFlight.goal.priority&&queue[0].priority===-1e9) {
      // Suspend ordinary work instead of making selected remote plots wait.
      const old=inFlight.goal;abortDraft();
      if(same(old,goals.get(old.tile.key)))queue.push(goals.get(old.tile.key));
      queue.sort((a,b)=>a.priority-b.priority||idCmp(a.tile.key,b.tile.key));
    }
  }

  function workStep() {
    if(!inFlight) {
      if(queue.length===0)return false;
      const goal=queue.shift(), serial=++creationSerial;
      const job={...goal,serial,index:0,draft:null}; inFlight={goal,job,draft:null,index:0};
      try{inFlight.draft=adapter.begin(job)}catch(error){recordError(error);failed.add(goalKey(goal));abortDraft()}
      return true;
    }
    const f=inFlight,{goal}=f;
    try{
      if(f.index<goal.representative.length) {
        adapter.append(f.draft,goal.representative[f.index++]);
      } else {
        const handle=adapter.finish(f.draft);
        const prev=active.get(goal.tile.key);
        if(prev){retire(prev);totals.lodReplacements++}
        adapter.show(handle,goal.visible);
        const pendingPlots=goal.representative.reduce((n,row)=>n+Number(row.stage===0),0);
        active.set(goal.tile.key,{...goal,handle,pendingPlots});
        inFlight=null;totals.buildsFinished++;
      }
    }catch(error){recordError(error);failed.add(goalKey(goal));abortDraft()}
    return true;
  }
  function tick(camera) {
    live();frame={planned:false,scannedCells:0,scannedTiles:0,buildSteps:0,released:0,sliceMs:0};
    const start=now();
    if(camera&&worldCoordinate(camera.x)&&worldCoordinate(camera.z)&&worldCoordinate(camera.altitude)) {
      if(own(camera,'targetId')&&pinned!==camera.targetId)setTarget(camera.targetId);
      const move=at?Math.hypot(camera.x-at.x,camera.z-at.z):0;
      const look=camera.prefetch;
      const predict=look&&finite(look.x)&&finite(look.z)?{x:look.x,z:look.z}:
        move>.01?{x:camera.x+(camera.x-at.x)/move*cfg.prefetchRadius,z:camera.z+(camera.z-at.z)/move*cfg.prefetchRadius}:at?.prefetch??null;
      at={x:camera.x,z:camera.z,altitude:camera.altitude,prefetch:predict};
      if(dirty||!plannedAt||Math.hypot(at.x-plannedAt.x,at.z-plannedAt.z,at.altitude-plannedAt.altitude)>=cfg.replanDistance)buildPlan();
    }
    for(let i=0;i<cfg.maxRetirePerTick&&now()-start<cfg.maxSliceMs;i++)if(!releaseOne())break;
    while(frame.buildSteps<cfg.maxBuildSteps&&now()-start<cfg.maxSliceMs&&workStep()){
      frame.buildSteps++;totals.buildSteps++;
    }
    frame.sliceMs=Math.max(0,now()-start);
    if(frame.sliceMs>cfg.maxSliceMs)totals.budgetSliceExceeded++;
    return stats();
  }
  function stats() {
    const visibleByLOD={}, residentByLOD={};
    for(const k of tiers){
      visibleByLOD[k]={tiles:0,representedRecords:0,assembledRecipes:0,stageZeroPlots:0,structures:0,renderObjects:0,instancedParts:0,transparentParts:0,expandedParts:0,assembledParts:0,presentedParts:0};
      residentByLOD[k]=0;
    }
    for(const e of active.values()){
      residentByLOD[e.tier]++;
      if(!e.visible||adapter.isScopeVisible?.()===false)continue;
      const s=visibleByLOD[e.tier], m=e.handle?.metrics??{};
      s.tiles++;s.representedRecords+=e.tile.records.length;s.assembledRecipes+=e.representative.length;
      s.stageZeroPlots+=e.pendingPlots;
      s.structures+=e.representative.length-e.pendingPlots;
      s.renderObjects+=m.renderObjects??0;s.instancedParts+=m.instancedParts??0;
      s.transparentParts+=m.transparentParts??0;s.expandedParts+=m.expandedParts??0;s.assembledParts+=m.assembledParts??0;
      s.presentedParts+=(m.instancedParts??0)+(m.transparentParts??0)+(m.expandedParts??0);
    }
    return {planetId:planet,targetId:pinned, totalRecords:index.byId.size,planetRecords:index.planets.get(planet)?.size??0,
      indexedTiles:index.tiles.size,residentByLOD,visibleByLOD,queued:queue.length,inFlight:inFlight?.goal?.tile?.key??null,
      retiring:retiring.length, budget:{maxSteps:cfg.maxBuildSteps,softSliceMs:cfg.maxSliceMs,maxRetired:cfg.maxRetired},
      frame:{...frame},total:{...totals},
      // Scene-residency/eligibility instrumentation is not GPU draw-call proof.
      countingBasis:'scene-eligible tiles and submitted scene objects; not a GPU visibility or FPS measurement'};
  }
  function dispose(){
    if(disposed)return;
    ++indexingSerial;cancelScope();while(releaseOne()){}
    disposed=true;adapter.dispose?.();
  }
  return {tick,setPlanet,setTarget,setRecords,setRecordsAsync,retryFailed,stats,getRecord:id=>index.byId.get(id)?.record??null,dispose};
}

// Shared geometry and material ownership stays with S-C's kit. Per-tile instancing
// buffers are disposed here and never reused after releasing their tile.
export function createScaleThreeAdapter({
  THREE:T,parent,kit,placeRecord,describeBuilding=defaultDescribe,sampleAssembly=defaultAssembly,ownsKit=false
}={}) {
  if(!T||!parent?.add||!kit?.geometry||!kit?.material||typeof kit.build!=='function')throw new TypeError('Three scope and shared building kit required');
  const root=new T.Group();root.name='G0 scale · 程序化建筑隔离层';parent.add(root);
  const place=typeof placeRecord==='function'?placeRecord:(o,r)=>o.position.set(r.plot.x,r.plot.y??0,r.plot.z);
  let closed=false, requestedExpanded=null, replayProgress=1, previewRecipe=null, expansion=null;
  const nearById=new Map(), registered=new Set();
  function begin(job){
    if(closed)throw new Error('Scale adapter disposed');
    const group=new T.Group();group.name='G0-scale-'+job.tier+'-'+job.tile.key;
    group.userData.scaleTile={key:job.tile.key,lod:job.tier,count:job.tile.records.length};
    group.visible=false;
    return {job,group,batches:new Map(),instances:[],nearPacks:new Map(),glass:[],records:new Map(),
      finished:false,released:false,metrics:{renderObjects:0,instancedParts:0,transparentParts:0,expandedParts:0,assembledParts:0}};
  }
  const rowOf=(record,part,i)=>({
    knowledgeId:record.knowledgeId,buildingId:record.buildingId,stage:record.stage,role:part.role,partIndex:i
  });
  function asset(part){
    const geometry=kit.geometry[part.shape],material=kit.material[part.material];
    if(!geometry||!material)throw new Error('Missing shared building asset: '+part.shape+'/'+part.material);
    return {geometry,material};
  }
  function transform(o,p){o.position.fromArray(p.position);o.rotation.set(...p.rotation);o.scale.fromArray(p.scale);o.updateMatrix();}
  function setMeshMetadata(m,r){m.name=r.role;m.userData.scalePart=r;}
  function append(draft,record){
    const {tier}=draft.job, near=tier==='near';
    const placement=new T.Object3D();place(placement,record);placement.updateMatrix();
    const partObj=new T.Object3D(), {parts}=describeBuilding(record,{lod:tier});
    if(near)draft.records.set(record.knowledgeId,record);
    for(let i=0;i<parts.length;i++) {
      const part=parts[i], {geometry,material}=asset(part), row=rowOf(record,part,i);
      transform(partObj,part);
      const matrix=partObj.matrix.clone().premultiply(placement.matrix);
      // Transparent near surfaces remain individual sorted render items. All
      // opaque details are real triangles, not simplified proxy parts.
      if(near&&material.transparent){
        const glass=new T.Mesh(geometry,material);matrix.decompose(glass.position,glass.quaternion,glass.scale);
        setMeshMetadata(glass,row);glass.receiveShadow=true;glass.castShadow=false;
        draft.group.add(glass);draft.glass.push(glass);draft.metrics.renderObjects++;draft.metrics.transparentParts++;
      }else{
        const castShadow=near&&record.stage!==0&&!material.transparent;
        const key=part.shape+'|'+part.material+'|'+Number(castShadow);
        const batch=draft.batches.get(key)??{geometry,material,castShadow,items:[]};
        if(!draft.batches.has(key))draft.batches.set(key,batch);
        batch.items.push({matrix,row});
      }
      draft.metrics.assembledParts++;
    }
  }
  function populatePack(pack,items,skipId=null,expose=true){
    const live=skipId===null?items:items.filter(v=>v.row.knowledgeId!==skipId);
    pack.count=live.length;
    for(let i=0;i<live.length;i++)pack.setMatrixAt(i,live[i].matrix);
    pack.userData.scaleRows=expose?live.map(v=>v.row):null;
    pack.instanceMatrix.needsUpdate=true;
    pack.visible=live.length>0;
    if(live.length){pack.computeBoundingSphere?.();pack.computeBoundingBox?.();}
  }
  function refreshNearMetrics(draft){
    let renderObjects=0,instancedParts=0,transparentParts=0,expandedParts=0;
    for(const pack of draft.nearPacks.keys())if(pack.visible&&pack.count){renderObjects++;instancedParts+=pack.count}
    for(const glass of draft.glass)if(glass.visible){renderObjects++;transparentParts++}
    if(expansion?.draft===draft)for(const m of expansion.pool)if(m.visible){renderObjects++;expandedParts++}
    Object.assign(draft.metrics,{renderObjects,instancedParts,transparentParts,expandedParts});
  }
  function restoreExpansion(){
    if(!expansion)return;
    const old=expansion;expansion=null;
    old.group.removeFromParent();old.group.clear();
    if(old.draft.released)return;
    for(const [pack,items] of old.draft.nearPacks)if(items.some(v=>v.row.knowledgeId===old.id))populatePack(pack,items);
    for(const glass of old.draft.glass)if(glass.userData.scalePart.knowledgeId===old.id)glass.visible=true;
    refreshNearMetrics(old.draft);
  }
  function expansionParts(record){
    const desc=previewRecipe?describeBuilding({...record,recipe:previewRecipe},{lod:'near'}):
      replayProgress===1?describeBuilding(record,{lod:'near'}):sampleAssembly(record,{lod:'near',progress:replayProgress});
    if(!desc||!Array.isArray(desc.parts))throw new Error('Invalid construction descriptor');
    return desc.parts;
  }
  function updateExpansionParts(entry,parts){
    for(let i=0;i<parts.length;i++){
      const p=parts[i], {geometry,material}=asset(p), row=rowOf(entry.record,p,i);
      let m=entry.pool[i];if(!m){m=new T.Mesh(geometry,material);entry.pool.push(m);entry.group.add(m)}
      m.geometry=geometry;m.material=material;transform(m,p);setMeshMetadata(m,row);
      m.castShadow=entry.record.stage!==0&&!material.transparent;m.receiveShadow=true;m.visible=true;
    }
    for(let i=parts.length;i<entry.pool.length;i++)entry.pool[i].visible=false;
    refreshNearMetrics(entry.draft);
  }
  function activateExpansion(id){
    const draft=nearById.get(id),record=draft?.records.get(id);
    if(!draft||draft.released||!record||!draft.group.visible)return null;
    if(expansion?.draft===draft&&expansion.id===id)return expansion.group;
    restoreExpansion();
    // Validate before changing instance buffers; expansion is presentation only.
    const parts=expansionParts(record);for(const p of parts)asset(p);
    const group=new T.Group();group.name='scale-knowledge:'+record.buildingId;
    group.userData={scaleKnowledgeId:id,scaleBuildingId:record.buildingId,scaleStage:record.stage,scaleExpanded:true};
    draft.group.add(group);place(group,record);
    expansion={id,draft,record,group,pool:[]};
    for(const [pack,items] of draft.nearPacks)if(items.some(v=>v.row.knowledgeId===id))populatePack(pack,items,id);
    for(const glass of draft.glass)if(glass.userData.scalePart.knowledgeId===id)glass.visible=false;
    updateExpansionParts(expansion,parts);
    return group;
  }
  function setExpanded(id){
    if(closed)return null;
    const next=typeof id==='string'&&id.length?id:null;
    if(requestedExpanded!==next){restoreExpansion();requestedExpanded=next;replayProgress=1;previewRecipe=null;}
    if(next===null){restoreExpansion();return null}
    return activateExpansion(next);
  }
  function setReplay(id,progress){
    if(progress==null){if(requestedExpanded===id)setExpanded(null);return null}
    if(!Number.isFinite(progress)||progress<0||progress>1)throw new RangeError('Invalid construction progress');
    if(typeof id!=='string'||id.length===0)throw new TypeError('Construction replay requires a knowledgeId');
    if(requestedExpanded!==id){restoreExpansion();requestedExpanded=id}
    replayProgress=progress;previewRecipe=null;
    const was=expansion,group=activateExpansion(id);
    if(group&&expansion===was)updateExpansionParts(expansion,expansionParts(expansion.record));
    return group;
  }
  function setRecipePreview(id,recipe){
    if(recipe==null){if(requestedExpanded===id)setExpanded(null);return null}
    if(typeof id!=='string'||!id)throw new TypeError('Preview requires a knowledgeId');
    const draft=nearById.get(id),record=draft?.records.get(id);if(!record||!draft.group.visible)return null;
    // Validate the replacement descriptor without changing any real record.
    const copy=JSON.parse(JSON.stringify(recipe));
    const desc=describeBuilding({...record,recipe:copy},{lod:'near'});for(const p of desc.parts)asset(p);
    if(requestedExpanded!==id){restoreExpansion();requestedExpanded=id}
    previewRecipe=copy;replayProgress=1;
    const was=expansion,group=activateExpansion(id);
    if(group&&expansion===was)updateExpansionParts(expansion,desc.parts);
    return group;
  }
  function finish(draft){
    if(draft.released||draft.finished)throw new Error('Tile released or already finished');
    const {tier}=draft.job;
    for(const [key,{geometry,material,castShadow,items}] of draft.batches) {
      if(!items.length)continue;
      const pack=new T.InstancedMesh(geometry,material,items.length);
      draft.instances.push(pack);pack.name='scale-instances:'+key;pack.receiveShadow=true;pack.castShadow=castShadow;
      populatePack(pack,items,null,tier!=='far');
      if(tier==='near')draft.nearPacks.set(pack,items);
      draft.group.add(pack);draft.metrics.renderObjects++;draft.metrics.instancedParts+=items.length;
    }
    draft.batches.clear();draft.finished=true;root.add(draft.group);registered.add(draft);
    for(const [id] of draft.records)nearById.set(id,draft);
    if(tier==='near')refreshNearMetrics(draft);
    return draft;
  }
  function show(draft,value){
    if(draft.released)return;
    draft.group.visible=!!value;
    if(!value&&expansion?.draft===draft)restoreExpansion();
    if(value&&requestedExpanded&&draft.records.has(requestedExpanded))activateExpansion(requestedExpanded);
  }
  function release(draft){
    if(draft.released)return;
    if(expansion?.draft===draft){expansion.group.removeFromParent();expansion.group.clear();expansion=null}
    draft.released=true;registered.delete(draft);
    for(const id of draft.records.keys())if(nearById.get(id)===draft)nearById.delete(id);
    draft.group.visible=false;draft.group.removeFromParent();
    for(const m of draft.instances)m.dispose();
    draft.group.clear();draft.instances.length=0;draft.batches.clear();draft.nearPacks.clear();draft.glass.length=0;draft.records.clear();
  }
  function resolveHit(hit){
    if(!hit?.object)return null;
    let o=hit.object,find=null,scope=false,tile=null;
    let item=o.userData?.scalePart??null;
    if(o.isInstancedMesh){
      const i=hit.instanceId;
      // A hidden/compacted instance cannot be resolved through its stale index.
      if(!Number.isInteger(i)||i<0||i>=o.count)return null;
      item=o.userData?.scaleRows?.[i]??null;
    }
    for(;o;o=o.parent){
      if(!o.visible)return null;
      if(o===root)scope=true;
      if(!find&&o.userData?.scaleKnowledgeId)find={knowledgeId:o.userData.scaleKnowledgeId,buildingId:o.userData.scaleBuildingId,stage:o.userData.scaleStage,lod:'near'};
      if(!tile&&o.userData?.scaleTile)tile=o.userData.scaleTile;
    }
    if(!scope||!tile)return null;
    if(item)return {...item,lod:tile.lod};
    if(tile.lod==='far'&&hit.object.isInstancedMesh)return {aggregate:true,...tile};
    return find;
  }
  return {
    root,begin,append,finish,show,setExpanded,setReplay,setRecipePreview,
    isScopeVisible(){for(let p=root;p;p=p.parent)if(!p.visible)return false;return !closed;},
    release,abort:release,resolveHit,
    dispose(){if(closed)return;closed=true;requestedExpanded=null;for(const h of [...registered])release(h);root.removeFromParent();root.clear();nearById.clear();if(ownsKit)kit.dispose()}
  };
}
