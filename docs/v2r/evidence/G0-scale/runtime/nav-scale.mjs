/* Presentation-only navigation. Retain actual visits, not guessed parents.
 * No graph mutation, notes persistence, external I/O, model calls or auto-routing. */
const LAYERS=new Set(['universe','galaxy','orbit','surface','building','knowledge','reading','note','focus','relations','projection','core','guide','workbench']);
const MAX_DEPTH=96,MAX_AUDIT=320,MAX_JSON_DEPTH=24,MAX_STRING=30000;
const UNSAFE=new Set(['__proto__','constructor','prototype']);
const stable=(v,label)=>{
  if(typeof v!=='string'||!v||v.length>160||/[\u0000-\u001f\u007f]/.test(v))throw Error('invalid navigation '+label);
  return v;
};
function copy(value,depth=0,seen=new Set()){
  if(depth>MAX_JSON_DEPTH)throw Error('navigation frame too deeply nested');
  if(value===null||typeof value==='boolean')return value;
  if(typeof value==='string'){if(value.length>MAX_STRING)throw Error('navigation string too long');return value;}
  if(typeof value==='number'){if(!Number.isFinite(value))throw Error('nonfinite camera/filter input');return value;}
  if(!value||typeof value!=='object'||seen.has(value))throw Error('navigation frame must be acyclic inert JSON');
  seen.add(value);
  try{
    const props=Object.getOwnPropertyDescriptors(value);
    if(Array.isArray(value)){
      if(value.length>16000)throw Error('navigation array too long');
      const result=[];
      for(let i=0;i<value.length;i++){
        const d=props[i];if(!d||!Object.hasOwn(d,'value'))throw Error('navigation array must be dense data');
        result.push(copy(d.value,depth+1,seen));
      }
      return result;
    }
    if(![Object.prototype,null].includes(Object.getPrototypeOf(value)))throw Error('navigation values must be plain JSON, not renderer objects');
    const result={};
    for(const [key,d] of Object.entries(props)){
      if(UNSAFE.has(key)||!Object.hasOwn(d,'value'))throw Error('unsupported navigation frame property: '+key);
      if(d.enumerable)result[key]=copy(d.value,depth+1,seen);
    }
    return result;
  } finally {seen.delete(value);}
}
function normalizeView(v,workspaceId){
  const out=copy(v);
  if(!out||Array.isArray(out)||typeof out!=='object'||!LAYERS.has(out.layer))throw Error('unknown navigation layer');
  if(Object.hasOwn(out,'workspaceId')&&out.workspaceId!==workspaceId)throw Error('navigation cannot cross workspace scope');
  if(Object.hasOwn(out,'entityId')&&out.entityId!==null)stable(out.entityId,'entity id');
  return {...out,workspaceId};
}
const summary=f=>({
  entryId:f.entryId,layer:f.view.layer,entityId:f.view.entityId??null,
  via:f.via,fromEntryId:f.fromEntryId,
});

/* Replacement within the current visit writes its camera/filter/editor state
 * before crossing to another view. An explicitly visited destination always gets
 * a new entryId even when the same entity was already visited elsewhere. */
export function createNavigation({workspaceId,initial,deepLink=false}={}){
  const owner=stable(workspaceId,'workspace id'),root=normalizeView(initial,owner);
  if(typeof deepLink!=='boolean')throw Error('invalid cold-start marker');
  let seq=0,event=0;
  const entries=[{entryId:'v1',fromEntryId:null,via:deepLink?'cold-link':'boot',view:root}],events=[];
  seq=1;
  function active(){return entries.at(-1);}
  function eventOf(kind,from,to,causeId){
    events.push({seq:++event,kind,causeId,from:from?summary(from):null,to:to?summary(to):null,depth:entries.length-1});
    if(events.length>MAX_AUDIT)events.shift();
  }
  eventOf('arrive',null,active(),deepLink?'cold-start':'start-workbench');
  function current(){return copy(active().view);}
  function describe(){
    return {workspaceId:owner,current:current(),entryId:active().entryId,trail:entries.map(summary),
      canBack:entries.length>1,historyDepth:entries.length-1,hasActualOrigin:active().fromEntryId!==null,
      coldStart:deepLink&&entries.length===1,events:copy(events)};
  }
  function snapshot(){return {...describe(),entries:entries.map(f=>({...summary(f),view:copy(f.view)}))};}
  function replace(patch,{expectEntryId}={}){
    const f=active();
    if(expectEntryId!==undefined&&expectEntryId!==f.entryId)return null;
    const data=copy(patch);
    if(!data||Array.isArray(data)||typeof data!=='object')throw Error('invalid navigation presentation patch');
    if(Object.hasOwn(data,'layer')&&data.layer!==f.view.layer)throw Error('changing layer requires a visit');
    if(Object.hasOwn(data,'entityId')&&data.entityId!==(f.view.entityId??null))throw Error('changing entity requires a visit');
    const next=normalizeView({...f.view,...data},owner);f.view=next;
    return current();
  }
  function enter(v,{causeId,expectEntryId}={}){
    const from=active();
    if(expectEntryId!==undefined&&expectEntryId!==from.entryId)return null;
    const cause=stable(causeId,'visit cause'),view=normalizeView(v,owner);
    if(entries.length>=MAX_DEPTH)throw Error('navigation history is full; return to a visited level');
    const to={entryId:'v'+(++seq),fromEntryId:from.entryId,via:cause,view};
    entries.push(to);eventOf('enter',from,to,cause);
    return current();
  }
  // Explicit replacement inside an already-open scale inspection visit: preserves the
  // original back checkpoint; logs the actual retarget rather than a fictitious return.
  function retargetSurface(view,{causeId,expectEntryId}={}){
    const from=active();
    if(entries.length===1||from.view.layer!=='surface'||(expectEntryId!==undefined&&from.entryId!==expectEntryId))return null;
    const next=normalizeView(view,owner);
    if(next.layer!=='surface')throw Error('scale retarget must stay in the surface inspection layer');
    const to={...from,view:next};
    entries[entries.length-1]=to;
    eventOf('retarget',from,to,stable(causeId,'retarget cause'));
    return current();
  }
  function goTo(entryId,{causeId='breadcrumb',expectEntryId}={}){
    const from=active();
    if(expectEntryId!==undefined&&expectEntryId!==from.entryId)return null;
    const i=entries.findIndex(f=>f.entryId===entryId);
    if(i<0||i===entries.length-1)return null;
    const cause=stable(causeId,'return cause');
    entries.length=i+1;eventOf('return',from,active(),cause);
    return current();
  }
  function back({causeId='back',expectEntryId}={}){
    return entries.length>1?goTo(entries.at(-2).entryId,{causeId,expectEntryId}):null;
  }
  function escape(closeTop=()=>false){
    if(typeof closeTop!=='function')throw Error('invalid overlay callback');
    if(closeTop()===true)return {kind:'overlay',view:current()};
    const view=back({causeId:'escape'});
    return view?{kind:'return',view}:{kind:'none',view:null};
  }
  function historyReceipt(){return {workspaceId:owner,trail:entries.map(summary),events:copy(events),canBack:entries.length>1};}
  return {current,describe,snapshot,replace,enter,retargetSurface,goTo,back,escape,historyReceipt};
}

/* Resolve exactly the stable ID; do not infer a prior location or go to a
 * near-match when the link is stale. Permission/visibility must be explicit.
 * The two suggested links below are destinations, not breadcrumbs. */
export function resolveDeepLink({workspaceId,noteId,lookup}={}){
  stable(workspaceId,'workspace id');stable(noteId,'note id');
  if(typeof lookup!=='function')throw Error('stable note lookup required');
  const x=lookup(noteId);
  const workbench={layer:'workbench',workspaceId,entityId:null};
  if(!x||x.id!==noteId||x.workspaceId!==workspaceId||x.visible!==true||x.deleted===true){
    return {status:'unavailable',noteId,returnAvailable:false,destinations:[workbench]};
  }
  const building=typeof x.buildingId==='string'&&x.buildingAccess===true?
    {layer:'building',workspaceId,entityId:stable(x.buildingId,'building id')}:null;
  return {status:'ready',noteId,returnAvailable:false,navigation:createNavigation({
    workspaceId,deepLink:true,initial:{layer:'note',entityId:noteId,projection:null,readOnly:true},
  }),destinations:building?[building,workbench]:[workbench]};
}

