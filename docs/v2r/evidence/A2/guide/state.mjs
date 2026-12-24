// A2 G0 offline rehearsal. This module has no model, media, network or product database interface.
export const GUIDE_FORMS = Object.freeze({solid:'实体', hologram:'全息投影', icon:'简化图标'});
export const GUIDE_PERMISSIONS = Object.freeze({online:false,microphone:false,speech:false,productionWrite:false,crossDomainWrite:false,isolatedGraph:true});
export const STORAGE_PREFIX = 'cognisphere.v2r.a2.guide.v1:';
export const SUGGESTION_STATES = Object.freeze({active:'待查看',deferred:'已暂缓',ignored:'已忽略',expired:'已过期',invalid:'依据失效',applied:'已应用'});
export const MAX_INPUT = 480;
const forms = Object.keys(GUIDE_FORMS);
const copy = x => JSON.parse(JSON.stringify(x));
const clean = (v, limit=MAX_INPUT) => typeof v === 'string' ? v.normalize('NFKC').replace(/[\u0000-\u0008\u000b-\u001f\u007f]/g,'').trim().slice(0,limit) : '';
const key = v => clean(v).replace(/\s+/g,' ').toLowerCase();
const name = v => clean(v,56).replace(/\s+/g,' ');
const finite = v => Number.isFinite(v) && v >= 0;
const isID = v => typeof v === 'string' && /^[\w:-]{1,110}$/.test(v);
const scopeId = v => isID(v) ? v : 'personal';
const kinds = ['galaxy','star','planet','knowledge'];
const modes = ['planet','batch','admit'];
const marks = ['active','deferred','ignored','expired','invalid','applied'];
const enumInt = (v,a,b) => Number.isInteger(v) && v>=a && v<=b;
const readableSeed = s => s==='' || s===null || s===undefined ? null : /^[0-9]+$/.test(String(s)) && Number.isSafeInteger(Number(s)) && Number(s)<=0xffffffff ? Number(s) : NaN;
function digest(s) { let h=2166136261; for (const c of String(s)) h=Math.imul(h^c.codePointAt(0),16777619); return (h>>>0).toString(36); }
export function guideScope(v='personal'){
  if(typeof v==='string')v={workspace:v};
  if(!v||typeof v!=='object')v={};
  const alias=v.workspace??v.workspaceId??'personal';
  const workspace=scopeId(typeof alias==='object'?alias.id:alias);
  return {workspace,fixture:['sample','demo','existing'].includes(workspace),
    selectionId:typeof v.selectionId==='string'?v.selectionId.slice(0,120):'',
    selectionLabel:name(v.selectionLabel),
    level:typeof v.level==='string'?v.level:'overview',focused:v.focused===true||['reading','exam','cold-note'].includes(v.level)};
}
const row = (id, kind, title, parentId=null, seed=null) => ({
  id,kind,name:title,parentId,seed,status:kind==='knowledge'?'unverified':'formal',
});
function makeFixture() {
 const nodes=[
   row('G-AI','galaxy','人工智能'),row('S-AI-00','star','人工智能管理恒星','G-AI'),
   row('P-ML-01','planet','机器学习','G-AI',31),
   row('K-ATTN','knowledge','注意力机制','P-ML-01'),
   row('K-TRANSFORMER','knowledge','Transformer','P-ML-01'),
   row('G-MATH','galaxy','数学'),row('DEMO-S-MATH','star','数学管理恒星','G-MATH'),
   row('DEMO-P-GEOMETRY','planet','几何','G-MATH',74),
   row('K-MATMUL','knowledge','矩阵乘法','DEMO-P-GEOMETRY'),
   row('G-SYSTEMS','galaxy','计算机系统'),row('DEMO-S-SYSTEMS','star','计算机系统管理恒星','G-SYSTEMS'),
   row('DEMO-P-SYSTEMS','planet','计算机系统基础','G-SYSTEMS',808),
 ];
 return {revision:0,nodes,edges:[]};
}
const makeGuide = scope => ({
  id:'guide.workspace.'+scope.workspace,profileId:'guide.default',name:'机械向导',appearance:'solid',
  conversationId:'a2.guide.dialogue.'+scope.workspace, draft:'', permission:GUIDE_PERMISSIONS,
});
function newState(scope) {
 return {schema:1,workspace:scope.workspace,fixture:scope.fixture,
    guide:makeGuide(scope), graph:scope.fixture ? makeFixture() : {revision:0,nodes:[],edges:[]},
    serial:0,messages:[],proposals:[],suggestions:[],activeProposalId:null,openedSuggestionId:null,latestReceipt:null,
    receipts:[],introSkipped:false,observedTime:0};
}
function related(nodes,id){return nodes.find(x=>x.id===id);}
function galaxyFor(domain){
  if(/机器学习|注意力机制|深度学习|神经网络|人工智能|Transformer/i.test(domain))return '人工智能';
  if(/CS:?APP|计算机系统|内存管理|操作系统|计算机组成/i.test(domain))return '计算机系统';
  if(/矩阵|几何|线性代数|数学|概率|统计学/.test(domain))return '数学';
  return domain;
}
function topicsFor(domain) {
 if(/机器学习|注意力|Transformer|人工智能|深度学习/i.test(domain))return [
  ['线性回归','用误差和数据解释拟合，适合作为起点。'],
  ['决策树','比较按条件划分样本的决策过程。'],
  ['注意力机制','区分查询、键、值与加权汇总。'],
  ['位置编码','探索顺序信息怎样进入表示。'],
 ];
 if(/CS:?APP|计算机系统|操作系统|内存/.test(domain))return [
  ['信息的表示','从位级表示到机器字。'],['高速缓存','访问局部性与存储层级。'],
  ['虚拟内存','区分地址翻译、页和进程隔离。'],['链接','从目标文件与符号走到程序装载。'],
 ];
 return [
  [domain+' · 核心概念','先整理基础术语、定义及适用范围。'],[domain+' · 典型方法','比较两种做法和判断标准。'],
  [domain+' · 应用实例','挑选一个可以独立解释或实践的案例。'],[domain+' · 前置地图','辨别依赖与仍待查清的边界。'],
 ];
}
const terms = ['auto','chat','planet','batch','locate'];
// Intent dispatch is deliberately small and has no executable/free-text tool language.
export function classifyGuideMessage(input, intent='auto'){
 const text=clean(input), cleaned=text.replace(/[。.!！?？]+$/u,'').trim();
 if(!text)return {intent:'empty',text};
 if(!terms.includes(intent))intent='auto';
 const quoted=cleaned.match(/^[「『“"](.*?)[」』”"]$/u)?.[1];
 const negative=/^(?:(?:请|先)[，, ]*)?(?:不|别|暂(?:时)?不|无需|禁止|取消|撤销)|(?:不要|不允许|别|不用|不能|不必|不需要).{0,4}(?:建|收录|执行)/u.test(cleaned);
 const question=/[?？]$/.test(text)||/(?:怎么|如何|能否|能不能|是否|是什么|为什么).{0,10}(?:创建|新建|建立|建域|星球)|(?:这样|可以|能)吗$/.test(cleaned);
 if(intent==='locate' || (intent==='auto' && /^(?:带我(?:去|到)|定位到?|找(?:到|一下))/.test(cleaned)))
   return {intent:'locate',text,domain:name(cleaned.replace(/^(?:带我(?:去|到)|定位到?|找(?:到|一下))\s*/,'').replace(/星系$|星球$/,''))};
 if(intent==='chat' || negative || (intent==='auto' && (question || quoted)))return {intent:'chat',text};
 const cmd=cleaned.match(/^(?:(?:请(?:帮我|你)?|帮我|我想|我要)\s*)?(?:先\s*)?(创建|新建|建立|搭建|建造|建域|建)\s*(?:(?:一颗|一个)\s*)?(.+)$/u);
 const explicit=cmd&&(cmd[1]==='建域'||/(?:星球|行星)(?:$|并)/u.test(cmd[2]));
 if(intent==='planet'||intent==='batch'||explicit){
   const value=(cmd?.[2]??cleaned).trim();
   const combined=intent==='batch'||cmd?.[1]==='建域'||/并(?:收录|创建|导入|加入)(?:我选的|所选的|选中的)?(?:知识|知识点)/u.test(cleaned);
   const domain=name(value.replace(/(?:星球|行星).*$/u,'').replace(/并(?:收录|创建|导入|加入).*$/u,'').replace(/^[「『“"]|[」』”"]$/gu,''));
   return domain && !/^(?:星球|行星|一下|一个|一颗|它)$/.test(domain) ? {intent:combined?'batch':'planet',text,domain}
      : {intent:'clarify',text};
 }
 if(/^(?:建议区|找回建议|查看建议|看看建议)$/.test(cleaned))return {intent:'suggestions',text};
 if(!/[，,。！!?？:：\s]/u.test(cleaned)&&cleaned.length<=18&&!/^(?:你好|您好|谢谢|再见|好|明白)$/.test(cleaned))
   return {intent:'clarify',text};
 return {intent:'chat',text};
}
function validState(d,scope) {
 if(!d || d.schema!==1 || d.workspace!==scope.workspace || d.fixture!==scope.fixture ||
   !enumInt(d.serial,0,1e6) || !finite(d.observedTime) || !Array.isArray(d.messages) || d.messages.length>80 ||
   typeof d.guide?.draft!=='string' || !forms.includes(d.guide?.appearance) ||
   !Array.isArray(d.graph?.nodes) || !Array.isArray(d.graph?.edges) ||
   !enumInt(d.graph?.revision,0,1e6) || !Array.isArray(d.proposals) ||
   !Array.isArray(d.suggestions) || !Array.isArray(d.receipts) || typeof d.introSkipped!=='boolean')return false;
 if(d.graph.nodes.length>900 || d.graph.edges.length>400 || d.proposals.length>160 || d.suggestions.length>200 || d.receipts.length>160)return false;
 const nodes=d.graph.nodes;
 const ids=new Set(nodes.map(x=>x?.id));
 if(ids.size!==nodes.length||nodes.some(x=>!isID(x?.id)||!kinds.includes(x.kind)||!name(x.name)||
       x.status!==(x.kind==='knowledge'?'unverified':'formal')||
       (x.kind==='galaxy'?x.parentId!==null:x.kind==='knowledge'?related(nodes,x.parentId)?.kind!=='planet':related(nodes,x.parentId)?.kind!=='galaxy')))return false;
 if(nodes.some(x=>x.kind==='galaxy'&&nodes.filter(y=>y.kind==='star'&&y.parentId===x.id).length!==1))return false;
 for(const e of d.graph.edges){
   const a=related(nodes,e?.from),b=related(nodes,e?.to);
   if(!isID(e?.id)||a?.kind!=='knowledge'||b?.kind!=='knowledge'||a.parentId!==b.parentId||e.status!=='confirmed-isolated')return false;
 }
 if(d.proposals.some(p=>!isID(p?.id)||!modes.includes(p.mode)||!enumInt(p.version,1,1e6)||
     !['pending','cancelled','applied'].includes(p.status)||!isID(p.suggestionId)||
     !Array.isArray(p.items)||p.items.length>15||p.items.some(i=>!isID(i?.id)||!['reuse','new','candidate','locked'].includes(i.kind)||!Array.isArray(i.depends)||typeof i.selected!=='boolean')||
     !name(p.domain?.name)||!name(p.domain?.galaxy)||!isID(p.domain?.id)||
     !enumInt(p.baseline,0,1e6)))return false;
 if(d.suggestions.some(s=>!isID(s?.id)||!marks.includes(s.status)||!isID(s.proposalId)||
      !finite(s.expiresAt)||!finite(s.deferredUntil)||!s.source||typeof s.source.label!=='string'))return false;
 if(d.messages.some(m=>!isID(m?.id)||!['you','guide'].includes(m.role)||typeof m.text!=='string'))return false;
 return true;
}
const storageKey = workspace => STORAGE_PREFIX+workspace;
export const guideStorageKey=storageKey;
function issue(message,code){const e=new Error(message);e.code=code;throw e;}
function planSource(input, id, label){
 return {kind:label==='手动创建'?'manual':'explicit-request',label:'隔离样板 · '+label,
   eventId:id,version:1,input:clean(input),note:'用户请求与离线示例。不是核验证据或跨域授权。'};
}
function normalizeBasis(source){
 if(!source)return null;
 if(!isID(source.eventId)||!enumInt(source.version,1,1e6)||!clean(source.label,150)||!clean(source.kind,40))
   issue('建议缺少可追溯的来源编号、版本或名称。','source');
 return {kind:clean(source.kind,40),label:clean(source.label,150),eventId:source.eventId,version:source.version,
   input:clean(source.input),note:clean(source.note,300)};
}
function count(graph){
 const n=k=>graph.nodes.filter(x=>x.kind===k).length;
 return {galaxies:n('galaxy'),stars:n('star'),planets:n('planet'),knowledge:n('knowledge'),edges:graph.edges.length};
}
function nodeId(scope,kind,parent,title){return 'A2-'+kind+'-'+digest([scope,kind,parent,key(title)].join('|'));}

export function createGuideSession({scope='personal', storage=null, clock=Date.now, bubbleMs=10000, suggestionMs=86400000}={}){
 if(typeof clock!=='function'||!finite(bubbleMs)||!finite(suggestionMs)||suggestionMs<1)throw TypeError('invalid guide clock');
 let ctx=guideScope(scope), storageMode=storage?'isolated-local':'in-memory',d,bubble=null,focus=ctx.focused;
 let highestTime=0;
 const ts=()=>{const v=Number(clock());highestTime=Math.max(highestTime,d?.observedTime??0,finite(v)?v:0);return highestTime;};
 function load(sc){
   storageMode=storage?'isolated-local':'in-memory';
   try{
     const raw=storage?.getItem(storageKey(sc.workspace));
     if(raw!==null&&raw!==undefined){
       if(typeof raw!=='string'||raw.length>2_000_000)throw Error('invalid snapshot length');
       const parsed=JSON.parse(raw);
       if(!validState(parsed,sc))throw Error('invalid isolation scope or schema');
       parsed.guide={...makeGuide(sc),appearance:parsed.guide.appearance,draft:parsed.guide.draft.slice(0,MAX_INPUT)};
       return parsed;
     }
   }catch{storageMode='unavailable-kept';}
   return newState(sc);
 }
 d=load(ctx);
 const cache=new Map([[ctx.workspace,d]]);
 function save(){
   d.observedTime=ts();
   if(!storage||storageMode==='unavailable-kept')return;
   try{storage.setItem(storageKey(ctx.workspace),JSON.stringify(d));storageMode='isolated-local';}
   catch{storageMode='write-unavailable';}
 }
 function next(prefix){if(d.serial>=1e6)issue('样板记录达到上限。','capacity');return prefix+'-'+(++d.serial);}
 function tick(){
   let changed=false,now=ts();
   for(const s of d.suggestions){
     if(s.status==='active'||s.status==='deferred'){
       if(now>=s.expiresAt){s.status='expired';s.statusReason='超过这份建议的可审查期限。';changed=true;}
       else if(s.status==='deferred'&&now>=s.deferredUntil){s.status='active';s.statusReason='暂缓期结束，可从认知核心查看。';changed=true;}
     }
   }
   if(bubble&&(now>=bubble.until||!d.suggestions.some(s=>s.id===bubble.id&&s.status==='active'))){bubble=null;changed=true;}
   if(changed)save();
   return changed;
 }
 function inspect(){
   tick();
   const p=d.proposals.find(x=>x.id===d.activeProposalId)||null;
   return copy({workspace:ctx.workspace,fixture:ctx.fixture,storage:storageMode,
     permissions:GUIDE_PERMISSIONS,guide:d.guide,graph:d.graph,counts:count(d.graph),
     proposals:d.proposals,suggestions:d.suggestions,messages:d.messages,activeProposal:p,
     activeProposalId:p?.id??null,openedSuggestionId:d.openedSuggestionId,
     latestReceipt:d.latestReceipt,introSkipped:d.introSkipped,
     focused:focus,bubble:!focus&&bubble?bubble:null, context:ctx});
 }
 function update(input={}){
   const incoming=typeof input==='string'?{workspace:input}:input??{};
   const requested=incoming.workspace??incoming.workspaceId??ctx.workspace;
   const nextScope=guideScope({workspace:requested}).workspace;
   const switched=nextScope!==ctx.workspace;
   const sc=guideScope({...(switched?{}:ctx),...incoming,workspace:nextScope,
     focused:'focused' in incoming ? incoming.focused : switched||'level' in incoming ? false : focus});
   if(sc.workspace!==ctx.workspace){
     const cached=cache.get(sc.workspace);d=cached||load(sc);cache.set(sc.workspace,d);
     // Resolve durability fresh for every scope; unrelated storage keys are never read.
     if(cached&&storage){
        try{const raw=storage.getItem(storageKey(sc.workspace));storageMode=raw&&(typeof raw!=='string'||!validState(JSON.parse(raw),sc))?'unavailable-kept':'isolated-local';}
        catch{storageMode='unavailable-kept';}
     }
     bubble=null;
   }
   ctx=sc;setFocused(sc.focused);return inspect();
 }
 function setFocused(v){focus=!!v;ctx={...ctx,focused:focus};if(focus)bubble=null;return focus;}
 function setDraft(value){d.guide.draft=typeof value==='string'?value.slice(0,MAX_INPUT):'';save();return d.guide.draft;}
 function setAppearance(appearance) { if(!forms.includes(appearance))issue('向导形态不存在。','appearance'); d.guide.appearance=appearance;save();return inspect(); }
 function skipIntro(){d.introSkipped=true;save();return inspect();}
 function message(role,text,proposalId=null){const m={id:next('message'),role,text:clean(text,1400),proposalId};d.messages.push(m);if(d.messages.length>80)d.messages.shift();return m;}
 function find(kind,title,parentId){return d.graph.nodes.find(n=>n.kind===kind&&n.parentId===parentId&&key(n.name)===key(title));}
 function ensure(kind,title,parentId,seed=null){
   return find(kind,title,parentId)||row(nodeId(ctx.workspace,kind,parentId,title),kind,title,parentId,seed);
 }
 function makeItems(domain,galaxy,seed,mode,oldItems=[]){
   const g=ensure('galaxy',galaxy,null);
   const s=d.graph.nodes.find(x=>x.kind==='star'&&x.parentId===g.id)||ensure('star',g.name+'管理恒星',g.id);
   const p=ensure('planet',domain,g.id,seed);
   const has=x=>!!related(d.graph.nodes,x.id);
   const expected=(node,depends,required)=>({id:node.id,kind:has(node)?'reuse':'new',node,depends,selected:true,required,
     label:node.name,detail:has(node)?'按同一归属和稳定 ID 复用。':node.kind==='planet'?'隔离样板中的行星；收录不等于掌握。':'必要上层；每个星系只设一颗管理恒星。'});
   const items=[expected(g,[],true),expected(s,[g.id],true),expected(p,[g.id,s.id],true)];
   const oldById=new Map(oldItems.map(i=>[i.id,i.selected]));
   const know=topicsFor(domain).map(([title,detail])=>{
     const k=ensure('knowledge',title,p.id);
     return {id:k.id,kind:has(k)?'reuse':'candidate',node:k,depends:[p.id],
      selected:has(k)?true:mode!=='planet'&&oldById.get(k.id)===true,required:false,available:mode!=='planet'&&!has(k),
      label:k.name,detail:has(k)?'同一行星中已收录，复用原记录。':detail+' 待核验，不代表已掌握。'};
   });
   items.push(...know);
   if(mode!=='planet'&&know.length>=2){
     const id=nodeId(ctx.workspace,'edge',know[0].id,know[1].id);
     const previously=d.graph.edges.some(e=>e.id===id);
     items.push({id,kind:previously?'reuse':'candidate',relation:{id,from:know[0].id,to:know[1].id,type:'概念对照'},
        depends:[know[0].id,know[1].id],selected:previously||oldById.get(id)===true,
        available:!previously,required:false,label:know[0].label+' ↔ '+know[1].label,
        detail:previously?'已存在的隔离知识关联。':'同一行星内的隔离示例关系。两端都获准后才可建联。'});
   }
   if(d.graph.nodes.some(x=>x.id==='K-MATMUL')&&g.id!=='G-MATH'){
     items.push({id:nodeId(ctx.workspace,'denied-edge',p.id,'K-MATMUL'),kind:'locked',depends:[],selected:false,required:false,available:false,
       label:'与数学星系的潜在前置',detail:'跨域连接须取得两端授权。本样板不会确认此关系，也不会读取数学原文。'});
   }
   return {items,domain:{id:p.id,name:p.name,galaxy:g.name,parentId:g.id,starId:s.id,seed:p.seed??seed,mode:'generated'}};
 }
 function showBubble(s){
   if(!focus&&s.status==='active'&&bubbleMs>0)bubble={id:s.id,title:s.title,until:ts()+bubbleMs};
 }
 function preview({domain,galaxy=null,seed=null,mode='planet',origin='guide',source=null,messageId=null,suggestOnly=false}={}){
   tick();
   const title=name(domain), g=name(galaxy)||galaxyFor(title), v=readableSeed(seed);
   if(!title || !g)issue('先填写一个星球名称。','domain');
   if(Number.isNaN(v))issue('种子须为 0 至 4294967295 的整数，或留空。','seed');
   if(!modes.includes(mode))issue('不支持的创建方式。','mode');
   source=normalizeBasis(source);
   if(mode==='admit'&&!find('planet',title,find('galaxy',g,null)?.id))issue('先明确确认创建星球，再选择候选知识。','missing-parent');
   const freshSeed=v??(parseInt(digest(g+'|'+title),36)>>>1);
   const signature=[mode,key(g),key(title)].join('|');
   const old=d.proposals.find(x=>x.signature===signature);
   const same=d.suggestions.find(s=>s.proposalId===old?.id);
   if(old&&same&&old.status==='pending'&&old.baseline===d.graph.revision&&(v===null||old.domain.seed===v)&&same.status==='active'){
      if(!suggestOnly)d.activeProposalId=old.id; save();return copy(old);
   }
   if(old&&same&&['deferred','ignored','expired','invalid'].includes(same.status)&&
       (suggestOnly || !source || (source.input===same.source.input&&source.kind===same.source.kind)))
     issue('这条建议的状态为「'+SUGGESTION_STATES[same.status]+'」。请核对来源，而非重复执行旧建议。','invalid-basis');
   if(suggestOnly&&old&&same&&['active','applied'].includes(same.status))return copy(old);
   if(old&&same&&old.status==='applied'&&(v===null||old.domain.seed===v)&&old.baseline<=d.graph.revision&&!source){
     if(!suggestOnly)d.activeProposalId=old.id;save();return copy(old);
   }
   if(!old&&(d.proposals.length>=150||d.suggestions.length>=190))issue('样板提案达到上限。','capacity');
   const baked=makeItems(title,g,freshSeed,mode,old?.items||[]);
   const activeId=old?.id??next('proposal'), suggestionId=same?.id??next('suggestion'), originTag=origin==='manual'?'manual':'guide';
   const fallbackSource=suggestOnly?{kind:'isolated-event',label:'隔离样板 · 建议触发',eventId:next('basis'),version:1,input:'',
     note:'此建议由隔离运行器触发；不是用户请求、核验证据或授权。'}:planSource('用户查看行星与知识规划',messageId||next('basis'),'用户主动查看');
   const p={id:activeId,signature,version:(old?.version??0)+1,baseline:d.graph.revision,mode,status:'pending',origin:originTag,
     suggestionId,...baked,source:source||old?.source||fallbackSource};
   const s={id:suggestionId,proposalId:activeId,title:mode==='admit'?'候选规划 · '+title:'星球规划 · '+title,
     status:'active',statusReason:'尚未成为正式授权。',stage:mode,
     createdAt:same?.createdAt??ts(),expiresAt:ts()+suggestionMs,deferredUntil:0,
     source:p.source,previewOnly:true};
   if(old)d.proposals[d.proposals.indexOf(old)]=p;else d.proposals.push(p);
   if(same)d.suggestions[d.suggestions.indexOf(same)]=s;else d.suggestions.push(s);
   if(!suggestOnly)d.activeProposalId=p.id;
   if(!same || !['active','deferred'].includes(same.status))showBubble(s);
   save();return copy(p);
 }
 function send(input=d.guide.draft, intent='auto'){
   tick();
   const parsed=classifyGuideMessage(input,intent);
   if(parsed.intent==='empty')return parsed;
   d.guide.draft='';
   const m=message('you',parsed.text);
   if(parsed.intent==='planet'||parsed.intent==='batch'){
     try{
       const p=preview({domain:parsed.domain,mode:parsed.intent,source:planSource(parsed.text,m.id,'向导文字请求'),messageId:m.id});
       message('guide',parsed.intent==='planet'?'我已列出上层与目标星球。知识分支保持候选，先审查再确认。':'我已列出这一批可选知识及其依赖。未勾选的项目不会进入知识图。',p.id);
       save();return {...parsed,proposal:p};
     }catch(err){message('guide',err?.message||'无法准备隔离预览。');save();return {...parsed,error:err?.code||'preview'};}
   }
   if(parsed.intent==='locate'){
      const matching=d.graph.nodes.filter(x=>key(x.name)===key(parsed.domain));
      const target=matching.length===1?matching[0]:null;
      message('guide',target?'找到了当前隔离宇宙中的「'+target.name+'」。只定位，不改变关系。':'当前隔离宇宙没有唯一匹配。请说出完整名称和归属。');
      save();return {...parsed,target:target?copy(target):null};
   }
   if(parsed.intent==='suggestions'){
     message('guide','已打开认知核心的建议区。查看记录不会建立星球或航道。');
   }else if(parsed.intent==='clarify'){
     message('guide','你是想了解这个主题、定位已有对象，还是预览一颗新星球？直接回答，或从发送选项选择。');
   }else if(/注意力机制/.test(parsed.text)){
     message('guide','注意力机制按相关性为不同输入分配权重，再汇总信息。可以从查询、键、值三者的角色开始。这里是离线文字示例，本次没有改变星图。');
   }else if(/我想学|我在学|学习/.test(parsed.text)){
     message('guide','先说清目标与希望练习的内容。可以先讨论学习路线；若要建图，请明确说「创建某某星球」。本次没有改变星图。');
   }else{
     message('guide','已收到。此独立样板只演示文字讨论和确认边界，不调用模型；你可以继续讨论、定位或明确请求预览。星图未改变。');
   }
   save();return parsed;
 }
 function manual({domain,galaxy,seed}={}){
    const source=planSource('手动预览 '+name(domain),next('basis'),'手动创建');
    return preview({domain,galaxy,seed,mode:'planet',origin:'manual',source});
 }
 function getP(id){const p=d.proposals.find(x=>x.id===id);if(!p)issue('没有这份隔离提案。','unknown-proposal');return p;}
 function getS(id){const s=d.suggestions.find(x=>x.id===id);if(!s)issue('建议已找不到。','unknown-suggestion');return s;}
 function current(id,version){
    tick();
    const p=getP(id);
    if(p.version!==version)issue('刚才那一版已不可用，请核对现在的预览。','stale-version');
    return p;
 }
 function toggle(id,version,itemId,checked){
   const p=current(id,version),s=getS(p.suggestionId),i=p.items.find(x=>x.id===itemId);
   if(p.status!=='pending'||s.status!=='active'||!i)issue('该提案或候选已不可修改。','not-pending');
   if(i.kind==='locked'||i.kind==='reuse'||(i.kind==='candidate'&&!i.available))issue('此项不可由这份提案收录。','not-selectable');
   i.selected=checked===true;save();return copy(p);
 }
 function cancel(id,version){
   const p=current(id,version);
   if(p.status==='applied')issue('已确认项目不能用取消预览撤销。','already-applied');
   p.status='cancelled';
   const s=getS(p.suggestionId);
   if(s.status==='active')s.statusReason='上一次预览已取消。可从认知核心重开，不会写入星图。';
   if(d.activeProposalId===p.id)d.activeProposalId=null;
   if(bubble?.id===s.id)bubble=null;
   save();return copy(p);
 }
 function chooseSuggestion(id){
   tick();
   if(id===null){d.openedSuggestionId=null;save();return null;}
   const s=getS(id);d.openedSuggestionId=s.id;
   if(bubble?.id===id)bubble=null;
   save();return copy(s);
 }
 function reviewSuggestion(id){
   tick();
   const s=getS(id),p=getP(s.proposalId);
   if(s.status==='applied'){d.activeProposalId=p.id;save();return copy(p);}
   if(s.status!=='active')issue('该建议'+SUGGESTION_STATES[s.status]+'，不能按旧依据批准。','invalid-basis');
   if(p.status==='cancelled'||p.baseline!==d.graph.revision){
     const rebuilt=makeItems(p.domain.name,p.domain.galaxy,p.domain.seed,p.mode,p.items);
     Object.assign(p,rebuilt,{status:'pending',version:p.version+1,baseline:d.graph.revision});
   }
   d.activeProposalId=p.id;d.openedSuggestionId=s.id;if(bubble?.id===id)bubble=null;
   save();return copy(p);
 }
 function updateSuggestion(id,action,{durationMs=3600000,reason='原始依据已更改或失效。'}={}){
   tick();const s=getS(id);
   if(s.status==='applied')issue('已应用记录保留，不可直接改为未处理。','already-applied');
   if(action==='defer' && (s.status==='active'||s.status==='deferred')){
     if(!finite(durationMs)||durationMs===0)issue('暂缓时长无效。','duration');
     s.status='deferred';s.deferredUntil=ts()+Math.min(durationMs,86400000*7);s.statusReason='保留来源，暂缓至指定时间。';
   }else if(action==='ignore'&&(s.status==='active'||s.status==='deferred')){
     s.status='ignored';s.statusReason='已忽略。依据不变时不重复提醒。';
   }else if(action==='invalidate'&&['active','deferred','ignored'].includes(s.status)){
     s.status='invalid';s.statusReason=clean(reason,160)||'原始依据已失效。';
   }else if(action==='resume'&&s.status==='deferred'){
     s.status='active';s.deferredUntil=0;s.statusReason='已从建议区恢复审阅。';
   }else issue('该状态不能执行此操作。','suggestion-state');
   if(bubble?.id===id)bubble=null;
   save();return copy(s);
 }
 function invalidateBasis({eventId,version,reason}={}){
   if(!isID(eventId)||!enumInt(version,1,1e6))issue('无法定位需要标记的原始依据和版本。','source');
   tick();
   const ids=d.suggestions.filter(s=>s.source.eventId===eventId&&s.source.version===version&&
     ['active','deferred','ignored'].includes(s.status)).map(s=>s.id);
   for(const id of ids)updateSuggestion(id,'invalidate',{reason});
   return ids;
 }
 function dismissBubble(){bubble=null;return inspect();}
 function confirm(id,version){
   const p=current(id,version),s=getS(p.suggestionId);
   const replay=d.receipts.find(r=>r.proposalId===id&&r.version===version);
   if(replay)return copy({...replay,replayed:true});
   if(p.status!=='pending'||s.status!=='active')issue('提案未在有效待审状态。旧方案不会执行。','not-pending');
   if(p.baseline!==d.graph.revision)issue('星图已变化。请回到建议区查看新一版再确认。','stale-graph');
   if(d.receipts.length>=160)issue('隔离确认记录已满，未写入星图。','capacity');
   const original=makeItems(p.domain.name,p.domain.galaxy,p.domain.seed,p.mode,p.items);
   if(JSON.stringify(original.domain)!==JSON.stringify(p.domain)||JSON.stringify(original.items.map(i=>({...i,selected:null})))!==
      JSON.stringify(p.items.map(i=>({...i,selected:null}))))issue('预览内容与隔离星图不一致，未写入。','preview-integrity');
   const accept=p.items.filter(i=>i.selected&&(i.kind==='new'||i.kind==='reuse'||(i.kind==='candidate'&&i.available)));
   const chosen=new Set(accept.map(i=>i.id));
   // No automatic re-selection of missing parents/edges and no cross-domain authority in this rehearsal.
   if(p.items.some(i=>i.required&&!chosen.has(i.id)))issue('必要上层未选。请重新选择或取消此提案；不会自动补回。','required-parent');
   if(accept.some(i=>i.depends.some(dep=>!chosen.has(dep)&&!related(d.graph.nodes,dep))))issue('选中的项目缺少已批准的依赖。请调整勾选。','dependency');
   const n=d.graph.nodes.slice(),e=d.graph.edges.slice(),created=[],reused=[];
   for(const i of accept){
     if(i.node){
       const exists=related(n,i.node.id);
       if(exists){
          if(key(exists.name)!==key(i.node.name)||exists.parentId!==i.node.parentId||exists.kind!==i.node.kind)issue('稳定标识冲突，未写入。','collision');
          reused.push(exists);
       }else if(i.kind==='reuse')issue('原复用对象不可用，请重新预览。','stale-reuse');
       else{n.push(i.node);created.push(i.node);}
     }else if(i.relation){
       const a=related(n,i.relation.from),b=related(n,i.relation.to);
       if(a?.kind!=='knowledge'||b?.kind!=='knowledge'||a.parentId!==b.parentId)issue('跨域关系未获授权。','cross-domain');
       const exists=e.find(x=>x.id===i.relation.id);
       if(!exists){const edge={...i.relation,kind:'edge',name:i.label,status:'confirmed-isolated'};e.push(edge);created.push(edge);}
       else reused.push(exists);
     }
   }
   if(n.length>900||e.length>400)issue('隔离样板图谱达到容量，未写入。','capacity');
   const revision=d.graph.revision+(created.length?1:0);
   const receipt={id:next('receipt'),origin:p.origin,proposalId:p.id,version,scope:ctx.workspace,domain:p.domain,mode:p.mode,
      created,reused,unselected:p.items.filter(i=>i.kind==='candidate'&&!chosen.has(i.id)).map(i=>({id:i.id,label:i.label})),
      locked:p.items.filter(i=>i.kind==='locked').map(i=>i.id),source:p.source,revision,changed:!!created.length,replayed:false,
      permissions:GUIDE_PERMISSIONS};
   d.graph={nodes:n,edges:e,revision};p.status='applied';s.status='applied';s.statusReason='已应用确认范围。未选候选和跨域锁定未执行。';
   d.latestReceipt=receipt;d.receipts.push(receipt);
   if(bubble?.id===s.id)bubble=null;
   // JR37: only the confirmed planet and necessary upper-level entities become formal.
   // Plan candidates as a separately reviewable batch, not new building records or rewards.
   if(p.mode==='planet'&&receipt.unselected.length && d.proposals.length<150 && d.suggestions.length<190){
     preview({domain:p.domain.name,galaxy:p.domain.galaxy,seed:p.domain.seed,mode:'admit',suggestOnly:true,source:{
      kind:'isolated-candidates',label:'隔离样板 · 候选规划',eventId:receipt.id,version:1,input:'',
      note:'来自刚才明确确认的星球，分支仅为候选。此前确认未授权收录这些知识。'}});
   }
   save();return copy(receipt);
 }
 return Object.freeze({inspect,update,tick,setDraft,setAppearance,setFocused,skipIntro,send,manual,preview,toggle,cancel,chooseSuggestion,reviewSuggestion,
  updateSuggestion,invalidateBasis,dismissBubble,confirm});
}
