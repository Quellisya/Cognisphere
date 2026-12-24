import test from 'node:test';
import assert from 'node:assert/strict';
import {mountPanels,normalisePanelView,DEMO_NOTES,createSyntheticNoteSession,demoBuilding} from './panels.mjs';
import {createNavigation,resolveDeepLink} from '../navigation/history.mjs';

/* Small, static DOM stand-in for view construction, event routing and focus.
   It does not claim actual browser rendering, device accessibility or GPU. */
class Element {
  constructor(doc,tag){this.ownerDocument=doc;this.tagName=tag;this.parentElement=null;this.children=[];
    this.attrs=new Map();this.handlers=new Map();this.hidden=false;this.disabled=false;this.scrollTop=0;
    this.value='';this.selectionStart=0;this.selectionEnd=0;this.ownText='';this.isConnected=true;
    const classes=new Set();this.classList={add:x=>classes.add(x),remove:x=>classes.delete(x),contains:x=>classes.has(x)};
  }
  setAttribute(k,v){this.attrs.set(k,String(v));}
  getAttribute(k){return this.attrs.get(k)??null;}
  append(...xs){for(const x of xs){assert(x instanceof Element);x.parentElement=this;this.children.push(x);}}
  prepend(x){x.parentElement=this;this.children.unshift(x);}
  replaceChildren(...xs){for(const x of this.children)x.parentElement=null;this.children=[];this.append(...xs);}
  contains(x){return this===x||this.children.some(c=>c.contains(x));}
  focus(){this.ownerDocument.activeElement=this;}
  setSelectionRange(a,b){this.selectionStart=a;this.selectionEnd=b;}
  set textContent(x){this.ownText=String(x);this.replaceChildren();}
  get textContent(){return [this.ownText,...this.children.map(c=>c.textContent)].filter(Boolean).join(' ')}
  addEventListener(k,f){this.handlers.set(k,f);}
  removeEventListener(k,f){if(this.handlers.get(k)===f)this.handlers.delete(k);}
  querySelectorAll(k){const tags=k.split(',');return this.children.flatMap(c=>[...(tags.includes(c.tagName)?[c]:[]),...c.querySelectorAll(k)]);}
}
function host(){
  const doc={activeElement:null,createElement(k){return new Element(doc,k);}};
  return doc.createElement('aside');
}
const all=(n,f)=>[...(f(n)?[n]:[]),...n.children.flatMap(c=>all(c,f))];
const matches=(root,key,value)=>all(root,n=>n.getAttribute(key)===value);
const at=(root,id,field,v)=>matches(root,'data-a10-action',id).find(n=>!field||n.getAttribute(field)===v);
const click=(root,n)=>{assert(n,'missing intended button');root.handlers.get('click')({target:n});};
const clone=x=>structuredClone(x);
function harness(){
  const root=host(),intents=[];
  const p=mountPanels({root,dispatch:x=>intents.push(x)});
  return {root,intents,p};
}
const camera={position:[12,40,50],target:[25,2,42],up:[.01,.99,.02],fov:47.5,near:.35};
const build=(s=createSyntheticNoteSession())=>demoBuilding('K-ATTN',s,[
  {id:'r1',targetId:'P-ML-01|matrix',title:'矩阵乘法 → 注意力机制',type:'前置知识',status:'confirmed'},
  {id:'r2',targetId:'P-ML-01|west',title:'最后依据待复核',type:'待复核',status:'review'},
  {id:'r3',targetId:'DEMO-PENDING',title:'未知状态'},
]);

test('building pick paints detail only, pending links fail closed, explicit enter is a different intent',()=>{
  const {root,intents,p}=harness(),building=build();
  p.update({mode:'detail',building,historyDepth:3});
  assert.equal(root.hidden,false);assert.equal(p.inspect().mode,'detail');
  assert.match(root.textContent,/仍在地表.*注意力机制/);
  assert.deepEqual(intents,[]);
  assert(!at(root,'reading'));
  assert.equal(at(root,'select-relation','data-relation-id','r1').disabled,false);
  click(root,at(root,'select-relation','data-relation-id','r2'));
  click(root,at(root,'select-relation','data-relation-id','r3'));
  assert.deepEqual(intents,[]);
  click(root,at(root,'select-relation','data-relation-id','r1'));
  click(root,at(root,'enter-knowledge'));
  assert.deepEqual(intents,[{type:'selectRelation',id:'r1',targetId:'P-ML-01|matrix'}, {type:'enterKnowledge',id:'K-ATTN'}]);
  assert.equal(p.handleEscape(),true);assert.deepEqual(intents.at(-1),{type:'close'});
});

test('hologram detail and pure reading require separate conscious choices; Escape uses runtime history',()=>{
  const {root,p,intents}=harness(),building=build();
  p.update({mode:'knowledge',building,historyDepth:2,holoNode:{id:'weight',title:'对值加权',description:'真实三维节点的说明'}});
  assert.equal(matches(root,'data-holo-node-id','weight').length,1);
  assert.match(root.textContent,/真实三维节点的说明/);assert.deepEqual(intents,[]);
  click(root,at(root,'reading'));
  assert.deepEqual(intents.at(-1),{type:'reading',noteId:'note.attn.personal'});
  assert(p.handleEscape());assert.deepEqual(intents.at(-1),{type:'back'});
  p.update({mode:'knowledge',building,historyDepth:0});
  assert(!at(root,'back'));assert(!p.handleEscape());
});

test('line layer, projection, and temporary goal controls never mutate incoming layout/graph',()=>{
  const {root,p,intents}=harness();
  const v={mode:'detail',building:build(),layerVisibility:{formal:true,free:false,study:false},
    goals:[{id:'exam-review',title:'机器学习期末复习'}],projection:'map',unrecognisedLayout:{positions:[[1,2,3]],formal:['r1']}};
  const initial=clone(v);
  p.update(v);
  const selector=(type,key,value)=>at(root,type,key,value);
  click(root,selector('toggle-layer','data-layer-id','free'));
  click(root,selector('toggle-layer','data-layer-id','formal'));
  click(root,selector('toggle-layer','data-layer-id','study'));
  click(root,selector('projection','data-projection-id','network'));
  click(root,at(root,'focus-goal'));
  p.update({...v,focus:{id:'exam-review',title:'机器学习期末复习'}});
  assert.match(root.textContent,/不移动建筑，也不修改关系/);
  click(root,at(root,'exit-focus'));
  assert.deepEqual(intents,[{type:'toggleLayer',id:'free',enabled:true},{type:'toggleLayer',id:'formal',enabled:false},
    {type:'toggleLayer',id:'study',enabled:true},{type:'projection',id:'network'},{type:'focusGoal',id:'exam-review'},{type:'exitFocus'}]);
  assert.deepEqual(v,initial);
});

test('personal and AI examples do not share IDs/body/working copies; explicit stale save fails',()=>{
  const s=createSyntheticNoteSession(), ai=s.get('note.attn.ai'), mine=s.get('note.attn.personal');
  assert.notEqual(ai.id,mine.id);assert.notEqual(ai.body,mine.body);
  assert.equal(s.save({noteId:ai.id,value:'bad',expectedVersion:ai.version}).reason,'read-only');
  mine.body='external reference mutation does not save';
  assert.notEqual(s.get(mine.id).body,mine.body);
  assert.equal(s.save({noteId:mine.id,value:'我的草稿',expectedVersion:0}).reason,'version-conflict');
  const saved=s.save({noteId:mine.id,value:'我的草稿',expectedVersion:1});
  assert.equal(saved.note.version,2);
  assert.equal(s.save({noteId:mine.id,value:'我的草稿',expectedVersion:2}).changed,false);
  assert.deepEqual(s.get(ai.id),ai);
  assert.notEqual(createSyntheticNoteSession().get(mine.id).body,'我的草稿');
  const main=s.notesForBuilding('K-MATMUL').find(x=>x.id==='note.matrix.personal');
  const ref=s.notesForBuilding('K-ATTN').find(x=>x.id===main.id);
  const strip=({isReference,...rest})=>rest;
  assert.deepEqual(strip(main),strip(ref));assert.equal(ref.isReference,true);
  assert.throws(()=>createSyntheticNoteSession({records:[DEMO_NOTES[0],DEMO_NOTES[0]]}),/duplicate/);
});

test('cold links show exact permitted note or explicit missing state, never a guessed back route',()=>{
  const {root,p,intents}=harness(),s=createSyntheticNoteSession();
  p.update({mode:'cold-note',noteId:'note.matrix.personal',note:s.get('note.matrix.personal'),historyDepth:999,editable:true});
  assert.equal(p.inspect().historyDepth,0);assert(!p.handleEscape());assert(!at(root,'back'));assert(!at(root,'edit-note'));
  assert.equal(matches(root,'data-reading-note-id','note.matrix.personal').length,1);
  click(root,at(root,'go-building'));click(root,at(root,'workbench'));
  assert.deepEqual(intents.filter(i=>i.type!=='notePosition'),[{type:'goBuilding',id:'K-MATMUL'},{type:'workbench'}]);
  p.update({mode:'cold-note',noteId:'note.matrix.absent',note:s.get('note.matrix.personal')});
  assert.match(root.textContent,/没有跳转到其他笔记/);
  assert.equal(matches(root,'data-reading-note-id','note.matrix.personal').length,0);
  assert(!at(root,'go-building'));
  const registry={...s.get('note.matrix.personal'),visible:true,buildingAccess:true,workspaceId:'sim-a10'};
  const resolved=resolveDeepLink({workspaceId:'sim-a10',noteId:registry.id,lookup:()=>registry});
  assert.equal(resolved.status,'ready');
  assert.equal(resolved.navigation.current().entityId,registry.id);
  assert.equal(resolved.navigation.back(),null);
  assert.deepEqual(resolved.destinations.map(x=>x.layer),['building','workbench']);
  assert.equal(resolveDeepLink({workspaceId:'sim-a10',noteId:'note.matrix.absent',lookup:()=>registry}).status,'unavailable');
});

test('mock AI sample is read-only even with editing flag; unknown HTML remains literal text',()=>{
  const {root,p,intents}=harness(),s=createSyntheticNoteSession(), note=s.get('note.attn.ai');
  p.update({mode:'reading',note:{...note,body:'<img src=https://example.invalid/fixture>'},historyDepth:1,editable:true,editing:true,draft:{noteId:note.id,value:'bad'}});
  assert(!at(root,'edit-note'));assert(!at(root,'save-note'));assert.equal(root.querySelectorAll('img').length,0);
  assert.match(root.textContent,/<img src=https:\/\/example.invalid\/fixture>/);
  assert.equal(p.inspect().noteKind,'ai');assert.equal(p.inspect().canEdit,false);
  assert.deepEqual(intents,[]);
});

test('stable note reference restores genuine draft, cursor, scroll, projection, focus and camera after return',()=>{
  const root=host(),notes=createSyntheticNoteSession();
  const original={layer:'building',entityId:'K-ATTN',camera,projection:'network',focus:{id:'exam-review',title:'机器学习期末复习'}};
  const nav=createNavigation({workspaceId:'sim-a10',initial:original});
  const log=[];
  let p;
  function render(){
    const v=nav.current();
    const note=v.noteId?notes.get(v.noteId):null;
    p.update({mode:({building:'detail',knowledge:'knowledge',reading:'reading'})[v.layer],building:build(notes),
      noteId:v.noteId,note,draft:v.draft,editing:!!v.draft,editable:true,readerScrollTop:v.readerScrollTop,
      projection:v.projection,focus:v.focus,historyDepth:nav.describe().historyDepth});
  }
  p=mountPanels({root,dispatch:i=>{
    log.push(i);const previous=nav.current();
    switch(i.type){
      case 'enterKnowledge':nav.enter({...previous,layer:'knowledge'},{causeId:'expand'});break;
      case 'reading':
      case 'openNote':nav.enter({...previous,layer:'reading',entityId:i.noteId,noteId:i.noteId,draft:null,readerScrollTop:0},{causeId:i.type});break;
      case 'editNote':{const note=notes.get(i.noteId);nav.replace({draft:{noteId:note.id,value:note.body,expectedVersion:note.version,selectionStart:0,selectionEnd:0,scrollTop:0}});break;}
      case 'noteDraft':nav.replace({draft:{...i,type:null}});break;
      case 'notePosition':nav.replace({readerScrollTop:i.scrollTop});break;
      case 'saveNote':assert(notes.save(i).ok);nav.replace({draft:null});break;
      case 'back':nav.back();break;
    }
    render();
  }});
  render();click(root,at(root,'enter-knowledge'));click(root,at(root,'reading'));click(root,at(root,'edit-note'));
  const text=root.querySelectorAll('textarea')[0];
  text.value='在原文里加一行，尚未保存。';text.setSelectionRange(2,6);text.scrollTop=58;root.scrollTop=91;
  root.handlers.get('input')({target:text});
  assert.equal(root.querySelectorAll('textarea')[0],text,'draft echo should not replace active editor');
  const storedDraft=clone(nav.current().draft);
  click(root,at(root,'open-note','data-note-id','note.matrix.personal'));
  assert.equal(p.inspect().noteId,'note.matrix.personal');
  assert.equal(notes.get('note.attn.personal').version,1,'draft is not a save');
  assert(!JSON.stringify(nav.historyReceipt()).includes('尚未保存'));
  assert(p.handleEscape());
  assert.equal(p.inspect().noteId,'note.attn.personal');
  assert.deepEqual(nav.current().draft,storedDraft);assert.equal(root.scrollTop,91);
  assert.equal(root.querySelectorAll('textarea')[0].selectionStart,2);
  assert.equal(root.querySelectorAll('textarea')[0].selectionEnd,6);
  assert.equal(root.querySelectorAll('textarea')[0].scrollTop,58);
  click(root,at(root,'save-note'));
  assert.equal(notes.get('note.attn.personal').body,storedDraft.value);
  assert.equal(notes.get('note.attn.personal').version,2);
  assert.equal(notes.get('note.matrix.personal').version,1);
  click(root,at(root,'back'));click(root,at(root,'back'));
  assert.deepEqual(nav.current().camera,original.camera);
  assert.equal(nav.current().projection,original.projection);assert.equal(nav.current().focus.id,original.focus.id);
  assert.equal(nav.current().layer,'building');assert.equal(nav.describe().historyDepth,0);
  assert(log.some(x=>x.type==='notePosition'&&x.scrollTop===91));
});

test('keyboard focus wraps in the reader, returns to real canvas focus when hidden; dispose unbinds',()=>{
  const {root,p,intents}=harness(),canvas=root.ownerDocument.createElement('canvas');
  canvas.focus();
  const s=createSyntheticNoteSession();
  p.update({mode:'reading',note:s.get('note.matrix.personal'),historyDepth:1});
  const btns=root.querySelectorAll('button');
  assert(btns.length>=2);
  btns.at(-1).focus();
  let prevented=false;
  root.handlers.get('keydown')({key:'Tab',shiftKey:false,preventDefault(){prevented=true;}});
  assert(prevented);assert.equal(root.ownerDocument.activeElement,btns[0]);
  p.update({mode:'hidden'});
  assert.equal(root.ownerDocument.activeElement,canvas);
  assert(root.hidden);assert.equal(root.children.length,0);
  p.dispose();assert.equal(root.handlers.size,0);assert(!p.handleEscape());assert.deepEqual(intents,[]);
});

test('normalisation never exposes denied records or unregistered default select, retains no phantom note',()=>{
  const s=createSyntheticNoteSession({records:[{...DEMO_NOTES[0],access:'denied'},DEMO_NOTES[1]]});
  assert.equal(s.get('note.attn.personal'),null);
  const v=normalisePanelView({mode:'cold-note',historyDepth:3,noteId:'deleted',note:s.get('note.attn.ai'),displayName:'fake',editing:true});
  assert.equal(v.note,null);assert.equal(v.historyDepth,0);assert.equal(v.editing,false);
});

test('map, structure tree, network and list are distinct views of the exact same approved and pending edges',()=>{
  const {root,p,intents}=harness(), b=build();
  const identicalIds=['r1','r2','r3'];
  for(const [projection,caption] of [['map','一阶关联'],['tree','结构树'],['network','关系网'],['list','关系记录列表']]){
    p.update({mode:'detail',building:b,projection});
    assert.equal(matches(root,'data-a10-projection-view',projection).length,1);
    assert(root.textContent.includes(caption));
    assert.deepEqual(matches(root,'data-a10-action','select-relation').map(n=>n.getAttribute('data-relation-id')),identicalIds);
    assert.equal(matches(root,'data-a10-action','select-relation').filter(x=>!x.disabled).length,1);
  }
  assert.equal(root.querySelectorAll('ol').length,1);
  assert.deepEqual(intents,[]);
});
