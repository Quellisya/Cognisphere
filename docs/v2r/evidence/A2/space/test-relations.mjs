import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createRelations,normalizeAnchors,LEGENDS,REVIEW_GRAPH,SURFACE_ANCHORS} from './relations.mjs';
import {planetPoint} from '../../A8/runtime/world.mjs';
import {sampleTerrain} from '../../A8/terrain/terrain.mjs';

const engines=[
 ['A6 shared WebGPU edition (CPU)',await import('../../A6/three-webgpu/vendor/three-webgpu.r187.mjs')],
 ['A8 WebGL2 edition (CPU)',await import('../../A8/runtime/vendor/three.r187.js')],
];
const star=(id,name,position,status='formal')=>({id,name,position,status});
const overview=[
 star('CORE','认知核心',[-10,1.8,2]),
 star('G-AI','人工智能星系',[9.7,-1.8,1]),
 star('G-MATH','数学星系',[-16,-8.2,-1.5]),
 star('G-SYSTEMS','计算机系统星系',[16,8,-1])
];
const galaxy=[
 star('S-AI-00','管理恒星',[0,0,0]),
 star('P-ML-01','机器学习',[13.6,.32,6.5]),
 star('DEMO-P-REASON','推理与搜索',[-7.5,-.4,-4.1]),
 star('DEMO-P-LANGUAGE','自然语言处理',[-16.4,.55,8.4]),
 star('DEMO-P-EMBRYO','孵化中的分支',[5,-.17,-19.3])
];
const surface=SURFACE_ANCHORS.map(o=>({...o,position:planetPoint(o.x,sampleTerrain(o.x,o.z).height+6,o.z)}));
const E17='P-ML-01|E17', M='P-ML-01|matrix', W='P-ML-01|west', G='P-GENERIC-A9|E17';
const at = (r, kind) => r.inspect().visible.filter(x=>x.kind===kind);
const dnames=r=>r.inspect().visible.map(x=>x.id).sort();
const compose = T => {
 const r=createRelations({THREE:T});
 r.setAnchors('universe',overview);
 r.setAnchors('galaxy',galaxy);
 r.setAnchors('surface',surface);
 return r;
};
const grayColor = c => Math.max(Math.abs(c.r-c.g),Math.abs(c.g-c.b),Math.abs(c.b-c.r))<1e-12;

for(const [engine,T] of engines){
 test(engine+' real same-scope geometry, registered layout, identity and SHA proofs',async()=>{
  const r=compose(T), before=await r.fingerprints();
  assert.equal(T.REVISION,'187');
  assert.equal(before.relationshipCount,6);
  assert.equal(before.approvedCount,4);
  assert.equal(before.positionIds.length,14);
  for(const s of ['universe','galaxy','surface']){
   r.setScope(s);
   assert.deepEqual(r.inspect().renderedRoots,[s]);
   assert(at(r,'formal').length>0);
   for(const edge of at(r,'formal')){
    assert(edge.vertices>0&&edge.segments>=52);
    assert.equal(edge.style,'double-solid');assert.equal(edge.confirmed,true);
   }
  }
  assert.throws(()=>r.setAnchors('surface',[...surface,{id:'false',position:[0,0,0]}]),/拒绝/);
  // Caller mutation never edits copied data, or activates as a hidden layout update.
  const raw=surface.map(x=>({...x,position:x.position.slice()}));
  r.setAnchors('surface',raw);
  raw[0].position[0]=550000;
  assert.deepEqual(await r.fingerprints(),before);
  r.dispose();assert.equal(r.root.parent,null);
 });

 test(engine+' admissible free jump between genuinely unconnected galaxies',async()=>{
  const r=compose(T);r.setScope('universe');
  const mark=await r.fingerprints();
  assert.deepEqual(dnames(r),['R0-AI-MATH']);
  assert.equal(r.setJump('G-AI','G-SYSTEMS'),true);
  assert.equal(r.relationsFor('G-SYSTEMS').length,0);
  assert.deepEqual(r.inspect().jump,{scope:'universe',sourceId:'G-AI',targetId:'G-SYSTEMS'});
  assert.equal(at(r,'jump')[0].persistent,false);
  assert.equal(at(r,'jump')[0].style,'short-dashes-chevron');
  assert.equal(at(r,'formal').length,1);
  r.setLayer('free',false);
  assert.equal(at(r,'jump').length,0);
  assert(r.inspect().jump); // only visibility was changed
  r.setLayer('free',true);
  assert.equal(at(r,'jump').length,1);
  r.clearJump();
  assert.equal(r.inspect().jump,null);
  assert.equal(at(r,'jump').length,0);
  assert.deepEqual(await r.fingerprints(),mark);
  r.setScope('galaxy');
  assert.equal(r.setJump('P-ML-01','DEMO-P-EMBRYO'),true);
  assert.equal(r.setJump('G-AI','G-SYSTEMS'),false); // scope is explicit
  r.setScope('surface');assert.equal(r.inspect().jump,null);
  r.dispose();
 });

 test(engine+' strict one-hop scene selection excludes both candidate and pending',()=>{
  const r=compose(T);
  assert.equal(r.select('unknown'),false);assert.equal(r.inspect().selection,null);
  assert(r.select(E17));
  assert.deepEqual(r.inspect().relatedIds,[M]);
  assert.equal(at(r,'formal').length,1);
  const pending=at(r,'review')[0];
  assert.equal(pending.phase,'review');
  assert.equal(pending.confirmed,false);
  assert.equal(pending.segments,3); // one badge, not a continuous knowledge edge
  assert.equal(r.relationsFor(E17).find(x=>x.targetId===W).status,'review');
  assert(!r.inspect().relatedIds.includes(W));
  assert.equal(r.inspect().visible.some(x=>x.id==='R2-TRANSFER'),false);
  r.select(M);
  assert.deepEqual(new Set(r.inspect().relatedIds),new Set([E17,G]));
  r.setScope('galaxy');r.select('P-ML-01');
  assert.equal(at(r,'candidate').length,1);
  assert.equal(at(r,'candidate')[0].confirmed,false);
  assert.deepEqual(r.inspect().relatedIds,['DEMO-P-LANGUAGE']);
  assert.equal(r.relationsFor('DEMO-P-REASON').length,0);
  r.dispose();
 });

 test(engine+' actual geometry, independent three layers and temporary graded focus',async()=>{
  const r=compose(T);
  const baseline=await r.fingerprints();
  // Simulate UI moving only its camera. Integration uses its real captured camera stack.
  const before={location:[111,54,100],quaternion:[0,0,0,1],projection:'map',filters:{formal:true}};
  const camera=JSON.parse(JSON.stringify(before));
  assert.equal(r.enterFocus('missing'),false);
  assert(r.enterFocus('exam-review'));r.select(M);r.setJump(G,W);
  camera.location=[210,68,120];
  const active=r.inspect();
  assert.deepEqual(active.focus.relevantIds,[M,E17,W]);
  assert.deepEqual(active.focus.order,active.focus.relevantIds);
  assert.equal(at(r,'study').length,2);
  assert.deepEqual(at(r,'study').flatMap(x=>x.markers.map(m=>m.text.slice(0,2))),['01','02','03']);
  assert.equal(at(r,'formal').length,1);
  assert.equal(at(r,'jump').length,1);
  r.setGrayscale(true);
  assert.equal(r.inspect().gray,true);
  let grayMeshes=0;
  r.root.traverse(x=>{
   if(x.isMesh&&x.geometry){
    assert(x.geometry.attributes.position.count>0);
    if(x.name.endsWith(':stroke')){assert(grayColor(x.material.color));grayMeshes++;}
   }
  });
  assert(grayMeshes>=4);
  for(const [key,kind] of [['free','jump'],['formal','formal'],['study','study']]){
   r.setLayer(key,false);
   assert.equal(at(r,kind).length,0);
   assert.equal(r.inspect().visible.filter(v=>v.kind!=='review').length,4-(kind==='study'?2:1));
   assert(r.inspect().focus);r.setLayer(key,true);
  }
  assert.equal(r.exitFocus(),true);Object.assign(camera,before);
  assert.deepEqual(camera,before);
  assert.equal(at(r,'study').length,0);
  assert.equal(r.inspect().focus,null);
  assert.deepEqual(await r.fingerprints(),baseline);
  r.setGrayscale(false);r.clearJump();r.select(null);
  assert.equal(r.inspect().jump,null);assert.equal(r.inspect().selection,null);
  assert.deepEqual(await r.fingerprints(),baseline);r.dispose();
 });
}

test('reject malformed or unauthorized official fixture instead of upgrading it',()=>{
 const T=engines[0][1], d=JSON.parse(JSON.stringify(REVIEW_GRAPH));
 d.routes[0].grant='not-confirmed';
 assert.throws(()=>createRelations({THREE:T,definition:d}),/正式关系必须/);
 const cloned=JSON.parse(JSON.stringify(REVIEW_GRAPH)); cloned.synthetic=false;
 assert.throws(()=>createRelations({THREE:T,definition:cloned}),/隔离/);
 assert.throws(()=>normalizeAnchors([{id:'x',position:[4,NaN,2]}]),/坐标/);
 assert.throws(()=>normalizeAnchors([{id:'x',position:[0,0,0]},{id:'x',position:[1,0,0]}]),/重复/);
 const r=createRelations({THREE:T});
 r.setAnchors('galaxy',[...galaxy,{id:'candidate',name:'待探索',position:[4,0,12],status:'candidate'}]);
 r.setScope('galaxy');
 assert.equal(r.setJump('P-ML-01','candidate'),false);
 r.dispose();
});

test('legend still differentiates three real line styles, glyphs and labels in grayscale',async()=>{
 const c=await readFile(new URL('./relations.css',import.meta.url),'utf8');
 const rows=['formal','jump','study'].map(k=>LEGENDS[k]);
 for(const k of ['style','symbol','title'])assert.equal(new Set(rows.map(x=>x[k])).size,3);
 assert.match(c,/a10-color-neutral-view[^{]*\{\s*filter: grayscale\(1\)/);
 assert.match(c,/a10-line-swatch-formal[^{}]*\{[^}]+double/);
 assert.match(c,/a10-line-swatch-jump[^{}]*\{[^}]+dashed/);
 assert.match(c,/a10-line-swatch-study[^{}]*\{[^}]+solid/);
});

// Narrow DOM law test: real Three camera projection, not substitute hardware proof.
class ClassList {
 constructor(){this.names=new Set();}
 toggle(x,force){if(force){this.names.add(x);return true;}this.names.delete(x);return false;}
}
class Doc {
 createElement(tag){return new Elem(this,tag);}
 createTextNode(t){const e=new Elem(this,'#text');e.textContent=t;return e;}
}
class Elem {
 constructor(doc,tag){
   this.ownerDocument=doc;this.tag=tag;this.dataset={};this.style={};this.classList=new ClassList();
   this.listeners={};this.children=[];this.attrs={};this.rect={left:0,top:0,width:1200,height:750};
 }
 getBoundingClientRect(){return this.rect;}
 append(...els){for(const e of els){this.children.push(e);e.parent=this;}}
 setAttribute(k,v){this.attrs[k]=v;}
 addEventListener(k,fn){this.listeners[k]=fn;}
 remove(){const a=this.parent?.children;if(a){a.splice(a.indexOf(this),1);this.parent=null;}}
 fire(k){this.listeners[k]?.({target:this});}
}
const walk=(elem,pred)=>[...(pred(elem)?[elem]:[]),...elem.children.flatMap(x=>walk(x,pred))];
test('native DOM binding contract projects with camera and exposes action selectors',async()=>{
 const T=engines[0][1], r=compose(T), doc=new Doc(), host=doc.createElement('div'), c=doc.createElement('canvas');
 const hits=[], buttons=[];
 const base=await r.fingerprints();
 r.mountLabels(host,c);
 r.mountControls(host,{onFocusChange:(...args)=>hits.push(args),onLayerChange:(...args)=>buttons.push(args)});
 for (const x of ['free','formal','study'])assert.equal(walk(host,e=>e.dataset.a10LineLayer===x).length,1);
 const enter=walk(host,e=>e.dataset.a10Focus==='enter')[0], exit=walk(host,e=>e.dataset.a10Focus==='exit')[0];
 enter.fire('click');
 assert.deepEqual(hits,[['before-enter','exam-review'],['enter','exam-review']]);
 assert(r.inspect().focus);
 r.setJump(G,W);
 const camera=new T.PerspectiveCamera(47,1200/750,.1,100000);
 camera.position.set(-30,235,680);camera.lookAt(-38,20,-68);camera.updateMatrixWorld();
 const proof=r.updateLabels(camera);
 assert(proof.some(p=>p.kind==='formal'));assert(proof.some(p=>p.kind==='jump'));
 assert(proof.some(p=>p.text.startsWith('01 ')));assert(proof.some(p=>p.text.startsWith('03 ')));
 assert.deepEqual(r.inspect().labelProof,proof);
 const toggle=walk(host,e=>e.dataset.a10LineLayer==='free')[0];toggle.checked=false;toggle.fire('change');
 assert.deepEqual(buttons,[['free',false]]);assert.equal(r.inspect().layerVisibility.free,false);
 assert(r.inspect().jump);
 exit.fire('click');assert.equal(r.inspect().focus,null);
 assert.deepEqual(hits.at(-1),['exit','exam-review']);
 assert.deepEqual(await r.fingerprints(),base);
 camera.lookAt(-30,235,1000);camera.updateMatrixWorld();
 assert.equal(r.updateLabels(camera).length,0);
 r.dispose();assert.equal(host.children.length,0);
});
