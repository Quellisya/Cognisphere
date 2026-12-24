import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {allowed,createDispatcher,normalizeIntent,parseSeed,timeField,timeValue,SHOT_IDS,LEGACY_VIEWPORTS,NATIVE_VIEWPORT} from './contract.mjs';
import {controlFacts,mountControls} from './controls.mjs';

const state=(extra={})=>({controls:{
  capabilities:{goto:['universe','galaxy'],camera:['door','landmark'],layers:true,focus:true,
    sample:true,generate:true,growth:true,civilization:true,preset:true,weather:['clear','rain'],
    time:true,lock:true,parts:true,quality:true,scale:true},
  level:'universe',layers:{knowledge:true,navigation:false,route:false},scale:100,
  quality:'locked',...extra}});
test('distinct viewport/native matrix and exact V order',()=>{
  assert.deepEqual(LEGACY_VIEWPORTS,[[1366,768],[1920,1080],[960,620],[390,844]]);
  assert.deepEqual(NATIVE_VIEWPORT,[2560,1600]);
  const p=JSON.parse(fs.readFileSync(new URL('./walkthrough.json',import.meta.url),'utf8'));
  assert.deepEqual(p.shots.map(q=>q.id),SHOT_IDS);
  assert.equal(p.shots[3].kind,'manual');
  assert.equal(p.shots[6].pose,'door');
  assert(p.shots.every(x=>x.title&&x.action&&x.observe));
});
test('integer load and five phases exact; formal mutation not a control',()=>{
  for(const value of [100,1000,10000])assert.deepEqual(normalizeIntent({type:'scale',value}),{ok:true,intent:{type:'scale',value}});
  for(const value of [1,2,3,4,5])assert.equal(normalizeIntent({type:'growth',value}).ok,true);
  for(const q of [{type:'delete',value:'all'},{type:'navigate',value:'../'},{type:'scale',value:'100'},
    {type:'scale',value:999},{type:'growth',value:6},{type:'layers',value:'knowledge',enabled:1},
    {type:'focus',value:'false'},{type:'goto',value:'galaxy',workspace:'/formal'}]){
    assert.equal(normalizeIntent(q).ok,false,q);
  }
});
test('custom domain input is data only; invalid clock/seed have no effect',()=>{
  assert.deepEqual(normalizeIntent({type:'generate',domain:'  火山声学·cafe\u0301  ',seed:102}),
    {ok:true,intent:{type:'generate',domain:'火山声学·café',seed:102}});
  for(const q of [{type:'generate',domain:'',seed:0},{type:'generate',domain:'x\u202Ex',seed:1},
    {type:'generate',domain:'domain',seed:1.2},{type:'generate',domain:'domain',seed:2147483648},
    {type:'generate',domain:'domain',seed:7,force:true},{type:'time',value:24}])
    assert.equal(normalizeIntent(q).ok,false,q);
  for(const s of ['00:00','11:05','20:40','23:59'])assert.equal(timeField(timeValue(s)),s);
  for(const s of ['24:00','03:60','ab:cd','3:02',''])assert(Number.isNaN(timeValue(s)));
  assert.equal(parseSeed(' +2147483647 '),2147483647);
  assert(Number.isNaN(parseSeed('1e3')));
});
test('capability defaults deny; environment lock only affects time/weather',()=>{
  assert(!allowed({}, {type:'scale',value:1000}));
  assert(!allowed(state(),{type:'camera',value:'terrain'}));
  assert(allowed(state(),{type:'camera',value:'door'}));
  for(const type of ['time','preset','weather'])assert(!allowed(state({locked:true}),{type}));
  assert(allowed(state({locked:true}),{type:'lock',value:false}));
  assert(allowed(state({locked:true}),{type:'growth',value:5}));
  assert(!allowed({...state(),quiet:true},{type:'lock',value:false}));
});
test('dispatch verifies success and does not conflate pending/blocked/confirmed',async()=>{
  let release;const intents=[],status=[];
  const d=createDispatcher({read:()=>state(),onIntent:i=>{assert(Object.isFrozen(i));intents.push(i);return new Promise(r=>release=r);},onStatus:s=>status.push(s)});
  const p=d.send({type:'layers',value:'knowledge',enabled:false});assert(d.busy());
  assert.equal(status.at(-1).pending,true);assert.equal((await d.send({type:'scale',value:1000})).ok,false);
  release({ok:true,message:'observed actual topology'});assert.equal((await p).ok,true);
  assert.equal(d.describe().message,'observed actual topology');
  const pend=d.send({type:'scale',value:1000});release({actual:false});assert.equal((await pend).ok,false);
  assert.equal((await d.send({type:'scale',value:-1})).ok,false);assert.equal(intents.length,2);
  d.dispose();assert(!(await d.send({type:'goto',value:'universe'})).ok);
});
test('requested load differs from measured instances; bogus hash not geometry',()=>{
  let c=controlFacts({controls:{scale:10000,buffer:[2560,'1600'],generation:{hash:'garbage'}}});
  assert.equal(c.scale,'未测');assert.equal(c.requestedScale,'10,000');assert.equal(c.drawn,'未测');
  assert.equal(c.buffer,'未测');assert.equal(c.generation,null);
  c=controlFacts(state({probe:{logicalCount:10000,instancedCount:10000,drawnInstances:0},
    backend:'webgpu',buffer:[2560,1600],generation:{domain:'对照',sha256:'a'.repeat(64),seed:2,slot:'E17',modules:[{},{}]}}));
  assert.equal(c.scale,'10,000');assert.equal(c.drawn,'0');assert.equal(c.generation.modules,2);
  assert.equal(c.buffer,'2560 × 1600');assert.equal(c.generation.sha,'aaaaaaaaaaaa');
});
class Node {
  constructor(d,t){this.ownerDocument=d;this.tagName=t;this.children=[];this.attrs={};this.hidden=false;this.disabled=false;
    this.checked=false;this.dataset={};this.textContent='';this.listeners={};this.classList={add(){}};}
  setAttribute(k,v){this.attrs[k]=v;if(k==='id')this.id=v;if(k.startsWith('data-')){
    const key=k.slice(5).replace(/-([a-z])/g,(_,x)=>x.toUpperCase());this.dataset[key]=v;}}
  getAttribute(k){return this.attrs[k]??null;}
  append(...n){for(const q of n){this.children.push(q);q.parent=this;}}
  before(n){const siblings=this.parent.children;siblings.splice(siblings.indexOf(this),0,n);n.parent=this.parent;}
  replaceChildren(...nodes){this.children.length=0;this.append(...nodes);}
  contains(n){return n===this||this.children.some(x=>x.contains(n));}
  addEventListener(k,h,{signal}={}){(this.listeners[k]??=[]).push([h,signal]);}
  event(type,props={}){for(const [f,s] of this.listeners[type]??[]){if(!s?.aborted)f({target:this,preventDefault(){},stopPropagation(){},...props});}}
  focus(){this.ownerDocument.activeElement=this;}
  find(f){if(f(this))return this;for(const x of this.children){const z=x.find(f);if(z)return z;}}
  remove(){this.parent.children.splice(this.parent.children.indexOf(this),1);}
}
function elements(){
  const d={createElement:t=>new Node(d,t)},p=d.body=new Node(d,'body'),r=new Node(d,'aside'),b=new Node(d,'button');
  d.activeElement=d.body;p.append(b,r);return {d,r,b};
}
const tick=()=>new Promise(r=>setTimeout(r,0));
test('mount starts folded, actual readback, keyboard close and quiet',async()=>{
  const {d,r,b}=elements();const intents=[],events=[];
  const api=mountControls({root:r,toggle:b,onSurface:e=>events.push(e),onIntent:q=>{
    intents.push(q);return {ok:true,snapshot:state({time:8.5,layers:{knowledge:false,navigation:false,route:true}})};}});
  assert.equal(r.hidden,true);assert.equal(b.getAttribute('aria-expanded'),'false');
  api.render(state({time:8}));b.focus();b.event('click');
  assert.equal(api.describe().tab,'show');assert.equal(r.hidden,false);
  let checkbox=r.find(n=>n.dataset.a2Intent==='layers'&&n.dataset.a2Value==='knowledge');
  assert.equal(checkbox.checked,true);checkbox.checked=false;checkbox.event('change');
  assert.equal(checkbox.checked,true,'pending must not optimistically change layer');
  await tick();assert.equal(checkbox.checked,false);
  assert.deepEqual(intents,[{type:'layers',value:'knowledge',enabled:false}]);
  assert.equal(r.find(n=>Object.hasOwn(n.dataset,'a2Receipt')).dataset.state,'ack');
  r.event('keydown',{key:'Escape'});assert.equal(d.activeElement,b);assert.equal(r.hidden,true);
  b.event('click');api.render({...state(),quiet:true});assert.equal(r.hidden,true);assert.equal(b.hidden,true);
  assert.equal(api.open(),false);api.render(state());assert.equal(b.hidden,false);assert.equal(r.hidden,true);
  assert.deepEqual(events.map(q=>q.reason),['manual','escape','manual','quiet']);
  api.dispose();b.event('click');assert.equal(r.children.length,0);
});
test('typed time survives live render while focus moves to submission',async()=>{
  const {r,b}=elements();const intents=[];
  const api=mountControls({root:r,toggle:b,onIntent:q=>{
    intents.push(q);return {ok:true,snapshot:state({time:q.value})};}});
  api.render(state({time:8}));api.open('environment');
  const time=r.find(n=>n.dataset.a2Input==='time');time.focus();time.value='21:15';time.event('input');
  r.find(n=>n.dataset.a2Intent==='time').focus();
  api.render(state({time:8.1}));assert.equal(time.value,'21:15');
  r.find(n=>n.dataset.a2Form==='time').event('submit');await tick();
  assert.deepEqual(intents,[{type:'time',value:21.25}]);assert.equal(time.value,'21:15');api.dispose();
});
