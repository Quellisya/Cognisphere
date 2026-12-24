// G0 S-E: scoped read-only index. No renderer, store or network dependency.
const normalize = value => String(value??'').normalize('NFKC').toLowerCase().replace(/\s+/g,' ').trim();
const clean = (value,limit=160) => typeof value==='string' ? value.trim().slice(0,limit) : '';
const safeKey = x => clean(x,240);
const ordinal = (x,y) => x<y?-1:x>y?1:0;
const number = (x,fallback) => Number.isFinite(Number(x)) ? Math.trunc(Number(x)) : fallback;
const labelSort = (a,b) => a.label.localeCompare(b.label,'zh-CN') || ordinal(a.id,b.id);
const EMPTY = Object.freeze([]);

export function normalizeSearchRecord(raw) {
 if(!raw || raw.access==='denied' || raw.deleted===true || raw.archived===true || raw.status==='archived' || raw.status==='candidate' || raw.formal===false) return null;
 const knowledgeId=safeKey(raw.knowledgeId??raw.id), name=clean(raw.name??raw.title);
 if(!knowledgeId||!name) return null;
 const aliases=Object.freeze([...new Set((Array.isArray(raw.aliases)?raw.aliases:EMPTY).slice(0,12).map(v=>clean(v,120)).filter(Boolean))]);
 const planetId=safeKey(raw.planetId),topicId=safeKey(raw.topicId),districtId=safeKey(raw.districtId);
 const hasPlot=raw.plot&&Number.isFinite(raw.plot.x)&&Number.isFinite(raw.plot.z);
 // Position and building ID are taken from the same authorized record, never inferred from its label.
 const plot=hasPlot?Object.freeze({x:raw.plot.x,z:raw.plot.z}):null, buildingId=safeKey(raw.buildingId??raw.projectionId??raw.structureId);
 const indexOnly=raw.indexOnly===true, canLocate=!indexOnly&&raw.canLocate!==false&&!!(plot||buildingId);
 return Object.freeze({knowledgeId,name,aliases,planetId,planetName:clean(raw.planetName??raw.planetLabel)||planetId,
  topicId,topicName:clean(raw.topicName??raw.topicLabel)||topicId,
  districtId,districtName:clean(raw.districtName??raw.districtLabel)||districtId,
  plot,buildingId,canLocate,indexOnly,synthetic:raw.synthetic===true,stage:raw.stage??null,
  // These optional strings are for a read-only adapter if the host does not supply a content resolver.
  summary:clean(raw.summary??raw.definition,1800), source:clean(raw.source,220)});
}

function rankMatch(entry,q,tokens) {
 if(!q) return 0;
 const {id,title,aliases}=entry;
 if(id===q || title===q)return 0;
 for(const a of aliases)if(a===q)return 1;
 if(title.startsWith(q))return 2;
 for(const a of aliases)if(a.startsWith(q))return 3;
 if(title.includes(q)||id.includes(q))return 4;
 for(const a of aliases)if(a.includes(q))return 5;
 if(tokens.length>1&&tokens.every(t=>title.includes(t)||id.includes(t)||aliases.some(a=>a.includes(t))))return 5;
 return -1;
}
function collect(scope, map, key, label) {
 if(!key)return;
 let item=map.get(key);
 if(!item) {item={id:key,label,list:[]};map.set(key,item);}
 item.list.push(scope);
}

export function createKnowledgeIndex(rows=EMPTY) {
 const all=[],byId=new Map(),planets=new Map(),topics=new Map(),districts=new Map();
 const byPlanetTopics=new Map(),byPlanetDistricts=new Map(),byTopicDistricts=new Map(),byPlanetTopicDistricts=new Map();
 let nMapped=0,nOnly=0,ignored=0,duplicate=0,revision=0;
 function scoped(map,key) {
  let m=map.get(key); if(!m){m=new Map();map.set(key,m);}return m;
 }
 function add(raw){
  const r=normalizeSearchRecord(raw);
  if(!r){ignored++;return false;}
  if(byId.has(r.knowledgeId)){duplicate++;return false;}
  const entry={record:r,id:normalize(r.knowledgeId),title:normalize(r.name),aliases:r.aliases.map(normalize)};
  byId.set(r.knowledgeId,entry); all.push(entry);
  collect(entry,planets,r.planetId,r.planetName);collect(entry,topics,r.topicId,r.topicName);collect(entry,districts,r.districtId,r.districtName);
  if(r.planetId&&r.topicId)collect(entry,scoped(byPlanetTopics,r.planetId),r.topicId,r.topicName);
  if(r.planetId&&r.districtId)collect(entry,scoped(byPlanetDistricts,r.planetId),r.districtId,r.districtName);
  if(r.topicId&&r.districtId){
   collect(entry,scoped(byTopicDistricts,r.topicId),r.districtId,r.districtName);
   if(r.planetId)collect(entry,scoped(scoped(byPlanetTopicDistricts,r.planetId),r.topicId),r.districtId,r.districtName);
  }
  nMapped+=Number(r.canLocate);nOnly+=Number(r.indexOnly);
  revision++;
  return true;
 }
 for(const row of rows)add(row);
 function facets({planetId='',topicId=''}={}) {
  const freezeOptions = map=> map ? Array.from(map.values(),v=>({id:v.id,label:v.label,count:v.list.length})).sort(labelSort) : [];
  const dBase=planetId&&topicId ? byPlanetTopicDistricts.get(planetId)?.get(topicId) :
   planetId ? byPlanetDistricts.get(planetId) : topicId ? byTopicDistricts.get(topicId) : districts;
  return {planets:freezeOptions(planets),topics:freezeOptions(planetId?byPlanetTopics.get(planetId):topics),districts:freezeOptions(dBase)};
 }
 function search({query='',planetId='',topicId='',districtId='',page=1,pageSize=12,mappedOnly=false}={}) {
  const q=normalize(String(query).slice(0,160)),tokens=q.split(' ').filter(Boolean).slice(0,12);
  const size=Math.min(50,Math.max(1,number(pageSize,12))), requested=Math.max(1,number(page,1));
  const checks=[[planets,planetId,'planetId'],[topics,topicId,'topicId'],[districts,districtId,'districtId']].filter(x=>x[1]);
  let source=all;
  for(const [map,key] of checks){
   const bucket=map.get(key)?.list??EMPTY;
   if(bucket.length<source.length)source=bucket;
  }
  // Always check all dimensions: different planets may use the same topic ID.
  const pass=r=>(!mappedOnly||r.canLocate)&&(!planetId||r.planetId===planetId)&&(!topicId||r.topicId===topicId)&&(!districtId||r.districtId===districtId);
  if(!q&&!mappedOnly&&checks.length<=1){
   const pages=Math.max(1,Math.ceil(source.length/size)),current=Math.min(requested,pages),offset=(current-1)*size;
   return {items:source.slice(offset,offset+size).map(x=>x.record),total:source.length,page:current,pageSize:size,pages};
  }
  // Each candidate is ranked once; bytes are cheap and never create an unbounded result DOM.
  const counts=[0,0,0,0,0,0],ranks=new Uint8Array(source.length);let total=0;
  for(let i=0;i<source.length;i++){
   const e=source[i];if(!pass(e.record))continue;
   const rank=rankMatch(e,q,tokens);
   if(rank>=0){ranks[i]=rank+1;counts[rank]++;total++;}
  }
  const pages=Math.max(1,Math.ceil(total/size)),current=Math.min(requested,pages),offset=(current-1)*size;
  let prefix=0;
  const needed=counts.map(count=>{const before=prefix;prefix+=count;return [Math.max(0,offset-before),Math.min(count,offset+size-before)];});
  const hits=counts.map(()=>[]),seen=[0,0,0,0,0,0];
  let remaining=Math.min(size,total-offset);
  for(let i=0;i<source.length&&remaining;i++){
   const rank=ranks[i]-1;
   if(rank>=0){
    const [lo,hi]=needed[rank],pos=seen[rank]++;
    if(pos>=lo&&pos<hi){hits[rank].push(source[i].record);remaining--;}
   }
  }  return {items:hits.flat(),total,page:current,pageSize:size,pages};
 }
 return Object.freeze({add,get:id=>byId.get(safeKey(id))?.record??null, facets,search,
  describe:()=>({records:all.length,mapped:nMapped,indexOnly:nOnly,ignored,duplicates:duplicate,revision})});
}

// Today is an input from a learning service, not a claim of mastery. The preview only reads it.
export function getTodayQueue(tasks,index,{at=Date.now(),limit=10000}={}){
 if(!tasks||typeof tasks[Symbol.iterator]!=='function')return [];
 const now=Number(at);
 if(!Number.isFinite(now))return [];
 const first=new Map();
 for(const task of tasks){
  const id=safeKey(task?.knowledgeId),taskId=safeKey(task?.taskId??task?.id),due=task?.dueAt instanceof Date?task.dueAt.valueOf():typeof task?.dueAt==='string'?Date.parse(task.dueAt):task?.dueAt;
  if(!id||!taskId||!Number.isFinite(due)||due>now||task.targetStatus!=='active'||(task.status!=null&&task.status!=='pending')||
    task.cancelled===true||task.complete===true||task.access==='denied'||!index.get(id))continue;
  const old=first.get(id);
  if(!old)first.set(id,{knowledgeId:id,taskId,dueAt:due,activeTargets:task.targetId?[safeKey(task.targetId)]:[]});
  else{
   if(due<old.dueAt||(due===old.dueAt&&taskId<old.taskId)){old.dueAt=due;old.taskId=taskId;}
   const target=safeKey(task.targetId);
   if(target&&!old.activeTargets.includes(target))old.activeTargets.push(target);
  }
 }
 return Array.from(first.values()).sort((a,b)=>a.dueAt-b.dueAt||ordinal(a.knowledgeId,b.knowledgeId))
  .slice(0,limit).map(x=>Object.freeze({...x,activeTargets:Object.freeze(x.activeTargets)}));
}
