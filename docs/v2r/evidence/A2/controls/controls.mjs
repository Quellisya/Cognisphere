import {allowed,createDispatcher,LABELS,VALUES,timeField,timeValue,parseSeed} from './contract.mjs';
const formids=Object.freeze({show:'观察',build:'样板',environment:'环境',render:'画质'});
const get=(q,k)=>q.controls?.[k]??q[k];
const formatN=x=>Number.isSafeInteger(x)&&x>=0?x.toLocaleString('zh-CN'):'未测';
const flag=x=>x===true?'开':x===false?'关':'未读';
const validBuffer=x=>Array.isArray(x)&&x.length===2&&x.every(v=>Number.isInteger(v)&&v>0);
const clean=(x,n=140)=>typeof x==='string'?x.slice(0,n):'';
function shortSHA(x){return /^[a-fA-F0-9]{64}$/.test(x??'')?x.slice(0,12):null;}
export function controlFacts(snapshot={}){
  const generation=get(snapshot,'generation'),probe=get(snapshot,'probe'),
    backend=get(snapshot,'backend'),buffer=get(snapshot,'buffer'),scale=get(snapshot,'scale'),quality=get(snapshot,'quality'),
    tier=get(snapshot,'qualityLevel'),changes=get(snapshot,'qualityChanges');
  const sample=get(snapshot,'sample'),phase=get(snapshot,'growth'),city=get(snapshot,'civilization'),
    lock=get(snapshot,'locked'),hour=timeField(get(snapshot,'time')),weather=get(snapshot,'weather');
  return {
    scene:LABELS.goto[get(snapshot,'goto')??get(snapshot,'level')]??clean(get(snapshot,'level')),
    sample:LABELS.sample[sample]??'未切换',
    phase:LABELS.growth[phase]??'未读',
    city:LABELS.civilization[city]??'未读',
    locked:flag(lock),
    environment:`${hour||'未读'} · ${LABELS.weather[weather]??'未读'} · 环境锁${flag(lock)}`,
    buffer:validBuffer(buffer)?buffer.join(' × '):'未测',
    backend:backend==='webgpu'?'原生 WebGPU':backend==='webgl2'?'硬件 WebGL2 兼容':clean(backend)||'未测',
    quality:(LABELS.quality[quality]??'未测')+(Number.isInteger(tier)?` · L${tier}`:''),
    degradation:Array.isArray(changes)&&changes.length?changes.slice(0,6).map(x=>clean(x,40)).filter(Boolean).join('、'):'',
    scale:formatN(probe?.logicalCount??probe?.logicalNodePrefix), requestedScale:formatN(scale),
    instanced:formatN(probe?.instancedCount??probe?.allocatedInstances),
    drawn:formatN(probe?.drawnInstances??probe?.instancesAcrossThoseDraws),
    generation:generation&&shortSHA(generation.glbSHA256??generation.sha256??generation.hash)
      ? {domain:clean(generation.domain,36),seed:generation.seed,sha:shortSHA(generation.glbSHA256??generation.sha256??generation.hash),
         slot:clean(generation.slot??generation.plotId),modules:Array.isArray(generation.modules)?generation.modules.length:undefined}
      : null
  };
}
export function mountControls({root,toggle=null,onIntent,onError,onSurface}={}){
  if(!root?.ownerDocument)throw TypeError('缺少 A2 验收控件容器。');
  const doc=root.ownerDocument,signal=new AbortController(),opts={signal:signal.signal};
  const el=(tag,props={},text)=>{const n=doc.createElement(tag);for(const [k,v] of Object.entries(props))if(v!=null)n.setAttribute(k,String(v));if(text!=null)n.textContent=text;return n;};
  if(!root.id)root.id='control-panel';
  const initialLabel=toggle?.textContent;
  const ownedToggle=!toggle;
  if(ownedToggle){toggle=el('button',{type:'button',id:'control-toggle',class:'a2-control-launcher'});root.before(toggle);}
  toggle.setAttribute('aria-controls',root.id);toggle.setAttribute('type','button');
  root.classList.add('a2-control-panel');
  root.setAttribute('aria-label','隔离样板验收工作台');
  root.hidden=true;
  const top=el('header',{class:'a2c-header'});
  const title=el('div');title.append(el('strong',{},'验收工作台'),el('p',{},'隔离样板 · 操作不写入正式知识库'));
  const closeButton=el('button',{type:'button',class:'a2c-close','data-a2-control':'close','aria-label':'收起验收工作台'},'收起');
  top.append(title,closeButton);
  const tabs=el('div',{class:'a2c-tabs',role:'tablist','aria-label':'验收控制分类'});
  const scroll=el('div',{class:'a2c-scroll'});
  const status=el('p',{class:'a2c-status',role:'status','aria-live':'polite','data-a2-receipt':''},'展开后可调节样板；验收机位不替代自由飞行。');
  const tabbuttons={},container={},checks=new Map(),outputs={},forms=[];
  let current='show',snapshot={},opened=false,lastFocus=null,timeDraftDirty=false;
  function add(parent,n){parent.append(n);return n;}
  function block(tab,name,desc){
    const b=add(container[tab],el('fieldset',{class:'a2c-group'}));
    add(b,el('legend',{},name));if(desc)add(b,el('p',{class:'a2c-note'},desc));return b;
  }
  for(const [id,label] of Object.entries(formids)){
    const bid=root.id+'-tab-'+id,pid=root.id+'-'+id;
    tabbuttons[id]=add(tabs,el('button',{type:'button',id:bid,role:'tab','aria-controls':pid,'data-a2-tab':id},label));
    container[id]=add(scroll,el('section',{id:pid,role:'tabpanel','aria-labelledby':bid}));
    tabbuttons[id].addEventListener('click',()=>selectTab(id,true),opts);
  }
  root.replaceChildren(top,tabs,scroll,status);
  function selectTab(id,focus=false){
    if(!Object.hasOwn(tabbuttons,id))return false;
    current=id;for(const [k,b] of Object.entries(tabbuttons)){b.setAttribute('aria-selected',String(k===id));b.tabIndex=k===id?0:-1;container[k].hidden=k!==id;}
    scroll.scrollTop=0;if(focus)tabbuttons[id].focus();return true;
  }
  function open(id=current,reason='manual'){
    if(snapshot.quiet)return false;
    const change=!opened;
    if(change)lastFocus=doc.activeElement;
    root.hidden=false;opened=true;selectTab(id);
    toggle.setAttribute('aria-expanded','true');toggle.textContent='收起验收';
    if(change){tabbuttons[current].focus();onSurface?.({surface:'controls',open:true,reason});}
    return true;
  }
  function close(reason='manual'){
    if(!opened)return false;
    const returnFocus=root.contains(doc.activeElement);
    opened=false;root.hidden=true;
    toggle.setAttribute('aria-expanded','false');toggle.textContent=initialLabel||'开启验收';
    if(returnFocus&&reason!=='quiet')((lastFocus&&lastFocus!==doc.body&&!root.contains(lastFocus))?lastFocus:toggle).focus({preventScroll:true});
    onSurface?.({surface:'controls',open:false,reason});return true;
  }
  toggle.textContent=initialLabel||'开启验收';toggle.setAttribute('aria-expanded','false');
  toggle.addEventListener('click',()=>{if(opened)close();else open();},opts);
  closeButton.addEventListener('click',()=>close(),opts);
  root.addEventListener('keydown',e=>{
    if(e.key==='Escape'){e.stopPropagation();e.preventDefault();close('escape');}
    if(e.target?.getAttribute('role')==='tab'&&['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){
      const ids=Object.keys(formids),i=ids.indexOf(current),n=e.key==='Home'?0:e.key==='End'?ids.length-1:(i+(e.key==='ArrowLeft'?-1:1)+ids.length)%ids.length;
      e.preventDefault();selectTab(ids[n],true);
    }
  },opts);
  const dispatcher=createDispatcher({read:()=>snapshot,onIntent,onError,onStatus:q=>{
    status.dataset.state=q.pending?'pending':q.ok?'ack':'denied';
    status.textContent=q.pending?'正在等待实际场景确认…':q.ok?q.message:q.reason;
    root.setAttribute('aria-busy',String(!!q.pending));
    update(); 
  }});
  function send(intent){return dispatcher.send(intent).then(r=>{if(r?.ok===true&&r.snapshot)render(r.snapshot);return r;});}
  function can(intent){return !dispatcher.busy()&&allowed(snapshot,intent);}
  function buttons(parent,type,ids=VALUES[type]){
    const line=add(parent,el('div',{class:'a2c-buttons'}));
    for(const value of ids){
      const n=add(line,el('button',{type:'button','data-a2-intent':type,'data-a2-value':value},LABELS[type][value]));
      const intent={type,value};n.addEventListener('click',()=>send(intent),opts);
      checks.set(n,{intent,selected:q=>get(q,type)===value});
    }
    return line;
  }
  function check(parent,type,label,key=type,value){
    const row=add(parent,el('label',{class:'a2c-line'})),n=add(row,el('input',{type:'checkbox','data-a2-intent':type,'data-a2-value':value}));
    add(row,el('span',{},label));const intent=type==='layers'?{type,value,enabled:true}:{type,value:true};
    const selected=q=>type==='layers'?get(q,'layers')?.[value]===true:get(q,key)===true;
    n.addEventListener('change',()=>{const desired=n.checked;n.checked=selected(snapshot);
      send(type==='layers'?{type,value,enabled:desired}:{type,value:desired});},opts);
    checks.set(n,{intent,selected,checkbox:true});
  }
  function output(parent,id){const q=add(parent,el('p',{class:'a2c-note','data-a2-observed':id}));outputs[id]=q;return q;}
  buttons(block('show','层级与位置','仅进入合法的下一层。行星降入与返回仍使用实飞。'),'goto');
  buttons(block('show','可复测机位','固定机位只用于验收对照，不计作自主飞航。'),'camera');
  const layers=block('show','显示图层','切换呈现，不新建航道、不重排建筑。');
  for(const v of VALUES.layers)check(layers,'layers',LABELS.layers[v],'layers',v);
  check(layers,'focus','临时备考聚焦');
  const sample=block('build','同址双样板','保持正式图谱不变。切换样板便于比较同一阶段。');
  buttons(sample,'sample');output(sample,'sample');
  const gen=block('build','现场构件组合','输入开发时没有预设的领域。空场地、组合和回执都属于本次隔离样板。');
  const gf=add(gen,el('form',{class:'a2c-form','data-a2-form':'generate'}));
  const domainLabel=add(gf,el('label',{},'自拟领域'));
  const domain=add(domainLabel,el('input',{type:'text',maxlength:36,required:'','data-a2-input':'domain',autocomplete:'off',placeholder:'输入未预设领域'}));
  const seedLabel=add(gf,el('label',{},'组合种子'));
  const seed=add(seedLabel,el('input',{type:'text',inputmode:'numeric',maxlength:11,required:'','data-a2-input':'seed',autocomplete:'off'}));seed.value='102';
  const generate=add(gf,el('button',{type:'submit','data-a2-intent':'generate'},'现场组合'));
  gf.addEventListener('submit',e=>{e.preventDefault();send({type:'generate',domain:domain.value,seed:parseSeed(seed.value)});},opts);
  forms.push({nodes:[domain,seed,generate],intent:{type:'generate'}});
  output(gen,'generation');
  const progress=block('build','学习模拟 · 五阶段','阶段只读写独立模拟，不从环境时间获取完成授权。');
  buttons(progress,'growth');output(progress,'growth');
  buttons(block('build','文明表现','影响样板显示密度，不改学习或贡献。'),'civilization');
  check(block('build','构件','观察原构件与分解构件的相对位置。'),'parts','拆解当前构件');
  buttons(block('environment','同机位时间与天气'),'preset');
  const env=block('environment','星球环境时钟','推进环境时间不会加速施工，不能生成学习证据。解锁后才能编辑。');
  const tf=add(env,el('form',{class:'a2c-form a2c-time','data-a2-form':'time'}));
  const timeLabel=add(tf,el('label',{},'当地时间')),timeInput=add(timeLabel,el('input',{type:'time',required:'',step:60,'data-a2-input':'time'}));
  const timeApply=add(tf,el('button',{type:'submit','data-a2-intent':'time'},'设定时间'));
  timeInput.addEventListener('input',()=>{timeDraftDirty=true;},opts);
  tf.addEventListener('submit',async e=>{e.preventDefault();const r=await send({type:'time',value:timeValue(timeInput.value)});if(r?.ok===true){timeDraftDirty=false;update();}},opts);
  forms.push({nodes:[timeInput,timeApply],intent:{type:'time'}});
  buttons(env,'weather');check(env,'lock','锁定环境时间和天气','locked');
  output(env,'environment');
  const load=block('render','规模 · 逻辑探针','数量指逻辑节点代理，不等同同量高模、可见节点或实际命中像素。');
  buttons(load,'scale');output(load,'scale');
  const quality=block('render','实时图形质量','自动适配不得降低核心建筑、地貌和近景材质。以运行器的真实缓冲为准。');
  buttons(quality,'quality');output(quality,'quality');
  function update(){
    const q=snapshot,c=controlFacts(q);
    for(const [n,s] of checks){
      const sel=!!s.selected(q);const intent=s.checkbox?(s.intent.type==='layers'?{...s.intent,enabled:!sel}:{...s.intent,value:!sel}):s.intent;
      const disabled=!can(intent);
      if(n.disabled!==disabled)n.disabled=disabled;
      if(s.checkbox){if(n.checked!==sel)n.checked=sel;}
      else n.setAttribute('aria-pressed',String(sel));
    }
    for(const f of forms){const d=!can(f.intent);for(const n of f.nodes)if(n.disabled!==d)n.disabled=d;}
    if(!timeDraftDirty && doc.activeElement!==timeInput && !dispatcher.busy())timeInput.value=timeField(get(q,'time'));
    const set=(n,s)=>{if(n.textContent!==s)n.textContent=s;};
    set(outputs.sample,'当前样板：'+c.sample+'；文明：'+c.city+'。');
    set(outputs.growth,'当前显示：'+c.phase+'。');
    set(outputs.environment,'已观察：'+c.environment+'。');
    set(outputs.scale,`逻辑探针 ${c.scale}；已分配实例 ${c.instanced}；本帧提交到绘制批次的实例 ${c.drawn}。`);
    set(outputs.quality,`${c.backend} · 实际画布 ${c.buffer} · ${c.quality}${c.degradation?' · 已调节 '+c.degradation:''}`);
    set(outputs.generation,c.generation?`组合：${c.generation.domain} · 种子 ${c.generation.seed} · GLB ${c.generation.sha}${c.generation.slot?' · '+c.generation.slot:''}${c.generation.modules==null?'':' · 模块 '+c.generation.modules}`:'尚无具备模型指纹的现场组合。');
    toggle.hidden=!!q.quiet;if(q.quiet)close('quiet');
  }
  function render(q={}){snapshot=q;update();}
  selectTab('show');update();
  return {render,open,close,isOpen:()=>opened,describe:()=>({opened,tab:current,quiet:!!snapshot.quiet,busy:dispatcher.busy(),facts:controlFacts(snapshot),last:dispatcher.describe()}),
    dispose(){close('dispose');signal.abort();dispatcher.dispose();root.replaceChildren();root.hidden=true;if(ownedToggle)toggle.remove();}};
}
