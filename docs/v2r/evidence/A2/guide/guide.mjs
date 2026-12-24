import {
  createGuideSession, GUIDE_FORMS, SUGGESTION_STATES, MAX_INPUT
} from './state.mjs';

const VIEWS = ['dialogue','manual','proposal','suggestions','receipt'];
const KIND = {galaxy:'星系',star:'管理恒星',planet:'星球',knowledge:'知识',edge:'关系'};
const ITEM = {reuse:'复用',new:'新增',candidate:'候选',locked:'权限锁定'};
const SCOPE = {personal:'空白个人宇宙',sample:'样板宇宙',demo:'样板宇宙',existing:'已有星图样板'};

export function mountGuide({
  root, onChange=()=>{}, onCreate=()=>{}, onLocate=()=>{}, getScope=null, storage=null,
  scope='personal', clock=Date.now, bubbleMs=10000, suggestionMs=86400000,
  trigger=null, addStyles=true
}={}) {
  if (!root || !root.ownerDocument) throw new TypeError('mountGuide requires an element');
  const doc=root.ownerDocument;
  const ctorScope=getScope?.()??scope;
  const session=createGuideSession({scope:ctorScope,storage,clock,bubbleMs,suggestionMs});
  session.update(ctorScope);
  let view=null, notice='', receipt=null, backTo=null, disposed=false;
  let formFields={domain:'',galaxy:'',seed:''}, dispatchGeneration=0;
  const panel=element('aside',{id:'a2-guide-view','aria-labelledby':'a2-guide-title'});
  const bubble=element('div',{id:'a2-guide-bubble','aria-label':'向导建议提示'});
  root.classList.add('a2g-host');
  root.replaceChildren(panel,bubble);
  root.hidden=false;
  if (addStyles && doc.head && !doc.querySelector('link[data-a2-guide-style]')) {
    const href=new URL('./guide.css',import.meta.url).href;
    if (![...doc.querySelectorAll('link[rel="stylesheet"]')].some(l=>l.href===href))
      doc.head.append(element('link',{rel:'stylesheet',href,'data-a2-guide-style':'true'}));
  }

  function element(tag,attrs={},...children) {
    const n=doc.createElement(tag);
    for(const [k,v] of Object.entries(attrs)) {
      if(v===null || v===undefined || v===false)continue;
      if(k==='class')n.className=v;
      else if(k==='text')n.textContent=v;
      else if(k==='value')n.value=v;
      else if(k==='checked')n.checked=Boolean(v);
      else n.setAttribute(k,v===true?'':String(v));
    }
    for (const c of children.flat(Infinity)) if(c!==null&&c!==undefined) n.append(c);
    return n;
  }
  function button(text,id,act,attrs={}) {
    const b=element('button',{type:'button',id,...attrs,text});
    b.addEventListener('click',act);return b;
  }
  function group(klass,...children){return element('div',{class:klass},...children);}
  function hint(text,attrs={}){return element('p',{class:'a2g-small',...attrs,text});}
  function subhead(text,id=null){return element('h3',{id,text});}
  const badge=(text,type)=>element('span',{class:'a2g-badge','data-guide-mark':type,text});
  function setView(next, focusSelector=null) {
    view=VIEWS.includes(next)?next:'dialogue';
    render(focusSelector||'#a2-guide-section-title');
  }
  function triggerElement(){return typeof trigger==='string'?doc.querySelector(trigger):trigger||doc.getElementById('guide-toggle');}
  function expose() {
    const s=session.inspect();
    const panelOpen=!s.focused&&!!view;
    return {...s,activeView:!s.focused?view:null,panelOpen,bubble:panelOpen?null:s.bubble,
      currentReceipt:receipt?.scope===s.workspace?receipt:s.latestReceipt,offline:true};
  }
  function notify(reason) {
    const s=expose();
    onChange(s,{reason});
    return s;
  }
  function updateExternal() {
    if (typeof getScope==='function') {
      const c=getScope();if(c) update(c,{notifyChange:false});
    }
  }
  function open(next='dialogue') {
    if(disposed)return expose();
    updateExternal();
    if(session.inspect().focused)return expose();
    if(!view)backTo=doc.activeElement;
    notice='';
    if(next==='core')next='suggestions';
    if(next==='create')next='manual';
    setView(next||'dialogue',next==='dialogue'?'#a2-guide-text':next==='manual'?'#a2-guide-domain':null);
    return notify('open');
  }
  function close({restoreFocus=true}={}) {
    if(disposed)return expose();
    const wasOpen=!!view;
    view=null;notice='';
    render();
    const target=(backTo?.isConnected&&backTo!==doc.body)?backTo:triggerElement();
    if(wasOpen&&restoreFocus&&target&&!panel.contains(target))target.focus?.({preventScroll:true});
    backTo=null;
    return notify('close');
  }
  function update(input={}, {notifyChange=true}={}) {
    if(disposed)return expose();
    const before=session.inspect();
    const after=session.update(input);
    if(before.workspace!==after.workspace){notice='';receipt=null;formFields={domain:'',galaxy:'',seed:''};++dispatchGeneration;}
    if(after.focused&&view){view=null;notice='';backTo=null;}
    render(null,before.workspace===after.workspace&&before.focused===after.focused&&before.guide.appearance===after.guide.appearance);
    return notifyChange?notify('context'):expose();
  }
  function setFocused(value) {
    if(disposed)return expose();
    if(session.inspect().focused===Boolean(value))return expose();
    session.setFocused(value);
    if(value){view=null;notice='';backTo=null;}
    render();return notify('focus');
  }
  function offerSuggestion(spec={}) {
    if(disposed)return {suppressed:true,status:'disposed'};
    try {
      const p=session.preview({...spec,suggestOnly:true});
      render(null,true);
      notify('background-suggestion');
      return p;
    } catch(err) {
      // Stale / ignored sources never generate replacement bubbles, previews or writes.
      if(err?.code==='invalid-basis')return {suppressed:true,status:err.code};
      throw err;
    }
  }
  function invalidateBasis(spec) {
    if(disposed)return [];
    const changed=session.invalidateBasis(spec);
    if(changed.length){render();notify('basis-invalidated');}
    return changed;
  }
  function apply(reason,fn,{focus=null,rebuild=true}={}) {
    notice='';
    try {
      const result=fn();
      render(focus,!rebuild);
      notify(reason);
      return result;
    } catch(e) {
      notice=String(e?.message||'此操作未完成。');
      render(focus);
      notify(reason+'-blocked');
      return null;
    }
  }
  function locate(node){
    if(node?.id)onLocate({id:node.id,kind:node.kind,name:node.name,workspace:session.inspect().workspace});
  }
  function confirm(p) {
    const result=apply('confirm',()=>{
      const r=session.confirm(p.id,p.version);
      receipt=r;view='receipt';
      return r;
    },{focus:'#a2-guide-section-title'});
    if(!result?.changed||result.replayed)return;
    const generation=++dispatchGeneration;
    const visualError=()=>{
      if(disposed||generation!==dispatchGeneration)return;
      notice='隔离变更已记录，但三维场景未能更新。此处仍保留回执。';
      render();notify('preview-geometry-failed');
    };
    try { Promise.resolve(onCreate(result)).catch(visualError); }
    catch { visualError(); }
  }
  function draftForm(s) {
    const form=element('form',{class:'a2g-compose'});
    const label=element('label',{for:'a2-guide-text',text:'给机械向导发消息'});
    const text=element('textarea',{id:'a2-guide-text',rows:3,maxlength:MAX_INPUT,
      placeholder:'例如：我想了解注意力机制',value:s.guide.draft});
    const intent=element('select',{id:'a2-guide-intent','aria-label':'发送方式'},[
      ['auto','自动判断'],['chat','只讨论'],['planet','预览一颗星球'],['batch','预览星球与可选知识'],['locate','定位已有对象']
    ].map(([value,title])=>element('option',{value,text:title})));
    const send=element('button',{id:'a2-guide-send',type:'submit',class:'a2g-primary',text:'发送'});
    let lastIntent='auto';
    intent.addEventListener('change',()=>{ lastIntent=intent.value; });
    text.addEventListener('input',()=>{session.setDraft(text.value);notify('draft');});
    const deliver=()=>{
      const before=session.inspect();
      apply('message',()=>{
        const r=session.send(text.value,lastIntent);
        if(r.proposal){view='proposal';session.dismissBubble();}
        else if(r.intent==='suggestions')view='suggestions';
        if(r.target)locate(r.target);
        if(r.intent==='empty')notice='先写一条消息。';
        return r;
      },{focus:()=>view==='dialogue'?'#a2-guide-text':'#a2-guide-section-title'});
      if (before.focused) close({restoreFocus:false});
    };
    form.addEventListener('submit',e=>{e.preventDefault();deliver();});
    text.addEventListener('keydown',e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)&&!e.isComposing){e.preventDefault();deliver();}});
    form.append(label,text,group('a2g-compose-row',intent,send));
    return form;
  }
  function dialogue(s) {
    const entries=s.messages.slice(-24);
    const list=element('ol',{class:'a2g-history','aria-label':'隔离文字对话'});
    if(!entries.length)list.append(element('li',{class:'a2g-first'},'你好，我是机械向导。我可以陪你讨论，或帮你预览一颗星球。'));
    for(const m of entries)list.append(element('li',{'data-guide-message':m.role,'data-guide-message-id':m.id},
      element('span',{class:'a2g-speaker',text:m.role==='you'?'你':'机械向导'}),element('p',{text:m.text})));
    const calm=hint('普通聊天和定位不修改星图。需要建图时，先看提案和作用范围。');
    return [subhead('文字对话','a2-guide-section-title'),calm,list,draftForm(s)];
  }
  function manual() {
    const form=element('form',{class:'a2g-compose'});
    const fields=[
      ['domain','a2-guide-domain','星球名称','例如：海洋环流',56,true],
      ['galaxy','a2-guide-galaxy','所属星系（可选）','例如：地球科学',56,false],
      ['seed','a2-guide-seed','建模种子（可选）','留空即用稳定种子',10,false]
    ];
    for(const [key,id,label,placeholder,maxlength,required] of fields){
      const e=element('input',{id,type:'text',placeholder,maxlength,required,value:formFields[key],autocomplete:'off'});
      if(key==='seed')e.setAttribute('inputmode','numeric');
      e.addEventListener('input',()=>{formFields[key]=e.value;});
      form.append(element('label',{for:id,text:label}),e);
    }
    form.append(element('button',{type:'submit',id:'a2-guide-preview-create',class:'a2g-primary',text:'预览创建范围'}));
    form.addEventListener('submit',e=>{
      e.preventDefault();
      apply('manual-preview',()=>{const p=session.manual(formFields);view='proposal';session.dismissBubble();return p;},{focus:'#a2-guide-section-title'});
    });
    return [subhead('创建星球','a2-guide-section-title'),hint('只预览新星球和必要上层。候选知识不会自动收录。'),form];
  }
  function provenance(source) {
    if(!source)return hint('这份记录没有可展示的来源。');
    return element('div',{class:'a2g-provenance','data-guide-basis-id':source.eventId||''},
      element('span',{class:'a2g-eyebrow',text:'依据与边界'}),
      element('strong',{text:source.label}),
      hint('记录 '+(source.eventId||'未编号')+' · v'+(source.version||1)),
      source.input?element('q',{text:source.input}):null,hint(source.note||'无额外说明。'));
  }
  function plan(s) {
    const p=s.activeProposal;
    if(!p)return [subhead('审核提案','a2-guide-section-title'),hint('当前没有打开的提案。可以从认知核心找回待审记录。'),
      button('打开建议区','a2-guide-proposal-find',()=>open('suggestions'))];
    const sug=s.suggestions.find(x=>x.id===p.suggestionId);
    const writable=p.status==='pending'&&sug?.status==='active';
    const list=element('ul',{class:'a2g-items','aria-label':'确认范围'});
    for(const i of p.items){
      const selectable=writable && (i.kind==='new'||(i.kind==='candidate'&&i.available));
      const attrs={'data-guide-item':i.id,'data-guide-kind':i.kind,'data-guide-selected':String(i.selected)};
      const c=element('input',{type:'checkbox',checked:i.selected,disabled:!selectable,'data-guide-check':i.id,
        'aria-label':(KIND[i.node?.kind]||'项目')+' '+i.label});
      c.addEventListener('change',()=>{apply('select-item',()=>session.toggle(p.id,p.version,i.id,c.checked),
        {focus:'[data-guide-check="'+i.id+'"]'});});
      list.append(element('li',attrs,element('label',{},c,group('a2g-item-body',
       group('a2g-item-head',element('strong',{text:i.label}),badge(ITEM[i.kind],i.kind)),
       hint((KIND[i.node?.kind]||'关系')+' · '+i.detail)))));
    }
    const finish=writable
      ? group('a2g-actions',button('取消整份提案','a2-guide-cancel',()=>apply('cancel',()=>{
          session.cancel(p.id,p.version);view='suggestions';
          notice='提案已取消，星图没有改变。这条记录仍可从建议区重新审查。';
        },{focus:'#a2-guide-section-title'})),
        button('确认所选范围','a2-guide-confirm',()=>confirm(p),{class:'a2g-primary'}))
      : group('a2g-actions',button('返回建议区','a2-guide-proposal-find',()=>open('suggestions')));
    const subtitle=p.mode==='planet'?'这次只允许创建星球及必要上层；下列知识仅供规划。':'请逐项勾选需要收录的知识；收录不等于掌握。';
    const reason=!writable&&sug?hint(SUGGESTION_STATES[sug.status]+'：'+sug.statusReason):null;
    return element('section',{id:'a2-guide-proposal','data-proposal-id':p.id,'data-proposal-version':p.version,'data-proposal-status':p.status},
      subhead(p.domain.name+' · 提案预览','a2-guide-section-title'),
      hint(p.domain.galaxy+' · 星图基线 '+p.baseline+' · v'+p.version+'. '+subtitle),reason,list,provenance(p.source),finish);
  }
  const toDate=n=>new Date(n).toLocaleString('zh-CN',{hour12:false});
  function suggestions(s) {
    const list=element('div',{class:'a2g-suggestions','aria-label':'建议状态与来源'});
    if (!s.suggestions.length)list.append(hint('暂无建议。明确提出建图后，提案和相关候选会保留在这里。'));
    for(const item of s.suggestions.slice().reverse()){
      const proof=s.openedSuggestionId===item.id;
      const attrs=action=>({'data-guide-suggestion':item.id,'data-guide-action':action});
      const card=element('article',{'data-guide-suggestion-id':item.id,'data-guide-status':item.status},
        group('a2g-item-head',element('strong',{text:item.title}),badge(SUGGESTION_STATES[item.status],item.status)),
        hint(item.statusReason),group('a2g-actions-compact',
          button(proof?'收起依据':'查看依据',null,()=>apply('suggestion-source',()=>{
            if(proof)session.chooseSuggestion(null);else session.chooseSuggestion(item.id);
          },{focus:'[data-guide-suggestion="'+item.id+'"][data-guide-action="source"]'}),attrs('source')),
          (item.status==='active'||item.status==='applied')?button(item.status==='applied'?'查看已应用范围':'打开提案',null,
            ()=>apply('review',()=>{session.reviewSuggestion(item.id);view='proposal';},{focus:'#a2-guide-section-title'}),attrs('review')):null,
          item.status==='active'?button('暂缓 1 小时',null,
            ()=>apply('defer',()=>session.updateSuggestion(item.id,'defer'),{focus:'#a2-guide-section-title'}),attrs('defer')):null,
          ['active','deferred'].includes(item.status)?button('忽略',null,
            ()=>apply('ignore',()=>session.updateSuggestion(item.id,'ignore'),{focus:'#a2-guide-section-title'}),attrs('ignore')):null,
          item.status==='deferred'?button('恢复审阅',null,
            ()=>apply('resume',()=>session.updateSuggestion(item.id,'resume'),{focus:'#a2-guide-section-title'}),attrs('resume')):null
        ),
        proof?group('a2g-source-box',provenance(item.source),
          hint('记录于 '+toDate(item.createdAt)+'；可审查至 '+toDate(item.expiresAt)+'。'),
          item.status==='deferred'?hint('暂缓至 '+toDate(item.deferredUntil)+'。'):null):null);
      list.append(card);
    }
    return [subhead('认知核心 · 建议区','a2-guide-section-title'),
      hint('建议提示会消失，记录留在这里。查看、暂缓或忽略都不会写入星图。'),list];
  }
  function receiptView(s){
    const r=receipt?.scope===s.workspace?receipt:s.latestReceipt;
    if(!r)return [subhead('确认回执','a2-guide-section-title'),hint('尚无确认记录。')];
    const k=element('div',{class:'a2g-receipt','data-guide-receipt':r.id,'data-guide-revision':r.revision});
    const summary='新增 '+r.created.length+' · 复用 '+r.reused.length+' · 保留候选 '+r.unselected.length+' · 不可授权 '+r.locked.length;
    k.append(hint(summary),hint('隔离星图版本 '+r.revision+' · '+r.id),provenance(r.source));
    if(r.created.length||r.reused.length){
      const list=element('ul',{class:'a2g-receipt-list'});
      for(const i of [...r.created,...r.reused])list.append(element('li',{text:(KIND[i.kind]||'记录')+' · '+i.name,
        'data-guide-record':i.id}));
      k.append(list);
    }
    const planet=s.graph.nodes.find(n=>n.id===r.domain.id);
    return [subhead('确认回执','a2-guide-section-title'),k,group('a2g-actions',
      planet?button('定位'+planet.name,'a2-guide-locate-result',()=>locate(planet),{class:'a2g-primary'}):null,
      button('查看建议与待选知识','a2-guide-receipt-suggestions',()=>open('suggestions')))];
  }
  function render(focusSelector=null,skipContent=false) {
    const s=expose();
    panel.hidden=!s.panelOpen;bubble.hidden=!s.bubble;
    panel.dataset.guideWorkspace=s.workspace;
    panel.dataset.guideId=s.guide.id;
    panel.dataset.guideAppearance=s.guide.appearance;
    panel.dataset.guideActiveView=s.activeView||'closed';
    const t=triggerElement();if(t)t.setAttribute('aria-expanded',String(s.panelOpen));
    if(s.bubble){
      const old=bubble.dataset.suggestionId;
      if(old!==s.bubble.id||!bubble.firstElementChild){
        bubble.dataset.suggestionId=s.bubble.id;
        bubble.replaceChildren(button(s.bubble.title,'a2-guide-open-bubble',()=>{
          view='suggestions';session.chooseSuggestion(s.bubble.id);render('#a2-guide-section-title');notify('open-bubble');
        }),button('×','a2-guide-dismiss-bubble',()=>apply('dismiss-bubble',()=>session.dismissBubble()),
          {'aria-label':'关闭建议提示，保留记录'}));
      }
    } else { delete bubble.dataset.suggestionId;bubble.replaceChildren(); }
    if(!s.panelOpen||skipContent)return;
    const oldFocus=panel.contains(doc.activeElement)?doc.activeElement:null;
    const oldId=oldFocus?.id;
    const oldCaret=oldFocus?.id==='a2-guide-text'?[oldFocus.selectionStart,oldFocus.selectionEnd]:null;
    const tabs=[['dialogue','对话','a2-guide-dialogue'],['manual','创建星球','a2-guide-manual'],
      ['suggestions','认知核心建议','a2-guide-suggestions']];
    const nav=element('nav',{class:'a2g-nav','aria-label':'向导页面'},tabs.map(([v,label,id])=>
      button(label,id,()=>open(v),{'aria-current':s.activeView===v?'page':null})));
    if(s.activeProposal&&s.activeView!=='proposal')
      nav.append(button('打开提案','a2-guide-open-proposal',()=>open('proposal')));
    const forms=group('a2g-forms',element('span',{class:'a2g-eyebrow',text:'向导形态'}),Object.entries(GUIDE_FORMS).map(([v,label])=>
      button(label,'a2-guide-form-'+v,()=>apply('appearance',()=>session.setAppearance(v),{focus:'#a2-guide-form-'+v}),
      {'aria-pressed':String(s.guide.appearance===v),'data-guide-form':v})));
    const header=group('a2g-head',element('span',{class:'a2g-identity','aria-hidden':'true'},'◈'),
      group('a2g-title-group',element('h2',{id:'a2-guide-title',text:'机械向导'}),
        hint((s.workspace==='personal'&&s.counts.planets?'个人宇宙':SCOPE[s.workspace]||s.workspace)+' · 隔离离线样板')),
      button('×','a2-guide-close',()=>close(),{'aria-label':'收起机械向导'}));
    const boundary=group('a2g-boundary',badge('离线模拟','offline'),hint('不联网，不调用真实模型，不使用麦克风。确认仅改隔离星图。'));
    const body=element('div',{class:'a2g-body'},
      s.activeView==='dialogue'?dialogue(s):s.activeView==='manual'?manual():s.activeView==='proposal'?plan(s):
      s.activeView==='suggestions'?suggestions(s):receiptView(s));
    const section=body.querySelector('#a2-guide-section-title');section?.setAttribute('tabindex','-1');
    const n=notice?element('p',{class:'a2g-notice',role:'status',id:'a2-guide-notice',text:notice}):null;
    const intro=!s.introSkipped&&!s.fixture?group('a2g-intro',
      hint('这是你的新宇宙。可以先创建一颗星球，也可以直接探索认知核心。'),
      button('跳过引导','a2-guide-skip',()=>{session.skipIntro();close();notify('skip');}),
      ):null;
    panel.replaceChildren(...[header,boundary,nav,forms,n,intro,body].filter(Boolean));
    if(s.activeView==='dialogue'){const h=panel.querySelector('.a2g-history');h.scrollTop=h.scrollHeight;}
    const selector=typeof focusSelector==='function'?focusSelector():focusSelector;
    const focusTo=selector?panel.querySelector(selector):oldId?doc.getElementById(oldId):null;
    focusTo?.focus?.({preventScroll:true});
    if(!selector&&oldCaret&&focusTo?.setSelectionRange)focusTo.setSelectionRange(...oldCaret);
  }
  function escape(e){if(e.key==='Escape'&&view&&!session.inspect().focused){e.stopPropagation();close();}}
  panel.addEventListener('keydown',escape);
  const timer=setInterval(()=>{if(!disposed&&session.tick()){render();notify('elapsed');}},500);
  timer?.unref?.();
  function dispose(){
    if(disposed)return;
    disposed=true;clearInterval(timer);panel.removeEventListener('keydown',escape);
    root.classList.remove('a2g-host');root.replaceChildren();
  }
  render();
  return Object.freeze({open,close,inspect:expose,setFocused,update,dispose,offerSuggestion,invalidateBasis});
}

