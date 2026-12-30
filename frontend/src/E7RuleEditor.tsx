import {useState} from 'react'
import {
 decimal,exactText,positiveSpeed,compareSpeed,previewGrowthRules,confirmGrowthRules,rewardBasis,rewardLabels,townMetrics,townLabel,
 prosperityMetrics,prosperityLabel,timeLabel,isExact,type E7Access,type E7RuleDraft,type E7RulesView,type E7RulePreview,
 type E7RewardKind,type E7TownMetric,type E7ProposedRule,type E7Rule
} from './E7GrowthClient'
import './e7-growth.css'
const keys=Object.keys(rewardBasis) as E7RewardKind[]
const counts=townMetrics.filter(k=>k!=='weightedMastery') as Exclude<E7TownMetric,'weightedMastery'>[]
const emptyReward=(k:E7RewardKind)=>({basis:rewardBasis[k],immediatePerUnit:'',energyPerUnit:''})
const newStage=(stageId:number)=>({stageId,minLdp:'',speedPerSecond:'',label:''})
const newTown=(stageId:number)=>({stageId,label:'',minimum:Object.fromEntries(counts.map(k=>[k,''])) as Partial<Record<E7TownMetric,string|number|null>>})
const d=(v:unknown)=>exactText(v,'')
function draftFrom(rule:E7Rule|null):E7RuleDraft{
 if(!rule)return {resourceName:'',energyName:'',includePriorVerified:false,rewards:{E:null,M:null,R:null,C:null},resourcePerEnergy:'',stages:[newStage(0),newStage(1)],historical:null,unconvertedCorrectionPolicy:null,townStages:null,prosperity:null,catalog:[]}
 return {resourceName:rule.resourceName,energyName:rule.energyName,includePriorVerified:rule.includePriorVerified,resourcePerEnergy:d(rule.resourcePerEnergy),stages:rule.stages.map(s=>({...s,minLdp:d(s.minLdp),speedPerSecond:d(s.speedPerSecond)})),
  rewards:Object.fromEntries(keys.map(k=>{const x=rule.rewards[k];return [k,x?{basis:x.basis,immediatePerUnit:d(x.immediatePerUnit),energyPerUnit:d(x.energyPerUnit)}:null]})) as E7RuleDraft['rewards'],
  historical:rule.historical?{...rule.historical,tiers:rule.historical.tiers.map(t=>({upTo:t.upTo===null?null:d(t.upTo),ldpPerRaw:d(t.ldpPerRaw),resourcePerRaw:d(t.resourcePerRaw)})),maxInitialResource:d(rule.historical.maxInitialResource),initialEnergyPerRaw:'0'}:null,
  unconvertedCorrectionPolicy:rule.unconvertedCorrectionPolicy,townStages:rule.townStages?.map(t=>({...t,minimum:Object.fromEntries(Object.entries(t.minimum).map(([k,v])=>[k,v===null?null:typeof v==='number'?String(v):d(v)]))}))??null,
  prosperity:rule.prosperity?{components:rule.prosperity.components.map(c=>({...c,weight:d(c.weight),scale:d(c.scale)}))}:null,catalog:rule.catalog?.map(c=>({...c,price:d(c.price)}))??[]}
}
const labelOk=(s:string)=>!!s.trim()&&s.trim().length<=80
const positive=(s:string)=>decimal(s)&&/[1-9]/.test(s)
const compare=(a:string,b:string)=>{const n=(v:string)=>{const [i,f='']=v.split('.');return BigInt(i)*10n**12n+BigInt((f+'000000000000').slice(0,12))};return n(a)>n(b)?1:n(a)<n(b)?-1:0}
const nonnegInt=(v:unknown)=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0||typeof v==='string'&&/^(?:0|[1-9][0-9]{0,9})$/.test(v)
const intValue=(v:unknown)=>Number(v)
function validate(draft:E7RuleDraft){
 if(!labelOk(draft.resourceName)||!labelOk(draft.energyName)||draft.resourceName.trim()===draft.energyName.trim()||!positive(draft.resourcePerEnergy))return '请填写两种资源的名称与实际转换产出规则。'
 if(!keys.some(k=>draft.rewards[k])||keys.some(k=>{const r=draft.rewards[k];return !!r&&(!decimal(r.immediatePerUnit)||!decimal(r.energyPerUnit))}))return '至少启用一种真实事件奖励；启用项必须明确填写即时资源和能量，包括主动填 0。'
 if(draft.stages.length<2||draft.stages[0].stageId!==0||!decimal(draft.stages[0].minLdp)||positive(draft.stages[0].minLdp)||draft.stages.some((s,i)=>!labelOk(s.label)||!decimal(s.minLdp)||!positiveSpeed(s.speedPerSecond)||(i>0&&(s.stageId!==i||decimal(draft.stages[i-1].minLdp)&&compare(s.minLdp,draft.stages[i-1].minLdp)<=0||positiveSpeed(draft.stages[i-1].speedPerSecond)&&compareSpeed(s.speedPerSecond,draft.stages[i-1].speedPerSecond)<0))))return '核心至少两级，从阶段 0、阈值 0 开始；逐阶段填写名称、严格递增的 LDP 阈值和正数非递减转换速率。'
 if(draft.historical){const h=draft.historical;if(!decimal(h.maxInitialResource)||h.tiers.length<2||h.tiers.some((t,i)=>!decimal(t.ldpPerRaw)||!decimal(t.resourcePerRaw)||t.upTo===null&&i!==h.tiers.length-1||i===h.tiers.length-1&&t.upTo!==null||t.upTo!==null&&!positive(t.upTo))||h.tiers.some((t,i)=>i>0&&(compare(t.ldpPerRaw,h.tiers[i-1].ldpPerRaw)>0||compare(t.resourcePerRaw,h.tiers[i-1].resourcePerRaw)>0||t.upTo!==null&&h.tiers[i-1].upTo!==null&&compare(t.upTo,h.tiers[i-1].upTo!)<=0))||!h.tiers.some((t,i)=>i>0&&compare(t.ldpPerRaw,h.tiers[i-1].ldpPerRaw)<0))return '历史折算至少两档，前档上限严格递增、末档不限；系数不递增，至少一档 LDP 系数递减，并明确初始资源总上限。'}
 if(draft.townStages&&(draft.townStages.length<2||draft.townStages.some((s,i)=>!labelOk(s.label)||counts.some(k=>!nonnegInt(s.minimum[k])||i===0&&intValue(s.minimum[k])!==0)||s.minimum.weightedMastery!=null&&s.minimum.weightedMastery!==''&&(!decimal(String(s.minimum.weightedMastery))||Number(s.minimum.weightedMastery)>100))))return '城镇至少两级，从阶段 0 开始；每阶段五个真实计数条件必须明确，正式掌握阈值可留空。'
 if(draft.prosperity&&(!draft.prosperity.components.length||draft.prosperity.components.some(c=>!positive(c.weight)||!positive(c.scale))||new Set(draft.prosperity.components.map(c=>c.metric)).size!==draft.prosperity.components.length))return '繁荣指标至少一项且不能重复，须有明确正权重和归一化尺度。'
 if(draft.catalog?.some(c=>!labelOk(c.label)||!c.itemId.trim()||!decimal(c.price)))return '已启用兑换项必须明确名称和价格。'
 return ''
}
function normalize(draft:E7RuleDraft):E7RuleDraft{return {...draft,townStages:draft.townStages?.map(s=>({...s,minimum:{...Object.fromEntries(counts.map(k=>[k,Number(s.minimum[k])])),weightedMastery:s.minimum.weightedMastery==null||s.minimum.weightedMastery===''?null:String(s.minimum.weightedMastery)}}))??null}}
function NumberField({label,value,onChange,fraction=false}:{label:string;value:unknown;onChange:(s:string)=>void;fraction?:boolean}){return <label>{label}<input inputMode={fraction?'text':'decimal'} value={value==null?'':String(value)} placeholder="未配置" onChange={e=>onChange(e.target.value)} maxLength={30}/></label>}
function ProofSummary({rule}:{rule:E7ProposedRule}){return <div className="e7-rule-proof">
 <p>拟批准规则 {rule.version} · 修订 {rule.revision}</p>
 <dl className="e7-values"><div><dt>单位能量最终产出</dt><dd>{d(rule.resourcePerEnergy)} {rule.resourceName}</dd></div><div><dt>核心最终阶段</dt><dd>{rule.stages.at(-1)?.label??'待确认'}</dd></div><div><dt>历史折算</dt><dd>{rule.historical?'已明确规则':'未配置'}</dd></div></dl>
 <table className="e7-table"><thead><tr><th>有效事件类型</th><th>即时资源/单位</th><th>能量/单位</th></tr></thead><tbody>{keys.map(k=><tr key={k}><th>{rewardLabels[k]}</th><td>{rule.rewards[k]?d(rule.rewards[k]!.immediatePerUnit):'待配置'}</td><td>{rule.rewards[k]?d(rule.rewards[k]!.energyPerUnit):'待配置'}</td></tr>)}</tbody></table>
 <p>核心阶段：{rule.stages.map(s=>s.label+'（LDP '+d(s.minLdp)+'，'+d(s.speedPerSecond)+' 能量/秒）').join(' → ')}</p>
 {rule.townStages&&<p>城镇阶段：{rule.townStages.map(s=>s.label).join(' → ')}。实际差额由正式建设数据计算。</p>}
 <p>{rule.prosperity?'繁荣：按已确认的独立证据指标，非另一正式掌握分。':'繁荣计算待配置。'} · 可兑换外观 {rule.catalog?.length??0} 项</p>
 </div>}
function ImpactValue({value,level=0}:{value:unknown;level?:number}){if(isExact(value,true))return <span>{d(value)}</span>;if(value===null||value===undefined)return <span>待定</span>;if(typeof value==='number'||typeof value==='string')return <span>{String(value)}</span>;if(typeof value==='boolean')return <span>{value?'是':'否'}</span>;if(level>=3)return <span>见实际逐项记录</span>;if(Array.isArray(value))return <ul>{value.slice(0,20).map((v,i)=><li key={i}><ImpactValue value={v} level={level+1}/></li>)}{value.length>20&&<li>共 {value.length} 项</li>}</ul>;return <dl className="e7-impact">{Object.entries(value as Record<string,unknown>).slice(0,30).map(([k,v])=><div key={k}><dt>{k}</dt><dd><ImpactValue value={v} level={level+1}/></dd></div>)}</dl>}
const impactLabels:Record<string,string>={sourceSummary:'实际证据来源',proposedEntitlements:'拟关联的奖励资格（预览）',coreStageBefore:'确认前核心',coreStageAfter:'确认后核心预览',townsBefore:'确认前城镇',townsAfter:'确认后城镇预览',warning:'注意'}
export function E7RuleEditor({access,view,onApplied}:{access:E7Access;view:E7RulesView;onApplied:(view:E7RulesView)=>void}){
 const [draft,setDraft]=useState(()=>draftFrom(view.rule)),[preview,setPreview]=useState<E7RulePreview>(),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const valid=validate(draft)
 function catalogId(appearanceKey:string){for(const h of [view.rule,...view.history])if(h&&Array.isArray(h.catalog)){const old=h.catalog.find(x=>x&&typeof x==='object'&&x.appearanceKey===appearanceKey&&typeof x.itemId==='string');if(old)return String(old.itemId)}return appearanceKey}
 const update=(fn:(d:E7RuleDraft)=>E7RuleDraft)=>{setDraft(fn);setPreview(undefined);setError('')}
 async function prepare(){if(valid||busy)return;setBusy(true);setError('');setPreview(undefined);try{setPreview(await previewGrowthRules(access,view.revision,normalize(draft)))}catch(e){setError(e instanceof Error?e.message:'成长规则预览未成功。')}finally{setBusy(false)}}
 async function confirm(){if(!preview||busy)return;setBusy(true);setError('');try{const result=await confirmGrowthRules(access,preview);setPreview(undefined);onApplied(result)}catch(e){setError(e instanceof Error?e.message:'成长规则未确认。')}finally{setBusy(false)}}
 return <section className="e7-editor" data-testid="e7-growth-rule-editor"><h3>成长与资源规则</h3><p className="e7-muted">{view.rule?'当前规则 '+view.rule.version+' · '+timeLabel(view.rule.effectiveAt):'尚未批准任何资源规则。未配置不等于零奖励。'} 不预填假设阈值或样例价格；只在确认真实影响后启用。</p>
  <fieldset disabled={busy}><legend>核心与转换</legend><div className="e7-grid"><label>统一资源名称<input value={draft.resourceName} onChange={e=>update(d=>({...d,resourceName:e.target.value}))}/></label><label>储存能量名称<input value={draft.energyName} onChange={e=>update(d=>({...d,energyName:e.target.value}))}/></label><NumberField label="每单位能量最终产出" value={draft.resourcePerEnergy} onChange={v=>update(d=>({...d,resourcePerEnergy:v}))}/></div>
   <p className="e7-muted">仅转换速度随核心实际等级变化，同等能量最终产出保持原批准规则。阶段数量有限，最高级不再升级。</p>
   {draft.stages.map((s,i)=><div className="e7-editor-row" key={s.stageId}><strong>核心阶段 {s.stageId}</strong><div className="e7-grid">
    <label>阶段 {s.stageId} 名称<input value={s.label} onChange={e=>update(d=>({...d,stages:d.stages.map((x,j)=>j===i?{...x,label:e.target.value}:x)}))}/></label>
    <NumberField label={'阶段 '+s.stageId+' 最低 LDP'} value={s.minLdp} onChange={v=>update(d=>({...d,stages:d.stages.map((x,j)=>j===i?{...x,minLdp:v}:x)}))}/>
    {i===0&&<small>转化速度支持精确分数，例如 1/7200 能量/秒 = 0.5 能量/小时，不需要四舍五入。</small>}
    <NumberField label={'阶段 '+s.stageId+' 能量/秒'} value={s.speedPerSecond} fraction onChange={v=>update(d=>({...d,stages:d.stages.map((x,j)=>j===i?{...x,speedPerSecond:v}:x)}))}/>
   </div>{i>0&&<button type="button" className="e7-text-button" onClick={()=>update(d=>({...d,stages:d.stages.filter((_,j)=>i!==j).map((s,j)=>({...s,stageId:j}))}))}>移除此阶段</button>}</div>)}
   <button type="button" onClick={()=>update(d=>({...d,stages:[...d.stages,newStage((d.stages.at(-1)?.stageId??-1)+1)]}))}>添加核心阶段</button>
  </fieldset>
  <fieldset disabled={busy}><legend>四类真实事件的资源与能量</legend>{keys.map(k=>{const rate=draft.rewards[k];return <div className="e7-editor-row" key={k}>
   <label className="e7-check"><input type="checkbox" checked={!!rate} onChange={e=>update(d=>({...d,rewards:{...d.rewards,[k]:e.target.checked?emptyReward(k):null}}))}/>{rewardLabels[k]}</label>
   {rate?<><small>{k==='M'||k==='R'?'按实际 dp-v1 分项原始贡献单位':k==='E'?'仅合格探索事件数':'仅独立证明合格的真实关系数'}，不是 AI 候选数或正式掌握分。</small><div className="e7-grid">
    <NumberField label={rewardLabels[k]+' 即时资源/单位'} value={rate.immediatePerUnit} onChange={v=>update(d=>({...d,rewards:{...d.rewards,[k]:{...rate,immediatePerUnit:v}}}))}/>
    <NumberField label={rewardLabels[k]+' 能量/单位'} value={rate.energyPerUnit} onChange={v=>update(d=>({...d,rewards:{...d.rewards,[k]:{...rate,energyPerUnit:v}}}))}/>
   </div></>:<small>奖励规则待配置</small>}</div>})}
   <label className="e7-check"><input type="checkbox" checked={draft.includePriorVerified} onChange={e=>update(d=>({...d,includePriorVerified:e.target.checked}))}/>明确允许规则核对既往有效但尚未结算的真实核验证据（不重复发放）</label>
  </fieldset>
  <details><summary>可选：历史评估折算、证据纠错</summary><fieldset disabled={busy}><legend>历史与纠错</legend>
   <fieldset disabled={!!view.rule?.historical}><legend>历史折算（已批准后不可改写）</legend><label className="e7-check"><input type="checkbox" checked={!!draft.historical} onChange={e=>update(d=>({...d,historical:e.target.checked?{basis:'verified-historical-unit-count',tiers:[{upTo:'',ldpPerRaw:'',resourcePerRaw:''},{upTo:null,ldpPerRaw:'',resourcePerRaw:''}],maxInitialResource:'',initialEnergyPerRaw:'0'}:null}))}/>配置经个人独立证明的历史折算</label>
   {draft.historical&&<><NumberField label="历史初始资源总上限" value={draft.historical.maxInitialResource} onChange={v=>update(d=>({...d,historical:{...d.historical!,maxInitialResource:v}}))}/><p className="e7-muted">历史折算初始能量固定为 0，不从团队背景或自述直接发放。已批准历史折算不会因改规则重复发放。</p>
    {draft.historical.tiers.map((t,i)=><div className="e7-editor-row" key={i}><div className="e7-grid"><NumberField label={'历史档 '+(i+1)+' 上限（末档留空不限）'} value={t.upTo} onChange={v=>update(d=>({...d,historical:{...d.historical!,tiers:d.historical!.tiers.map((x,j)=>j===i?{...x,upTo:v||null}:x)}}))}/><NumberField label={'历史档 '+(i+1)+' LDP/单位'} value={t.ldpPerRaw} onChange={v=>update(d=>({...d,historical:{...d.historical!,tiers:d.historical!.tiers.map((x,j)=>j===i?{...x,ldpPerRaw:v}:x)}}))}/><NumberField label={'历史档 '+(i+1)+' 资源/单位'} value={t.resourcePerRaw} onChange={v=>update(d=>({...d,historical:{...d.historical!,tiers:d.historical!.tiers.map((x,j)=>j===i?{...x,resourcePerRaw:v}:x)}}))}/></div>{i>0&&<button type="button" onClick={()=>update(d=>({...d,historical:{...d.historical!,tiers:d.historical!.tiers.filter((_,j)=>j!==i)}}))}>移除折算档</button>}</div>)}
    <button type="button" onClick={()=>update(d=>({...d,historical:{...d.historical!,tiers:[...d.historical!.tiers,{upTo:null,ldpPerRaw:'',resourcePerRaw:''}]}}))}>添加历史折算档</button></>}</fieldset>
   <label>已确认错误证据的未转化能量处理<select aria-label="纠错能量规则" value={draft.unconvertedCorrectionPolicy??''} onChange={e=>update(d=>({...d,unconvertedCorrectionPolicy:(e.target.value||null) as E7RuleDraft['unconvertedCorrectionPolicy']}))}><option value="">待配置（不擅自处理）</option><option value="pending">等待确认</option><option value="preserve">保留尚未转化部分</option><option value="reduce-unused">仅减少错误贡献尚未转化的部分</option></select></label>
   <p className="e7-muted">已到账的资源与已兑换外观不追回；普通遗忘不会扣除历史拓知值。</p>
  </fieldset></details>
  <details><summary>可选：城镇阶段与繁荣指标</summary><fieldset disabled={busy}><legend>阶段条件必须来自实际建设</legend>
   <label className="e7-check"><input type="checkbox" checked={!!draft.townStages} onChange={e=>update(d=>({...d,townStages:e.target.checked?[newTown(0),newTown(1)]:null}))}/>使用明确城镇阶段规则</label>
   {draft.townStages?.map((s,i)=><div className="e7-editor-row" key={s.stageId}><strong>城镇阶段 {s.stageId}</strong><div className="e7-grid"><label>城镇阶段 {s.stageId} 名称<input value={s.label} onChange={e=>update(d=>({...d,townStages:d.townStages!.map((x,j)=>j===i?{...x,label:e.target.value}:x)}))}/></label>{townMetrics.map(k=><NumberField key={k} label={'城镇 '+s.stageId+' '+townLabel[k]} value={s.minimum[k]} onChange={v=>update(d=>({...d,townStages:d.townStages!.map((x,j)=>j===i?{...x,minimum:{...x.minimum,[k]:v}}:x)}))}/>)}</div>{i>0&&<button type="button" onClick={()=>update(d=>({...d,townStages:d.townStages!.filter((_,j)=>j!==i).map((s,j)=>({...s,stageId:j}))}))}>移除此城镇阶段</button>}</div>)}
   {draft.townStages&&<button type="button" onClick={()=>update(d=>({...d,townStages:[...d.townStages!,newTown((d.townStages!.at(-1)?.stageId??-1)+1)]}))}>添加城镇阶段</button>}
   <label className="e7-check"><input type="checkbox" checked={!!draft.prosperity} onChange={e=>update(d=>({...d,prosperity:e.target.checked?{components:[]}:null}))}/>配置繁荣观察指标（不改变正式掌握）</label>
   {draft.prosperity&&prosperityMetrics.map(k=>{const c=draft.prosperity!.components.find(x=>x.metric===k);return <div className="e7-editor-row" key={k}><label className="e7-check"><input type="checkbox" checked={!!c} onChange={e=>update(d=>({...d,prosperity:{components:e.target.checked?[...d.prosperity!.components,{metric:k,weight:'',scale:''}]:d.prosperity!.components.filter(x=>x.metric!==k)}}))}/>{prosperityLabel[k]}</label>{c&&<div className="e7-grid"><NumberField label={prosperityLabel[k]+' 繁荣权重'} value={c.weight} onChange={v=>update(d=>({...d,prosperity:{components:d.prosperity!.components.map(x=>x.metric===k?{...x,weight:v}:x)}}))}/><NumberField label={prosperityLabel[k]+' 归一化尺度'} value={c.scale} onChange={v=>update(d=>({...d,prosperity:{components:d.prosperity!.components.map(x=>x.metric===k?{...x,scale:v}:x)}}))}/></div>}</div>})}
  </fieldset></details>
  <details><summary>可选：实际装饰资产与兑换价格</summary><fieldset disabled={busy}><legend>仅可选择已存在的渲染资产</legend>{view.catalogOptions.length?view.catalogOptions.map(o=>{const c=draft.catalog?.find(x=>x.appearanceKey===o.appearanceKey);return <div className="e7-editor-row" key={o.appearanceKey}><label className="e7-check"><input type="checkbox" checked={!!c} onChange={e=>update(d=>({...d,catalog:e.target.checked?[...(d.catalog??[]),{...o,itemId:catalogId(o.appearanceKey),price:''}]:(d.catalog??[]).filter(x=>x.appearanceKey!==o.appearanceKey)}))}/>{o.label} · {o.kind==='style'?'样式永久复用':'实体按件'}</label>{c&&<NumberField label={o.label+' 兑换单价'} value={c.price} onChange={v=>update(d=>({...d,catalog:d.catalog?.map(x=>x.appearanceKey===o.appearanceKey?{...x,price:v}:x)}))}/>}</div>}):<p>当前没有已映射的装饰资产。</p>}</fieldset></details>
  {valid&&<p role="note" className="e7-muted">{valid}</p>}
  <button type="button" className="e7-primary" disabled={!!valid||busy} onClick={()=>void prepare()}>预览完整成长规则</button>
  {preview&&<section className="e7-preview" data-testid="e7-growth-rule-preview"><h4>规则确认预览（尚未生效）</h4><ProofSummary rule={preview.rule}/>
   {Object.entries(preview.impact).map(([k,value])=><details key={k} open={k==='warning'}><summary>{impactLabels[k]??k}</summary><ImpactValue value={value}/></details>)}
   <div className="e7-actions"><button type="button" onClick={()=>setPreview(undefined)} disabled={busy}>取消预览</button><button type="button" className="e7-primary" onClick={()=>void confirm()} disabled={busy}>确认整套规则并启用</button></div>
  </section>}
  {error&&<p role="alert">{error}</p>}
  {view.history.length>0&&<details><summary>历史规则版本（{view.history.length}）</summary><ul>{view.history.map(h=><li key={h.digest}>{h.version} · 修订 {h.revision} · {timeLabel(h.effectiveAt)}</li>)}</ul></details>}
 </section>
}
