import assert from 'node:assert/strict';
import {test} from 'node:test';
import {mountGuide} from './guide.mjs';

// A minimal DOM event fixture: exercise the module's real handlers and element shape, not CSS/paint.
// A connected browser remains an independent integration requirement.
class El{
  constructor(tag,doc){
    this.tagName=tag;this.ownerDocument=doc;this.attrs=new Map();this.dataset={};
    this.className='';this.value='';this.checked=false;this.hidden=false;
    this.children=[];this.owner=null;this.handlers={};this.textContent='';
    this.classList={add:x=>{this.className=[...new Set([...this.className.split(' ').filter(Boolean),x])].join(' ');},
      remove:x=>{this.className=this.className.split(' ').filter(y=>y!==x).join(' ');}};
  }
  get id(){return this.getAttribute('id')||'';}
  get href(){return this.getAttribute('href')||'';}
  get isConnected(){let n=this;while(n.owner)n=n.owner;return n===this.ownerDocument.body||n===this.ownerDocument.head;}
  get firstElementChild(){return this.children.find(x=>x instanceof El)||null;}
  setAttribute(k,v){this.attrs.set(k,String(v));if(k.startsWith('data-'))this.dataset[k.slice(5).replace(/-([a-z])/g,(_,x)=>x.toUpperCase())]=String(v);}
  getAttribute(k){return this.attrs.get(k)??null;}
  append(...args){for(const x of args){
    if(x instanceof El){x.owner=this;this.children.push(x);}
    else{assert.ok(typeof x==='string','only element or text is appended');this.children.push(x);}
  }}
  replaceChildren(...args){for(const x of this.children)if(x instanceof El)x.owner=null;this.children=[];this.append(...args);}
  contains(x){return x===this||this.children.some(y=>y instanceof El&&y.contains(x));}
  focus(){this.ownerDocument.activeElement=this;}
  setSelectionRange(a,b){this.selectionStart=a;this.selectionEnd=b;}
  addEventListener(k,fn){this.handlers[k]??=new Set();this.handlers[k].add(fn);}
  removeEventListener(k,fn){this.handlers[k]?.delete(fn);}
  event(k,more={}){
    const e={target:this,defaultPrevented:false,preventDefault(){this.defaultPrevented=true;},stopPropagation(){},...more};
    for(const f of this.handlers[k]||[])f(e);
    return e;
  }
  click(){
    if(this.getAttribute('disabled')!==null)return;
    this.focus();const e=this.event('click');
    if(!e.defaultPrevented&&this.getAttribute('type')==='submit'){
      let form=this.owner;while(form&&form.tagName!=='form')form=form.owner;form?.event('submit');
    }
  }
  select(value){this.checked=value;this.event('change');}
  input(value){this.value=value;this.event('input');}
  matches(q){
    if(q.startsWith('#'))return this.id===q.slice(1);
    if(q.startsWith('.'))return this.className.split(' ').includes(q.slice(1));
    const m=q.match(/^([a-z0-9-]+)?((?:\[[a-z0-9-]+(?:="[^"]*")?\])*)$/i);
    if(!m)return false;
    if(m[1]&&m[1]!==this.tagName)return false;
    return [...m[2].matchAll(/\[([a-z0-9-]+)(?:="([^"]*)")?\]/gi)].every(([,a,b])=>{
      const v=this.getAttribute(a);
      return b===undefined?v!==null:v===b;
    });
  }
  querySelectorAll(q){
    return this.children.flatMap(n=>n instanceof El?[...(n.matches(q)?[n]:[]),...n.querySelectorAll(q)]:[]);
  }
  querySelector(q){return this.querySelectorAll(q)[0]||null;}
}

function fixture(){
  const doc={createElement(tag){return new El(tag,this);},
    querySelectorAll(q){return [...this.head.querySelectorAll(q),...this.body.querySelectorAll(q)];},
    querySelector(q){return this.querySelectorAll(q)[0]||null;},getElementById(id){return this.querySelector('#'+id);}};
  doc.head=doc.createElement('head');doc.body=doc.createElement('body');doc.activeElement=doc.body;
  const scope={workspace:'personal',level:'overview'};
  const changes=[],created=[],located=[];
  const root=doc.createElement('div');root.setAttribute('id','guide-panel');
  const trigger=doc.createElement('button');trigger.setAttribute('id','guide-toggle');
  doc.body.append(trigger,root);
  const guide=mountGuide({root, getScope:()=>scope,
    onCreate:v=>created.push(v),onLocate:v=>located.push(v),onChange:(s,e)=>changes.push([s,e])});
  trigger.addEventListener('click',()=>guide.open());
  const id=name=>{const e=doc.getElementById(name);assert.ok(e,'missing #'+name);return e;};
  const text=v=>id('a2-guide-text').input(v);
  const click=idn=>id(idn).click();
  const submit=v=>{text(v);click('a2-guide-send');};
  return {doc,root,scope,click,id,text,submit,guide,changes,created,located};
}

test('UI handlers expose stable selectors and preserve draft and focus without graph writes',()=>{
  const {doc,root,id,click,text,submit,guide,created,located}=fixture();
  try{
    assert.equal(root.hidden,false);
    assert.equal(id('a2-guide-view').hidden,true);
    assert.match(doc.querySelector('link[data-a2-guide-style]').href,/guide\.css$/);
    click('guide-toggle');
    assert.equal(id('guide-toggle').getAttribute('aria-expanded'),'true');
    assert.equal(doc.activeElement.id,'a2-guide-text');
    text('尚未发送');
    for(const mode of ['solid','hologram','icon']){
      click('a2-guide-form-'+mode);
      assert.equal(id('a2-guide-form-'+mode).getAttribute('aria-pressed'),'true');
      assert.equal(id('a2-guide-text').value,'尚未发送');
      assert.equal(guide.inspect().guide.appearance,mode);
    }
    click('a2-guide-close');
    assert.equal(doc.activeElement.id,'guide-toggle');
    click('guide-toggle');
    assert.equal(id('a2-guide-text').value,'尚未发送');
    click('a2-guide-skip');
    assert.equal(guide.inspect().introSkipped,true);
    assert.equal(id('a2-guide-view').hidden,true);
    click('guide-toggle');
    submit('我想了解一下注意力机制');
    assert.equal(guide.inspect().counts.planets,0);
    assert.equal(guide.inspect().activeView,'dialogue');
    assert.equal(root.querySelectorAll('[data-guide-message]').length,2);
    submit('创建机器学习星球');
    const p=id('a2-guide-proposal'), version=p.getAttribute('data-proposal-version');
    const firstId=p.getAttribute('data-proposal-id');
    click('a2-guide-cancel');
    assert.equal(guide.inspect().counts.planets,0);
    click('a2-guide-suggestions');
    const review=root.querySelector('[data-guide-action="review"]');
    assert.ok(review);review.click();
    assert.equal(id('a2-guide-proposal').getAttribute('data-proposal-id'),firstId);
    assert.equal(Number(id('a2-guide-proposal').getAttribute('data-proposal-version')),Number(version)+1);
    const confirm=id('a2-guide-confirm');
    confirm.click();confirm.click();
    assert.equal(created.length,1);
    assert.equal(guide.inspect().counts.knowledge,0);
    click('a2-guide-locate-result');
    assert.equal(located[0].id,'A2-planet-718cz4');
    click('a2-guide-dialogue');
    submit('创建机器学习星球并收录我选的知识');
    const linear=root.querySelector('input[data-guide-check="A2-knowledge-1nsk13n"]');
    assert.ok(linear);linear.select(true);
    assert.equal(root.querySelector('input[data-guide-check="A2-knowledge-1tsrg57"]').checked,false);
    click('a2-guide-confirm');
    assert.equal(guide.inspect().counts.knowledge,1);
    assert.ok(root.querySelector('[data-guide-receipt]'));
  } finally{ guide.dispose(); }
});

test('manual form routes seed to runtime, while focused recommendations have no DOM bubble',()=>{
  const {root,scope,id,click,guide,created}=fixture();
  try{
    guide.open('manual');
    id('a2-guide-domain').input('高山冰川');
    id('a2-guide-galaxy').input('地球科学');
    id('a2-guide-seed').input('701');
    click('a2-guide-preview-create');
    assert.equal(guide.inspect().counts.planets,0);
    click('a2-guide-confirm');
    assert.equal(created[0].domain.seed,701);
    assert.equal(created[0].domain.name,'高山冰川');
    scope.level='reading';
    guide.update(scope);
    const spec={domain:'盐湖生物学',source:{kind:'fixture-event',label:'文本审阅样板',
      eventId:'guide-read-001',version:2,input:'测试语境',note:'此事件不是作者的图谱授权。'}};
    const p=guide.offerSuggestion(spec);
    assert.equal(id('a2-guide-view').hidden,true);
    assert.equal(id('a2-guide-bubble').hidden,true);
    assert.equal(guide.inspect().bubble,null);
    assert.equal(guide.inspect().counts.planets,1);
    scope.level='surface';
    guide.update(scope);
    guide.open('suggestions');
    const source=root.querySelector('[data-guide-suggestion="'+p.suggestionId+'"][data-guide-action="source"]');
    assert.ok(source);source.click();
    assert.ok(root.querySelector('[data-guide-basis-id="guide-read-001"]'));
    source.click();
    guide.invalidateBasis({eventId:'guide-read-001',version:2,reason:'测试原文已变更'});
    assert.equal(root.querySelector('[data-guide-suggestion-id="'+p.suggestionId+'"]').getAttribute('data-guide-status'),'invalid');
    assert.equal(root.querySelector('[data-guide-suggestion="'+p.suggestionId+'"][data-guide-action="review"]'),null);
  } finally{ guide.dispose(); }
});

