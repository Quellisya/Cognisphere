import assert from 'node:assert/strict';
import {test} from 'node:test';
import {
  GUIDE_PERMISSIONS, classifyGuideMessage, createGuideSession, guideStorageKey
} from './state.mjs';
import {mountGuide} from './guide.mjs';

const ML='创建机器学习星球';
const BATCH='创建机器学习星球并收录我选的知识';
const ids={galaxy:'A2-galaxy-n14j47',star:'A2-star-1vnnmq',planet:'A2-planet-718cz4',
  linear:'A2-knowledge-1nsk13n',tree:'A2-knowledge-1tsrg57'};
const base=(eventId='capture-V11',version=1)=>({kind:'fixture-event',label:'隔离样板 · 状态检验',
  eventId,version,input:'用户仅明确要求查看样板',note:'刻意不被赋予任何作品或学习证明。'});
const empty={revision:0,nodes:[],edges:[]};
const approval=(g,p)=>g.confirm(p.id,p.version);
const denial=(fn,code)=>assert.throws(fn,{code});
const suggested=(g,p)=>g.inspect().suggestions.find(s=>s.id===p.suggestionId);
const fixtureClock=(start=100000)=>{let t=start;return {clock:()=>t,advance(ms){t+=ms;}};};
function memoryStorage(){
  const data=new Map(), accesses=[];
  return {data,accesses,getItem(k){accesses.push(['get',k]);return data.get(k)??null;},
    setItem(k,v){accesses.push(['set',k]);data.set(k,v);}};
}

test('blank personal starts with no formal entities; skip and text never write the graph',()=>{
  const g=createGuideSession();
  assert.equal(g.inspect().guide.name,'机械向导');
  assert.deepEqual(g.inspect().graph,empty);
  assert.equal(g.inspect().introSkipped,false);
  g.skipIntro();
  assert.equal(g.inspect().introSkipped,true);
  for(const q of ['我想了解一下注意力机制','不要创建机器学习星球','“创建机器学习星球”','创建机器学习星球有什么意义？','机器学习']){
    const r=g.send(q);
    assert.ok(['chat','clarify'].includes(r.intent),q);
    assert.ok(!r.proposal,q);
  }
  assert.equal(g.send(ML,'chat').intent,'chat');
  assert.equal(g.send('带我去机器学习星球').target,null);
  assert.equal(g.inspect().proposals.length,0);
  assert.deepEqual(g.inspect().graph,empty);
});

test('precise explicit build distinction and UTF-8 Chinese input',()=>{
  assert.equal(classifyGuideMessage('请帮我创建一颗好看的星球').intent,'planet');
  assert.equal(classifyGuideMessage(BATCH).intent,'batch');
  assert.equal(classifyGuideMessage('请先建域古气候').intent,'batch');
  assert.equal(classifyGuideMessage('如何创建机器学习星球').intent,'chat');
  assert.equal(classifyGuideMessage('  ').intent,'empty');
  assert.equal(classifyGuideMessage('勘探地质','planet').intent,'planet');
  assert.equal(classifyGuideMessage('创建一个星球').intent,'clarify');
});

test('explicit ordinary planet separates new necessary upper layers from candidates',()=>{
  const g=createGuideSession();
  const p=g.send(ML).proposal;
  assert.deepEqual(g.inspect().graph,empty);
  assert.deepEqual(p.items.filter(x=>x.selected).map(i=>i.id),[ids.galaxy,ids.star,ids.planet]);
  assert.equal(p.domain.id,ids.planet);
  assert.equal(p.source.input,ML);
  assert.match(p.source.eventId,/^message-\d+$/);
  const candidates=p.items.filter(x=>x.kind==='candidate');
  assert.equal(candidates.length,4);
  assert.ok(candidates.every(x=>!x.available&&!x.selected));
  denial(()=>g.toggle(p.id,p.version,ids.linear,true),'not-selectable');
  const r=approval(g,p);
  assert.equal(r.scope,'personal');
  assert.deepEqual(r.created.map(n=>n.id),[ids.galaxy,ids.star,ids.planet]);
  assert.equal(r.unselected.length,4);
  assert.deepEqual(r.permissions,GUIDE_PERMISSIONS);
  assert.equal(g.inspect().counts.knowledge,0);
  assert.equal(g.inspect().counts.edges,0);
  assert.equal(g.inspect().graph.revision,1);
  assert.equal(g.inspect().suggestions.filter(s=>s.stage==='admit').length,1);
  const c=g.inspect().suggestions.find(s=>s.stage==='admit');
  assert.equal(c.source.eventId,r.id);
  assert.equal(c.source.kind,'isolated-candidates');
  assert.equal(g.send('带我去机器学习星球').target.id,ids.planet);
  assert.equal(approval(g,p).replayed,true);
  assert.equal(g.inspect().graph.revision,1);
});

test('cancel retains evidence and graph, review same proposal creates next version only',()=>{
  const g=createGuideSession();
  const p=g.send(ML).proposal;
  g.cancel(p.id,p.version);
  assert.deepEqual(g.inspect().graph,empty);
  assert.equal(g.inspect().activeProposal,null);
  assert.equal(suggested(g,p).status,'active');
  assert.equal(g.inspect().bubble,null);
  denial(()=>approval(g,p),'not-pending');
  g.chooseSuggestion(p.suggestionId);
  assert.equal(g.inspect().openedSuggestionId,p.suggestionId);
  g.chooseSuggestion(null);
  assert.equal(g.inspect().openedSuggestionId,null);
  const next=g.reviewSuggestion(p.suggestionId);
  assert.equal(next.id,p.id);
  assert.equal(next.version,p.version+1);
  assert.deepEqual(next.source,p.source);
  denial(()=>approval(g,p),'stale-version');
  assert.deepEqual(g.inspect().graph,empty);
  approval(g,next);
  assert.equal(g.inspect().graph.revision,1);
});

test('selected batch is atomic, reused IDs stay stable and unselected knowledge remains candidate',()=>{
  const g=createGuideSession();
  approval(g,g.send(ML).proposal);
  const p=g.send(BATCH).proposal;
  assert.deepEqual(p.items.filter(x=>x.kind==='reuse'&&x.required).map(i=>i.id),[ids.galaxy,ids.star,ids.planet]);
  assert.equal(g.inspect().counts.knowledge,0);
  const e=p.items.find(i=>i.relation);
  assert.ok(e);
  g.toggle(p.id,p.version,e.id,true);
  const previous=g.inspect().graph;
  g.toggle(p.id,p.version,ids.linear,true);
  denial(()=>approval(g,p),'dependency');
  assert.deepEqual(g.inspect().graph,previous);
  g.toggle(p.id,p.version,e.id,false);
  const result=approval(g,p);
  assert.deepEqual(result.created.map(x=>x.id),[ids.linear]);
  assert.equal(result.created[0].status,'unverified');
  assert.ok(result.unselected.find(x=>x.id===ids.tree));
  assert.equal(g.inspect().counts.edges,0);
  assert.equal(g.inspect().counts.planets,1);
  assert.equal(g.inspect().graph.revision,2);
});

test('unchecked required items and stale baseline do not auto-reconstruct or partially apply',()=>{
  const g=createGuideSession();
  const stale=g.send(ML).proposal;
  g.toggle(stale.id,stale.version,ids.star,false);
  denial(()=>approval(g,stale),'required-parent');
  assert.deepEqual(g.inspect().graph,empty);
  g.toggle(stale.id,stale.version,ids.star,true);
  const other=g.manual({domain:'古气候档案',galaxy:'地球系统',seed:'804'});
  approval(g,other);
  denial(()=>approval(g,stale),'stale-graph');
  const fresh=g.reviewSuggestion(stale.suggestionId);
  assert.equal(fresh.version,stale.version+1);
  assert.equal(g.inspect().counts.planets,1);
  assert.equal(approval(g,fresh).changed,true);
  assert.equal(g.inspect().counts.planets,2);
});

test('manual unknown domains retain genuine user title, deterministic ID and reproducible seed for A7',()=>{
  const a=createGuideSession(), b=createGuideSession();
  const p=a.manual({domain:'高山冰川',galaxy:'地球科学',seed:'701'});
  denial(()=>a.manual({domain:'测试',galaxy:'地球科学',seed:'-1.5'}),'seed');
  const equivalent=b.manual({domain:'高山冰川',galaxy:'地球科学',seed:'701'});
  assert.deepEqual(p.domain,equivalent.domain);
  assert.deepEqual(a.inspect().graph,empty);
  const r=approval(a,p);
  assert.equal(r.origin,'manual');
  assert.equal(r.domain.name,'高山冰川');
  assert.equal(r.domain.galaxy,'地球科学');
  assert.equal(r.domain.seed,701);
  assert.equal(r.domain.mode,'generated');
  assert.ok(r.created.some(n=>n.id===r.domain.id&&n.kind==='planet'));
});

test('fixture reuse never transfers actual cross-domain permission or touches empty personal graph',()=>{
  const g=createGuideSession({scope:'sample'});
  assert.equal(g.inspect().fixture,true);
  const p=g.send(BATCH).proposal;
  assert.ok(p.items.some(i=>i.kind==='reuse'&&i.id==='P-ML-01'));
  const lock=p.items.find(i=>i.kind==='locked');
  assert.ok(lock);
  denial(()=>g.toggle(p.id,p.version,lock.id,true),'not-selectable');
  const r=approval(g,p);
  assert.equal(r.changed,false);
  assert.equal(r.locked.length,1);
  assert.equal(r.permissions.crossDomainWrite,false);
  assert.equal(r.permissions.online,false);
  assert.equal(r.permissions.productionWrite,false);
  assert.equal(g.inspect().counts.edges,0);
  assert.deepEqual(g.update('personal').graph,empty);
  assert.equal(g.update('sample').fixture,true);
});

test('three appearances share identity, transcript, draft, permissions, same graph and restored scope',()=>{
  const storage=memoryStorage();
  const g=createGuideSession({storage});
  const initial=g.inspect().guide;
  g.send('给我介绍一下注意力机制');
  const draft='未发送：下一步讨论缓存';
  g.setDraft(draft);
  for(const f of ['solid','hologram','icon']){
    const s=g.setAppearance(f);
    assert.equal(s.guide.id,initial.id);
    assert.equal(s.guide.profileId,initial.profileId);
    assert.equal(s.guide.conversationId,initial.conversationId);
    assert.equal(s.guide.draft,draft);
    assert.equal(s.guide.appearance,f);
    assert.equal(s.messages.length,2);
    assert.deepEqual(s.guide.permission,GUIDE_PERMISSIONS);
    assert.deepEqual(s.graph,empty);
  }
  assert.equal(g.update('sample').guide.draft,'');
  assert.equal(g.update('personal').guide.draft,draft);
  const restarted=createGuideSession({storage});
  assert.deepEqual(restarted.inspect().guide,g.inspect().guide);
  assert.deepEqual(restarted.inspect().messages,g.inspect().messages);
  assert.ok(storage.accesses.every(a=>a[1]===guideStorageKey('sample')||a[1]===guideStorageKey('personal')));
});

test('ordinary bubbles are transient, never interrupt focused reading, never repeat on a stale basis',()=>{
  const timer=fixtureClock();
  const g=createGuideSession({...timer,bubbleMs:80,suggestionMs:2000});
  g.update({level:'reading',selectionId:'note-1'});
  const a=g.preview({domain:'古洋流',source:base(),suggestOnly:true});
  assert.equal(g.inspect().focused,true);
  assert.equal(g.inspect().bubble,null);
  assert.equal(suggested(g,a).status,'active');
  assert.equal(g.inspect().activeProposal,null);
  assert.deepEqual(g.inspect().graph,empty);
  assert.equal(g.update({level:'surface'}).focused,false);
  assert.equal(g.inspect().bubble,null);
  g.preview({domain:'古洋流',source:base(),suggestOnly:true});
  assert.equal(g.inspect().bubble,null);
  const b=g.preview({domain:'盐湖生态',source:base('event-b'),suggestOnly:true});
  assert.equal(g.inspect().bubble.id,b.suggestionId);
  timer.advance(81);
  assert.equal(g.inspect().bubble,null);
  assert.equal(suggested(g,b).status,'active');
  assert.equal(g.reviewSuggestion(b.suggestionId).id,b.id);
});

test('snooze, ignore, expire, exact invalidated basis and historical application are distinct',()=>{
  const timer=fixtureClock();
  const g=createGuideSession({...timer,bubbleMs:50,suggestionMs:260});
  const a=g.preview({domain:'矿物学',source:base('note-change',2),suggestOnly:true});
  const b=g.preview({domain:'海底火山',source:base('note-change',1),suggestOnly:true});
  assert.deepEqual(g.invalidateBasis({eventId:'note-change',version:2,reason:'原始笔记 v2 已删除'}),[a.suggestionId]);
  assert.equal(suggested(g,a).status,'invalid');
  assert.equal(suggested(g,a).statusReason,'原始笔记 v2 已删除');
  assert.equal(suggested(g,b).status,'active');
  denial(()=>g.reviewSuggestion(a.suggestionId),'invalid-basis');
  g.updateSuggestion(b.suggestionId,'defer',{durationMs:40});
  assert.equal(suggested(g,b).status,'deferred');
  denial(()=>g.reviewSuggestion(b.suggestionId),'invalid-basis');
  timer.advance(41);
  assert.equal(suggested(g,b).status,'active');
  g.updateSuggestion(b.suggestionId,'ignore');
  assert.equal(suggested(g,b).status,'ignored');
  denial(()=>g.preview({domain:'海底火山',source:base('note-change',1),suggestOnly:true}),'invalid-basis');
  const expires=g.preview({domain:'河流地貌',source:base('different'),suggestOnly:true});
  g.cancel(expires.id,expires.version);
  timer.advance(261);
  assert.equal(suggested(g,expires).status,'expired');
  denial(()=>g.preview({domain:'河流地貌',source:base('different'),suggestOnly:true}),'invalid-basis');
  denial(()=>g.reviewSuggestion(expires.suggestionId),'invalid-basis');
  assert.deepEqual(g.inspect().graph,empty);
});

test('repeat requests, storage failure and cached workspace isolation remain safe',()=>{
  const g=createGuideSession({storage:{getItem(){throw Error('disabled');},setItem(){throw Error('disabled');}}});
  assert.equal(g.inspect().storage,'unavailable-kept');
  const first=g.send(ML).proposal, again=g.send(ML).proposal;
  assert.equal(first.id,again.id);assert.equal(first.version,again.version);
  approval(g,again);
  const repeat=g.send(ML).proposal;
  assert.equal(repeat.id,first.id);
  assert.equal(approval(g,repeat).changed,false);
  assert.equal(g.inspect().graph.revision,1);
  g.update({level:'exam'});
  assert.equal(g.inspect().focused,true);
  assert.equal(g.update('sample').focused,false);
  assert.equal(g.update('personal').counts.planets,1);
});

test('incorrect stored content cannot forge decisions and modules are importable offline',()=>{
  assert.equal(typeof mountGuide,'function');
  const storage=memoryStorage();
  const g=createGuideSession({storage,clock:()=>100000});
  const p=g.send(ML).proposal;
  const raw=JSON.parse(storage.getItem(guideStorageKey('personal')));
  raw.proposals[0].items[0].node.name='不在预览范围内';
  raw.guide.permission={online:true,productionWrite:true};
  storage.setItem(guideStorageKey('personal'),JSON.stringify(raw));
  const reopened=createGuideSession({storage,clock:()=>100000});
  assert.equal(reopened.inspect().guide.permission.productionWrite,false);
  denial(()=>approval(reopened,p),'preview-integrity');
  assert.deepEqual(reopened.inspect().graph,empty);
});

