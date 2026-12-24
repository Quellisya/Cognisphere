/**
 * Isolated G0 knowledge-to-place projection. This module owns no real note,
 * permission, evidence or score. Only its trusted caller may deliver verified
 * events or approved IDs. Snapshots are data, never authority to execute.
 */
export const SCHEMA='cognisphere.g0-scale.registry/1';
export const ARCHETYPES=Object.freeze(['arcade','terrace','rotunda']);
export const STYLES=Object.freeze(['jade','copper','slate']);
export const DEFAULT_LAYOUT=Object.freeze({
  originX:0,originZ:0,plotSpacing:24,districtColumns:6,districtRows:4,streetGap:18,maxCell:350
});
export class RegistryError extends Error {
  constructor(code,message=code){super(message);this.name='RegistryError';this.code=code;}
}
const need=(condition,code,message)=>{if(!condition)throw new RegistryError(code,message);};
const object=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const clone=x=>JSON.parse(JSON.stringify(x));
const integer=(value,min,max)=>Number.isSafeInteger(value)&&value>=min&&value<=max;
function str(value,key,max=160){
  need(typeof value==='string'&&value===value.trim()&&value.length>0&&value.length<=max&&!/[\x00-\x1F\x7F]/.test(value),'INVALID_VALUE','Invalid '+key);
  return value;
}
const id=(value,key)=>str(value,key);
const token=(...items)=>JSON.stringify(items);
const cellId=(planetId,u,v)=>'district:'+planetId+':'+u+':'+v;
const buildingId=knowledgeId=>'building:'+knowledgeId;
const deepFreeze=value=>{
  if(value&&typeof value==='object'&&!Object.isFrozen(value)){
    for(const child of Object.values(value))deepFreeze(child);
    Object.freeze(value);
  }
  return value;
};
export function stableSeed(text){
  let result=2166136261;
  for(let i=0;i<text.length;i++){result^=text.charCodeAt(i);result=Math.imul(result,16777619);}
  return result>>>0;
}
function layoutOf(config){
  need(config===undefined||object(config),'INVALID_LAYOUT');
  const l={...DEFAULT_LAYOUT,...config};
  need(Object.keys(l).every(k=>Object.hasOwn(DEFAULT_LAYOUT,k)), 'INVALID_LAYOUT','Unknown layout field');
  for(const k of ['originX','originZ'])need(integer(l[k],-1e6,1e6),'INVALID_LAYOUT',k);
  for(const k of ['districtColumns','districtRows'])need(integer(l[k],2,20),'INVALID_LAYOUT',k);
  need(integer(l.plotSpacing,8,1000)&&integer(l.streetGap,1,1000)&&integer(l.maxCell,1,3000),'INVALID_LAYOUT');
  return Object.freeze(l);
}
function normalizeRecipe(value,defaultArtRevision=1){
  need(object(value)&&integer(value.version,1,65535)&&integer(value.seed,0,0xffffffff),'INVALID_RECIPE');
  // Old snapshots predate this field; they mean the original authored art v1.
  const artRevision=value.artRevision===undefined?defaultArtRevision:value.artRevision;
  need(integer(artRevision,1,2),'UNSUPPORTED_RECIPE','Unsupported art revision');
  const out={version:value.version,artRevision,seed:value.seed,archetype:id(value.archetype,'archetype'),style:id(value.style,'style')};
  if(value.components!==undefined){
    need(object(value.components),'INVALID_RECIPE');
    const entries=Object.entries(value.components);
    need(entries.length<=32&&entries.every(([k,v])=>/^[a-z][a-z0-9_-]{0,47}$/i.test(k)&&integer(v,0,255)),'INVALID_RECIPE','Invalid component overrides');
    out.components=Object.fromEntries(entries.sort(([a],[b])=>a<b?-1:a>b?1:0));
  }
  return out;
}
/** Installed S-C v1 catalog, independent of knowledge semantics. */
export function supportsRecipeV1(recipe){
  return object(recipe)&&recipe.version===1&&integer(recipe.seed,0,0xffffffff)&&
    integer(recipe.artRevision===undefined?1:recipe.artRevision,1,2)&&
    ARCHETYPES.includes(recipe.archetype)&&STYLES.includes(recipe.style)&&
    (recipe.components===undefined||object(recipe.components))&&Object.entries(recipe.components??{}).every(([key,value])=>
      ['window','roof','equipment'].includes(key)&&integer(value,0,2));
}
export function defaultRecipe(row,seed){
  need(row.style===undefined||STYLES.includes(row.style),'INVALID_RECIPE','No installed default style pack');
  const choose=k=>stableSeed(token(seed,k))%3;
  return {version:1,artRevision:2,seed,archetype:ARCHETYPES[choose('shape')],style:row.style??STYLES[choose('style')],components:{
    equipment:choose('equipment'),roof:choose('roof'),window:choose('window')
  }};
}
function strList(value){
  if(value===undefined)return [];
  need(Array.isArray(value)&&value.length<=64,'INVALID_VALUE','Invalid aliases');
  return [...new Set(value.map(v=>str(v,'alias',320)))];
}
function intake(value){
  need(object(value),'INVALID_VALUE','Expected knowledge row');
  const row={
    knowledgeId:id(value.knowledgeId,'knowledgeId'),name:str(value.name,'name',320),
    planetId:id(value.planetId,'planetId'),topicId:id(value.topicId,'topicId'),
    aliases:strList(value.aliases)
  };
  for(const k of ['planetName','topicName','districtName','style'])if(value[k]!==undefined)row[k]=str(value[k],k,k==='districtName'?400:320);
  return row;
}
function asPlot(value){
  need(object(value)&&Number.isSafeInteger(value.x)&&Number.isSafeInteger(value.z),'INVALID_PLOT');
  return {x:value.x,z:value.z};
}
function spiral(index){
  if(index===0)return [0,0];
  const r=Math.ceil((Math.sqrt(index+1)-1)/2),n=(2*r+1)**2-1-index,s=2*r;
  if(n<s)return [r-n,-r];if(n<2*s)return [-r,-r+n-s];
  if(n<3*s)return [-r+n-2*s,r];return [r,r-n+3*s];
}
export function createRegistry(options={}){
  need(object(options),'INVALID_OPTIONS');
  const snapshot=typeof options.snapshot==='string'?JSON.parse(options.snapshot):options.snapshot;
  const recipeFactory=options.recipeFactory??defaultRecipe;
  const acceptGrowthEvent=options.acceptGrowthEvent??(()=>false);
  need(typeof recipeFactory==='function'&&typeof acceptGrowthEvent==='function','INVALID_OPTIONS');
  if(snapshot!==undefined)need(object(snapshot)&&snapshot.schema===SCHEMA&&snapshot.simulated===true,'INVALID_SNAPSHOT','Expected isolated registry snapshot');
  const layout=layoutOf(snapshot?.layout??options.layout);
  if(snapshot&&options.layout)need(token(layout)===token(layoutOf(options.layout)),'LAYOUT_MISMATCH');
  const NX=layout.districtColumns,NZ=layout.districtRows;
  const count=NX*NZ,SX=NX*layout.plotSpacing+layout.streetGap,SZ=NZ*layout.plotSpacing+layout.streetGap;
  const records=new Map(),districtById=new Map(),byPlanet=new Map(),byTopic=new Map(),referencesById=new Map(),refsByKnowledge=new Map();
  const receipts=new Map(),events=new Map(),evidence=new Map(),cursorByPlanet=new Map(),previews=new WeakMap();
  let rev=0,writing=false;
  const direction=[[1,0],[0,1],[-1,0],[0,-1]];
  const keyTopic=(p,t)=>token(p,t);
  const oldAddress=(row)=>({planetId:row.planetId,topicId:row.topicId,districtId:row.districtId,plot:{...row.plot}});
  const addressKey=(a)=>token(a.planetId,a.topicId,a.districtId,a.plot.x,a.plot.z);
  const inBounds=(u,v)=>integer(u,-layout.maxCell,layout.maxCell)&&integer(v,-layout.maxCell,layout.maxCell);
  const bounds=(u,v)=>{const minX=layout.originX+u*SX,minZ=layout.originZ+v*SZ;
    return {minX,maxX:minX+(NX-1)*layout.plotSpacing,minZ,maxZ:minZ+(NZ-1)*layout.plotSpacing};};
  const coord=(d,slot)=>({x:d.bounds.minX+(slot%NX)*layout.plotSpacing,z:d.bounds.minZ+Math.floor(slot/NX)*layout.plotSpacing});
  function cellFor(p,plot){
    const u=Math.floor((plot.x-layout.originX)/SX),v=Math.floor((plot.z-layout.originZ)/SZ),b=bounds(u,v);
    const c=(plot.x-b.minX)/layout.plotSpacing,r=(plot.z-b.minZ)/layout.plotSpacing;
    if(!inBounds(u,v)||!integer(c,0,NX-1)||!integer(r,0,NZ-1))return null;
    return {u,v,districtId:cellId(p,u,v),slot:r*NX+c};
  }
  function makeDistrict(p,t,u,v,label,connection){
    return {districtId:cellId(p,u,v),planetId:p,topicId:t,districtName:label,cell:{u,v},bounds:bounds(u,v),
      ...(connection?{connection}:{}),slots:new Map()};
  }
  const push=(map,k,value)=>{if(!map.has(k))map.set(k,[]);map.get(k).push(value);};
  function install(d){
    need(!districtById.has(d.districtId),'DISTRICT_CONFLICT');
    districtById.set(d.districtId,d);push(byPlanet,d.planetId,d);push(byTopic,keyTopic(d.planetId,d.topicId),d);
  }
  function tx(){
    const created=new Map(),slots=new Map(),pendingTopics=new Map(),cursors=new Map();
    const district=di=>created.get(di)??districtById.get(di);
    const owner=(di,s)=>slots.get(di)?.get(s)??district(di)?.slots.get(s);
    const reserve=(di,s,k,former=false)=>{if(!slots.has(di))slots.set(di,new Map());slots.get(di).set(s,{knowledgeId:k,former});};
    function create(p,t,u,v,label,connection){
      const d=makeDistrict(p,t,u,v,label,connection);
      need(!district(d.districtId),'DISTRICT_CONFLICT');
      created.set(d.districtId,d);push(pendingTopics,keyTopic(p,t),d);return d;
    }
    function freeFirst(p){
      let n=cursors.get(p)??cursorByPlanet.get(p)??0;
      for(;n<(2*layout.maxCell+1)**2;n++){
        const [u,v]=spiral(n);
        if(!district(cellId(p,u,v))){cursors.set(p,n+1);return [u,v];}
      }throw new RegistryError('PLANET_FULL');
    }
    function expand(p,members){
      const origin=members[0].cell;
      let best=null;
      for(const d of members)for(const [du,dv] of direction){
        const u=d.cell.u+du,v=d.cell.v+dv;
        if(!inBounds(u,v)||district(cellId(p,u,v)))continue;
        const distance=(u-origin.u)**2+(v-origin.v)**2;
        if(!best||distance<best.distance)best={u,v,distance,connection:{kind:'edge',fromDistrictId:d.districtId}};
      }
      if(best)return [best.u,best.v,best.connection];
      // A district can become enclosed by older neighborhoods. Shared street
      // corridors reach the next legal land without moving any of them.
      const limit=(4*layout.maxCell+1)**2;
      for(let i=1;i<limit;i++){
        const [du,dv]=spiral(i),u=origin.u+du,v=origin.v+dv;
        if(!inBounds(u,v)||district(cellId(p,u,v)))continue;
        let from=members[0];
        const dist=d=>(u-d.cell.u)**2+(v-d.cell.v)**2;
        for(const d of members)if(dist(d)<dist(from))from=d;
        return [u,v,{kind:'road',fromDistrictId:from.districtId}];
      }
      throw new RegistryError('PLANET_FULL','No valid land across the shared streets');
    }
    function place(row,requested){
      const {planetId:p,topicId:t}=row,k=keyTopic(p,t);
      const members=[...(byTopic.get(k)??[]),...(pendingTopics.get(k)??[])];
      let d,slot;
      if(requested!==undefined){
        const a=cellFor(p,asPlot(requested));need(a,'INVALID_PLOT','Target is not a plot');
        d=district(a.districtId);need(d&&d.topicId===t,'PLOT_WRONG_DISTRICT','Target is not in this topic');
        const standing=owner(a.districtId,a.slot);
        need(!standing||(standing.knowledgeId===row.knowledgeId&&standing.former),'PLOT_OCCUPIED');slot=a.slot;
      }else{
        for(const cand of members){
          if(cand.slots.size+(slots.get(cand.districtId)?.size??0)>=count)continue;
          for(let s=0;s<count;s++)if(!owner(cand.districtId,s)){d=cand;slot=s;break;}
          if(d)break;
        }
        if(!d){
          const [u,v,connection]=members.length?expand(p,members):freeFirst(p);
          const base=row.districtName??row.topicName??row.topicId;
          d=create(p,t,u,v,members.length?base.slice(0,385)+' · '+(members.length+1):base,connection);slot=0;
        }
      }
      reserve(d.districtId,slot,row.knowledgeId);
      return {planetId:p,topicId:t,districtId:d.districtId,districtName:d.districtName,plot:coord(d,slot)};
    }
    function finish(){
      for(const d of created.values())install(d);
      for(const [di,entries] of slots)for(const [s,entry] of entries)districtById.get(di).slots.set(s,entry);
      for(const [p,n] of cursors)cursorByPlanet.set(p,n);
    }
    return {place,finish,reserve};
  }
  function atomic(action){
    need(!writing,'REENTRANT_WRITE');writing=true;
    try{return action();}finally{writing=false;}
  }
  function stampPlan(kind,payload){
    const plan=deepFreeze({kind,baseRevision:rev,...payload});previews.set(plan,plan);return plan;
  }
  function confirmPlan(preview,kind){
    need(object(preview)&&previews.get(preview)===preview&&preview.kind===kind,'UNKNOWN_PREVIEW','Preview is absent, foreign or expired');
    return preview;
  }
  function keyOrThrow(value){return id(value,'idempotencyKey');}
  function replay(key,fingerprint){
    const previous=receipts.get(key);if(!previous)return null;
    need(previous.fingerprint===fingerprint,'IDEMPOTENCY_CONFLICT');
    return clone(previous.receipt);
  }
  function saveReceipt(key,fingerprint,kind,value){
    const receipt={kind,idempotencyKey:key,revision:rev,...value};
    receipts.set(key,deepFreeze({fingerprint,receipt}));return clone(receipt);
  }
  const current=idValue=>{const row=records.get(id(idValue,'knowledgeId'));need(row,'KNOWLEDGE_NOT_FOUND');return row;};
  function mapSlot(where){
    const a=cellFor(where.planetId,where.plot);
    need(a&&a.districtId===where.districtId,'INVALID_PLOT');
    return a;
  }
  function putSlot(where,k,former){
    const a=mapSlot(where),d=districtById.get(a.districtId);
    need(d&&d.topicId===where.topicId,'INVALID_PLOT');
    const occupied=d.slots.get(a.slot);
    need(!occupied||occupied.knowledgeId===k,'PLOT_OCCUPIED');
    d.slots.set(a.slot,{knowledgeId:k,former});
  }
  function previewBatch(rows){
    need(Array.isArray(rows)&&rows.length<=100000,'INVALID_BATCH');
    const unique=new Map();
    for(const raw of rows){
      const row=intake(raw),prev=unique.get(row.knowledgeId);
      if(prev){need(token(prev)===token(row),'DUPLICATE_CONFLICT','Duplicate row has different data');continue;}
      unique.set(row.knowledgeId,row);
    }
    return stampPlan('batch',{rows:[...unique.values()].map(row=>{
      const old=records.get(row.knowledgeId);
      return {...row,status:!old?'new':old.planetId===row.planetId&&old.topicId===row.topicId?'reuse':'conflict'};
    })});
  }
  function commitBatch(preview,{approvedKnowledgeIds,idempotencyKey}={}){return atomic(()=>{
    const plan=confirmPlan(preview,'batch'),key=keyOrThrow(idempotencyKey);
    need(Array.isArray(approvedKnowledgeIds)&&approvedKnowledgeIds.length>0,'APPROVAL_REQUIRED');
    const selected=new Set(approvedKnowledgeIds.map(x=>id(x,'approvedKnowledgeId')));
    const fingerprint=token('batch',plan.baseRevision,plan.rows,[...selected].sort());
    const prev=replay(key,fingerprint);if(prev)return prev;
    need(plan.baseRevision===rev,'STALE_PREVIEW');
    const approved=plan.rows.filter(row=>selected.has(row.knowledgeId));
    need(approved.length===selected.size,'APPROVAL_SCOPE','Selected ID is outside preview');
    need(approved.every(row=>row.status!=='conflict'),'MIGRATION_REQUIRED','Existing identity cannot move by import');
    const t=tx(),added=[],reused=[];
    for(const entry of approved){
      if(entry.status==='reuse'){reused.push(entry.knowledgeId);continue;}
      const {status,style,...row}=entry;
      const address=t.place(row),seed=stableSeed(token(row.planetId,row.knowledgeId));
      const recipe=normalizeRecipe(recipeFactory(deepFreeze({...row,...address,style}),seed),2);
      added.push({...row,...address,buildingId:buildingId(row.knowledgeId),recipe,stage:0,effectiveStage:0,version:1,formerPlots:[]});
    }
    t.finish();for(const row of added)records.set(row.knowledgeId,deepFreeze(row));
    // A reuse-only batch records an authorization but remains layout-read-only.
    rev++;return saveReceipt(key,fingerprint,'batch',{created:added.map(r=>r.knowledgeId),reused});
  });}
  function previewMigration(knowledgeId,target){
    const row=current(knowledgeId);need(object(target),'INVALID_TARGET');
    const planetId=target.planetId===undefined?row.planetId:id(target.planetId,'planetId');
    const topicId=target.topicId===undefined?row.topicId:id(target.topicId,'topicId');
    need(planetId!==row.planetId||topicId!==row.topicId||target.plot!==undefined,'SAME_ADDRESS');
    const labels={};
    for(const k of ['planetName','topicName','districtName'])if(target[k]!==undefined)labels[k]=str(target[k],k,k==='districtName'?400:320);
    const request={knowledgeId:row.knowledgeId,planetId,topicId,...labels};
    if(planetId===row.planetId&&request.planetName===undefined&&row.planetName!==undefined)request.planetName=row.planetName;
    if(planetId===row.planetId&&topicId===row.topicId&&request.topicName===undefined&&row.topicName!==undefined)request.topicName=row.topicName;
    const reserved=tx().place(request,target.plot);
    return stampPlan('migration',{knowledgeId:row.knowledgeId,from:oldAddress(row),to:reserved,request,
      requestedPlot:target.plot===undefined?null:asPlot(target.plot),sourceVersion:row.version});
  }
  function commitMigration(preview,{approved,idempotencyKey}={}){return atomic(()=>{
    const plan=confirmPlan(preview,'migration'),key=keyOrThrow(idempotencyKey);
    need(approved===true,'APPROVAL_REQUIRED');
    const fingerprint=token('migration',plan.baseRevision,plan.knowledgeId,plan.from,plan.to,plan.request,plan.requestedPlot);
    const prev=replay(key,fingerprint);if(prev)return prev;
    need(plan.baseRevision===rev,'STALE_PREVIEW');const row=current(plan.knowledgeId);
    need(row.version===plan.sourceVersion,'STALE_PREVIEW');
    const t=tx(),next=t.place(plan.request,plan.requestedPlot??undefined);
    need(token(next)===token(plan.to),'STALE_PREVIEW');
    t.finish();putSlot(plan.from,row.knowledgeId,true);
    const {planetName,topicName,...base}=row;
    const {planetName:pn,topicName:tn}=plan.request;
    const formerPlots=[...row.formerPlots.filter(where=>addressKey(where)!==addressKey(next)),plan.from];
    records.set(row.knowledgeId,deepFreeze({...base,...next,...(pn?{planetName:pn}:{}),...(tn?{topicName:tn}:{}),version:row.version+1,formerPlots}));
    rev++;return saveReceipt(key,fingerprint,'migration',{knowledgeId:row.knowledgeId,from:plan.from,to:next,
      ...(planetName?{sourcePlanetName:planetName}:{}),...(topicName?{sourceTopicName:topicName}:{})});
  });}
  function previewRecipe(knowledgeId,proposed){return atomic(()=>{
    const row=current(knowledgeId);
    need(supportsRecipeV1(row.recipe),'UNSUPPORTED_RECIPE','Archived recipe needs its original installed pack before editing');
    need(object(proposed)&&Object.keys(proposed).length>0&&Object.keys(proposed).every(k=>
      ['version','artRevision','seed','archetype','style','components'].includes(k)),'INVALID_RECIPE','Expected explicit recipe fields only');
    for(const key of Object.keys(proposed))need(proposed[key]!==undefined,'INVALID_RECIPE','Undefined recipe field');
    if(proposed.version!==undefined)
      need(proposed.version===row.recipe.version,'UNSUPPORTED_RECIPE','Recipe version migrations need an installed migration path');
    if(proposed.components!==undefined)need(object(proposed.components),'INVALID_RECIPE','Component patch must be an object');
    const candidate=normalizeRecipe({...row.recipe,...proposed,...(proposed.components===undefined?{}:{
      components:{...row.recipe.components,...proposed.components}
    })});
    need(supportsRecipeV1(candidate),'UNSUPPORTED_RECIPE','Recipe uses an unavailable version, shape, material or component');
    need(token(row.recipe)!==token(candidate),'UNCHANGED_RECIPE');
    return stampPlan('recipe',{knowledgeId:row.knowledgeId,sourceVersion:row.version,from:clone(row.recipe),to:candidate});
  });}
  function commitRecipe(preview,{approved,idempotencyKey}={}){return atomic(()=>{
    const plan=confirmPlan(preview,'recipe'),key=keyOrThrow(idempotencyKey);
    need(approved===true,'APPROVAL_REQUIRED');
    const fingerprint=token('recipe',plan.baseRevision,plan.knowledgeId,plan.sourceVersion,plan.from,plan.to);
    const prev=replay(key,fingerprint);if(prev)return prev;
    need(plan.baseRevision===rev,'STALE_PREVIEW');
    const row=current(plan.knowledgeId);
    need(row.version===plan.sourceVersion&&token(row.recipe)===token(plan.from),'STALE_PREVIEW');
    const recipe=normalizeRecipe(plan.to);
    need(recipe.version===row.recipe.version&&supportsRecipeV1(row.recipe)&&supportsRecipeV1(recipe),'UNSUPPORTED_RECIPE');
    records.set(row.knowledgeId,deepFreeze({...row,recipe,version:row.version+1}));
    rev++;return saveReceipt(key,fingerprint,'recipe',{knowledgeId:row.knowledgeId,from:plan.from,to:recipe});
  });}
  function previewUndo(idempotencyKey){
    const key=keyOrThrow(idempotencyKey),entry=receipts.get(key)?.receipt;
    need(entry&&['batch','migration','recipe'].includes(entry.kind),'NOT_REVERSIBLE');
    need(entry.revision===rev,'UNDO_CONFLICT','Changes after this commit must be reviewed separately');
    need(entry.kind!=='batch'||entry.created.length>0,'NOT_REVERSIBLE');
    if(entry.kind==='recipe'){
      const row=current(entry.knowledgeId),prior=normalizeRecipe(entry.from),replaced=normalizeRecipe(entry.to);
      need(supportsRecipeV1(prior)&&supportsRecipeV1(replaced)&&token(row.recipe)===token(replaced),'UNDO_CONFLICT');
      return stampPlan('undo',{sourceKey:key,knowledgeId:row.knowledgeId,from:replaced,to:prior,sourceVersion:row.version});
    }
    return stampPlan('undo',{sourceKey:key});
  }
  function commitUndo(preview,{approved,idempotencyKey}={}){return atomic(()=>{
    const plan=confirmPlan(preview,'undo'),key=keyOrThrow(idempotencyKey);
    need(approved===true,'APPROVAL_REQUIRED');
    const fingerprint=token('undo',plan.baseRevision,plan.sourceKey);
    const prev=replay(key,fingerprint);if(prev)return prev;
    need(plan.baseRevision===rev,'STALE_PREVIEW');
    const src=receipts.get(plan.sourceKey).receipt;
    need(src.revision===rev,'UNDO_CONFLICT');
    if(src.kind==='batch'){
      for(const k of src.created){
        const row=current(k);
        need(row.version===1&&row.stage===0&&!refsByKnowledge.has(k),'UNDO_CONFLICT');
      }
      for(const k of src.created){const a=mapSlot(records.get(k));districtById.get(a.districtId).slots.delete(a.slot);records.delete(k);}
    }else if(src.kind==='recipe'){
      const row=current(src.knowledgeId),prior=normalizeRecipe(src.from),replaced=normalizeRecipe(src.to);
      need(prior.version===replaced.version&&supportsRecipeV1(prior)&&supportsRecipeV1(replaced)&&
        token(row.recipe)===token(replaced)&&row.version===plan.sourceVersion,'UNDO_CONFLICT','The current recipe is not the approved replacement');
      // Reinstating the previous persisted value is not a catalog upgrade.
      records.set(row.knowledgeId,deepFreeze({...row,recipe:prior,version:row.version+1}));
    }else{
      const row=current(src.knowledgeId),previous=src.from,fromKey=addressKey(previous);
      const fromDistrict=districtById.get(previous.districtId),a=mapSlot(previous);
      const reserved=fromDistrict?.slots.get(a.slot);
      need(addressKey(row)===addressKey(src.to)&&row.formerPlots.some(v=>addressKey(v)===fromKey)&&
        reserved?.former&&reserved.knowledgeId===row.knowledgeId,'UNDO_CONFLICT','The old parcel is not the confirmed former address');
      putSlot(row,row.knowledgeId,true);putSlot(previous,row.knowledgeId,false);
      const formerPlots=row.formerPlots.filter(v=>addressKey(v)!==fromKey);
      formerPlots.push(oldAddress(row));
      const {planetName,topicName,...base}=row;
      records.set(row.knowledgeId,deepFreeze({...base,...previous,districtName:fromDistrict.districtName,
        ...(src.sourcePlanetName?{planetName:src.sourcePlanetName}:{}),...(src.sourceTopicName?{topicName:src.sourceTopicName}:{}),
        formerPlots,version:row.version+1}));
    }
    rev++;return saveReceipt(key,fingerprint,'undo',{sourceKey:plan.sourceKey});
  });}
  function rename(knowledgeId,name,{expectedVersion}={}){return atomic(()=>{
    const row=current(knowledgeId),label=str(name,'name',320);
    if(expectedVersion!==undefined)need(expectedVersion===row.version,'STALE_RECORD');
    if(row.name===label)return clone(row);
    const next={...row,name:label,version:row.version+1};
    records.set(row.knowledgeId,deepFreeze(next));rev++;return clone(next);
  });}
  function normalizeReference(value,knowledgeId){
    need(object(value),'INVALID_REFERENCE');
    return {referenceId:id(value.referenceId,'referenceId'),knowledgeId,
      fromPlanetId:id(value.fromPlanetId,'fromPlanetId'),fromTopicId:id(value.fromTopicId,'fromTopicId')};
  }
  function addReference(knowledgeId,value,{approved}={}){return atomic(()=>{
    current(knowledgeId);need(approved===true,'APPROVAL_REQUIRED');
    const ref=normalizeReference(value,knowledgeId),old=referencesById.get(ref.referenceId);
    if(old){need(token(old)===token(ref),'REFERENCE_CONFLICT');return clone(old);}
    referencesById.set(ref.referenceId,deepFreeze(ref));push(refsByKnowledge,knowledgeId,ref);rev++;return clone(ref);
  });}
  function normalizeEvent(value){
    need(object(value)&&integer(value.stage,0,4)&&['verification','correction'].includes(value.kind),'INVALID_GROWTH_EVENT');
    return {eventId:id(value.eventId,'eventId'),knowledgeId:id(value.knowledgeId,'knowledgeId'),
      evidenceId:id(value.evidenceId,'evidenceId'),kind:value.kind,stage:value.stage};
  }
  function applyGrowthEvent(value){return atomic(()=>{
    const event=normalizeEvent(value),row=current(event.knowledgeId),prev=events.get(event.eventId);
    if(prev){need(token(prev)===token(event),'EVENT_CONFLICT');return clone(row);}
    const evidenceKey=token(event.knowledgeId,event.evidenceId,event.kind),old=evidence.get(evidenceKey);
    if(old){need(old.stage===event.stage,'EVIDENCE_CONFLICT');return clone(row);}
    need(acceptGrowthEvent(deepFreeze(clone(event)))===true,'UNVERIFIED_GROWTH','Only an authorized evidence projection can drive growth');
    if(event.kind==='verification'){
      need(event.stage>=1&&event.stage>=row.effectiveStage,'INVALID_GROWTH_EVENT','Use an authorized correction to downgrade');
      if(row.stage===0)need(event.stage===1,'FIRST_VERIFICATION_REQUIRED');
    }else need(row.stage>0&&event.stage<=row.effectiveStage,'INVALID_GROWTH_EVENT','Correction cannot create or advance a building');
    const next={...row,stage:Math.max(row.stage,event.stage),effectiveStage:event.stage,version:row.version+1};
    records.set(row.knowledgeId,deepFreeze(next));
    events.set(event.eventId,deepFreeze(event));evidence.set(evidenceKey,event);rev++;return clone(next);
  });}
  function districtList({planetId,topicId}={}){
    const rows=planetId===undefined?[...districtById.values()]:topicId===undefined?byPlanet.get(planetId)??[]:byTopic.get(keyTopic(planetId,topicId))??[];
    return rows.filter(d=>topicId===undefined||d.topicId===topicId).map(({slots,...d})=>({
      ...clone(d),buildingCount:[...slots.values()].filter(x=>!x.former).length
    }));
  }
  function list({planetId,topicId,districtId}={}){
    if(planetId===undefined&&topicId===undefined&&districtId===undefined)return [...records.values()].map(clone);
    const dirs=districtId!==undefined?[districtById.get(districtId)].filter(Boolean):
      planetId===undefined?[...districtById.values()]:
        topicId===undefined?byPlanet.get(planetId)??[]:byTopic.get(keyTopic(planetId,topicId))??[];
    const out=[];
    for(const d of dirs){
      if((planetId!==undefined&&d.planetId!==planetId)||(topicId!==undefined&&d.topicId!==topicId))continue;
      for(const entry of d.slots.values())if(!entry.former)out.push(clone(records.get(entry.knowledgeId)));
    }
    return out;
  }
  function resolvePlot(planetId,plot){
    const a=cellFor(id(planetId,'planetId'),asPlot(plot));
    const slot=a&&districtById.get(a.districtId)?.slots.get(a.slot);if(!slot)return null;
    const row=records.get(slot.knowledgeId);
    return {knowledgeId:slot.knowledgeId,former:slot.former,buildingId:row.buildingId,districtId:a.districtId,
      current:oldAddress(row)};
  }
  function serialize(){
    return clone({schema:SCHEMA,simulated:true,layout,revision:rev,records:[...records.values()],
      districts:[...districtById.values()].map(({slots,...d})=>d),references:[...referencesById.values()],
      events:[...events.values()],receipts:[...receipts.values()]});
  }
  if(snapshot){
    for(const key of ['records','districts','references','events','receipts'])
      need(Array.isArray(snapshot[key])&&snapshot[key].length<=1e6,'INVALID_SNAPSHOT',key);
    need(integer(snapshot.revision,0,Number.MAX_SAFE_INTEGER-1),'INVALID_SNAPSHOT','revision');rev=snapshot.revision;
    for(const raw of snapshot.districts){
      need(object(raw)&&object(raw.cell)&&inBounds(raw.cell.u,raw.cell.v),'INVALID_SNAPSHOT');
      let connection;
      if(raw.connection!==undefined){
        need(object(raw.connection)&&['edge','road'].includes(raw.connection.kind),'INVALID_SNAPSHOT');
        const from=districtById.get(raw.connection.fromDistrictId);
        need(from&&from.planetId===raw.planetId&&from.topicId===raw.topicId,'INVALID_SNAPSHOT');
        if(raw.connection.kind==='edge')need(Math.abs(from.cell.u-raw.cell.u)+Math.abs(from.cell.v-raw.cell.v)===1,'INVALID_SNAPSHOT');
        connection={kind:raw.connection.kind,fromDistrictId:from.districtId};
      }
      const d=makeDistrict(id(raw.planetId,'planetId'),id(raw.topicId,'topicId'),raw.cell.u,raw.cell.v,str(raw.districtName,'districtName',400),connection);
      need(d.districtId===raw.districtId&&token(d.bounds)===token(raw.bounds),'INVALID_SNAPSHOT');install(d);
    }
    for(const raw of snapshot.records){
      const row=intake(raw),di=id(raw.districtId,'districtId');need(!records.has(row.knowledgeId),'DUPLICATE_KNOWLEDGE');
      const d=districtById.get(di);need(d&&d.districtName===raw.districtName,'INVALID_SNAPSHOT');
      need(raw.buildingId===buildingId(row.knowledgeId)&&integer(raw.version,1,rev+1)&&
        integer(raw.stage,0,4)&&integer(raw.effectiveStage,0,raw.stage)&&Array.isArray(raw.formerPlots),'INVALID_SNAPSHOT');
      const plot=asPlot(raw.plot),formerPlots=raw.formerPlots.map(a=>{
        need(object(a),'INVALID_SNAPSHOT');return {planetId:id(a.planetId,'planetId'),topicId:id(a.topicId,'topicId'),
          districtId:id(a.districtId,'districtId'),plot:asPlot(a.plot)};
      });
      const priorKeys=formerPlots.map(a=>token(a.districtId,a.plot.x,a.plot.z));
      need(new Set(priorKeys).size===priorKeys.length&&!priorKeys.includes(token(di,plot.x,plot.z)),'INVALID_SNAPSHOT');
      const recipe=normalizeRecipe(raw.recipe);
      records.set(row.knowledgeId,deepFreeze({...row,districtId:di,districtName:d.districtName,plot,formerPlots,recipe,
        buildingId:raw.buildingId,version:raw.version,stage:raw.stage,effectiveStage:raw.effectiveStage}));
      for(const a of formerPlots)putSlot(a,row.knowledgeId,true);
      putSlot(records.get(row.knowledgeId),row.knowledgeId,false);
    }
    for(const raw of snapshot.references){
      const k=current(raw.knowledgeId).knowledgeId,ref=normalizeReference(raw,k);
      need(!referencesById.has(ref.referenceId),'INVALID_SNAPSHOT');
      referencesById.set(ref.referenceId,deepFreeze(ref));push(refsByKnowledge,k,ref);
    }
    const visual=new Map();
    for(const raw of snapshot.events){
      const e=normalizeEvent(raw);current(e.knowledgeId);
      const k=token(e.knowledgeId,e.evidenceId,e.kind),old=visual.get(e.knowledgeId)??{stage:0,effectiveStage:0};
      need(!events.has(e.eventId)&&!evidence.has(k),'INVALID_SNAPSHOT');
      if(e.kind==='verification')need(e.stage>=1&&e.stage>=old.effectiveStage&&(old.stage>0||e.stage===1),'INVALID_SNAPSHOT');
      else need(old.stage>0&&e.stage<=old.effectiveStage,'INVALID_SNAPSHOT');
      visual.set(e.knowledgeId,{stage:Math.max(e.stage,old.stage),effectiveStage:e.stage});
      events.set(e.eventId,deepFreeze(e));evidence.set(k,e);
    }
    for(const row of records.values()){
      const expected=visual.get(row.knowledgeId)??{stage:0,effectiveStage:0};
      need(row.stage===expected.stage&&row.effectiveStage===expected.effectiveStage,'INVALID_SNAPSHOT','Growth projection does not match evidence ledger');
    }
    const seenRevision=new Set();
    for(const raw of snapshot.receipts){
      need(object(raw)&&typeof raw.fingerprint==='string'&&object(raw.receipt),'INVALID_SNAPSHOT');
      const restored=clone(raw),r=restored.receipt,k=keyOrThrow(r.idempotencyKey);
      need(!receipts.has(k)&&['batch','migration','recipe','undo'].includes(r.kind)&&integer(r.revision,1,rev)&&!seenRevision.has(r.revision),'INVALID_SNAPSHOT');
      if(r.kind==='batch'){
        need(Array.isArray(r.created)&&Array.isArray(r.reused),'INVALID_SNAPSHOT');
        for(const k of [...r.created,...r.reused])id(k,'knowledgeId');
      }else if(r.kind==='migration'){
        id(r.knowledgeId,'knowledgeId');mapSlot(r.from);mapSlot(r.to);
      }else if(r.kind==='recipe'){
        id(r.knowledgeId,'knowledgeId');
        const from=normalizeRecipe(r.from),to=normalizeRecipe(r.to);
        need(from.version===to.version&&supportsRecipeV1(from)&&supportsRecipeV1(to)&&token(from)!==token(to),'INVALID_SNAPSHOT','Invalid persisted recipe change');
        // The original audit fingerprint stays opaque, but recoverable receipt
        // values and the current recipe both acquire the same explicit legacy revision.
        r.from=from;r.to=to;
      }else id(r.sourceKey,'sourceKey');
      seenRevision.add(r.revision);receipts.set(k,deepFreeze(restored));
    }
  }
  return Object.freeze({schema:SCHEMA,simulated:true,layout,get revision(){return rev;},
    get size(){return records.size;},get:knowledgeId=>records.has(knowledgeId)?clone(records.get(knowledgeId)):null,
    list,districts:districtList,resolvePlot,serialize,previewBatch,commitBatch,rename,
    previewMigration,commitMigration,previewRecipe,commitRecipe,previewUndo,commitUndo,
    getReceipt:key=>receipts.has(key)?clone(receipts.get(key).receipt):null,
    addReference,references:knowledgeId=>clone(refsByKnowledge.get(knowledgeId)??[]),applyGrowthEvent});
}

/** Synthetic loads live solely in this isolated harness. Derive names, not theories. */
export function syntheticRecords(n,{planetIds=['G0S:planet-1','G0S:planet-2','G0S:planet-3'],
    topics=['系统结构','程序与数据','存储与缓存','虚拟化','并发','网络'],prefix='G0S'}={}){
  need(integer(n,0,100000)&&Array.isArray(planetIds)&&planetIds.length>0&&Array.isArray(topics)&&topics.length>0,'INVALID_FIXTURE');
  id(prefix,'prefix');const pp=planetIds.map(p=>id(p,'planetId')),tt=topics.map(t=>str(t,'topicName'));
  need(new Set(pp).size===pp.length&&new Set(tt).size===tt.length,'INVALID_FIXTURE');
  return Array.from({length:n},(_,i)=>{
    const seq=i+1;
    const p=pp.length===1?0:seq%10<6?0:1+Math.floor(i/10)%(pp.length-1);
    const t=Math.floor(i/5)%tt.length;
    return {knowledgeId:prefix+':k'+seq,name:tt[t]+'条目 '+seq,aliases:['概念 '+seq],
      planetId:pp[p],planetName:'验收星球 '+(p+1),topicId:prefix+':topic-'+(t+1),topicName:tt[t]};
  });
}
export function fixtureRegistry(n,{layout,recipeFactory,staged=false,...fixture}={}){
  let authorized=null;
  const registry=createRegistry({layout,recipeFactory,acceptGrowthEvent:e=>authorized===token(e)});
  const rows=syntheticRecords(n,fixture);
  if(rows.length){
    registry.commitBatch(registry.previewBatch(rows),{approvedKnowledgeIds:rows.map(r=>r.knowledgeId),idempotencyKey:'synthetic-fixture'});
    if(staged)for(let i=0;i<rows.length;i++){
      if(i%7===0)continue;
      const knowledgeId=rows[i].knowledgeId,first={eventId:'fixture:first:'+i,knowledgeId,evidenceId:'fixture:first-evidence:'+i,kind:'verification',stage:1};
      authorized=token(first);registry.applyGrowthEvent(first);
      if(i%4>0){
        const next={eventId:'fixture:advance:'+i,knowledgeId,evidenceId:'fixture:advance-evidence:'+i,kind:'verification',stage:1+i%4};
        authorized=token(next);registry.applyGrowthEvent(next);
      }
    }
  }
  authorized=null;return registry;
}

