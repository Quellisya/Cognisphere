import assert from 'node:assert/strict';
import test from 'node:test';
import {normalisePresentationView,buildCeremonyQueue,createPlayback,mountPresentation} from './presentation.mjs';
import * as Growth from '../growth/growth.mjs';
import {compareConversion} from '../economy/fixture.mjs';
import {createEconomyState,projectEconomy} from '../economy/economy.mjs';

/* Narrow DOM stand-in. Verifies built elements/delegation, not rendered browser pixels. */
class Node {
 constructor(doc,tag){this.ownerDocument=doc;this.tagName=tag;this.childNodes=[];this.props=new Map;this.handlers=new Map;this.hidden=false;this.disabled=false;}
 get attributes(){return [...this.props].map(([name,value])=>({name,value}));}
 setAttribute(k,v){this.props.set(k,String(v));}
 getAttribute(k){return this.props.get(k)??null;}
 append(...kids){for(const k of kids){assert.notEqual(k,undefined);if(k instanceof Node)k.parent=this;this.childNodes.push(k);}}
 replaceChildren(...kids){this.childNodes=[];this.append(...kids);}
 get children(){return this.childNodes.filter(x=>x instanceof Node);}
 get textContent(){return this.childNodes.map(k=>k instanceof Node?k.textContent:String(k)).join(' ');}
 addEventListener(k,f){this.handlers.set(k,f);}
 removeEventListener(k,f){if(this.handlers.get(k)===f)this.handlers.delete(k);}
 contains(node){return node===this||this.children.some(c=>c.contains(node));}
 closest(tag){return this.tagName===tag?this:this.parent?.closest(tag)??null;}
 focus(){this.ownerDocument.activeElement=this;}
 querySelectorAll(tag){return [...(this.tagName===tag?[this]:[]),...this.children.flatMap(c=>c.querySelectorAll(tag))];}
}
const doc=()=>{const d={activeElement:null,defaultView:null,createElement(tag){return new Node(d,tag)}};return d;};
const all=(n,p)=>[...(p(n)?[n]:[]),...n.children.flatMap(c=>all(c,p))];
const by=(n,k,v)=>all(n,c=>c.getAttribute(k)===v)[0];
const pane=(n,id)=>by(n,'data-presentation-pane',id);
const action=(n,id)=>by(n,'data-presentation-action',id);
const fire=(root,target)=>{assert.ok(target);root.handlers.get('click')({target});};
const tab=(root,k)=>fire(root,by(root,'data-presentation-tab',k));
const clock=Date.UTC(2026,11,24,9);
const entry=[
 {id:'01',plotId:'P-ML-01|E17',knowledgeId:'K-ATTN',label:'注意力核验',outcome:'pass',changed:true,sourceRef:'demo/attn-proof'},
 {id:'02',plotId:'P-ML-01|west',knowledgeId:'K-TRANSFORMER',label:'Transformer',outcome:'fail',sourceRef:'demo/west-proof'},
 {id:'03',plotId:'P-GENERIC-A9|E17',knowledgeId:'K-GENERIC',label:'通用样板',outcome:'uncovered'},
 {id:'04',plotId:'P-ML-01|matrix',knowledgeId:'K-MATMUL',label:'矩阵通过但无新变化',outcome:'pass',changed:false,sourceRef:'demo/matrix-proof'},
 {id:'05',plotId:'P-GENERIC-A9|matrix',knowledgeId:'K-MATMUL',label:'矩阵独立复习',outcome:'pass',changed:true,sourceRef:'demo/retention-proof'},
];
const scheduler=()=>{let id=0;const jobs=new Map;return {after(fn){jobs.set(++id,fn);return id},cancel(token){jobs.delete(token)},
 step(){const next=jobs.entries().next().value;if(!next)return false;jobs.delete(next[0]);next[1]();return true;},size:()=>jobs.size}};
const runGrowth=(commands=[])=>Growth.replayGrowth(Growth.createGrowthState(clock),commands).state;
const growthView=(state=runGrowth(),t=state.wallMs)=>Growth.projectGrowth(state,t);
const input=()=>({nowMs:clock,growth:growthView(),economy:projectEconomy(createEconomyState(clock),clock),available:[{id:'build.recommend',label:'模拟推荐',group:'五阶段',enabled:true},{id:'build.verify',label:'核验',group:'五阶段',enabled:false}],audition:{mode:'buildings',isolated:true,scenarioLabel:'独立合成学习工作台'}});
const phase=n=>{const scenario=Growth.getGrowthScenarios(clock);return growthView(runGrowth(scenario.phases.ai[n]))};
const fields=(n,name)=>by(n,'data-field-value',name)?.textContent;

test('normalise view never adds action IDs, receipts or counts to source input',()=>{
 const v=Object.freeze({available:[{id:'wrong',enabled:1},{id:'ok',enabled:true},{id:'ok',enabled:false,label:'dup'},{}],comparison:{receiptId:'same'}});
 const p=normalisePresentationView(v);
 assert.deepEqual(p.available.map(x=>[x.id,x.enabled]),[['wrong',false],['ok',true]]);
 assert.equal(p.comparison.receiptId,'same');
 assert.equal(p.ceremony.items.length,0);
 assert.equal(v.available.length,4);
});
test('verified real changes only; failed/uncovered/pending, unchanged and duplicates never drive camera',()=>{
 assert.deepEqual(buildCeremonyQueue([...entry,entry[0],{outcome:'pending',plotId:'pending'}]).map(i=>i.id),['01','05']);
 const ticks=scheduler(), seen=[],core=[];
 const c=createPlayback({...ticks,focusPlot:(plot)=>seen.push(plot),focusCore:m=>core.push(m.reason)});
 c.load({id:'fixture-1',items:entry});
 assert.equal(c.play(),true);
 assert.deepEqual(seen,[entry[0].plotId]);
 assert.equal(ticks.step(),true);
 assert.deepEqual(seen,[entry[0].plotId,entry[4].plotId]);
 c.skip();
 assert.equal(ticks.size(),0);
 assert.equal(c.state().status,'skipped');
 assert.equal(core.length,1);
 assert.equal(c.play(),true);
 c.exit();
 assert.equal(ticks.step(),false);
 assert.equal(c.state().status,'exited');
});
test('re-renders do not restart active play, and reduced-motion bypasses automatic camera',()=>{
 const ticks=scheduler(),seen=[];
 const c=createPlayback({...ticks,focusPlot:plot=>seen.push(plot)});
 c.load({id:'x',items:entry});c.play();c.load({id:'x',items:entry});
 assert.equal(ticks.size(),1);ticks.step();ticks.step();assert.equal(c.state().status,'complete');
 assert.equal(seen.length,2);
 c.load({id:'x',items:entry});assert.equal(c.state().status,'complete');
 c.load({id:'y',items:[entry[1]]});c.play();assert.equal(c.state().status,'complete');assert.equal(seen.length,2);
 let reducedCalls=0;
 const calm=createPlayback({reducedMotion:true,focusPlot:()=>reducedCalls++});
 calm.load({id:'z',items:entry});calm.play();
 assert.equal(calm.state().status,'complete');assert.equal(reducedCalls,0);
 c.dispose();calm.dispose();assert.equal(ticks.size(),0);
});
test('real growth phases, separate metrics and actual target conditions show up, disabled actions never dispatch',()=>{
 const d=doc(),r=d.createElement('div'),intents=[];
 const panel=mountPresentation({root:r,onIntent:x=>intents.push(x),reducedMotion:true});
 const model=input();
 for(let i=0;i<5;i++){
  const p={...model,growth:phase(i),selectedPlotId:'P-ML-01|E17'};
  panel.render(p);
  const tile=all(pane(r,'plots'),n=>n.getAttribute('data-plot-id')==='P-ML-01|E17'&&n.getAttribute('data-phase')!==null)[0];
  assert.equal(tile.getAttribute('data-phase'),String(i));assert.equal(tile.getAttribute('data-selected-plot'),'true');
  assert.ok(fields(tile,'mastery'));assert.ok(fields(tile,'practice'));assert.ok(fields(tile,'maturity'));
 }
 fire(r,by(r,'data-intent','build.verify'));fire(r,by(r,'data-intent','build.recommend'));
 assert.deepEqual(intents,['build.recommend']);
 tab(r,'goals');
 const target=by(r,'data-target-id','target.attention');
 assert.equal(target.getAttribute('data-target-met'),'true');
 assert.match(target.textContent,/要求 100%/);
 assert.match(target.textContent,/实践设施/);
 assert.match(target.textContent,/成熟细节/);
 panel.dispose();assert.equal(r.children.length,0);
});
test('pending audit is not elapsed work; recovery and evidence use raw receipts without dispatch',()=>{
 const d=doc(),r=d.createElement('div'),intents=[];
 const panel=mountPresentation({root:r,onIntent:x=>intents.push(x)});
 const scenario=Growth.getGrowthScenarios(clock).offline;
 const before=runGrowth(scenario.before), after=Growth.replayGrowth(before,[scenario.reopen]).state;
 const wait=phase(1),view0=input();
 panel.render({...view0,growth:growthView(before),recovery:{open:false,items:[]}});
 const audit=by(r,'data-project-id','audit-matrix');
 assert.equal(audit.getAttribute('data-project-status'),'pendingAudit');
 assert.match(audit.textContent,/待抽查/);
 assert.equal(audit.querySelectorAll('progress').length,0);
 assert.ok(all(r,n=>n.getAttribute('data-construction-status')==='waiting').length);
 assert.ok(all(r,n=>n.getAttribute('data-construction-status')==='authorized').length);
 panel.render({...view0,growth:growthView(after),recovery:{id:'return-one',fromMs:before.wallMs,toMs:after.wallMs,open:true,
  items:[{id:'eligible-01',label:'已确认完工',sourceRef:'synthetic-a9/offline/attention-initial',plotId:'P-ML-01|E17'}]}});
 tab(r,'playback');const p=pane(r,'playback');
 assert.equal(by(p,'data-recovery-open','true').getAttribute('data-recovery-count'),'1');
 fire(r,action(p,'recovery-trace'));
 assert.equal(panel.readUI().activeTab,'evidence');
 assert.match(pane(r,'evidence').textContent,/synthetic-a9\/offline\/attention-initial/);
 tab(r,'playback');fire(r,action(p,'recovery-skip'));
 assert.equal(panel.readUI().recoveryDismissed,true);assert.ok(by(p,'data-recovery-open','false'));
 fire(r,action(p,'recovery-open'));assert.ok(by(p,'data-recovery-open','true'));
 panel.render({...view0,growth:wait,recovery:{id:'return-one',open:false,items:[{id:'eligible-01',label:'已确认完工'}]}});
 assert.ok(by(p,'data-recovery-open','true'));
 assert.deepEqual(intents,[]);
 panel.dispose();
});
test('real equal-energy fixture appears alongside DP/LDP and playback controls never touch action dispatcher',()=>{
 const d=doc(),r=d.createElement('div'),calls=[],view=input();
 const panel=mountPresentation({root:r,onIntent:id=>calls.push(id),reducedMotion:true});
 const cmp=compareConversion({atMs:clock});
 const m={...view,comparison:cmp,ceremony:{id:'batch-1',items:entry},lastAction:{id:'sleep.batch',ok:true,label:'核验已完成'}};
 const readBefore=JSON.stringify(m);
 panel.render(m);tab(r,'core');
 assert.ok(fields(pane(r,'core'),'balance'));
 assert.ok(fields(pane(r,'core'),'estimated-dp'));
 assert.ok(fields(pane(r,'core'),'ldp'));
 assert.equal(pane(r,'core').querySelectorAll('tbody')[0].children.length,2);
 assert.match(pane(r,'core').textContent,/同量输入 · 同量产出/);
 tab(r,'playback');
 const p=pane(r,'playback');
 fire(r,action(p,'ceremony-play')); assert.ok(by(p,'data-ceremony-state','complete'));
 fire(r,action(p,'ceremony-replay')); assert.ok(by(p,'data-ceremony-state','complete'));
 fire(r,action(p,'ceremony-skip')); assert.equal(panel.readUI().activeTab,'core');
 tab(r,'playback');assert.ok(by(p,'data-ceremony-state','skipped'));
 const fail=all(p,n=>n.getAttribute('data-presentation-action')==='ceremony-trace'&&n.getAttribute('data-item-id')==='02')[0];
 fire(r,fail); assert.match(pane(r,'evidence').textContent,/未通过/);
 assert.match(pane(r,'evidence').textContent,/demo\/west-proof/);
 assert.equal(action(pane(r,'evidence'),'trace-focus'),undefined);
 assert.equal(JSON.stringify(m),readBefore);
 assert.deepEqual(calls,[]);
 panel.dispose();
});
test('synthetic source and blocked-storage reason are rendered as plain text, not HTML',()=>{
 const d=doc(),r=d.createElement('div'),calls=[];
 const v=input();const unsafe='<img src=https://private.invalid onerror=alert(1)>';
 const panel=mountPresentation({root:r,onIntent:id=>calls.push(id)});
 panel.render({...v,audition:{...v.audition,warning:unsafe},available:[],ceremony:{id:'ref',items:[{...entry[1],sourceRef:unsafe}]}});
 assert.ok(by(r,'data-isolated-storage-warning',''));assert.equal(r.querySelectorAll('img').length,0);
 tab(r,'playback');fire(r,action(pane(r,'playback'),'ceremony-trace'));
 assert.match(pane(r,'evidence').textContent,/private.invalid/);
 assert.equal(r.querySelectorAll('img').length,0);assert.deepEqual(calls,[]);
 panel.dispose();
});
