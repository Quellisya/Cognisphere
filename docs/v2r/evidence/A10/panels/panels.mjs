import {NOTE_LIMIT} from './notes.mjs';
export {DEMO_KNOWLEDGE, DEMO_NOTES, demoBuilding, createSyntheticNoteSession} from './notes.mjs';

const MODES=['hidden','tools','detail','knowledge','reading','cold-note'];
const PROJECTIONS=[['map','星图'],['tree','结构树'],['network','关系网'],['list','列表']];
const LAYERS=[['formal','正式知识航道','实线 · 方向'],['free','自由跃迁','虚线 · 临时'],['study','学习路线','点划线 · 序号']];
const DEFAULT_GOALS=Object.freeze([{id:'exam-review',title:'机器学习期末复习'}]);
const string=(x,max=200)=>typeof x==='string'?x.slice(0,max):'';
const number=(x,max=1000000)=>Number.isFinite(x)?Math.max(0,Math.min(max,Math.floor(x))):0;
const seq=(x,max=30)=>Array.isArray(x)?x.slice(0,max):[];
const freeze=Object.freeze;
const bool=(x,def)=>typeof x==='boolean'?x:def;

function normaliseNote(n) {
  if(!n || !['personal','ai'].includes(n.kind) || !string(n.id) || n.access==='denied' || n.deleted===true)return null;
  return {id:string(n.id),title:string(n.title)||'未命名笔记',kind:n.kind,body:string(n.body,NOTE_LIMIT),
    buildingId:string(n.buildingId),version:number(n.version),source:string(n.source),
    isReference:n.isReference===true,links:seq(n.links).filter(x=>x&&string(x.noteId)).map(x=>({noteId:string(x.noteId),title:string(x.title)||'相关笔记'}))};
}

export function normalisePanelView(v={}) {
  if(!v || typeof v!=='object')v={};
  const b=v.building, notes=seq(b?.notes).map(normaliseNote).filter(Boolean);
  const building=b&&string(b.id)?{id:string(b.id),title:string(b.title)||'知识建筑',label:string(b.label),
    definition:string(b.definition,2000),status:string(b.status),notes,
    relations:seq(b.relations).filter(x=>x&&string(x.id)&&string(x.targetId)).map(x=>({id:string(x.id),
        targetId:string(x.targetId),title:string(x.title)||string(x.targetId),type:string(x.type),status:string(x.status)||'unknown'}))
  }:null;
  const mode=MODES.includes(v.mode)?v.mode:'hidden';
  const noteId=string(v.noteId)||string(v.note?.id);
  const note=(noteId ? (v.note?.id===noteId?normaliseNote(v.note):notes.find(n=>n.id===noteId)) : null)??null;
  const historyDepth=mode==='cold-note'?0:number(v.historyDepth);
  const canEdit=mode==='reading' && !!note && note.kind==='personal' && v.editable===true;
  const draft=v.draft && note && v.draft.noteId===note.id && canEdit ? {
    noteId:note.id,value:string(v.draft.value,NOTE_LIMIT),
    selectionStart:number(v.draft.selectionStart,NOTE_LIMIT),selectionEnd:number(v.draft.selectionEnd,NOTE_LIMIT),
    scrollTop:number(v.draft.scrollTop),expectedVersion:number(v.draft.expectedVersion)||note.version
  }:null;
  const activeNode=v.holoNode&&string(v.holoNode.id)?{id:string(v.holoNode.id),title:string(v.holoNode.title),
    description:string(v.holoNode.description,1800),noteId:string(v.holoNode.noteId)}:null;
  const focus=v.focus&&string(v.focus.id)?{id:string(v.focus.id),title:string(v.focus.title)||'备考聚焦'}:null;
  const layerVisibility=Object.fromEntries(LAYERS.map(([id])=>[id,bool(v.layerVisibility?.[id],id==='formal')]));
  const goals=seq(v.goals??DEFAULT_GOALS,12).filter(g=>g&&string(g.id)).map(g=>({id:string(g.id),title:string(g.title)||'学习目标'}));
  return {mode,building,noteId,note,historyDepth,canEdit,draft,editing:canEdit&&(v.editing===true||!!draft),
    holoNode:activeNode,projection:PROJECTIONS.some(([id])=>id===v.projection)?v.projection:'map',
    focus,layerVisibility,goals,showTools:bool(v.showTools,mode==='tools'||mode==='detail'),
    allowKnowledge:bool(v.allowKnowledge,true),status:string(v.status,320),
    canGoBuilding:bool(v.canGoBuilding,true),canWorkbench:bool(v.canWorkbench,true),
    evidenceReadOnly:true};
}

const action=(type, payload={})=>freeze({type,...payload});
const ACTIONS=freeze({
  back:'back',close:'close','enter-knowledge':'enterKnowledge',reading:'reading','open-note':'openNote',
  'select-relation':'selectRelation','edit-note':'editNote','save-note':'saveNote','discard-draft':'discardDraft',
  'focus-goal':'focusGoal','exit-focus':'exitFocus','toggle-layer':'toggleLayer',projection:'projection',
  'go-building':'goBuilding',workbench:'workbench'
});
const NON_NAV=new Set(['editNote','saveNote','discardDraft','toggleLayer','projection','focusGoal','exitFocus']);
const APPROVED=new Set(['confirmed','approved','formal']);
function relationPending(r){return !APPROVED.has(r.status.toLowerCase());}

/**
 * Render-only view. The runtime owns scene/history, relation permissions, all note versions and the actual input events.
 * No persistence, timers, HTML parsing, external fetch, model calls or global keyboard listener.
 */
export function mountPanels({root,dispatch=()=>{}}={}) {
  if(!root?.ownerDocument || typeof dispatch!=='function')throw new TypeError('A10 panels need a DOM root and dispatcher');
  const doc=root.ownerDocument;
  let current=normalisePanelView(), key='', editor=null, editorDraftVersion=0, statusNode=null;
  let heading=null, preservedOutside=null, localSnapshot=null, disposed=false;
  const handlers=new WeakMap();
  const detailsOpen=new Map();
  root.classList?.add('a10-panels');
  root.setAttribute('data-a10-panels','');
  root.setAttribute('data-panel-mode','hidden');
  root.hidden=true;

  function el(tag, cls='', value='') {
    const n=doc.createElement(tag);
    if(cls)n.className=cls;
    if(value)n.textContent=value;
    return n;
  }
  function button(label, id, data={}, opts={}) {
    const n=el('button',opts.className??'a10-panel-button',label);
    n.type='button';
    n.setAttribute('data-a10-action',id);
    for(const [k,v] of Object.entries(data))n.setAttribute('data-'+k,String(v));
    if(opts.label)n.setAttribute('aria-label',opts.label);
    if(opts.pressed!==undefined)n.setAttribute('aria-pressed',String(!!opts.pressed));
    if(opts.disabled)n.disabled=true;
    handlers.set(n,{id,data});
    return n;
  }
  function trackedDetails(id,label,initial) {
    const d=el('details','a10-panel-fold');
    d.setAttribute('data-a10-section',id);
    d.open=detailsOpen.get(id)??initial;
    d.addEventListener('toggle',()=>detailsOpen.set(id,!!d.open));
    d.append(el('summary','',label));
    return d;
  }
  function sectionTitle(s){return el('h3','a10-panel-section-title',s);}
  function head(card,kicker,title,opts={}) {
    const row=el('div','a10-panel-heading');
    const left=el('div','a10-panel-heading-text');
    left.append(el('p','a10-panel-overline',kicker));
    heading=el('h2','a10-panel-title',title);
    heading.tabIndex=-1;heading.id='a10-panel-heading';
    left.append(heading);
    row.append(left);
    if(opts.close)row.append(button('×','close',{}, {className:'a10-panel-button a10-panel-icon',label:'关闭建筑详情'}));
    card.setAttribute('aria-labelledby',heading.id);
    card.append(row);
  }
  function controls(card,v){
    const d=trackedDetails('views','视图与路线',v.mode==='tools');
    if(v.focus){
      const active=el('div','a10-panel-focus');
      active.append(el('p','',v.focus.title),button('退出聚焦','exit-focus'));
      active.setAttribute('data-focus-id',v.focus.id);
      d.append(active,el('p','a10-panel-caption','仅高亮与编号；不移动建筑，也不修改关系。'));
    }
    const tabs=el('div','a10-panel-tabs');tabs.setAttribute('role','group');tabs.setAttribute('aria-label','投影方式');
    for(const [id,label] of PROJECTIONS)tabs.append(button(label,'projection',{'projection-id':id},{pressed:id===v.projection}));
    d.append(tabs);
    const layers=el('div','a10-panel-layer-list');layers.setAttribute('role','group');layers.setAttribute('aria-label','路线图层');
    for(const [id,label,legend] of LAYERS){
      const n=button(label,'toggle-layer',{'layer-id':id},{pressed:v.layerVisibility[id],label:label+'（'+legend+'）'});
      const glyph=el('span','a10-panel-legend a10-panel-legend-'+id,id==='study'?'1':'');
      glyph.setAttribute('aria-hidden','true');
      n.prepend?.(glyph);
      n.append(el('small','a10-panel-caption',legend));
      layers.append(n);
    }
    d.append(layers);
    if(!v.focus && v.goals.length){
      const goals=el('div','a10-panel-goals');
      for(const g of v.goals)goals.append(button('聚焦：'+g.title,'focus-goal',{'goal-id':g.id}));
      d.append(goals);
    }
    card.append(d);
  }
  function noteLabel(note) {return note.kind==='ai'?'AI 笔记':'个人笔记';}
  function noteButtons(host,notes,{defaultOpen=false}={}){
    const d=trackedDetails('notes','笔记 · '+notes.length+' 篇',defaultOpen);
    if(!notes.length){d.append(el('p','a10-panel-caption','此处尚无可阅读的笔记。'));host.append(d);return;}
    const groups=[['personal','个人笔记'],['ai','AI 笔记 · 只读示例']];
    for(const [kind,label] of groups){
      const items=notes.filter(n=>n.kind===kind);
      if(!items.length)continue;
      const g=el('div','a10-panel-note-group');
      g.setAttribute('data-a10-note-kind',kind);
      g.append(sectionTitle(label));
      for(const n of items) {
        const row=el('div','a10-panel-note-row');
        row.append(button(n.title,'open-note',{'note-id':n.id},{label:noteLabel(n)+'：'+n.title}));
        if(n.isReference)row.append(el('span','a10-panel-caption','引用 · 同一原文'));
        g.append(row);
      }
      d.append(g);
    }
    host.append(d);
  }
  function relationRow(r,tag='div'){
    const row=el(tag,'a10-panel-relation');
    const pending=relationPending(r);
    row.append(button(r.title,'select-relation',{'relation-id':r.id,'target-id':r.targetId},{disabled:pending}));
    if(r.type||pending)row.append(el('small','a10-panel-caption',pending?'未确认 · 不作为正式航道':r.type));
    return row;
  }
  function relationProjection(v,b){
    const titles={map:'一阶关联',tree:'结构树 · 按关系类型',network:'关系网 · 一阶端点',list:'关系记录列表'};
    const group=trackedDetails('relations',titles[v.projection]+' · '+b.relations.length,true);
    group.setAttribute('data-a10-projection-view',v.projection);
    if(v.projection==='tree'){
      const tree=el('ul','a10-panel-projection-tree'), owner=el('li','a10-panel-projection-root',b.title), branches=el('ul');
      const buckets=new Map();
      for(const r of b.relations){
        const key=relationPending(r)?'待复核与候选':r.type||'已确认关联';
        if(!buckets.has(key))buckets.set(key,[]);
        buckets.get(key).push(r);
      }
      for(const [caption,items] of buckets){
        const branch=el('li','a10-panel-projection-branch',caption), leaves=el('ul');
        for(const r of items)leaves.append(relationRow(r,'li'));
        branch.append(leaves);branches.append(branch);
      }
      owner.append(branches);tree.append(owner);group.append(tree);
    }else if(v.projection==='network'){
      const net=el('div','a10-panel-projection-network');
      const center=el('div','a10-panel-projection-center','当前 · '+b.title), leaves=el('div','a10-panel-projection-leaves');
      for(const r of b.relations)leaves.append(relationRow(r));
      net.append(center,leaves);group.append(net);
    }else if(v.projection==='list'){
      const list=el('ol','a10-panel-projection-list');
      for(const r of b.relations)list.append(relationRow(r,'li'));
      group.append(list);
    }else{
      for(const r of b.relations)group.append(relationRow(r));
    }
    return group;
  }
  function detail(v) {
    const card=el('section','a10-panel-card');
    const b=v.building;
    head(card,'建筑聚焦 · 仍在地表',b?.title??'知识建筑',{close:true});
    if(!b){card.append(el('p','a10-panel-caption','没有可展示的建筑。'));return card;}
    if(b.label||b.status)card.append(el('p','a10-panel-meta',[b.label,b.status].filter(Boolean).join('　·　')));
    if(b.definition)card.append(el('p','a10-panel-definition',b.definition));
    if(v.allowKnowledge)card.append(button('进入独立知识空间','enter-knowledge',{'building-id':b.id},{className:'a10-panel-button a10-panel-primary'}));
    if(b.relations.length)card.append(relationProjection(v,b));
    noteButtons(card,b.notes);
    if(v.showTools)controls(card,v);
    return card;
  }
  function knowledge(v) {
    const card=el('section','a10-panel-card a10-panel-knowledge');
    const b=v.building;
    head(card,'独立知识空间 · 全息探索',b?.title??'全息探索');
    if(v.historyDepth)card.append(button('返回原建筑','back'));
    const node=v.holoNode;
    if(node){
      const d=el('div','a10-panel-hologram');
      d.setAttribute('data-holo-node-id',node.id);
      d.append(sectionTitle(node.title||'所选全息节点'),el('p','a10-panel-definition',node.description));
      if(node.noteId && b?.notes.some(n=>n.id===node.noteId))d.append(button('读对应笔记','reading',{'note-id':node.noteId}));
      card.append(d);
    } else card.append(el('p','a10-panel-definition','选择全息节点，查看概念及其联系。'));
    const first=b?.notes.find(n=>n.kind==='personal')??b?.notes[0];
    if(first)card.append(button('专注阅读','reading',{'note-id':first.id},{className:'a10-panel-button a10-panel-primary'}));
    if(b)noteButtons(card,b.notes);
    return card;
  }
  function reader(v) {
    const card=el('section','a10-panel-reader');
    const n=v.note, cold=v.mode==='cold-note', noOrigin=v.historyDepth===0;
    const links=el('nav','a10-panel-reader-actions');links.setAttribute('aria-label',cold?'明确目的地':'笔记导航');
    if(v.historyDepth>0)links.append(button('返回来处','back'));
    if(noOrigin && v.canGoBuilding && n?.buildingId)links.append(button('前往所属建筑','go-building',{'building-id':n.buildingId}));
    if(noOrigin && v.canWorkbench)links.append(button('今日工作台','workbench'));
    card.setAttribute('role','dialog');card.setAttribute('aria-modal','true');
    card.append(links);
    head(card,cold?'笔记直达 · 无来路':'专注阅读 · 隔离模拟',n?.title??'笔记不可用');
    if(!n){card.append(el('p','a10-panel-definition','此笔记无权访问、已删除或链接失效。没有跳转到其他笔记。'));return card;}
    card.setAttribute('data-reading-note-id',n.id);
    card.setAttribute('data-reading-note-kind',n.kind);
    const metadata=el('div','a10-panel-note-metadata');
    metadata.append(el('span','a10-panel-chip',noteLabel(n)),el('span','a10-panel-caption','版本 '+(n.version||'—')),
      el('span','a10-panel-caption',n.source||'合成样例'));
    card.append(metadata);
    if(v.editing) {
      const label=el('label','a10-panel-editor-label','编辑个人原文（仅本次模拟）');
      label.setAttribute('for','a10-personal-editor');
      editor=el('textarea','a10-panel-editor');
      editor.id='a10-personal-editor';editor.maxLength=NOTE_LIMIT;editor.spellcheck=false;
      editor.setAttribute('data-a10-draft',n.id);
      editor.value=v.draft?.value??n.body;
      editorDraftVersion=v.draft?.expectedVersion??n.version;
      const actions=el('div','a10-panel-reader-actions');
      actions.append(button('保存模拟版本','save-note',{'note-id':n.id},{className:'a10-panel-button a10-panel-primary'}),
        button('放弃这份草稿','discard-draft',{'note-id':n.id}));
      card.append(label,editor,actions);
    } else {
      const article=el('article','a10-panel-reading-body');
      for(const para of n.body.split(/\n{2,}/))article.append(el('p','',para));
      card.append(article);
      if(v.canEdit)card.append(button('编辑个人笔记','edit-note',{'note-id':n.id}));
      if(n.kind==='ai')card.append(el('p','a10-panel-caption','AI 来源独立保留；阅读不会生成或改写笔记，也不改变核验或贡献。'));
    }
    if(n.links.length){
      const references=el('div','a10-panel-note-references');
      references.append(sectionTitle('原文引用'));
      for(const r of n.links)references.append(button(r.title,'open-note',{'note-id':r.noteId}));
      card.append(references);
    }
    return card;
  }
  function editorState() {
    if(!editor || !current.note)return null;
    return {noteId:current.note.id,value:string(editor.value,NOTE_LIMIT),selectionStart:number(editor.selectionStart,NOTE_LIMIT),
      selectionEnd:number(editor.selectionEnd,NOTE_LIMIT),scrollTop:number(editor.scrollTop),
      expectedVersion:editorDraftVersion};
  }
  function restoreEditor(d) {
    if(!editor||!d)return;
    if(editor.value!==d.value)editor.value=d.value;
    editor.setSelectionRange?.(Math.min(d.selectionStart,editor.value.length),Math.min(d.selectionEnd,editor.value.length));
    editor.scrollTop=d.scrollTop;
  }
  function emit(type,data={}) {
    if(disposed)return false;
    const snapshot=editorState();
    if((current.mode==='reading'||current.mode==='cold-note') && current.note && !NON_NAV.has(type) && type!=='noteDraft'){
      dispatch(action('notePosition',{noteId:current.note.id,scrollTop:number(root.scrollTop)}));
    }
    if(snapshot && !NON_NAV.has(type) && type!=='noteDraft'){
      localSnapshot=snapshot;
      dispatch(action('noteDraft',snapshot));
    }
    dispatch(action(type,data));
    return true;
  }
  function click(event) {
    let n=event.target;
    while(n && n!==root && !handlers.has(n))n=n.parentElement??n.parentNode??n.parent;
    if(!n||n===root||!root.contains(n)||n.disabled||current.mode==='hidden')return;
    const {id,data}=handlers.get(n);
    const type=ACTIONS[id];
    if(!type)return;
    const noteId=data['note-id'];
    if((type==='back' && current.historyDepth===0) ||
       (type==='enterKnowledge' && (current.mode!=='detail'||!current.building||!current.allowKnowledge)) ||
       (type==='editNote' && !current.canEdit) ||
       ((type==='saveNote'||type==='discardDraft') && (!current.editing||!editor)))return;
    const payload=type==='toggleLayer'?{id:data['layer-id'],enabled:!current.layerVisibility[data['layer-id']]}:
      type==='projection'?{id:data['projection-id']}:
      type==='focusGoal'?{id:data['goal-id']}:
      type==='selectRelation'?{id:data['relation-id'],targetId:data['target-id']}:
      type==='enterKnowledge'||type==='goBuilding'?{id:data['building-id']}:
      type==='saveNote'?editorState():
      noteId?{noteId}:{};
    emit(type,payload);
  }
  let lastDraftSent='';
  function syncDraft() {
    const snapshot=editorState();
    if(!snapshot)return;
    localSnapshot=snapshot;
    const serial=JSON.stringify(snapshot);
    if(serial===lastDraftSent)return;
    lastDraftSent=serial;
    emit('noteDraft',snapshot);
  }
  function keyboard(event) {
    if(event.key!=='Tab'||(current.mode!=='reading'&&current.mode!=='cold-note'))return;
    const all=[...(root.querySelectorAll?.('button,textarea')??[])].filter(n=>!n.disabled&&!n.hidden);
    if(!all.length)return;
    const active=all.indexOf(doc.activeElement);
    if(active<0 || (event.shiftKey?active===0:active===all.length-1)){
      event.preventDefault();
      (event.shiftKey?all.at(-1):all[0]).focus?.({preventScroll:true});
    }
  }
  root.addEventListener('click',click);
  root.addEventListener('keydown',keyboard);
  for(const type of ['input','change','select','keyup','scroll'])root.addEventListener(type,syncDraft,true);

  function update(view={}) {
    if(disposed)return;
    const before=current;
    const oldDraft=editorState();
    const active=doc.activeElement;
    const focusedOnPanel=active&&root.contains(active);
    const focusedAction=focusedOnPanel?handlers.get(active):null;
    const oldReaderScroll=root.scrollTop??0;
    current=normalisePanelView(view);
    if(current.mode==='hidden' || current.note?.id!==before.note?.id || !current.editing)localSnapshot=null;
    const nextKey=JSON.stringify({...current,draft:null,status:''});
    root.hidden=current.mode==='hidden';
    root.setAttribute('data-panel-mode',current.mode);
    if(nextKey===key){
      if(statusNode){statusNode.textContent=current.status;statusNode.hidden=!current.status;}
      if(editor && current.draft && (current.draft.value!==editor.value || current.draft.expectedVersion!==editorDraftVersion)){
        editorDraftVersion=current.draft.expectedVersion;
        restoreEditor(current.draft);
      }
      return;
    }
    key=nextKey;
    editor=null;statusNode=null;heading=null;
    if(root.hidden){root.replaceChildren();if(focusedOnPanel&&preservedOutside?.isConnected)preservedOutside.focus?.({preventScroll:true});return;}
    if(active && !focusedOnPanel)preservedOutside=active;
    const isReader=current.mode==='reading'||current.mode==='cold-note';
    let card;
    if(isReader)card=reader(current);
    else if(current.mode==='detail')card=detail(current);
    else if(current.mode==='knowledge')card=knowledge(current);
    else {card=el('section','a10-panel-card a10-panel-tools');head(card,'知穹 · 隔离模拟','显示图层');controls(card,current);}
    statusNode=el('p','a10-panel-status',current.status);
    statusNode.setAttribute('role','status');statusNode.hidden=!current.status;
    card.append(statusNode);
    root.replaceChildren(card);
    if(isReader){
      const changedNote=current.mode!==before.mode || current.noteId!==before.noteId;
      root.scrollTop=changedNote?number(view.readerScrollTop):oldReaderScroll;
      if(editor){
        const same=oldDraft?.noteId===current.noteId;
        restoreEditor(current.draft??(same?oldDraft:null)??localSnapshot);
        if(changedNote||!before.editing||focusedOnPanel)editor.focus?.({preventScroll:true});
      } else if(changedNote || before.editing)heading?.focus?.({preventScroll:true});
    }
    if(focusedAction && !(isReader && (before.noteId!==current.noteId || !!editor))) {
      const buttons=root.querySelectorAll?.('button')??[];
      const match=[...buttons].find(n=>{const h=handlers.get(n);return h&&h.id===focusedAction.id&&JSON.stringify(h.data)===JSON.stringify(focusedAction.data)&&!n.disabled;});
      if(match)match.focus?.({preventScroll:true});
      else if(focusedOnPanel)heading?.focus?.({preventScroll:true});
    }
  }
  function handleEscape(){
    if(disposed||current.mode==='hidden'||current.mode==='tools'||current.mode==='cold-note')return false;
    if(current.mode==='detail')return emit('close');
    return current.historyDepth>0?emit('back'):false;
  }
  function inspect(){
    return {mode:current.mode,buildingId:current.building?.id??null,noteId:current.noteId||null,noteKind:current.note?.kind??null,
      historyDepth:current.historyDepth,projection:current.projection,layerVisibility:{...current.layerVisibility},
      focusId:current.focus?.id??null,canEdit:current.canEdit,editing:current.editing,holoNodeId:current.holoNode?.id??null};
  }
  function dispose(){
    if(disposed)return;
    disposed=true;
    root.removeEventListener('click',click);
    root.removeEventListener('keydown',keyboard);
    for(const type of ['input','change','select','keyup','scroll'])root.removeEventListener(type,syncDraft,true);
    root.replaceChildren();root.hidden=true;root.setAttribute('data-panel-mode','hidden');
    root.classList?.remove('a10-panels');editor=null;localSnapshot=null;preservedOutside=null;
  }
  return freeze({update,handleEscape,inspect,dispose,editorState});
}
