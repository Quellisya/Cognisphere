import {integer,identifier,rec,requestKey,type AssessmentAccess} from './E3EvaluationClient'
export type E7Access=AssessmentAccess
export type E7Exact={numerator:number|string;denominator:number|string}
export type E7RewardKind='E'|'M'|'R'|'C'
export const rewardBasis={E:'qualified-discovery-count',M:'dp-v1-raw',R:'dp-v1-raw',C:'qualified-relation-count'} as const
export const rewardLabels={E:'有效探索',M:'独立学习核验',R:'合格复习保持',C:'独立核验的跨域联系'} as const
export const townMetrics=['collected','completedBuildings','practiceCount','retentionCount','confirmedRelationCount','weightedMastery'] as const
export type E7TownMetric=typeof townMetrics[number]
export const townLabel:Record<E7TownMetric,string>={collected:'实际已收录知识',completedBuildings:'已建主体（阶段 2+）',practiceCount:'独立实践成果',retentionCount:'有效保持复习',confirmedRelationCount:'已确认正式关系',weightedMastery:'正式加权掌握（%）'}
export const prosperityMetrics=['mastery','practiceCount','retentionCount','confirmedRelationCount'] as const
export type E7ProsperityMetric=typeof prosperityMetrics[number]
export const prosperityLabel:Record<E7ProsperityMetric,string>={mastery:'正式掌握（%）',practiceCount:'独立实践成果',retentionCount:'有效保持复习',confirmedRelationCount:'实际确认的正式关系'}
type CorrectionPolicy='pending'|'preserve'|'reduce-unused'
type RewardRate<T>={basis:string;immediatePerUnit:T;energyPerUnit:T}
type CoreStage<T>={stageId:number;minLdp:T;speedPerSecond:T;label:string;appearanceKey?:string|null}
type Historical<T>={basis:'verified-historical-unit-count';tiers:{upTo:T|null;ldpPerRaw:T;resourcePerRaw:T}[];maxInitialResource:T;initialEnergyPerRaw:T}
type TownStage<T>={stageId:number;label:string;minimum:Partial<Record<E7TownMetric,T|number|null>>}
export type E7CatalogOption={appearanceKey:string;kind:'style'|'entity';label:string}
export type E7CatalogItem<T> = E7CatalogOption&{itemId:string;price:T}
type Prosperity<T>={components:{metric:E7ProsperityMetric;weight:T;scale:T}[]}
type RuleValues<T>={resourceName:string;energyName:string;includePriorVerified:boolean;rewards:Record<E7RewardKind,RewardRate<T>|null>;resourcePerEnergy:T;stages:CoreStage<T>[];historical:Historical<T>|null;unconvertedCorrectionPolicy:CorrectionPolicy|null;townStages:TownStage<T>[]|null;prosperity:Prosperity<T>|null;catalog?:E7CatalogItem<T>[]|null}
export type E7RuleDraft=RuleValues<string>
type RuleVersion={version:number|string;revision:number;digest:string;effectiveAt?:string|number|null;confirmed?:boolean}
export type E7Rule=RuleValues<E7Exact>&RuleVersion&{effectiveAt:string|number;confirmed:true}
export type E7ProposedRule=RuleValues<E7Exact>&RuleVersion
export type E7Identity={workspaceId:string;profileInstanceId:string|null}
export type E7RulesView=E7Identity&{revision:number;rule:E7Rule|null;history:{version:number|string;revision:number;digest:string;effectiveAt:string|number;[key:string]:unknown}[];catalogOptions:E7CatalogOption[]}
export type E7RulePreview=E7Identity&{revision:number;previewToken:string;requestKey:string;rule:E7ProposedRule;impact:Record<string,unknown>}
export const growthBase='/api/v2/civilization'
export class E7Error extends Error{constructor(readonly status:number,message:string){super(message);this.name='E7Error'}}
export const growthFail=()=>new E7Error(502,'未取得当前工作区完整的实际成长记录，请重新读取。')
const errorMessage=(status:number)=>status===403||status===401?'当前工作区或资源操作未获授权。':status===409?'规则、余额或成长版本已变化。请重新读取与预览；没有自动确认。':status===422?'参数或证据不符合实际规则，请核对。':status===404?'该实际成长记录不可用。':status===429?'操作暂受限制，请稍后重新读取。':'实际成长数据读取或操作失败，请重试。'
export async function growthRequest(a:E7Access,route:string,body?:object,query:Record<string,string|number|undefined>={}){
 const params=new URLSearchParams({path:a.path});for(const [k,v]of Object.entries(query))if(v!==undefined)params.set(k,String(v))
 const response=await fetch(growthBase+route+(body===undefined?'?'+params:''),{method:body===undefined?'GET':'POST',signal:a.signal,cache:'no-store',headers:{'X-Session':a.token,...(body===undefined?{}:{'Content-Type':'application/json'})},...(body===undefined?{}:{body:JSON.stringify({path:a.path,...body,...(a.profileInstanceId!==undefined?{expectedProfileInstanceId:a.profileInstanceId}:{})})})})
 if(!response.ok)throw new E7Error(response.status,errorMessage(response.status))
 let x:unknown;try{x=await response.json()}catch{throw growthFail()}
 if(!rec(x)||!identifier(x.workspaceId)||x.profileInstanceId!==null&&!identifier(x.profileInstanceId)||a.workspaceId!==undefined&&x.workspaceId!==a.workspaceId||a.profileInstanceId!==undefined&&x.profileInstanceId!==a.profileInstanceId)throw growthFail()
 return x
}
export const growthKey=requestKey
const exactInt=(v:unknown):v is number|string=>typeof v==='number'&&Number.isSafeInteger(v)||typeof v==='string'&&/^-?(?:0|[1-9][0-9]{0,140})$/.test(v)
export function isExact(v:unknown,allowNegative=false):v is E7Exact{return rec(v)&&exactInt(v.numerator)&&exactInt(v.denominator)&&BigInt(v.denominator)>0n&&(allowNegative||BigInt(v.numerator)>=0n)}
export const exactOrNull=(v:unknown,allowNegative=false):v is E7Exact|null=>v===null||isExact(v,allowNegative)
/** Display exact decimals without JS floating-point rounding. Repeating values are fractions. */
export function exactText(v:unknown,fallback='尚未记录'):string{
 if(!isExact(v,true))return fallback
 const n=BigInt(v.numerator),d=BigInt(v.denominator),negative=n<0n,abs=negative?-n:n
 if(abs===0n)return '0'
 const whole=abs/d;let rest=abs%d;if(!rest)return (negative?'-':'')+String(whole)
 const seen=new Set<bigint>();let digits=''
 while(rest&&digits.length<40){if(seen.has(rest))return String(n)+'/'+String(d);seen.add(rest);rest*=10n;digits+=String(rest/d);rest%=d}
 return rest?String(n)+'/'+String(d):(negative?'-':'')+String(whole)+'.'+digits
}
export function decimal(v:string){return /^(?:0|[1-9][0-9]{0,15})(?:\.[0-9]{1,12})?$/.test(v)}
/** Rule editor conversion speeds may be exact rational input, not a rounded decimal. */
export function speedParts(v:string):[bigint,bigint]|null{
 if(decimal(v)){const [i,f='']=v.split('.');return [BigInt(i+f),10n**BigInt(f.length)]}
 const m=/^([1-9][0-9]{0,14})\/([1-9][0-9]{0,14})$/.exec(v)
 return m?[BigInt(m[1]),BigInt(m[2])]:null
}
export function positiveSpeed(v:string){const p=speedParts(v);return p!==null&&p[0]>0n}
export function compareSpeed(a:string,b:string){const l=speedParts(a),r=speedParts(b);if(!l||!r)throw growthFail();const x=l[0]*r[1],y=r[0]*l[1];return x>y?1:x<y?-1:0}
function wireSpeed(v:string):string|{numerator:number;denominator:number}{
 if(decimal(v))return v
 const p=speedParts(v);if(!p)throw growthFail()
 // The explicit fraction input is bounded to 15 digits per side,
 // both safely representable as JSON integers (server rejects string ratios).
 return {numerator:Number(p[0]),denominator:Number(p[1])}
}
export const exactGreater=(left:E7Exact,right:E7Exact)=>BigInt(left.numerator)*BigInt(right.denominator)>BigInt(right.numerator)*BigInt(left.denominator)
const maybeLabel=(v:unknown)=>v===undefined||v===null||identifier(v)
const version=(v:unknown)=>integer(v)||identifier(v)
const at=(v:unknown)=>typeof v==='string'&&Number.isFinite(Date.parse(v))||typeof v==='number'&&Number.isFinite(v)&&v>=0
export function timeLabel(v:unknown){if(!at(v))return '时间尚未记录';const date=typeof v==='number'?new Date(v<1e12?v*1000:v):new Date(String(v));return Number.isFinite(date.getTime())?date.toLocaleString('zh-CN',{hour12:false}):'时间尚未记录'}
function ruleValues(v:unknown):v is RuleValues<E7Exact>&Record<string,unknown>{
 if(!rec(v)||!identifier(v.resourceName)||!identifier(v.energyName)||typeof v.includePriorVerified!=='boolean'||!rec(v.rewards)||!isExact(v.resourcePerEnergy)||!Array.isArray(v.stages)||!v.stages.length)return false
 const rewards=v.rewards
 if(!(Object.keys(rewardBasis) as E7RewardKind[]).every(k=>{const rate=rewards[k];return rate===null||rec(rate)&&rate.basis===rewardBasis[k]&&isExact(rate.immediatePerUnit)&&isExact(rate.energyPerUnit)}))return false
 if(!v.stages.every(s=>rec(s)&&integer(s.stageId)&&identifier(s.label)&&isExact(s.minLdp)&&isExact(s.speedPerSecond)&&maybeLabel(s.appearanceKey)))return false
 if(v.unconvertedCorrectionPolicy!==null&&!['pending','preserve','reduce-unused'].includes(String(v.unconvertedCorrectionPolicy)))return false
 if(v.historical!==null){
  const h=v.historical;if(!rec(h)||h.basis!=='verified-historical-unit-count'||!Array.isArray(h.tiers)||!h.tiers.length||!isExact(h.maxInitialResource)||!(h.initialEnergyPerRaw===0||isExact(h.initialEnergyPerRaw)&&BigInt(h.initialEnergyPerRaw.numerator)===0n)||!h.tiers.every(t=>rec(t)&&(t.upTo===null||isExact(t.upTo))&&isExact(t.ldpPerRaw)&&isExact(t.resourcePerRaw)))return false
 }
 if(v.townStages!==null&&(!Array.isArray(v.townStages)||!v.townStages.every(s=>rec(s)&&integer(s.stageId)&&identifier(s.label)&&rec(s.minimum)&&Object.entries(s.minimum).every(([k,value])=>townMetrics.includes(k as E7TownMetric)&&(k==='weightedMastery'?(value===null||isExact(value)):integer(value))))))return false
 if(v.prosperity!==null&&(!rec(v.prosperity)||!Array.isArray(v.prosperity.components)||!v.prosperity.components.length||!v.prosperity.components.every(c=>rec(c)&&prosperityMetrics.includes(c.metric as E7ProsperityMetric)&&isExact(c.weight)&&isExact(c.scale)&&BigInt(c.weight.numerator)>0n&&BigInt(c.scale.numerator)>0n)))return false
 if(v.catalog!=null&&(!Array.isArray(v.catalog)||!v.catalog.every(c=>rec(c)&&identifier(c.itemId)&&identifier(c.label)&&identifier(c.appearanceKey)&&['style','entity'].includes(String(c.kind))&&isExact(c.price))))return false
 return true
}
function approvedRule(v:unknown):E7Rule{
 if(!ruleValues(v)||!rec(v)||!version(v.version)||!integer(v.revision)||!identifier(v.digest)||!at(v.effectiveAt)||v.confirmed!==true)throw growthFail()
 return v as E7Rule
}
export function rulesView(x:Record<string,unknown>):E7RulesView{
 if(!integer(x.revision)||!Array.isArray(x.catalogOptions)||!x.catalogOptions.every(c=>rec(c)&&identifier(c.appearanceKey)&&identifier(c.label)&&['style','entity'].includes(String(c.kind)))||!Array.isArray(x.history)||!x.history.every(h=>rec(h)&&version(h.version)&&integer(h.revision)&&identifier(h.digest)&&at(h.effectiveAt))||x.rule!==null&&!rec(x.rule))throw growthFail()
 const rule=x.rule===null?null:approvedRule(x.rule)
 if(rule&&rule.revision!==x.revision)throw growthFail()
 return {...x,rule} as E7RulesView
}
export async function readGrowthRules(a:E7Access){return rulesView(await growthRequest(a,'/rules'))}
export async function previewGrowthRules(a:E7Access,revision:number,draft:E7RuleDraft):Promise<E7RulePreview>{
 const wire={...draft,stages:draft.stages.map(s=>({...s,speedPerSecond:wireSpeed(s.speedPerSecond)}))}
 const x=await growthRequest(a,'/rules/preview',{revision,draft:wire})
 if(x.revision!==revision||!identifier(x.previewToken)||!rec(x.impact))throw growthFail()
 if(!ruleValues(x.rule)||!rec(x.rule)||!version(x.rule.version)||!integer(x.rule.revision)||x.rule.revision!==revision+1||!identifier(x.rule.digest)||x.rule.confirmed!==false||x.rule.effectiveAt!==null)throw growthFail()
 return {...x,rule:x.rule,requestKey:growthKey()} as E7RulePreview
}
export async function confirmGrowthRules(a:E7Access,p:E7RulePreview){
 const x=rulesView(await growthRequest(a,'/rules/confirm',{revision:p.revision,previewToken:p.previewToken,requestKey:p.requestKey}))
 if(!x.rule||x.revision!==p.revision+1||x.rule.digest!==p.rule.digest)throw growthFail()
 return x
}
import type {E7GrowthEvent} from './E7GrowthPlayback'
export type E7CoreStage={stageId:number;label:string;minLdp:E7Exact;speedPerSecond:E7Exact}
export type E7Core={status:string;currentStage:E7CoreStage|null;nextStage:E7CoreStage|null;remainingLdp:E7Exact|null;speedPerSecond:E7Exact|null;stageRetained?:boolean}
export type E7GalaxyContribution={galaxyId:string|null;immediate:E7Exact;convertedIncome:E7Exact;energyIssued:E7Exact;historicalUnits:number}
export type E7Asset={id:string;itemId:string;kind:'style'|'entity';appearanceKey:string;acquiredAt:string;ruleVersion:string|number}
export type E7Placement={id:string;assetId:string;targetId:string|null;slot:number|null;position?:{x:number;z:number}|null}
export type E7EnergyLot={lotId:string;galaxyId:string|null;ruleVersion:string|number;sourceId:string;earnedAt:string;totalEnergy:E7Exact;remainingEnergy:E7Exact;resourcePerEnergy:E7Exact;held:boolean;reducedEnergy:E7Exact}
export type E7Wallet=E7Identity&{status:'unconfigured'|'ready';revision:number;ruleVersion:string|number|null;asOf:string;settledAt:string|null;balance:E7Exact|null;issued:E7Exact|null;spent:E7Exact|null;energyStored:E7Exact|null;energyConverted:E7Exact|null;energyIssued:E7Exact|null;projectedIncome:E7Exact|null;core:E7Core|null;historicalStage:number|null;weeklyLdp:E7Exact;initialLdp:E7Exact|null;historicalStatus:string;historicalRuleVersion:string|null;historicalIssued:E7Exact|null;lots:E7EnergyLot[];galaxyContributions:E7GalaxyContribution[];catalog:E7CatalogItem<E7Exact>[];assets:E7Asset[];placements:E7Placement[];pendingSourcesCount:number;unconfiguredSourceCount:number;pendingCorrections:unknown[]}
const stringOrNull=(v:unknown)=>v===null||identifier(v)
const stringList=(v:unknown):v is string[]=>Array.isArray(v)&&v.every(identifier)&&new Set(v).size===v.length
const cosmetic=(v:Record<string,unknown>)=>v.kind==='style'&&v.appearanceKey==='aurora-trim'||v.kind==='entity'&&v.appearanceKey==='star-beacon'
const coreStage=(v:unknown)=>v===null||rec(v)&&integer(v.stageId)&&identifier(v.label)&&isExact(v.minLdp)&&isExact(v.speedPerSecond)
const slot=(v:unknown)=>v===null||integer(v)&&v<=3
function wallet(x:Record<string,unknown>):E7Wallet{
 if(!['ready','unconfigured'].includes(String(x.status))||!integer(x.revision)||!(x.ruleVersion===null||version(x.ruleVersion))||!at(x.asOf)||!(x.settledAt===null||at(x.settledAt))||
  !['balance','issued','spent','energyStored','energyConverted','energyIssued','projectedIncome','initialLdp','historicalIssued'].every(k=>exactOrNull(x[k]))||!isExact(x.weeklyLdp)||
  !(x.core===null||rec(x.core)&&typeof x.core.status==='string'&&coreStage(x.core.currentStage)&&coreStage(x.core.nextStage)&&exactOrNull(x.core.remainingLdp)&&exactOrNull(x.core.speedPerSecond))||
  !(x.historicalStage===null||integer(x.historicalStage))||!identifier(x.historicalStatus)||!integer(x.pendingSourcesCount)||!integer(x.unconfiguredSourceCount)||!Array.isArray(x.pendingCorrections)||!Array.isArray(x.lots)||
  !x.lots.every(l=>rec(l)&&identifier(l.lotId)&&identifier(l.sourceId)&&stringOrNull(l.galaxyId)&&version(l.ruleVersion)&&at(l.earnedAt)&&['totalEnergy','remainingEnergy','resourcePerEnergy','reducedEnergy'].every(k=>isExact(l[k]))&&typeof l.held==='boolean')||
  !Array.isArray(x.galaxyContributions)||!x.galaxyContributions.every(g=>rec(g)&&stringOrNull(g.galaxyId)&&isExact(g.immediate)&&isExact(g.convertedIncome)&&isExact(g.energyIssued)&&integer(g.historicalUnits))||
  !Array.isArray(x.catalog)||!x.catalog.every(c=>rec(c)&&identifier(c.itemId)&&identifier(c.label)&&cosmetic(c)&&isExact(c.price))||
  !Array.isArray(x.assets)||!x.assets.every(c=>rec(c)&&identifier(c.id)&&identifier(c.itemId)&&cosmetic(c)&&at(c.acquiredAt)&&version(c.ruleVersion))||
  !Array.isArray(x.placements)||!x.placements.every(p=>rec(p)&&identifier(p.id)&&identifier(p.assetId)&&stringOrNull(p.targetId)&&slot(p.slot)))throw growthFail()
 if(x.status==='unconfigured'&&x.ruleVersion!==null||x.status==='ready'&&x.ruleVersion===null)throw growthFail()
 return x as E7Wallet
}
const getWallet=(a:E7Access,route:string,body?:object,query:Record<string,string|number|undefined>={})=>growthRequest(a,'/economy'+route,body,query)
export async function readGrowthWallet(a:E7Access){return wallet(await getWallet(a,''))}
export async function settleGrowthWallet(a:E7Access){return wallet(await getWallet(a,'/settle',{}))}
export type E7RedemptionQuote=E7Identity&{token:string;revision:number;ruleVersion:string|number;itemId:string;kind:'style'|'entity';appearanceKey:string;quantity:number;cost:E7Exact;alreadyOwned:boolean;canConfirm:boolean;requestKey:string}
export async function previewRedemption(a:E7Access,w:E7Wallet,item:E7CatalogItem<E7Exact>,quantity:number):Promise<E7RedemptionQuote>{
 const requestKey=growthKey(),x=await getWallet(a,'/redeem/preview',{revision:w.revision,itemId:item.itemId,quantity,requestKey})
 if(!identifier(x.token)||x.revision!==w.revision||x.ruleVersion!==w.ruleVersion||x.itemId!==item.itemId||x.kind!==item.kind||x.appearanceKey!==item.appearanceKey||x.quantity!==quantity||!isExact(x.cost)||typeof x.alreadyOwned!=='boolean'||typeof x.canConfirm!=='boolean')throw growthFail()
 if(x.alreadyOwned&&(item.kind!=='style'||BigInt(x.cost.numerator)!==0n)||x.canConfirm&&(!w.balance||exactGreater(x.cost,w.balance)))throw growthFail()
 return {...x,requestKey} as E7RedemptionQuote
}
function receiptWallet(a:E7Access,x:Record<string,unknown>){
 if(!rec(x.snapshot)||x.snapshot.workspaceId!==x.workspaceId||x.snapshot.profileInstanceId!==x.profileInstanceId||a.workspaceId!==undefined&&x.snapshot.workspaceId!==a.workspaceId||a.profileInstanceId!==undefined&&x.snapshot.profileInstanceId!==a.profileInstanceId||!identifier(x.receiptId)||!integer(x.revision)||x.snapshot.revision!==x.revision)throw growthFail()
 return wallet(x.snapshot)
}
export async function confirmRedemption(a:E7Access,q:E7RedemptionQuote){
 if(!q.canConfirm)throw growthFail()
 const x=await getWallet(a,'/redeem/confirm',{revision:q.revision,token:q.token,requestKey:q.requestKey}),snapshot=receiptWallet(a,x)
 if(x.itemId!==q.itemId||!stringList(x.assetIds)||x.assetIds.length!==q.quantity||!isExact(x.cost)||exactGreater(x.cost,q.cost)||exactGreater(q.cost,x.cost)||x.alreadyOwned!==q.alreadyOwned||
  !x.assetIds.every(id=>snapshot.assets.some(a=>a.id===id&&a.itemId===q.itemId)))throw growthFail()
 return {snapshot,receiptId:x.receiptId as string,assetIds:x.assetIds,cost:x.cost}
}
export async function placeDecoration(a:E7Access,w:E7Wallet,asset:E7Asset,targetId:string|null,atSlot:number|null){
 if(asset.kind==='style'&&(targetId===null||atSlot!==null)||asset.kind==='entity'&&((targetId===null)!==(atSlot===null))||!slot(atSlot))throw growthFail()
 const x=await getWallet(a,'/assets/place',{revision:w.revision,assetId:asset.id,targetId,slot:atSlot,requestKey:growthKey()}),snapshot=receiptWallet(a,x),placement=x.placement
 if(!rec(placement)||!identifier(placement.id)||placement.assetId!==asset.id||placement.targetId!==targetId||placement.slot!==atSlot||!isExact(x.cost)||BigInt(x.cost.numerator)!==0n||!snapshot.placements.some(p=>p.id===placement.id))throw growthFail()
 return {snapshot,receiptId:x.receiptId as string,placement:placement as E7Placement}
}
export type E7EventPage=E7Identity&{total:number;results:E7GrowthEvent[];nextOffset:number|null}
function growthEvent(v:unknown):E7GrowthEvent{
 if(!rec(v)||!identifier(v.id)||!identifier(v.kind)||!at(v.at)||v.receiptIds!=null&&!stringList(v.receiptIds)||v.knowledgeId!=null&&!identifier(v.knowledgeId)||v.planetId!=null&&!identifier(v.planetId)||v.plotId!=null&&!identifier(v.plotId))throw growthFail()
 const authority=rec(v.authority)?v.authority:undefined,revival=rec(v.revival)?v.revival:undefined
 const receipts=stringList(v.receiptIds)?v.receiptIds:stringList(authority?.receiptIds)?authority.receiptIds:identifier(v.receiptId)?[v.receiptId]:[]
 const event={...v,receiptIds:receipts,sourceEventId:identifier(v.sourceEventId)?v.sourceEventId:identifier(authority?.sourceEventId)?authority.sourceEventId:undefined,taskId:identifier(v.taskId)?v.taskId:identifier(authority?.taskId)?authority.taskId:undefined,
  directKnowledgeIds:stringList(v.directKnowledgeIds)?v.directKnowledgeIds:stringList(revival?.directKnowledgeIds)?revival.directKnowledgeIds:undefined,neighborKnowledgeIds:stringList(v.neighborKnowledgeIds)?v.neighborKnowledgeIds:stringList(revival?.neighborKnowledgeIds)?revival.neighborKnowledgeIds:undefined}
 return event as E7GrowthEvent
}
export async function readWalletEvents(a:E7Access,offset=0):Promise<E7EventPage>{
 const x=await getWallet(a,'/events',undefined,{offset,limit:30})
 if(!integer(x.total)||!Array.isArray(x.results)||x.results.length>30||!(x.nextOffset===null||integer(x.nextOffset)&&x.nextOffset>offset))throw growthFail()
 return {...x,results:x.results.map(growthEvent)} as E7EventPage
}
export type E7MetricValue=number|E7Exact|null
export type E7Metrics={collected:number;completedBuildings:number|null;pendingBuildings:number;constructionBuildings:number;historicalBuildings:number;upgradedBuildings?:number|null;districtCount?:number;sourceMissingCount?:number;practiceCount:number;retentionCount:number;confirmedRelationCount:number;weightedMastery:E7Exact|null;[key:string]:unknown}
export type E7Town={status:string;currentStage:TownStage<E7Exact>|null;nextStage:TownStage<E7Exact>|null;remaining:{metric:E7TownMetric;required:E7MetricValue;current:E7MetricValue;remaining:E7MetricValue;status:'met'|'missing'|'unknown';nextAction:string|null}[];reason:string|null}
export type E7Prosperity={status:string;value:E7Exact|null;exact:E7Exact|null;components:{metric:E7ProsperityMetric;weight:E7Exact;scale:E7Exact;actual:E7MetricValue;normalized:E7Exact|null}[];reason:string|null}
export type E7KnowledgeGrowth={knowledgeId:string;plotId:string;noteId:string;title:string;planetId:string;planetIds?:string[];stage:number;historicalStage:number;currentState:string;mastery:E7Exact|null;practiceCount:number;retentionCount:number;confirmedRelationCount:number;practiceReceiptIds:string[];reviewCycleIds:string[];relationIds:string[];stageMissingReason?:string|null;districtId?:string|null;nextVerification?:{taskId:string;criterionIndex:number}|null;nextReviewUnitId?:string|null;nextStageThreshold?:unknown;review?:Record<string,unknown>|null;prosperity:E7Prosperity}
export type E7SourceSummary={eligibleNew:number;eligibleHistorical:number;byKind:Record<E7RewardKind,{count:number;basis:string;rawExact:E7Exact}>;pendingCount:number;pending:{kind:string;reason:string;sourceEventId?:string|null;canonicalIds?:string[]}[];fingerprint:string}
function sourceSummary(v:unknown):E7SourceSummary{if(!rec(v)||!integer(v.eligibleNew)||!integer(v.eligibleHistorical)||!integer(v.pendingCount)||!rec(v.byKind)||!identifier(v.fingerprint)||!Array.isArray(v.pending)||!v.pending.every(r=>rec(r)&&identifier(r.kind)&&typeof r.reason==='string'))throw growthFail();const by=v.byKind;if(!(Object.keys(rewardBasis) as E7RewardKind[]).every(k=>{const r=by[k];return rec(r)&&integer(r.count)&&identifier(r.basis)&&r.basis===rewardBasis[k]&&isExact(r.rawExact)}))throw growthFail();return v as E7SourceSummary}
export type E7Settlement={scopeKind:'planet'|'district';scopeId:string;planetId:string;districtId:string|null;label:string;metrics:E7Metrics;town:E7Town;prosperity:E7Prosperity}
export type E7GrowthView=E7Identity&{scopeId:string;rule:E7Rule|null;metrics:E7Metrics;knowledge:E7KnowledgeGrowth[];stageRuleVersion:string|number|null;town:E7Town;prosperity:E7Prosperity;settlements:E7Settlement[];sourceSummary:E7SourceSummary;events:E7GrowthEvent[];asOf:string}
const metric=(v:unknown):v is E7MetricValue=>v===null||integer(v)||isExact(v)
const townStage=(v:unknown)=>v===null||rec(v)&&integer(v.stageId)&&identifier(v.label)&&rec(v.minimum)
function town(v:unknown):E7Town{
 if(!rec(v)||!identifier(v.status)||!townStage(v.currentStage)||!townStage(v.nextStage)||!Array.isArray(v.remaining)||!v.remaining.every(r=>rec(r)&&townMetrics.includes(r.metric as E7TownMetric)&&metric(r.required)&&metric(r.current)&&metric(r.remaining)&&['met','missing','unknown'].includes(String(r.status))&&stringOrNull(r.nextAction)))throw growthFail()
 return v as E7Town
}
function prosperity(v:unknown):E7Prosperity{
 if(!rec(v)||!identifier(v.status)||!exactOrNull(v.value)||!exactOrNull(v.exact)||!Array.isArray(v.components)||!v.components.every(c=>rec(c)&&prosperityMetrics.includes(c.metric as E7ProsperityMetric)&&isExact(c.weight)&&isExact(c.scale)&&metric(c.actual)&&exactOrNull(c.normalized)))throw growthFail()
 return v as E7Prosperity
}
function knowledgeGrowth(v:unknown):E7KnowledgeGrowth{
 if(!rec(v)||!identifier(v.knowledgeId)||!identifier(v.plotId)||!identifier(v.noteId)||!identifier(v.planetId)||!identifier(v.title)||!integer(v.stage)||v.stage>4||!integer(v.historicalStage)||v.historicalStage>4||!identifier(v.currentState)||!exactOrNull(v.mastery)||
  !['practiceCount','retentionCount','confirmedRelationCount'].every(k=>integer(v[k]))||!stringList(v.practiceReceiptIds)||!stringList(v.reviewCycleIds)||!stringList(v.relationIds)||v.nextVerification!=null&&(!rec(v.nextVerification)||!identifier(v.nextVerification.taskId)||!integer(v.nextVerification.criterionIndex))||v.nextReviewUnitId!=null&&!identifier(v.nextReviewUnitId))throw growthFail()
 return {...v,prosperity:prosperity(v.prosperity)} as E7KnowledgeGrowth
}
export async function readGrowthOverview(a:E7Access,scopeId='universe'):Promise<E7GrowthView>{
 const x=await growthRequest(a,'/overview',undefined,{scopeId}),m=x.metrics
 if(x.scopeId!==scopeId||!at(x.asOf)||!rec(m)||!['collected','pendingBuildings','constructionBuildings','historicalBuildings','practiceCount','retentionCount','confirmedRelationCount'].every(k=>integer(m[k]))||
  !(m.completedBuildings===null||integer(m.completedBuildings))||!exactOrNull(m.weightedMastery)||!Array.isArray(x.knowledge)||!Array.isArray(x.events)||!rec(x.sourceSummary)||!Array.isArray(x.settlements))throw growthFail()
 const settlements=x.settlements.map(v=>{if(!rec(v)||!['planet','district'].includes(String(v.scopeKind))||!identifier(v.scopeId)||!identifier(v.planetId)||!identifier(v.label)||!stringOrNull(v.districtId)||!rec(v.metrics))throw growthFail();return {...v,town:town(v.town),prosperity:prosperity(v.prosperity)} as E7Settlement})
 return {...x,rule:x.rule===null?null:approvedRule(x.rule),knowledge:x.knowledge.map(knowledgeGrowth),town:town(x.town),prosperity:prosperity(x.prosperity),settlements,sourceSummary:sourceSummary(x.sourceSummary),events:x.events.map(growthEvent)} as E7GrowthView
}
export type E7ReportPeriod='week'|'month'|'year'
export type E7ReportView=E7Identity&{scopeId:string;period:E7ReportPeriod;status:'pending'|'recorded';start:string|null;endExclusive:string|null;timezone:string|null;settledDp:E7Exact|null;estimatedCurrentWeekDp:E7Exact|null;settledWeeks:Record<string,unknown>[];sourceSummary:E7SourceSummary|null;events:E7GrowthEvent[];definition:string|Record<string,unknown>;[key:string]:unknown}
export async function readGrowthReport(a:E7Access,scopeId:string,period:E7ReportPeriod,anchor?:string):Promise<E7ReportView>{
 const x=await growthRequest(a,'/reports',undefined,{scopeId,period,anchor})
 if(x.scopeId!==scopeId||x.period!==period||!['pending','recorded'].includes(String(x.status))||!exactOrNull(x.settledDp)||!exactOrNull(x.estimatedCurrentWeekDp)||!Array.isArray(x.settledWeeks)||!x.settledWeeks.every(rec)||!Array.isArray(x.events)||x.status==='pending'&&(x.start!==null||x.endExclusive!==null||x.timezone!==null||x.sourceSummary!==null||x.settledDp!==null||x.estimatedCurrentWeekDp!==null)||x.status==='recorded'&&(typeof x.start!=='string'||typeof x.endExclusive!=='string'||!identifier(x.timezone)||!rec(x.sourceSummary)))throw growthFail()
 return {...x,sourceSummary:x.sourceSummary===null?null:sourceSummary(x.sourceSummary),events:x.events.map(growthEvent)} as E7ReportView
}
export function metricText(value:unknown,fallback='待定'){return typeof value==='number'&&Number.isSafeInteger(value)?String(value):exactText(value,fallback)}
