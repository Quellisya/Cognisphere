/* The sole writer for the isolated A9 demonstration. Assets, camera, weather,
 * reports and presentation may only read projections, never issue synthetic scores. */
import * as G from '../growth/growth.mjs';
import * as E from '../economy/economy.mjs';
import {compareConversion} from '../economy/fixture.mjs';
import {SITES} from './site-plan.mjs';
export const SCHEMA='cognisphere.v2r.a9.preview/1';
export const PREFIX='cognisphere.v2r.a9.sandbox.v1.';
export const SYNTHETIC_EPOCH=Date.UTC(2026,11,13,23,58,0);
const HOUR=3600000, DAY=24*HOUR, WEEK=7*DAY;
const IDs=Object.freeze({ai:'K-ATTN',generic:'K-GENERIC',matrix:'K-MATMUL',west:'K-TRANSFORMER'});
const KNOWLEDGE_LABEL=Object.freeze({'K-ATTN':'注意力机制','K-GENERIC':'未预设领域 · 折页馆','K-MATMUL':'矩阵乘法','K-TRANSFORMER':'Transformer'});
const PLOT_IDS=Object.freeze({'K-ATTN':'P-ML-01|E17','K-GENERIC':'P-GENERIC-A9|E17','K-MATMUL':'P-ML-01|matrix','K-TRANSFORMER':'P-ML-01|west'});
const DOMAINS=Object.freeze({ai:'D-ML',generic:'D-GENERIC',matrix:'D-ML',west:'D-ML'});
const shape=(value)=>value&&typeof value==='object'&&!Array.isArray(value);
const own=(v,k)=>Object.prototype.hasOwnProperty.call(v,k);
const flat=x=>Array.isArray(x)?x:Object.values(x??{});
const clone=x=>JSON.parse(JSON.stringify(x));
const note=(test,msg)=>{if(!test)throw Error(msg);return test;};

const actions=[
 ['build.ai','选择注意力机制地块','观测'],['build.generic','选择通用折页地块','观测'],
 ['build.collect','收录选中知识','五阶段'],['build.recommend','模拟 AI 推荐建筑等级','五阶段'],['build.plan','手动设为专属地标','五阶段'],
 ['build.verify','独立首次核验：100%','五阶段'],['time.20s','模拟时钟前进 20 秒','五阶段'],
 ['build.practice','合成证据：领域实践核验','五阶段'],['build.review','提交新的独立复习证据','五阶段'],
 ['three.offline','准备三种工程（离线重开）','离线'],['time.long','模拟时钟前进 45 天（观察休眠）','离线'],
 ['sleep.prepare','准备相邻已核验投影','离线'],['sleep.batch','执行部分通过综合核验','离线'],['build.shared.practice','共享项目仅核验机器学习应用','离线'],
 ['economy.compare','比较同量能量的快慢转化','资源'],['economy.prepare','准备合成周贡献','资源'],['economy.next-week','至下周一（校验周结）','资源'],
 ['economy.style.buy','一次兑换晨光样式','资源'],['economy.style.ai','在人工智能星球应用','资源'],['economy.style.generic','在通用样板应用同一样式','资源'],
 ['economy.entity.buy','兑换一件实体观景碑','资源'],['economy.entity.move','免费移动已拥有实体','资源'],['economy.entity.duplicate','尝试重复摆放同一实体','资源'],
 ['economy.correct','确认独立纠错（保留历史建设）','资源'],['economy.recover','提交有效新成果以便恢复阶段','资源'],
];
const COMMAND_LABELS=Object.fromEntries(actions.map(a=>[a[0],a[1]]));
const isEpoch=x=>Number.isSafeInteger(x)&&x>=0&&x<=8.64e15;
const awake=p=>['authorized','building','in-progress','eligible'].includes(p?.status);
function stamp(t){return new Date(t).toISOString();}
function nextMonday(t){
  const d=new Date(t),m=Date.UTC(d.getUTCFullYear(),d.getUTCMonth(),d.getUTCDate());
  return m+DAY*(7-((d.getUTCDay()+6)%7));
}
const weekStart=t=>nextMonday(t)-WEEK;
function compactEffect(e){return e&&shape(e)?clone(e):null;}
function coreData(economy,now){return E.projectEconomy(economy,now);}
function activePlots(growth,now){return G.projectGrowth(growth,now);}
const finite=v=>typeof v==='number'&&Number.isFinite(v);
const successReceipt=(effect)=>effect?.type==='contribution'||effect?.type==='construction-completed';
function countReceipts(growth){const p=flat(growth?.contributions);return p.filter(x=>x?.effective!==false).length;}
function encode(state){
 const {growth,economy,...subset}=state;
 return JSON.stringify({...subset,growth:G.serializeGrowth(growth),economy:E.serializeEconomy(economy)});
}
function decode(raw,scope){
 const s=JSON.parse(raw);
 note(shape(s)&&s.schema===SCHEMA&&s.simulated===true&&s.scope===scope&&Number.isSafeInteger(s.revision)&&s.revision>=0
   &&Number.isSafeInteger(s.serial)&&s.serial>=0&&Number.isSafeInteger(s.offset)&&isEpoch(s.atMs)&&Array.isArray(s.journal)&&s.journal.length<170
   &&Array.isArray(s.creditReceipts)&&s.creditReceipts.length<220,'不是同一个 A9 模拟会话');
 const g=G.restoreGrowth(s.growth),e=E.restoreEconomy(s.economy);
 note(shape(g)&&shape(e),'模拟记录已损坏');
 return {...s,growth:g,economy:e};
}
function newState(scope,now){
 return {schema:SCHEMA,simulated:true,scope,revision:0,serial:0,offset:SYNTHETIC_EPOCH-now,atMs:SYNTHETIC_EPOCH,
  growth:G.createGrowthState(SYNTHETIC_EPOCH,{...G.DEFAULT_GROWTH_FIXTURE,sites:G.DEFAULT_GROWTH_FIXTURE.sites.map(p=>{const s=Object.values(SITES).find(x=>x.id===p.siteId);return s?{...p,position:[s.x,s.z]}:p;})}),economy:E.createEconomyState(SYNTHETIC_EPOCH),journal:[],creditReceipts:[],ceremony:null,lastEffects:[],lastRecoveryAt:null,
  benchmark:{offlinePrepared:false,economyPrepared:false,verifySequence:0,reviewSequence:0,practiceSequence:0,corrected:null,entityMoves:0}};
}
export function createSession({storage,clock=()=>Date.now(),scope='main',onFocus=()=>{}}={}){
 note(['main','buildings','offline','ledger','compat'].includes(scope),'未知 A9 模拟工作区');
 const key=PREFIX+scope;
 let stored=null, blocked=null, selected='ai', lastAction=null, lastError=null, comparison=null, writes=0, recovery={open:false,items:[]};
 try{stored=storage?.getItem(key)??null;}catch{blocked='隔离存储不可读；请允许本地保存或换用新浏览器。';}
 note(isEpoch(clock()),'系统墙钟无效');
 let current;
 try{current=stored?decode(stored,scope):newState(scope,clock());}
 catch(err){blocked='隔离存档校验失败；不会覆盖原记录。';current=newState(scope,clock());}
 const getTime=()=>Math.max(current.atMs,Math.floor(clock()+current.offset));
 function commit(next,label,{effects=[],savedByAuto=false,force=false}={}){
    note(!blocked,blocked??'模拟存储不可读');
    next={...next,revision:current.revision+1,lastEffects:effects.map(compactEffect).filter(Boolean)};
    if(!savedByAuto)next.journal=[...next.journal,{id:'a9-'+next.revision,label,atMs:next.atMs}].slice(-96);
    const bytes=encode(next);
    if(!storage){blocked='没有本页隔离存储，不能承诺离线重开。';throw Error(blocked);}
    note(storage.getItem(key)===stored,'隔离会话已在另一标签更新，请重新打开当前页。');
    storage.setItem(key,bytes);
    note(storage.getItem(key)===bytes,'隔离记录未保存。');
    current=next;stored=bytes;writes++;return next;
 }
 const ecommand=(work,type,payload={},time=work.atMs,id=null)=>{
    work.economy=E.reduceEconomy(work.economy,{id:id??`a9-${work.scope}-economy-${++work.serial}`,type,atMs:time,expectedRevision:work.economy.revision,...payload});
    return work.economy;
 };
 const fresh=(work,atMs=getTime())=>({...work,atMs,benchmark:{...work.benchmark},creditReceipts:work.creditReceipts.slice(),lastEffects:[]});
 function sync(work,effects){
    if(effects.length)work.economy=E.applyGrowthEconomyEffects(work.economy,effects);
    for(const e of effects)if(e.type==='contribution'){
      const id=e.contributionId??e.receiptId;
      if(id&&!work.creditReceipts.some(x=>x.id===id))work.creditReceipts.push({id,knowledgeId:e.knowledgeId,evidenceId:e.evidenceId,atMs:e.atMs,dp:e.dp,sourceRef:e.sourceRef});
    }
 }
 function gcommand(work,type,payload={},time=work.atMs,{reject=true}={}){
    const id=`a9-${work.scope}-growth-${++work.serial}`;
    const result=G.reduceGrowth(work.growth,{id,type,atMs:time,...payload});
    if(!result.accepted&&reject)throw Error(result.reason??'模拟证据被拒绝');
    if(result.accepted){
      work.growth=result.state;
      const effects=Array.isArray(result.effects)?result.effects:[];
      work.lastEffects.push(...effects);sync(work,effects);
    }
    return result;
 }
 function tick(work,mode='online'){
    gcommand(work,'tick',{mode});
    ecommand(work,'advance');
 }
 function completeItems(effects,view){
    return effects.filter(e=>e.type==='construction-completed').map((e,i)=>{
      const projects=flat(view.projects),p=projects.find(v=>v.id===(e.projectId??e.id))??e;
      return {id:String(e.projectId??p.id??'work-'+i),plotId:e.siteId??p.siteId??PLOT_IDS[e.knowledgeId??p.knowledgeId],
        label:(KNOWLEDGE_LABEL[e.knowledgeId??p.knowledgeId]??'建筑')+' · 已解锁工程完成',
        sourceRef:e.sourceRef??p.sourceRef??p.evidenceId??null,completedAt:e.atMs??p.completedAtMs??p.dueAtMs??null};
    });
 }
 function restoreWall(){
    if(blocked||!stored)return;
    const now=getTime(),work=fresh(current,now),from=current.atMs;
    try{
      tick(work,'reopen');
      const items=completeItems(work.lastEffects,activePlots(work.growth,now));
      const old=coreData(current.economy,current.atMs),cur=coreData(work.economy,now);
      recovery={id:'a9-return-'+current.revision,open:!!items.length,items,fromMs:from,toMs:now,balanceBefore:old.balance,balanceAfter:cur.balance};
      if(items.length)work.lastRecoveryAt=now;
      // Save only persistent construction/reward work, not opening/playing a report.
      if(work.lastEffects.some(successReceipt)||old.balance!==cur.balance||old.storedEnergy!==cur.storedEnergy||old.ldp!==cur.ldp)
        commit(work,'离线自动结算',{effects:work.lastEffects,savedByAuto:true});
    }catch(err){blocked='模拟存档重开失败：'+String(err.message??err);}
 }
 restoreWall();
 function due(project){
    const v=[project.dueAtMs,project.dueMs,project.endsAtMs,project.finishAtMs,project.completeAtMs,project.targetAtMs,project.dueAt,project.endAt].find(finite);
    return v??Infinity;
 }
 function tryOnline(){
    if(blocked||!stored||getTime()-current.atMs<550)return false;
    const p=activePlots(current.growth,getTime());
    if(!flat(p.projects).some(j=>awake(j)&&due(j)<=getTime()))return false;
    try{const work=fresh(current);tick(work);if(!work.lastEffects.some(successReceipt))return false;
      commit(work,'在线工程自动完成',{effects:work.lastEffects,savedByAuto:true});return true;
    }catch(error){lastError=String(error.message??error);return false;}
 }
 const kname=id=>KNOWLEDGE_LABEL[id]??id;
 const ev=(knowledgeId,suffix,optional={})=>({knowledgeId,evidenceId:`sample.${knowledgeId}.${suffix}`,
    independent:true,sourceRef:`a9.synthetic/${knowledgeId}/${suffix}`,...optional});
 function status(work,id){const g=activePlots(work.growth,work.atMs);return g.knowledge?.[id]??flat(g.knowledge).find(k=>k.knowledgeId===id||k.id===id)??{};}
 function collected(work,id,time=work.atMs){gcommand(work,'collect',{knowledgeId:id},time,{reject:false});}
 function verify(work,id,score,suffix,time=work.atMs){return gcommand(work,'verify',ev(id,suffix,{score}),time);}
 const localAllow=Object.freeze(new Set(actions.map(x=>x[0])));
 function intent(id){
   if(!localAllow.has(id))return {ok:false,reason:'未知模拟操作'};
   lastError=null;
   if(id==='build.ai'||id==='build.generic'){
    selected=id.endsWith('.ai')?'ai':'generic';onFocus(PLOT_IDS[IDs[selected]],{smooth:true});
    lastAction={id,ok:true,label:COMMAND_LABELS[id],focusOnly:true};return lastAction;
   }
   if(id==='economy.compare'){
     comparison=compareConversion({atMs:getTime()});
     lastAction={id,ok:true,label:COMMAND_LABELS[id],readOnly:true};return lastAction;
   }
   try{
    note(!blocked,blocked);
    let work=fresh(current),k=IDs[selected],t=work.atMs;
    const advance=(ms)=>{work.offset+=ms;work.atMs+=ms;t=work.atMs;};
    switch(id){
      case 'build.collect':collected(work,k);break;
      case 'build.recommend':gcommand(work,'recommend',{knowledgeId:k,importance:65,relationshipCount:5,goalAlignment:74});break;
      case 'build.plan':gcommand(work,'planTier',{knowledgeId:k,tier:'landmark'});break;
      case 'build.verify':verify(work,k,100,'understanding-first');break;
      case 'build.practice':gcommand(work,'practice',ev(k,'field-tested',{domainId:DOMAINS[selected],
        projectId:'project.shared-a9.field-notebook',outcome:'pass'}));break;
      case 'build.review':gcommand(work,'review',ev(k,'retention-'+(++work.benchmark.reviewSequence),{score:100}));break;
      case 'time.20s':advance(20000);break;
      case 'time.long':advance(45*DAY);break;
      case 'three.offline': {
        note(!work.benchmark.offlinePrepared,'三类工程已在这个模拟会话中准备');
        note(![IDs.ai,IDs.matrix,IDs.west].some(x=>status(work,x).mastery!==null&&status(work,x).mastery!==undefined),
          '请在“离线”独立演示工作区内准备三种工程，不覆盖已有模拟成果');
        collected(work,IDs.matrix);verify(work,IDs.matrix,70,'offline.matrix');
        advance(16500);tick(work);
        gcommand(work,'selfAssess',{knowledgeId:IDs.matrix,projectId:'audit-matrix',score:100,trusted:true});
        collected(work,IDs.west);collected(work,IDs.ai);verify(work,IDs.ai,70,'offline.attention');
        work.benchmark.offlinePrepared=true;
        break;
      }
      case 'sleep.prepare':{
        for(const x of [IDs.ai,IDs.matrix,IDs.west,IDs.generic])collected(work,x);
        for(const x of [IDs.ai,IDs.matrix,IDs.west])if(status(work,x).mastery==null)verify(work,x,70,'before-dormancy');
        break;
      }
      case 'build.shared.practice':{
        collected(work,IDs.matrix);
        const projectId='project.shared-matrix.field-notebook';
        gcommand(work,'practice',ev(IDs.matrix,'shared-practice.machine-learning',{domainId:'D-ML',projectId,outcome:'pass'}));
        gcommand(work,'practice',ev(IDs.matrix,'shared-practice.generic-pending',{domainId:'D-GENERIC',projectId,outcome:'pending',independent:false}));
        break;
      }
      case 'sleep.batch':{
        const ref='a9.synthetic/comprehensive-quiz/'+(work.benchmark.verifySequence+1);
        const before=activePlots(work.growth,t);
        const items=[
         {type:'review',...ev(IDs.ai,'quiz-review-'+(++work.benchmark.verifySequence),{score:100})},
         {type:'review',...ev(IDs.matrix,'quiz-review-'+work.benchmark.verifySequence,{score:100})},
         {type:'verify',...ev(IDs.west,'quiz-not-passed-'+work.benchmark.verifySequence,{score:16})},
         {type:'review',knowledgeId:IDs.generic,outcome:'uncovered'},
        ];
        const result=gcommand(work,'verifyBatch',{items,sourceRef:ref});
        const after=activePlots(work.growth,t);
        const positive=new Set(work.lastEffects.filter(e=>e.type==='contribution').map(e=>e.knowledgeId));
        work.ceremony={id:'a9-ceremony-'+work.benchmark.verifySequence,status:'ready',atMs:t,items:items.map((a,i)=>({
          id:'q'+(i+1),label:kname(a.knowledgeId),knowledgeId:a.knowledgeId,plotId:PLOT_IDS[a.knowledgeId],
          outcome:result.outcomes?.[i]?.outcome??'pending',
          changed:positive.has(a.knowledgeId),sourceRef:a.sourceRef??ref,
          contributionId:work.lastEffects.find(e=>e.type==='contribution'&&e.knowledgeId===a.knowledgeId)?.contributionId??null}))};
        work.ceremony.projection={verifiedBefore:countReceipts(before),verifiedAfter:countReceipts(after),actualResults:clone(result.outcomes??[])};
        break;
      }
      case 'economy.prepare':{
        note(!work.benchmark.economyPrepared,'该模拟会话已准备周贡献');
        for(const x of [IDs.ai,IDs.matrix,IDs.generic]){collected(work,x);verify(work,x,90,'ledger.understanding');}
        work.benchmark.economyPrepared=true;break;
      }
      case 'economy.next-week':advance(nextMonday(t)+2000-t);break;
      case 'economy.style.buy':ecommand(work,'buy-style',{sku:'style.aurora',galaxyId:'S-AI-00'});break;
      case 'economy.style.ai':ecommand(work,'apply-style',{sku:'style.aurora',galaxyId:'S-AI-00',targetId:'P-ML-01'});break;
      case 'economy.style.generic':ecommand(work,'apply-style',{sku:'style.aurora',galaxyId:'S-GENERIC-A9',targetId:'P-GENERIC-A9'});break;
      case 'economy.entity.buy':ecommand(work,'buy-entity',{sku:'entity.obelisk',galaxyId:'S-AI-00',quantity:1});break;
      case 'economy.entity.move':{
        const p=coreData(work.economy,t);
        const entity=flat(p.decorations?.entities??p.entities).find(v=>v.sku==='entity.obelisk')??flat(p.decorations?.entities??p.entities)[0];
        note(entity?.id??entity?.entityId,'先兑换一个实体');
        const toGeneric=work.benchmark.entityMoves%2===0;
        ecommand(work,'move-entity',{entityId:entity.id??entity.entityId,location:{galaxyId:toGeneric?'S-GENERIC-A9':'S-AI-00',targetId:toGeneric?'P-GENERIC-A9|E17':'P-ML-01|E17'}});
        work.benchmark.entityMoves++;break;
      }
      case 'economy.entity.duplicate':ecommand(work,'move-entity',{entityId:'unowned.synthetic.second-obelisk',location:{galaxyId:'S-AI-00',targetId:'P-ML-01|E17'}});break;
      case 'economy.correct':{
        note(!work.benchmark.corrected,'同一证据已纠错，不能再扣');
        const target=work.creditReceipts.find(a=>a.knowledgeId===IDs.ai&&a.evidenceId?.endsWith('ledger.understanding'))??work.creditReceipts.find(a=>a.knowledgeId===IDs.ai);
        note(target&&weekStart(target.atMs)<weekStart(t),'先以合成贡献完成上周周结');
        gcommand(work,'correct',ev(IDs.ai,'independent-correction',{targetEvidenceId:target.evidenceId,correctedScore:null}));
        work.benchmark.corrected=target.id;
        break;
      }
      case 'economy.recover':{
        note(work.benchmark.corrected,'先确认独立纠错');
        verify(work,IDs.ai,98,'recovery-independent-new-proof');
        break;
      }
    }
    tick(work);
    commit(work,COMMAND_LABELS[id],{effects:work.lastEffects});
    if(id==='build.collect'||id==='build.verify'||id==='build.practice'||id==='build.review')onFocus(PLOT_IDS[k],{smooth:true});
    if(id==='three.offline')onFocus(PLOT_IDS[IDs.ai],{smooth:true});
    lastAction={id,ok:true,label:COMMAND_LABELS[id],effects:current.lastEffects.length};
   }catch(ex){lastError=String(ex?.message??ex);lastAction={id,ok:false,label:COMMAND_LABELS[id],reason:lastError};}
   return lastAction;
 }
 function view(){
   const ms=getTime(),growth=activePlots(current.growth,ms),economy=coreData(current.economy,ms);
   return {nowMs:ms,nowLabel:stamp(ms),selected,selectedKnowledgeId:IDs[selected],selectedPlotId:PLOT_IDS[IDs[selected]],
    growth,economy,lastAction,lastError,comparison,economyComparison:comparison,ceremony:current.ceremony,recovery,
    available:actions.map(([id,label,group])=>({id,label,group,enabled:!blocked||id.startsWith('build.ai')||id.startsWith('build.generic')||id==='economy.compare'})),
    journal:current.journal.slice(-24),audition:{mode:scope,scenarioLabel:'独立合成学习工作台',isolated:true,realWorkspaceWrites:0,warning:blocked},
    metrics:{revision:current.revision,serial:current.serial,writes,atMs:current.atMs,offset:current.offset,persisted:!!stored,scope,key,synthetic:true,
     lastRecoveryAt:current.lastRecoveryAt,receiptCount:current.creditReceipts.length,rawBytes:stored?.length??0,offlinePrepared:current.benchmark.offlinePrepared}};
 }
 return Object.freeze({view,intent,tryOnline,saved:()=>stored,namespace:key});
}
