// A2 offline analogue: reload A9's genuine serialized ledger using only scoped memory.
// Simulated elapsed wall time is not the adjustable environmental time.
import {createSession,SYNTHETIC_EPOCH} from '../../A9/runtime/session.mjs';
export function offlineComparison(){
 const records=new Map(),storage={getItem:k=>records.get(k)??null,setItem:(k,v)=>records.set(k,v)};
 let now=SYNTHETIC_EPOCH;
 const open=()=>createSession({scope:'offline',storage,clock:()=>now});
 let s=open();const init=s.intent('three.offline');
 if(!init.ok)throw Error(init.reason);
 const before=s.view();
 now+=16000;s=open();const after=s.view();
 s=open();const reopen=s.view();
 const short=v=>v.growth.plots.map(p=>({id:p.siteId,status:p.constructionStatus,phase:p.phase,mastery:p.mastery}));
 if(before.metrics.receiptCount!==after.metrics.receiptCount||JSON.stringify(short(after))!==JSON.stringify(short(reopen))||reopen.recovery.items.length)
  throw Error('隔离重开出现重复施工或奖励');
 return {before,after,reopen,summary:{before:short(before),after:short(after),reopen:short(reopen),items:after.recovery.items,
  elapsedMs:16000,rewardReceipts:[before.metrics.receiptCount,after.metrics.receiptCount,reopen.metrics.receiptCount],genuineReopenFromSerializedLedger:true}};
}
export function mountOfflineComparison({root,applyView,onClose}){
 const doc=root.ownerDocument,e=(tag,t,attrs={})=>{const n=doc.createElement(tag);if(t)n.textContent=t;for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);return n};
 let trial=null;
 function show(view='before'){
  if(!trial)return;const data=trial[view],shot=trial.summary[view];applyView(data);
  const title=e('strong','离线工程对照 · 隔离演示'),stage=e('p',
   view==='before'?'离线前：只有已核验项目可以推进。':view==='after'?'按独立工程时钟模拟离线 16 秒并暴露真实完工。':'再次重开：未重复完工、无新增奖励。');
  const list=e('ul');
  const labels={'P-ML-01|E17':'注意力机制','P-ML-01|matrix':'矩阵乘法','P-ML-01|west':'Transformer'};
  const status={authorized:'已核验 · 工程进行中',waiting:'未核验 · 待建',pendingAudit:'待独立抽查 · 不会自行完工',complete:'已完工'};
  for(const p of shot.filter(p=>p.id in labels))list.append(e('li',labels[p.id]+'：'+(status[p.status]??p.status)));
  if(view==='after')for(const item of data.recovery.items)list.append(e('li',item.label+' · 依据 '+String(item.sourceRef??'')));
  const buttons=e('div',null,{class:'a2-core-actions'});
  for(const [label,id,fn] of [['离线 16 秒后重开','offline-reopen',()=>show('after')],['再次重开','offline-repeat',()=>show('reopen')],
   ['跳过展示 / 返回原状','offline-close',()=>close()]]){
   const b=e('button',label,{type:'button',id});b.onclick=fn;buttons.append(b);
  }
  root.replaceChildren(title,stage,list,buttons);root.hidden=false;
 }
 function open(){trial=offlineComparison();show();}
 function close(){root.hidden=true;onClose?.();}
 root.hidden=true;
 return {open,close,inspect:()=>trial?.summary??null,get visible(){return !root.hidden}};
}
