import {createKnowledgeIndex,getTodayQueue} from './knowledge-index.mjs';

const PAGE=12, VIEWS=new Set(['search','today','index']);
let serial=0;
const clock=()=>globalThis.performance?.now?.()??Date.now();
const actionOk=value=>value!==false&&value?.ok!==false;
const safeText=(value,len=12000)=>typeof value==='string'?value.slice(0,len):'';
const humanCount=value=>new Intl.NumberFormat('zh-CN').format(value);
const humanDate=value=>new Intl.DateTimeFormat('zh-CN',{month:'short',day:'numeric'}).format(value);

export function mountLearning({
 host, records=[], tasks=[], at, getContent, getActivePlanet, onOpen, onClose, onLocate, onInteraction, keyboard=true
}={}) {
 if(!host?.ownerDocument)throw new TypeError('Learning host must be an Element');
 const doc=host.ownerDocument, win=doc.defaultView, uid='g0-learning-'+(++serial);
 const index=createKnowledgeIndex(),state={shown:false,mode:'search',origin:'search',knowledgeId:null,queue:[],cursor:0,revealed:false,notice:'',locating:false,activePlanet:''};
 const scopes={search:{query:'',planetId:'',topicId:'',districtId:'',page:1},index:{query:'',planetId:'',topicId:'',districtId:'',page:1}};
 let taskRows=Array.from(tasks??[]), todayPage=1, taskCache=null,taskVersion=0, indexTimer=0, searchTimer=0, builds=[],paintingAt=-Infinity,pumpError='';
 let destroyed=false, focusBefore=null,snapshot=null,viewToken=0, locateToken=0, done=false, current={}, latest=null, targetError='', pageRenders=0;
 const receipts={loads:0,steps:0,opened:0,closed:0,located:0,locateFailures:0,lastSearchMs:null,searchP95Ms:null,lastReadableMs:null,firstReviewMs:null,hookErrors:[]};
 const searchSamples=[];let indexSlices=0,indexCpuMs=0,indexSliceMaxMs=0,indexReadyMs=null;
 let interactionSerial=0,searchInteraction=null,contentInteraction=null;
 const initial=clock();

 const el=(tag,cls,text)=>{const n=doc.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=String(text);return n;};
 const button=(text,fn,{cls='',disabled=false,name='',action=''}={})=>{
  const b=el('button',cls,text);b.type='button';b.disabled=disabled;if(name)b.setAttribute('aria-label',name);if(action)b.dataset.g0Action=action;
  b.addEventListener('click',fn);return b;
 };
 const overlay=el('section','g0-learning');overlay.hidden=true;overlay.tabIndex=-1;overlay.setAttribute('role','dialog');overlay.setAttribute('aria-modal','true');overlay.setAttribute('aria-labelledby',uid+'-title');
 const shell=el('div','g0l-shell');
 const head=el('header','g0l-header'),brand=el('div','g0l-brand'),tag=el('p','g0l-kicker','知穹 / 知识工作台'),headline=el('h2','','轻量学习');headline.id=uid+'-title';
 brand.append(tag,headline);head.append(brand,button('关闭',()=>close(),{cls:'g0l-close',name:'关闭轻量学习',action:'close'}));
 const tabs=el('nav','g0l-tabs');tabs.setAttribute('aria-label','学习入口');
 const tabDefs=[['search','全局搜索'],['today','今日复习'],['index','星球知识索引']];
 const tabButtons=new Map(tabDefs.map(([id,label])=>[id,button(label,()=>setView(id,{focus:true}),{action:id})]));
 for(const b of tabButtons.values())tabs.append(b);
 const surface=el('div','g0l-surface'),notice=el('p','g0l-notice');
 notice.setAttribute('role','status');notice.hidden=true;
 const foot=el('p','g0l-foot','G0 隔离合成资料 · 不写入正式知识库 · 复习预览不发放奖励');
 shell.append(head,tabs,notice,surface,foot);overlay.append(shell);host.append(overlay);

 function hooked(fn,...args){
  try{return fn?.(...args);}catch(e){receipts.hookErrors.push(String(e?.message??e));return undefined;}
 }
 function interaction(kind,event,details={}){
  const marker={id:++interactionSerial,kind,event:event??null,start:clock(),details};
  hooked(onInteraction,kind,'start',marker.event,{id:marker.id,...details});
  return marker;
 }
 function finish(marker,phase='committed',extra={}){
  if(!marker)return;
  hooked(onInteraction,marker.kind,phase,marker.event,{id:marker.id,elapsedMs:clock()-marker.start,...marker.details,...extra});
 }
 function cancelInteractions(){
  finish(searchInteraction,'cancelled');searchInteraction=null;
  finish(contentInteraction,'cancelled');contentInteraction=null;
 }
 function setNotice(value=''){
  state.notice=value;notice.textContent=value;notice.hidden=!value;
 }
 function activePlanet(){
  const id=hooked(getActivePlanet)??state.activePlanet;
  return typeof id==='string'?id:'';
 }
 function today(){
  const v=taskVersion,r=index.describe().revision,now=typeof at==='function'?at():at??Date.now(),minute=Math.floor(now/60000);
  if(!taskCache||taskCache.v!==v||taskCache.r!==r||taskCache.minute!==minute)taskCache={v,r,minute,queue:getTodayQueue(taskRows,index,{at:now})};
  return taskCache.queue;
 }
 function targetFocus(value){
  try{value?.focus?.({preventScroll:true});}catch{value?.focus?.();}
 }
 function currentHeading(){return current.input??surface.querySelector('[data-g0-focus]')??overlay;}
 function updateTabs(){
  for(const [name,b] of tabButtons)b.setAttribute('aria-pressed',String(state.mode===name));
 }
 function setView(newMode,{focus=false,useActive=true}={}){
  if(!VIEWS.has(newMode))return false;
  ++viewToken;cancelInteractions();
  state.mode=newMode;state.origin=newMode;state.knowledgeId=null;state.queue=[];state.cursor=0;state.revealed=false;latest=null;targetError='';setNotice();
  if(newMode==='index'&&useActive){
   const id=activePlanet();
   if(id&&scopes.index.planetId!==id){Object.assign(scopes.index,{planetId:id,topicId:'',districtId:'',page:1});}
  }
  draw();
  if(focus)targetFocus(currentHeading());
  return true;
 }
 function show(){
  if(state.shown)return;
  ++locateToken;
  focusBefore=doc.activeElement;snapshot=hooked(onOpen);state.shown=true;receipts.opened++;
  overlay.hidden=false;
 }
 function open(newMode='search'){
  if(destroyed||!VIEWS.has(newMode))return false;
  show();return setView(newMode,{focus:true});
 }
 function close({reason='close'}={}){
  if(!state.shown)return false;
  ++viewToken; ++locateToken;cancelInteractions();
  if(searchTimer)win.clearTimeout(searchTimer);searchTimer=0;
  state.shown=false;receipts.closed++;overlay.hidden=true;
  const prior=snapshot,takeFocus=focusBefore;
  snapshot=null;focusBefore=null;
  hooked(onClose,prior,{reason});
  if(reason!=='locate'&&reason!=='destroy'&&takeFocus?.isConnected)targetFocus(takeFocus);
  return true;
 }
 function keydown(e){
  if(destroyed)return;
  if(state.shown){
   if(e.key==='Escape') {e.preventDefault();e.stopImmediatePropagation();close({reason:'escape'});return;}
   if(e.key==='Tab'){
    const focusables=Array.from(overlay.querySelectorAll('button:not([disabled]),input:not([disabled]),select:not([disabled]),a[href]')).filter(x=>x.getClientRects().length);
    const first=focusables[0],last=focusables.at(-1),focus=doc.activeElement;
    if(!first){e.preventDefault();targetFocus(overlay);}
    else if(e.shiftKey&&(focus===first||!focusables.includes(focus))){e.preventDefault();targetFocus(last);}
    else if(!e.shiftKey&&(focus===last||!focusables.includes(focus))){e.preventDefault();targetFocus(first);}
   }
   return;
  }
  if(keyboard&&(e.ctrlKey||e.metaKey)&&!e.altKey&&!e.shiftKey&&e.key.toLowerCase()==='k'&&!e.isComposing&&
   !e.target?.matches?.('input,textarea,select,[contenteditable=true]')){
   e.preventDefault();e.stopImmediatePropagation();open('search');
  }
 }
 win.addEventListener('keydown',keydown,true);
 function restrictFocus(event){
  if(state.shown&&!overlay.contains(event.target))targetFocus(currentHeading());
 }
 doc.addEventListener('focusin',restrictFocus);
 function paragraph(text,cls=''){return el('p',cls,text);}
 function caption(tagName,text){
  const h=el(tagName,'g0l-focus',text);h.tabIndex=-1;h.dataset.g0Focus='';return h;
 }
 function appendSelect(parent,key,label,change){
  const lab=el('label','g0l-filter',label),select=el('select');select.dataset.g0Field=key;lab.append(select);parent.append(lab);
  select.addEventListener('change',()=>change(select.value));return select;
 }
 function optionsInto(select,rows,value,empty){
  const fragment=doc.createDocumentFragment();
  const first=el('option','',empty);first.value='';fragment.append(first);
  for(const row of rows){
   const o=el('option','',row.label+' ('+humanCount(row.count)+')');o.value=row.id;fragment.append(o);
  }
  if(value&&!rows.some(r=>r.id===value)){const pending=el('option','',value+'（索引中或无记录）');pending.value=value;fragment.append(pending);}
  select.replaceChildren(fragment);select.value=value;
 }
 function updateOptions(){
  if(!current.planet)return;
  const scope=scopes[state.mode],facets=index.facets(scope);
  optionsInto(current.planet,facets.planets,scope.planetId,'全部星球');
  optionsInto(current.topic,facets.topics,scope.topicId,'全部主题');
  optionsInto(current.district,facets.districts,scope.districtId,'全部街区');
 }
 function scheduleResults(event){
  finish(searchInteraction,'cancelled');searchInteraction=interaction('search',event);
  if(searchTimer)win.clearTimeout(searchTimer);
  searchTimer=win.setTimeout(()=>{searchTimer=0;if(state.shown&&current.result)renderMatches();},35);
 }
 function listControls(){
  const mode=state.mode,scope=scopes[mode],pane=el('div','g0l-search'),filters=el('div','g0l-filters');
  const label=el('label','g0l-filter g0l-query','按知识名、别名或 ID 搜索');
  const input=el('input');input.type='search';input.value=scope.query;input.placeholder='例如：虚拟内存、cache、TLB';input.autocomplete='off';input.maxLength=160;input.dataset.g0Field='query';label.append(input);pane.append(label);
  input.addEventListener('input',e=>{scope.query=input.value;scope.page=1;if(!e.isComposing)scheduleResults(e);});
  input.addEventListener('compositionend',e=>{scope.query=input.value;scope.page=1;scheduleResults(e);});
  input.addEventListener('keydown',e=>{
   if(e.key==='Enter'&&!e.isComposing){e.preventDefault();if(searchTimer)win.clearTimeout(searchTimer);
    searchTimer=0;renderMatches();if(current.items?.[0])openKnowledge(current.items[0].knowledgeId,e);}
  });
  const planet=appendSelect(filters,'planet','星球',v=>{Object.assign(scope,{planetId:v,topicId:'',districtId:'',page:1});updateOptions();renderMatches();});
  const topic=appendSelect(filters,'topic','主题',v=>{Object.assign(scope,{topicId:v,districtId:'',page:1});updateOptions();renderMatches();});
  const district=appendSelect(filters,'district','街区',v=>{Object.assign(scope,{districtId:v,page:1});renderMatches();});
  pane.append(filters);
  if(mode==='index'){
   const currentPlanet=button('当前星球',()=>{
    const id=activePlanet();if(!id){setNotice('现在没有选中的星球，请从筛选器选择。');return;}
    Object.assign(scope,{planetId:id,topicId:'',districtId:'',page:1});setNotice();updateOptions();renderMatches();
   },{action:'active-planet'});
   const all=button('清除范围',()=>{Object.assign(scope,{planetId:'',topicId:'',districtId:'',page:1});setNotice();updateOptions();renderMatches();},{action:'all-planets'});
   const small=el('div','g0l-row-actions');small.append(currentPlanet,all);pane.append(small);
  }
  const status=paragraph('','g0l-status'),result=el('div','g0l-results');
  status.setAttribute('aria-live','polite');pane.append(status,result);surface.replaceChildren(pane);
  current={input,planet,topic,district,status,result};
  updateOptions();renderMatches();
 }
 function navPage(currentPage,pages,turn){
  const p=el('div','g0l-pages'),status=paragraph('第 '+currentPage+' / '+pages+' 页','g0l-page-number');
  p.append(button('上一页',()=>turn(currentPage-1),{disabled:currentPage<=1,action:'previous-page'}),status,
   button('下一页',()=>turn(currentPage+1),{disabled:currentPage>=pages,action:'next-page'}));
  return p;
 }
 function entryRow(r,{review=false}={}){
  const item=el('li','g0l-item');item.dataset.knowledgeId=r.knowledgeId;
  const info=el('div','g0l-item-info'),meta=[r.planetName,r.topicName,r.districtName].filter(Boolean).filter((v,i,a)=>a.indexOf(v)===i).join(' / ');
  info.append(el('h3','',r.name),paragraph(meta||'隔离工作区','g0l-meta'));
  if(r.aliases.length)info.append(paragraph('别名：'+r.aliases.join('、'),'g0l-alias'));
  if(r.indexOnly)info.append(paragraph('索引样本 · 无建筑投影','g0l-badge'));
  else if(r.stage===0||r.stage==='pending'||r.stage==='unbuilt')info.append(paragraph('待建地块','g0l-badge'));
  const actions=el('div','g0l-row-actions');
  actions.append(button('阅读',e=>openKnowledge(r.knowledgeId,e),{name:'阅读 '+r.name,action:'read'}),button('复习',e=>startReview([r.knowledgeId],e),{name:'复习 '+r.name,action:'review',cls:review?'g0l-primary':''}));
  if(onLocate&&r.canLocate)actions.append(button('定位建筑',()=>locate(r),{name:'定位建筑 '+r.name,action:'locate'}));
  item.append(info,actions);
  return item;
 }
 function renderMatches(){
  if(!current.result||!scopes[state.mode])return;
  const scope=scopes[state.mode],t=clock(),data=index.search({...scope,pageSize:PAGE});
  const ms=clock()-t;receipts.lastSearchMs=ms;searchSamples.push(ms);if(searchSamples.length>100)searchSamples.shift();
  const sorted=searchSamples.slice().sort((a,b)=>a-b);receipts.searchP95Ms=sorted[Math.max(0,Math.ceil(sorted.length*.95)-1)];
  state.mode==='search'?scopes.search.page=data.page:scopes.index.page=data.page;
  current.items=data.items;
  const count=index.describe();
  current.status.textContent=humanCount(data.total)+' 条结果 · '+humanCount(count.records)+' 条知识已索引'+(done?'':'（仍在建立索引）');
  if(pumpError)current.status.textContent+='；索引异常：'+pumpError;
  const list=el('ul','g0l-list');
  data.items.forEach(r=>list.append(entryRow(r)));
  current.result.replaceChildren(data.items.length?list:paragraph(done?'没有匹配的知识。':'正在建立本地索引，请稍候。','g0l-empty'));
  if(data.pages>1)current.result.append(navPage(data.page,data.pages,p=>{scope.page=p;renderMatches();targetFocus(current.result.querySelector('button:not([disabled])'));}));
  pageRenders++;
  finish(searchInteraction,'committed',{results:data.total,indexed:count.records});searchInteraction=null;
 }
 function drawToday(){
  const plans=today(),pane=el('div','g0l-search'),header=el('div','g0l-today-head');
  const max=Math.max(1,Math.ceil(plans.length/PAGE));todayPage=Math.max(1,Math.min(todayPage,max));
  header.append(caption('h3','今日到期'),paragraph(humanCount(plans.length)+' 项 · 同一知识只出现一次，仅显示活跃目标的到期任务。','g0l-status'));
  header.append(button('开始今日复习',e=>startReview(plans.map(p=>p.knowledgeId),e),{cls:'g0l-primary',action:'start-today',disabled:!plans.length}));
  pane.append(header);
  if(!plans.length)pane.append(paragraph(done?'目前没有到期的复习任务。':'正在读取本地复习索引。','g0l-empty'));
  else{
   const list=el('ul','g0l-list');
   for(const plan of plans.slice((todayPage-1)*PAGE,todayPage*PAGE)){
    const r=index.get(plan.knowledgeId);if(!r)continue;
    const row=entryRow(r,{review:true});row.querySelector('.g0l-item-info').append(paragraph(humanDate(plan.dueAt)+'到期'+(plan.activeTargets.length>1?' · 关联 '+plan.activeTargets.length+' 个活跃目标':''),'g0l-badge'));list.append(row);
   }
   pane.append(list);
   if(max>1)pane.append(navPage(todayPage,max,p=>{todayPage=p;drawToday();targetFocus(currentHeading());}));
  }
  surface.replaceChildren(pane);current={};
 }
 function contentRequest(knowledgeId,marker){
  finish(contentInteraction,'cancelled');contentInteraction=marker;
  ++viewToken; const token=viewToken,start=clock(),r=index.get(knowledgeId);
  latest=null;targetError='';
  if(!r){targetError='该知识不存在或不在本地授权范围。';draw();finish(marker,'cancelled');contentInteraction=null;return;}
  const settle=(value,error='')=>{
   if(token!==viewToken||destroyed||!state.shown)return;
   targetError=error;
   latest={title:r.name,summary:r.summary,source:r.source,...(value&&typeof value==='object'?value:{})};
   fillContent();
   // This receipt marks the committed DOM, not a browser paint or visibility check.
   const committedMs=clock()-(marker?.start??start);
   receipts.loads++;
   if(state.mode==='read')receipts.lastReadableMs=committedMs;
   if(marker?.kind==='review-first')receipts.firstReviewMs=committedMs;
   finish(marker,'committed',{contentError:error||null});contentInteraction=null;
  };
  let v;
  try{v=getContent?.(r.knowledgeId,r);}catch(e){settle(null,'本地资料读取失败；仍可查看知识索引。');return;}
  if(v&&typeof v.then==='function')Promise.resolve(v).then(x=>settle(x),()=>settle(null,'本地资料读取失败；仍可查看知识索引。'));
  else settle(v);
 }
 function goOrigin(){return setView(state.origin,{focus:true,useActive:false});}
 function detailFrame(){
  const r=index.get(state.knowledgeId),pane=el('div','g0l-detail'),head=el('div','g0l-detail-head'),heading=caption('h3',r?.name??'知识未找到'),actions=el('div','g0l-row-actions');
  pane.dataset.knowledgeId=state.knowledgeId??'';
  const back=button('返回'+(state.origin==='today'?'今日复习':state.origin==='index'?'星球索引':'搜索结果'),goOrigin,{action:'back'});
  head.append(back,heading);
  head.append(paragraph([r?.planetName,r?.topicName,r?.districtName].filter(Boolean).filter((v,i,a)=>a.indexOf(v)===i).join(' / '),'g0l-meta'));
  if(r?.indexOnly)head.append(paragraph('十万索引样本 · 本条无建筑投影','g0l-badge'));
  if(state.mode==='read'&&r){
   actions.append(button('开始复习',e=>startReview([r.knowledgeId],e),{action:'start-single',cls:'g0l-primary'}));
   if(onLocate&&r.canLocate)actions.append(button('定位建筑',()=>locate(r),{action:'locate'}));
   head.append(actions);
  }
  if(state.mode==='review')head.append(paragraph('复习预览 '+(state.cursor+1)+' / '+state.queue.length+' · 只浏览，不写入掌握度','g0l-badge'));
  const slot=el('div','g0l-article');pane.append(head,slot);
  if(state.mode==='review'){
   const next=button(state.cursor+1<state.queue.length?'下一项':'结束本次预览',nextReview,{cls:'g0l-primary',action:'next-review'});
   const nav=el('div','g0l-review-actions');
   nav.append(button('上一项',e=>moveReview(state.cursor-1,e),{disabled:state.cursor<=0,action:'previous-review'}),next);pane.append(nav);
  }
  surface.replaceChildren(pane);current={slot,heading};
  fillContent();
 }
 function fillContent(){
  const slot=current.slot;
  if(!slot||!['read','review'].includes(state.mode))return;
  const r=index.get(state.knowledgeId);
  if(!latest){
   slot.replaceChildren(paragraph(targetError||'载入本地资料…','g0l-status'));return;
  }
  slot.replaceChildren();
  if(targetError)slot.append(paragraph(targetError,'g0l-status'));
  const {summary,source,prompt,reference,personalNotes,aiNotes}=latest;
  if(state.mode==='review'){
   const card=el('article','g0l-review-card'),q=safeText(prompt)||'先回忆「'+r.name+'」的概念，再查看本地资料。';
   card.append(el('h4','','先回忆'),paragraph(q,'g0l-copy'));
   if(state.revealed){
    card.append(el('h4','','参考内容'),paragraph(safeText(reference)||safeText(summary)||'没有附带参考内容；可返回索引或继续下一项。','g0l-copy'));
   }else card.append(button('查看参考内容',()=>{state.revealed=true;fillContent();targetFocus(overlay.querySelector('[data-g0-action=next-review]'));},{action:'reveal'}));
   slot.append(card);
  }else{
   slot.append(el('h4','','条目摘要'),paragraph(safeText(summary)||'未附内容。可返回索引查看其他条目。','g0l-copy'));
   for(const [rows,label] of [[personalNotes,'本地笔记'],[aiNotes,'AI 笔记']])if(Array.isArray(rows)&&rows.length){
    const group=el('section','g0l-notes');group.append(el('h4','',label));
    for(const note of rows.slice(0,24)){
     const article=el('article','g0l-note');
     article.append(el('h5','',safeText(note?.title,160)||label),paragraph(safeText(note?.body),'g0l-copy'));
     if(note?.source)article.append(paragraph(safeText(note.source,240),'g0l-meta'));group.append(article);
    }
    slot.append(group);
   }
  }
  if(source)slot.append(paragraph(safeText(source,240),'g0l-source'));
 }
 function drawComplete(){
  const pane=el('div','g0l-detail g0l-complete');
  pane.append(caption('h3','本次复习预览已结束'),paragraph('预览队列共 '+state.queue.length+' 项。学习证据、知识成长与奖励均未更改。'),
   button('返回'+(state.origin==='today'?'今日复习':state.origin==='index'?'星球索引':'搜索结果'),goOrigin,{cls:'g0l-primary',action:'back'}));
  surface.replaceChildren(pane);current={};
 }
 function draw(){
  if(!state.shown||destroyed)return;
  updateTabs();
  if(state.mode==='today')drawToday();
  else if(VIEWS.has(state.mode))listControls();
  else if(state.mode==='complete')drawComplete();
  else detailFrame();
 }
 function openKnowledge(knowledgeId,event){
  if(destroyed)return false;
  if(!index.get(knowledgeId))return false;
  if(!state.shown)show();
  if(VIEWS.has(state.mode))state.origin=state.mode;
  const marker=interaction('read',event,{knowledgeId});
  state.mode='read';state.knowledgeId=knowledgeId;state.revealed=false;latest=null;targetError='';setNotice();draw();contentRequest(knowledgeId,marker);
  targetFocus(currentHeading());return true;
 }
 function startReview(ids,event){
  const queue=[...new Set(ids)].filter(id=>index.get(id));
  if(!queue.length||destroyed)return false;
  if(!state.shown)show();
  if(VIEWS.has(state.mode))state.origin=state.mode;
  const marker=interaction('review-first',event,{knowledgeId:queue[0]});
  state.mode='review';state.queue=queue;state.cursor=0;state.revealed=false;state.knowledgeId=queue[0];
  latest=null;targetError='';setNotice();draw();contentRequest(state.knowledgeId,marker);targetFocus(currentHeading());return true;
 }
 function moveReview(i,event){
  if(state.mode!=='review'||i<0||i>=state.queue.length)return false;
  state.cursor=i;state.revealed=false;state.knowledgeId=state.queue[i];receipts.steps++;
  const marker=interaction('review-step',event,{knowledgeId:state.knowledgeId,cursor:i});
  latest=null;targetError='';draw();contentRequest(state.knowledgeId,marker);targetFocus(currentHeading());return true;
 }
 function nextReview(event){
  if(state.cursor+1<state.queue.length)return moveReview(state.cursor+1,event);
  ++viewToken;cancelInteractions();state.mode='complete';draw();targetFocus(currentHeading());return true;
 }
 async function locate(r){
  if(state.locating||!r.canLocate||!onLocate)return false;
  const ret=VIEWS.has(state.mode)?state.mode:state.origin,fromDetail=state.mode==='read',knowledgeId=r.knowledgeId;
  state.locating=true;close({reason:'locate'});const token=locateToken;
  let ok=false;
  try{ok=actionOk(await onLocate(r));}catch{}
  state.locating=false;
  if(ok){receipts.located++;return true;}
  receipts.locateFailures++;
  if(!destroyed&&!state.shown&&token===locateToken){
   show();setView(ret,{focus:!fromDetail,useActive:false});
   if(fromDetail)openKnowledge(knowledgeId);
   setNotice('暂时不能定位这栋建筑。你仍可阅读和复习。');
  }
  return false;
 }
 function setActivePlanet(planetId){state.activePlanet=typeof planetId==='string'?planetId:'';}
 function setTasks(next){taskRows=Array.from(next??[]);taskVersion++;if(state.shown&&state.mode==='today')drawToday();}
 function renderWhileBuilding(force=false){
  if(!state.shown||destroyed||(!force&&clock()-paintingAt<140))return;
  paintingAt=clock();
  if(state.mode==='today')drawToday();
  else if(current.result){updateOptions();renderMatches();}
 }
 // A bounded CPU slice lets search/reading be opened while remaining index-only data is assembled.
 let readyResolve;
 const ready=new Promise(resolve=>{readyResolve=resolve;});
 function pump(){
  indexTimer=0;if(destroyed)return;
  const started=clock(),deadline=started+7;
  let ops=0;
  while(builds.length&&ops<1400&&(ops%32!==0||clock()<deadline)){
   const batch=builds[0];
   try{
    const item=batch.iterator.next();
    if(item.done){builds.shift();batch.resolve({done:true,...index.describe()});continue;}
    index.add(item.value);ops++;
   }catch(e){
    builds.shift();pumpError=safeText(String(e?.message??e),160);batch.resolve({done:false,error:pumpError,...index.describe()});
   }
  }
  const slice=clock()-started;indexSlices++;indexCpuMs+=slice;indexSliceMaxMs=Math.max(indexSliceMaxMs,slice);
  if(!builds.length){done=true;indexReadyMs=clock()-initial;readyResolve({done:!pumpError,...index.describe()});}
  renderWhileBuilding(done);
  if(builds.length)indexTimer=win.setTimeout(pump,0);
 }
 function addRecords(source){
  if(destroyed)return Promise.resolve({done:false,cancelled:true,...index.describe()});
  if(!source||typeof source[Symbol.iterator]!=='function')throw new TypeError('Knowledge records must be iterable');
  done=false;
  const p=new Promise(resolve=>builds.push({iterator:source[Symbol.iterator](),resolve}));
  if(!indexTimer)indexTimer=win.setTimeout(pump,0);
  return p;
 }
 function describe(){
  return {syntheticPreview:true,persistentWrites:0,renderIndependent:true,shown:state.shown,view:state.mode,knowledgeId:state.knowledgeId,
   index:{...index.describe(),done,error:pumpError},queue:{today:today().map(p=>p.knowledgeId),sessionSize:state.queue.length,cursor:state.cursor},
   framesRequested:0,pageRenders,uptimeMs:clock()-initial,indexTiming:{slices:indexSlices,cpuMs:indexCpuMs,maxSliceMs:indexSliceMaxMs,readySinceMountMs:indexReadyMs},...receipts,hookErrors:receipts.hookErrors.slice()};
 }
 function destroy(){
  if(destroyed)return;
  close({reason:'destroy'});destroyed=true; ++viewToken;
  if(indexTimer)win.clearTimeout(indexTimer);if(searchTimer)win.clearTimeout(searchTimer);
  for(const b of builds){b.iterator.return?.();b.resolve({done:false,cancelled:true,...index.describe()});}
  builds=[];readyResolve({done:false,cancelled:true,...index.describe()});
  win.removeEventListener('keydown',keydown,true);doc.removeEventListener('focusin',restrictFocus);
  overlay.remove();
 }
 addRecords(records);
 return Object.freeze({open,close,openKnowledge,startReview,setActivePlanet,setTasks,addRecords,get:index.get,describe,destroy,ready});
}
