const TABS=[['plots','地块与工程'],['goals','学习目标'],['core','认知核心'],['playback','回归与演出'],['evidence','证据回溯']];
const PHASES=['自然原貌','收录待建','已核验 · 初建','主体建成','成熟街区'];
const TIER={standard:'标准构件',specialized:'专属建筑',landmark:'地标建筑',auto:'未指定'};
const TEMPLATE={ai:'人工智能样板',generic:'通用样板'};
const OUTCOME={recorded:'已记录',pass:'已通过',fail:'未通过',uncovered:'未覆盖',pending:'待核验',rejected:'未采纳'};
const STATUS={natural:'自然原貌',collected:'待建 · 未核验',foundation:'解锁 · 施工中',established:'主体已建成',thriving:'成熟街区',locked:'待建 · 未核验',unauthorized:'待建 · 未核验',unverified:'待建 · 未核验',waiting:'待建',planned:'仅规划',pending:'待核验',pendingAudit:'待抽查 · 不能离线完工',maintenance:'维护中 · 保留历史外观',pendingReview:'待抽查','pending-review':'待抽查',pending_review:'待抽查',provisional:'待抽查',awaitingCheck:'待抽查',authorized:'已解锁',building:'已解锁 · 施工中',construction:'已解锁 · 施工中',in_progress:'已解锁 · 施工中','in-progress':'已解锁 · 施工中',complete:'已完工',completed:'已完工',built:'已完工',corrected:'已纠错',rejected:'未通过',notStarted:'未开始',none:'无工程'};
const METRIC={mastery:'核验掌握',practice:'实践设施',maturity:'成熟细节'};
const ACTION_TYPE={collect:'收录',recommend:'等级建议',planTier:'修改规划等级',verify:'独立核验',review:'有效复习',practice:'实践核验',selfAssess:'自评待抽查',spotCheck:'独立抽查',correct:'独立纠错',tick:'施工时钟',verifyBatch:'批次核验',settleWeek:'周结算',purchaseStyle:'兑换样式',applyStyle:'应用样式',purchaseEntity:'兑换实体',moveEntity:'移动实体'};
const GROUP={growth:'建筑与核验',build:'建筑与核验',simulation:'样板实验',compare:'样板对照',time:'模拟时钟',sleep:'休眠、复苏和核验',economy:'资源与装饰',scope:'样板保存'};
const N=n=>n!==null&&n!==''&&typeof n==='number'&&Number.isFinite(n);
const FORMAT=[0,1,2,3].map(maximumFractionDigits=>new Intl.NumberFormat('zh-CN',{maximumFractionDigits}));
const num=(n,d=2)=>N(n)?FORMAT[d].format(n):'—';
const ratio=(n,d)=>N(n)&&N(d)?num(n)+' / '+num(d):'—';
const pct=n=>N(n)?num(n,1)+'%':'待核验';
const str=(v,fail='')=>typeof v==='string'&&v.length?v:fail;
const arr=v=>Array.isArray(v)?v:[];
const obj=v=>v&&typeof v==='object'?v:{};
const pick=(o,...keys)=>keys.map(k=>o?.[k]).find(v=>v!==undefined&&v!==null);
const yes=(v,y,n)=>v===true?y:v===false?n:'—';
const label=(table,id,unknown='—')=>typeof id==='string'&&Object.hasOwn(table,id)?table[id]:str(id,unknown);
const idOf=(o,i)=>String(pick(o,'id','receiptId','eventId','evidenceId','projectId','sourceRef','sourceId')??('item-'+i));
const utc=ms=>{
 if(!N(ms))return '—';
 const d=new Date(ms);
 return Number.isFinite(d.valueOf())?d.toISOString().slice(0,19).replace('T',' ')+' UTC':'—';
};
const dur=ms=>N(ms)?num(ms/1000,3)+' 秒':'—';
const level=n=>N(n)?'等级 '+num(n):label(TIER,n);
const phases=p=>N(p)&&Number.isInteger(p)?PHASES[p]??'—':label(STATUS,p);
const nameOf=(o,fallback='未命名记录')=>str(pick(o,'label','name','title'),fallback);
const objList=(v,idKey)=>Array.isArray(v)?v:v&&typeof v==='object'?Object.entries(v).map(([id,p])=>({[idKey]:id,...obj(p)})):[];
const projectId=(p,i)=>String(pick(p,'projectId','id')??('project-'+i));
const clockMs=p=>pick(p,'atMs','completedAtMs','completedAt','toMs');
const openingId=rec=>str(rec.id)||String(rec.fromMs??'')+'/'+String(rec.toMs??'')+'/'+arr(rec.items).map(idOf).join(',');
const jsonSig=v=>JSON.stringify(v,(k,x)=>typeof x==='bigint'?String(x):x);

export function normalisePresentationView(input={}) {
 const v=obj(input), g=obj(v.growth), e=obj(v.economy), recovery=obj(v.recovery), ceremony=obj(v.ceremony);
 const actionIds=new Set();
 const available=arr(v.available).filter(a=>{
  if(!a||!str(a.id)||actionIds.has(a.id))return false;
  actionIds.add(a.id);return true;
 }).map(a=>({id:a.id,label:nameOf(a,a.id),enabled:a.enabled===true,group:str(a.group,a.id.split('.')[0]),hint:str(a.hint)}));
 return {nowMs:v.nowMs,selectedPlotId:v.selectedPlotId,growth:g,economy:e,available,lastAction:obj(v.lastAction),example:obj(v.audition),
  comparison:v.economyComparison??v.comparison??e.comparison??null,
  journal:arr(v.journal),recovery:{...recovery,id:openingId(recovery),items:arr(recovery.items)},
  ceremony:{...ceremony,id:str(ceremony.id),items:arr(ceremony.items)}};
}

export function buildCeremonyQueue(items) {
 const seen=new Set(), queue=[];
 for(const item of arr(items)){
  if(!item||item.outcome!=='pass'||!str(item.plotId)||item.changed===false)continue;
  const key=String(pick(item,'id','contributionId','evidenceId','sourceRef','knowledgeId')??item.plotId)+'|'+item.plotId;
  if(seen.has(key))continue;
  seen.add(key); queue.push(item);
 }
 return queue;
}

/** Local, cancellable playback. No action dispatcher, process clock or storage is available here. */
export function createPlayback({
 focusPlot=()=>false,focusCore=()=>undefined,onUpdate=()=>{},after=(fn,ms)=>setTimeout(fn,ms),
 cancel=t=>clearTimeout(t),holdMs=1650,reducedMotion=false
}={}) {
 let id='',items=[],queue=[],cursor=-1,status='empty',timer=null,generation=0,attempted=[],note='',disposed=false;
 const state=()=>({id,status,cursor,total:queue.length,current:queue[cursor]??null,outcomes:items.slice(),attempted:attempted.slice(),note});
 const notify=()=>{if(!disposed)onUpdate(state());};
 const clear=()=>{generation++;if(timer!==null)cancel(timer);timer=null;};
 function end(next,back=true){
  clear();status=next;cursor=-1;
  if(back&&!reducedMotion){
   try { Promise.resolve(focusCore({smooth:true,reason:'growth-ceremony-return'})).catch(()=>{}); }catch{}
  }
  notify();
 }
 function next(g){
  if(disposed||g!==generation||status!=='playing')return;
  cursor++;
  if(cursor>=queue.length){end('complete');return;}
  const item=queue[cursor];
  attempted.push(item.plotId);note='';
  const rejectFocus=()=>{if(g===generation&&status==='playing'&&queue[cursor]===item){note='此项无可用镜头，可从证据回溯查看。';notify();}};
  try {
   Promise.resolve(focusPlot(item.plotId,{smooth:true,reason:'growth-ceremony',itemId:idOf(item,cursor)}))
     .then(result=>{if(result===false)rejectFocus();},rejectFocus);
  }catch{rejectFocus();}
  notify();
  timer=after(()=>next(g),holdMs);
 }
 return {
  state,
  load(ceremony){
   const newId=str(ceremony?.id), incoming=arr(ceremony?.items);
   if(disposed)return;
   if(newId===id){items=incoming.slice();if(status!=='playing')queue=buildCeremonyQueue(items);return;}
   clear();id=newId;items=incoming.slice();queue=buildCeremonyQueue(items);cursor=-1;attempted=[];note='';
   status=id?'ready':'empty';notify();
  },
  play(){
   if(disposed||!id)return false;
   clear();attempted=[];cursor=-1;note='';queue=buildCeremonyQueue(items);
   if(reducedMotion||!queue.length){end('complete',false);return true;}
   status='playing';next(generation);return true;
  },
  skip(){if(id&&!disposed)end('skipped')},
  exit(){if(id&&!disposed)end('exited',status==='playing')},
  dispose(){clear();disposed=true;},
 };
}

let panelSerial=0;
export function mountPresentation({root,onIntent,focusPlot,focusCore,reducedMotion}={}) {
 if(!root||typeof onIntent!=='function')throw new TypeError('presentation root and onIntent are required');
 const doc=root.ownerDocument;
 if(!doc)throw new TypeError('presentation ownerDocument is required');
 const panelId='a9p-'+(++panelSerial);
 const make=(tag,attrs={},children=[])=>{
  const node=doc.createElement(tag);
  for(const [name,value] of Object.entries(attrs))if(value!==null&&value!==undefined){
   if(name==='class')node.className=value;
   else if(name==='hidden')node.hidden=Boolean(value);
   else if(name==='disabled')node.disabled=Boolean(value);
   else node.setAttribute(name,String(value));
  }
  for(const c of [children].flat(Infinity))if(c!==null&&c!==undefined)node.append(typeof c==='object'?c:String(c));
  return node;
 };
 const el=(c,kids,attrs={})=>make('div',{class:c,...attrs},kids);
 const span=(c,t,attrs={})=>make('span',{class:c,...attrs},t);
 const heading=(t,small)=>el('a9p-heading',[make('h3',{},t),small?span('a9p-caption',small):null]);
 const hint=t=>make('p',{class:'a9p-hint'},t);
 const card=(title,kids,subtitle,attrs={})=>make('section',{class:'a9p-card',...attrs},[heading(title,subtitle),kids].flat());
 const command=(action,title,attrs={})=>make('button',{type:'button','data-presentation-action':action,...attrs},title);
 const field=(name,value,key,sub)=>el('a9p-field',[span('a9p-caption',name),make('strong',{'data-field-value':key},value),sub?span('a9p-field-note',sub):null],
     {'data-field':key});
 const pills=(v,tone='plain')=>span('a9p-pill a9p-'+tone,v);
 const codes=(xs)=>el('a9p-codes',xs.filter(x=>str(x)||N(x)).map(x=>make('code',{},String(x))));
 const grid=(kids)=>el('a9p-grid',kids);
 const getUiShort=receipt=>str(receipt.label)||str(receipt.reason)||label(ACTION_TYPE,receipt.type,'上次操作');
 const details=(title,children,attrs={})=>make('details',attrs,[make('summary',{},title),...[children].flat()]);
 function plotTitle(plot) {
  const k=arr(view.growth.knowledge).find(k=>pick(k,'knowledgeId','id')===plot.knowledgeId);
  return nameOf(plot,nameOf(k,plot.knowledgeId||plot.siteId||'地块'));
 }
 function sourceLines(item,extra=[]) {
  const fields=[['来源依据',pick(item,'sourceRef','sourceId')],['证据 ID',item.evidenceId],['贡献 ID',item.contributionId],['首核授权日期',N(item.authorizedAtMs)?utc(item.authorizedAtMs):null],['实际完工记录',N(pick(item,'completedAtMs','completedAt'))?utc(pick(item,'completedAtMs','completedAt')):null],['完工路径',label({online:'在线推进',reopen:'离线后重开',offline:'离线'} ,item.completionMode,'')],
   ['回执 ID',item.receiptId],['知识 ID',item.knowledgeId],['地块 ID',pick(item,'plotId','siteId')],['工程 ID',item.projectId],
   ['已关联证据',arr(item.evidenceIds).join('、')],['关联来源',arr(item.sources).map(s=>str(s)||str(pick(s,'sourceRef','evidenceId','receiptId','id'))).filter(Boolean).join('、')],
   ...extra].filter(([,v])=>str(v)||N(v));
  return fields.length?make('dl',{class:'a9p-proof'},fields.flatMap(([k,v])=>[make('dt',{},k),make('dd',{},make('code',{},String(v)))])):hint('此条没有已公开的模拟来源字段。');
 }
 function traces(variant,items){
  return el('a9p-stack',items.map((item,i)=>{
   const id=idOf(item,i),outcome=item.outcome, tone=outcome==='pass'?'ok':outcome==='fail'?'warning':'plain';
   return el('a9p-trace-line',[el('',[make('strong',{},nameOf(item,item.knowledgeId||id)),
    outcome?pills(label(OUTCOME,outcome),tone):null,
    str(item.changeLabel)?span('a9p-caption',item.changeLabel):null]),
    command(variant+'-trace','查看依据',{'data-item-id':id,'data-item-index':i,'aria-label':'查看 '+nameOf(item,id)+' 的依据'})],
    {'data-trace-id':id,'data-outcome':outcome??null});
  }));
 }
 function showTrace(target,item,title,{focus=false,id}={}) {
  if(!item){selectedTrace=null;refresh();return;}
  selectedTrace={target,item,title,focus,id:id??idOf(item,0)};
  selectTab('evidence');refresh();
 }
 function replaceIf(key,node,token,child) {
  if(rendererCache.get(key)===token)return;
  rendererCache.set(key,token);
  const active=doc.activeElement;
  const wasInside=active&&typeof node.contains==='function'&&node.contains(active);
  const oldKey=wasInside&&[...active.attributes??[]].find(a=>a.name==='data-intent'||a.name==='data-presentation-action');
  const itemId=wasInside&&active.getAttribute('data-item-id');
  node.replaceChildren(...[typeof child==='function'?child():child].flat().filter(x=>x!==null&&x!==undefined));
  if(oldKey&&typeof node.querySelectorAll==='function'){
   const next=[...node.querySelectorAll('button')].find(b=>b.getAttribute(oldKey.name)===oldKey.value&&b.getAttribute('data-item-id')===itemId&&!b.disabled);
   next?.focus({preventScroll:true});
  }
 }
 function createActions() {
  const controls=new Map();
  for(const a of view.available){
   if(!controls.has(a.group))controls.set(a.group,[]);
   controls.get(a.group).push(make('button',{type:'button','data-intent':a.id,disabled:!a.enabled,title:a.hint||null},a.label));
  }
  if(!controls.size)return hint('等待样板状态载入。');
  return [...controls].map(([k,buttons])=>el('a9p-action-group',[span('a9p-caption',label(GROUP,k)),el('a9p-buttonset',buttons)],{'data-action-group':k}));
 }
 function buildPlots(){
  const plots=arr(view.growth.plots), allProjects=[...arr(view.growth.projects),...arr(view.growth.practiceProjects)];
  const samples=plots.map(p=>{
   const practice=obj(p.practice),rec=obj(p.recommendation),position=arr(p.position);
   const plan=pick(p,'planTier','plannedTier'),stats=arr(p.projects),title=plotTitle(p);
   const phase=pick(p,'phase','phaseName'), status=pick(p,'constructionStatus','status');
   const facilities=arr(practice.facilities).map(f=>str(f)||nameOf(f,str(f.id))).filter(Boolean);
   return card(title,[
    el('a9p-row',[pills(phases(phase)),pills(label(STATUS,status),['pendingAudit','pending-review','pending_review','pendingReview','provisional','pending'].includes(status)?'warning':'plain'),p.dormant===true?pills('休眠 · 历史保留','warning'):null,p.neighborResponse?pills('短暂响应 · 不计核验'):null]),
    el('a9p-phase',PHASES.map((n,i)=>span(i===phase?'active':'',String(i+1),{title:n,'aria-label':n,'aria-current':i===phase?'step':null})),{'aria-label':'同址五期'}),
    grid([field('核验掌握',pct(p.mastery),'mastery'),field('实践设施',N(practice.count)?num(practice.count)+' 项':'—','practice',facilities.join('、')),field('成熟细节',num(p.maturity),'maturity','不是掌握分')]),
    grid([field('有效／已建级',ratio(p.effectiveLevel,p.builtLevel),'building-level'),field('规划等级',level(plan),'plan-tier','改级不解锁'),field('AI 建议',level(rec.tier),'recommendation','建议不是核验')]),
    p.maintenance||p.needsRecovery?hint('已建外观保留。请根据独立纠错依据恢复有效级。'):null,
    str(rec.reason)?hint(rec.reason):null,
    stats.length?codes(stats.map(q=>str(q)||str(pick(q,'projectId','id')))):null,
    el('a9p-row a9p-split',[codes([p.siteId,p.knowledgeId,...(position.length?['('+position.map(v=>num(v,3)).join(', ')+') m']:[])]),
     p.siteId?command('focus-plot','观察此地块',{'data-plot-id':p.siteId,'aria-label':'观察地块 '+title}):null]),
   ],label(TEMPLATE,p.template),{'data-plot-id':p.siteId,'data-knowledge-id':p.knowledgeId,'data-phase':phase,'data-template':p.template,'data-construction-status':status,'data-selected-plot':String(p.siteId===view.selectedPlotId),'data-phase-current':p.phaseCurrent});
  });
  const seen=new Set();
  const projects=allProjects.filter((p,i)=>{
   const id=projectId(p,i);if(seen.has(id))return false;seen.add(id);return true;
  }).map((p,i)=>{
   const status=pick(p,'status','state','constructionStatus'),pid=projectId(p,i),p0=pick(p,'progress','constructionProgress');
   const measured=p0??p.stageProgress;
   const waitingForAudit=['pendingAudit','pending','pending_review','pending-review','pendingReview','provisional'].includes(status);
   const percent=N(measured)?(measured<=1?measured*100:measured):null;
   return el('a9p-project',[
    el('a9p-row a9p-split',[make('strong',{},nameOf(p,p.knowledgeId||pid)),pills(label(STATUS,status),waitingForAudit?'warning':'plain')]),
    waitingForAudit?hint('可见脚手架只是待抽查示意，不随时钟完成。'):N(percent)?el('a9p-row',[make('progress',{value:Math.min(100,Math.max(0,percent)),max:100,'aria-label':'已授权工程的可见进度'}),span('a9p-caption',pct(percent)),N(p.remainingMs)?span('a9p-caption','尚需 '+dur(p.remainingMs)):null]):null,
    el('a9p-row a9p-split',[codes([pid,p.siteId??p.plotId]),command('project-trace','工程依据',{'data-item-index':i,'data-item-id':pid})]),
   ],{'data-project-id':pid,'data-project-status':status});
  });
  mountedProjects=allProjects.filter((p,i)=>allProjects.findIndex((q,j)=>projectId(q,j)===projectId(p,i))===i);
  return [
   card('同址双样板',[hint('自然原貌 → 收录待建 → 初建 → 主体建成 → 成熟街区。地块 ID 和位置始终可核对。'),samples.length?el('a9p-stack',samples):hint('没有已载入地块。')],str(view.example.scenarioLabel)),
   card('施工与离线检查',[hint('仅已核验并解锁的工程可按施工时钟完工。调节星球昼夜不授权工程；未核验和待抽查必须保留。'),projects.length?el('a9p-stack',projects):hint('当前没有工程记录。')])
  ];
 }
 function buildGoals(){
  const targets=objList(view.growth.targets,'id'),coverage=obj(view.growth.coverage),k=arr(view.growth.knowledge);
  return [
   card('三项独立指标',[
    hint('核验掌握、实践设施、成熟细节分别记录。收录或装饰都不是掌握证明，不能替代目标的约定条件。'),
    Object.keys(coverage).length?grid([
     field('核验覆盖',ratio(pick(coverage,'verified','assessed','verifiedCount'),pick(coverage,'collected','included','total','totalCount')),'coverage'),
     field('已核验项目',num(pick(coverage,'verified','assessed','verifiedCount')),'coverage-verified'),
     field('待核验项目',num(pick(coverage,'pending','unverified','pendingCount')),'coverage-pending'),
    ]):null,
    k.map((item,i)=>el('a9p-row a9p-split',[make('strong',{},nameOf(item,pick(item,'knowledgeId','id')||'知识项')),span('a9p-caption',pct(item.mastery))],{'data-knowledge-id':pick(item,'knowledgeId','id')??i})),
   ].flat()),
   card('按各目标约定判断',[targets.length?targets.map((t,i)=>{
    const conditions=arr(pick(t,'conditions','checks','items')),id=idOf(t,i),met=pick(t,'met','passed','achieved','satisfied','completed');
    return el('a9p-project',[el('a9p-row a9p-split',[make('strong',{},nameOf(t,id)),pills(yes(met,'达标','未达标'),met===true?'ok':'plain')]),
     conditions.map(c=>{
      const isMastery=c.metric==='mastery',display=isMastery?pct:num;
      const actual=pick(c,'actual','value','current'),minimum=pick(c,'minimum','required','threshold');
      return el('a9p-row a9p-condition',[pills(label(METRIC,c.metric)),span('',display(actual)+' / 要求 '+display(minimum)),span('a9p-caption',yes(pick(c,'met','passed','satisfied'),'符合','缺证或未达到')),codes([c.knowledgeId,c.domainId])]);
     })].flat(),{'data-target-id':id,'data-target-met':met});
   }):hint('没有已确认的模拟目标。')].flat()),
  ];
 }
 function comparisonRows(c) {
  if(!c||typeof c!=='object')return null;
  const choices=arr(pick(c,'cases','rows','runs'));
  const rows=choices.length?choices:[c.slow,c.fast].filter(x=>x&&typeof x==='object');
  if(!rows.length)return null;
  return make('table',{class:'a9p-table','aria-label':'相同能量不同速率试验'},[
   make('thead',{},make('tr',{},['路径','投放能量','速率','耗尽用时','最终产出'].map(x=>make('th',{scope:'col'},x)))),
   make('tbody',{},rows.map((r,i)=>make('tr',{'data-comparison-case':idOf(r,i)},[
    nameOf(r,level(r.stage)),num(pick(r,'inputEnergy','energy')),num(pick(r,'ratePerSecond','rate')),
    dur(pick(r,'elapsedMs','drainMs','durationMs')),num(pick(r,'outputResources','convertedResources','finalOutput'))
   ].map((x,j)=>make(j?'td':'th',j?{}:{scope:'row'},x)))))
  ]);
 }
 function buildCore() {
  const e=view.economy, c=obj(e.core),d=obj(e.decorations),ts=obj(e.totals);
  const compar=comparisonRows(view.comparison);
  const ledger=arr(e.entries), sources=arr(e.contributions),styles=arr(d.ownedStyles),apps=arr(d.applications),entities=arr(d.entities);
  return [
   card('认知核心 · 统一余额',[
    grid([field('可消费文明资源',num(e.balance),'balance','全宇宙统一'),field('未转化能量',num(e.storedEnergy),'stored-energy','可积累 · 至耗尽'),
     field('每秒转化',num(e.ratePerSecond),'conversion-rate'),field('本周预计 DP',num(e.weekEstimatedDp),'estimated-dp','未周结'),
     field('最近已结 DP',num(e.lastSettledWeek?.dp??e.weekSettledDp),'settled-dp',str(e.lastSettledWeek?.weekKey,'不可消费')),field('累计 LDP',num(e.ldp),'ldp','不可消费')]),
    el('a9p-row',[pills('有效 '+level(e.stage)),pills('历史 '+level(e.historicalStage)),e.needsRecovery?pills('待恢复 · 原外观保留','warning'):null]),
    grid([field('阶段上限',num(c.maxStage),'stage-cap'),field('阶段内细节',ratio(c.details,c.detailCap),'detail-cap'),field('原有历史细节',num(c.historicalDetails),'historical-details')]),
    e.clockRollback?hint('检测到模拟时钟回拨。读数未倒计或重复结算。'):null,
    hint('资源不得用于兑换掌握度、主体等级或 DP/LDP。样板数值不代表正式产品阈值。')
   ],str(e.weekKey)),
   card('同量输入，最终产出',[
    view.comparison?.receiptId?codes([view.comparison.receiptId]):null,
    view.comparison?.sameInput===true&&view.comparison?.sameOutput===true?pills('同量输入 · 同量产出','ok'):null,
    compar??hint('通过样板操作对照相同输入在不同速率下的耗尽用时；这里仅显示实际回执。'),
    grid([field('即时资源',num(ts.instantResources),'instant-resources'),field('已转化资源',num(ts.convertedResources),'converted-resources'),field('累计消费',num(ts.spentResources),'spent-resources')])
   ]),
   card('星系贡献来源',sources.length?sources.map(s=>el('a9p-project',[codes([s.galaxyId]),grid([
    field('有效 DP',num(s.effectiveDp),'galaxy-effective-dp'),field('所得能量',num(s.grantedEnergy),'galaxy-energy'),field('消费去向',num(s.spentResources),'galaxy-spent')]),codes(arr(s.receiptIds))],{'data-galaxy-id':s.galaxyId})):hint('暂无合成贡献。')),
   card('样式与实体',[
    hint('已拥有样式可重复应用。实体按数量兑换，可移动或收纳，不可同时复制。'),
    el('a9p-row',[pills('已拥有样式 '+styles.length),pills('应用位置 '+apps.length),pills('已拥有实体 '+entities.length)]),
    styles.length?codes(styles.map(s=>str(s)||str(s.sku))):null,
    apps.map(a=>el('a9p-row',[span('',str(a.sku,'样式')),codes([a.galaxyId,a.targetId])],{'data-style-application':a.sku})),
    entities.map(i=>el('a9p-row',[span('',str(i.sku,'实体')),codes([i.entityId,i.location?.galaxyId,i.location?.targetId]),!i.location?pills('已收纳'):null],{'data-entity-id':i.entityId}))
   ].flat()),
   details('资源流水 · '+ledger.length+' 条',ledger.slice(-8).reverse().map((x,i)=>el('a9p-trace-line',[
    el('',[make('strong',{},nameOf(x,label(ACTION_TYPE,x.type,idOf(x,i)))),span('a9p-caption',utc(x.atMs))]),
    command('economy-trace','依据',{'data-item-index':Math.max(0,ledger.length-1-i),'data-item-id':idOf(x,i)})
   ]))),
  ];
 }
 function buildPlayback(){
  const r=view.recovery, c=view.ceremony,s=playback.state();
  const dismissed=dismissedRecovery.has(r.id);
  const completed=r.items.length;
  const activeRec=(r.open===true||openedRecovery.has(r.id))&&!dismissed;
  const statusText={empty:'暂无批次',ready:'待播放',playing:'展示中',complete:'已完成展示',skipped:'已跳过展示',exited:'已退出展示'};
  const nowPlaying=s.current?el('a9p-spotlight',[
   span('a9p-caption','已核验变化 '+(s.cursor+1)+' / '+s.total),
   make('strong',{},nameOf(s.current,s.current.knowledgeId||s.current.plotId)),hint(str(s.current.changeLabel,'定位到由核验结果驱动的变化。')),
   s.note?hint(s.note):null
  ],{'data-current-plot-id':s.current.plotId}):null;
  return [
   card('离线回归',[pills(activeRec?'有已确认工程在离线期间完工':dismissed?'已收起回归展示':'未显示新的完工展示',activeRec?'ok':'plain'),
    hint('未核验与待抽查仍由施工区检查。展示可跳过，不改变施工或奖励。'),
    r.fromMs!=null||r.toMs!=null?span('a9p-caption',utc(r.fromMs)+' → '+utc(r.toMs)):null,
    el('a9p-buttonset',[
     completed?command('recovery-open','查看已完工项目',{'aria-pressed':String(activeRec)}):null,
     activeRec?command('recovery-skip','跳过回归展示'):null
    ]),
    activeRec?traces('recovery',r.items):null
   ],completed?completed+' 项已有完工记录':null,{'data-recovery-open':String(activeRec),'data-recovery-count':completed}),
   card('集中成长演出',[
    el('a9p-row',[pills(statusText[s.status]??'待播放',s.status==='playing'?'ok':'plain'),pills('可展示 '+s.total+' 项')]),
    hint('镜头只聚焦已通过且真实变化的地块。未通过和未覆盖仍可追溯。重播与跳过不写入账本。'),
    nowPlaying,
    el('a9p-buttonset',[
     c.id&&s.status==='ready'?command('ceremony-play','播放成长演出'):null,
     c.id&&s.status!=='playing'&&s.status!=='ready'?command('ceremony-replay','重播'):null,
     c.id?command('ceremony-skip','跳过并回认知核心'):null,
     c.id?command('ceremony-exit','退出展示'):null,
     c.id?command('receipt-core','查看认知核心汇总'):null
    ]),
    c.items.length?traces('ceremony',c.items):null,
   ],c.id||null,{'data-ceremony-id':c.id,'data-ceremony-state':s.status,'data-ceremony-total':s.total}),
  ];
 }
 function buildEvidence() {
  const t=selectedTrace, h=arr(view.growth.history);
  const log=view.journal.length?view.journal:h;
  mountedOutcomes=h.flatMap(event=>arr(event.outcomes).map((o,i)=>({...o,id:event.id+':'+String(i+1),atMs:event.atMs,type:o.type??event.type,sourceRef:o.sourceRef??event.sourceRef,receiptId:event.id})));
  const receipt=view.lastAction;
  return [
   card('当前依据',t?[
    make('strong',{},nameOf(t.item,t.id)),t.item.outcome?pills(label(OUTCOME,t.item.outcome),t.item.outcome==='pass'?'ok':'warning'):null,
    sourceLines(t.item,[['回执标识',t.id],['事件时间',N(clockMs(t.item))?utc(clockMs(t.item)):null]]),
    t.focus?command('trace-focus','定位到此处已通过结果',{'data-plot-id':pick(t.item,'plotId','siteId')}):null,
    t.target==='ceremony'?command('show-playback','返回演出清单'):null,
    t.target==='recovery'?command('show-playback','返回回归清单'):null
   ]:[hint('从工程、回归记录、账目或演出清单点「依据」。显示的是此合成样板的实际回执，而非个人资料。')],t?.title),
   card('核验与建设：实际逐项依据',mountedOutcomes.length?mountedOutcomes.map((x,i)=>({x,i})).slice(-12).reverse().map(({x,i})=>el('a9p-trace-line',[el('',[
    make('strong',{},label(ACTION_TYPE,x.type,x.type||'证据')),x.outcome?pills(label(OUTCOME,x.outcome)):null,codes([x.knowledgeId,x.evidenceId])
   ]),command('history-trace','依据',{'data-item-index':i,'data-item-id':x.id})])):hint('尚无实际证据事件。')),
   card('操作日志',log.length?log.map((x,i)=>({x,i})).slice(-12).reverse().map(({x,i})=>el('a9p-trace-line',[el('',[
    make('strong',{},nameOf(x,label(ACTION_TYPE,x.type,idOf(x,i)))),span('a9p-caption',utc(x.atMs))
   ]),command('journal-trace','依据',{'data-item-index':i,'data-item-id':idOf(x,i)})])):hint('等待模拟操作。')),
   str(receipt.id)?card('最近一次操作',[pills(yes(receipt.ok,'接受','未执行')),hint(getUiShort(receipt)),sourceLines(receipt,[['动作 ID',receipt.id]])]):null,
  ];
 }

 let view=normalisePresentationView(),active='plots',selectedTrace=null,mountedProjects=[],mountedOutcomes=[],dismissedRecovery=new Set(),openedRecovery=new Set(),oldScope='';
 const rendererCache=new Map();
 const tabs=el('a9p-tabs',TABS.map(([id,name])=>make('button',{type:'button','data-presentation-tab':id,'aria-controls':panelId+'-'+id,'aria-pressed':String(id===active)},name)),{'aria-label':'工作台栏目'});
 const banner=el('a9p-topline',[]);
 const scopeWarning=el('a9p-scope-warning',[]);
 const receipt=el('a9p-receipt',[],{'data-presentation-receipt':'','role':'status','aria-live':'polite'});
 const bank=el('a9p-actions',[],{'data-presentation-actions':''});
 const sections=new Map(TABS.map(([id])=>[id,el('a9p-pane',[],{id:panelId+'-'+id,'data-presentation-pane':id,hidden:id!==active})]));
 const panel=el('a9p-panel',[
  el('a9p-title',[el('a9p-emblem','◈',{'aria-hidden':'true'}),el('',[
   span('a9p-eyebrow','知穹 · 潮弧共生带'),make('h2',{},'文明观察工作台')
  ]),pills('隔离模拟','warning')]),
  hint('所有变化只作用于独立合成样板。不接个人工作区，不产生真实学习记录。'),
  banner,scopeWarning,tabs,receipt,
  details('模拟操作 · 仅作用于当前样板',[bank],{'data-presentation-control-bank':'',open:''}),
  ...sections.values(),
 ]);
 root.replaceChildren(panel);
 const preferred=reducedMotion??doc.defaultView?.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches??false;
 let painting=false;
 const playback=createPlayback({focusPlot,focusCore,reducedMotion:preferred,onUpdate:()=>{if(!painting)refresh()}});
 function refresh() {
  const last=view.lastAction,cs=playback.state(),rec=view.recovery;
  replaceIf('topline',banner,jsonSig([view.nowMs,view.example.scenarioLabel,cs.status,cs.id,rec.open,rec.id,dismissedRecovery.has(rec.id)]),()=>el('a9p-row a9p-split',[
   span('a9p-caption',str(view.example.scenarioLabel,'当前模拟样板')+' · '+utc(view.nowMs)),
   rec.open&&!dismissedRecovery.has(rec.id)?command('show-playback','查看回归'):cs.id?command('show-playback','成长演出'):null
  ]));
  replaceIf('scope-warning',scopeWarning,jsonSig(view.example.warning),()=>str(view.example.warning)?el('a9p-receipt',view.example.warning,{'role':'alert','data-isolated-storage-warning':''}):null);
  replaceIf('receipt',receipt,jsonSig(last),()=>str(last.id)?el('a9p-row',[pills(yes(last.ok,'已接受','未执行'),last.ok===true?'ok':'warning'),span('',getUiShort(last)),str(last.reason)&&last.reason!==last.label?span('a9p-caption',last.reason):null],
   {'data-receipt-id':last.id,'data-receipt-ok':last.ok}):hint('先选一个模拟实验，平台会如实显示其回执。'));
  replaceIf('bank',bank,jsonSig(view.available),createActions);
  const section=sections.get(active);
  if(active==='plots')replaceIf(active,section,jsonSig([view.growth.plots,view.growth.projects,view.growth.practiceProjects,view.growth.knowledge,view.example.scenarioLabel,view.selectedPlotId]),buildPlots);
  if(active==='goals')replaceIf(active,section,jsonSig([view.growth.targets,view.growth.coverage,view.growth.knowledge]),buildGoals);
  if(active==='core')replaceIf(active,section,jsonSig([view.economy,view.comparison]),buildCore);
  if(active==='playback')replaceIf(active,section,jsonSig([view.recovery,view.ceremony,cs,dismissedRecovery.has(rec.id),openedRecovery.has(rec.id)]),buildPlayback);
  if(active==='evidence')replaceIf(active,section,jsonSig([selectedTrace,view.journal,view.growth.history,last]),buildEvidence);
 }
 function selectTab(name){
  if(!sections.has(name))return;
  active=name;
  for(const [id,pane] of sections)pane.hidden=id!==name;
  for(const b of tabs.children)b.setAttribute('aria-pressed',String(b.getAttribute('data-presentation-tab')===name));
 }
 function focusAt(plotId,reason) {
  if(!str(plotId)||typeof focusPlot!=='function')return;
  try {Promise.resolve(focusPlot(plotId,{smooth:!preferred,reason})).catch(()=>{});}catch{}
 }
 function handle(event) {
  const b=event.target?.closest?.('button');
  if(!b||b.disabled||!root.contains(b))return;
  const tab=b.getAttribute('data-presentation-tab'), intent=b.getAttribute('data-intent');
  if(tab){selectTab(tab);refresh();return;}
  if(intent){
   if(view.available.some(x=>x.id===intent&&x.enabled))onIntent(intent);
   return;
  }
  const action=b.getAttribute('data-presentation-action'),itemId=b.getAttribute('data-item-id'),idx=Number(b.getAttribute('data-item-index')),plotId=b.getAttribute('data-plot-id');
  switch(action){
   case 'show-playback':selectTab('playback');break;
   case 'receipt-core':selectTab('core');break;
   case 'focus-plot':focusAt(plotId,'selected-plot');break;
   case 'trace-focus':focusAt(plotId,'evidence-trace');break;
   case 'recovery-open':dismissedRecovery.delete(view.recovery.id);openedRecovery.add(view.recovery.id);break;
   case 'recovery-skip':dismissedRecovery.add(view.recovery.id);break;
   case 'recovery-trace':showTrace('recovery',view.recovery.items[idx],'离线完工回执',{focus:true,id:itemId});break;
   case 'ceremony-play':case 'ceremony-replay':playback.play();break;
   case 'ceremony-skip':playback.skip();selectTab('core');break;
   case 'ceremony-exit':playback.exit();selectTab('plots');break;
   case 'ceremony-trace': {
    const item=view.ceremony.items[idx];showTrace('ceremony',item,'逐项核验回执',{focus:item?.outcome==='pass'&&item.changed!==false,id:itemId});break;
   }
   case 'project-trace':showTrace('project',mountedProjects[idx],'施工授权与依据',{id:itemId});break;
   case 'economy-trace':showTrace('economy',arr(view.economy.entries)[idx],'资源流水回执',{id:itemId});break;
   case 'history-trace':showTrace('history',mountedOutcomes[idx],'核验与建设依据',{id:itemId});break;
   case 'journal-trace':showTrace('journal',(view.journal.length?view.journal:arr(view.growth.history))[idx],'模拟操作回执',{id:itemId});break;
  }
  refresh();
 }
 root.addEventListener('click',handle);
 function render(incoming){
  painting=true;
  try{
   view=normalisePresentationView(incoming);
   const scope=String(pick(view.example,'id','scopeId','mode')??'');
   if(scope!==oldScope){oldScope=scope;dismissedRecovery.clear();openedRecovery.clear();selectedTrace=null;}
   if(view.lastAction.id==='scope.reset'&&view.lastAction.ok===true){dismissedRecovery.clear();openedRecovery.clear();selectedTrace=null;}
   playback.load(view.ceremony);
  }finally{painting=false;}
  refresh();
 }
 render();
 return {render, dispose(){playback.dispose();root.removeEventListener('click',handle);root.replaceChildren();},
  readUI(){const s=playback.state();return {activeTab:active,recoveryDismissed:dismissedRecovery.has(view.recovery.id),ceremonyId:s.id,ceremonyState:s.status,attemptedPlots:s.attempted,selectedTraceId:selectedTrace?.id??null};}};
}
