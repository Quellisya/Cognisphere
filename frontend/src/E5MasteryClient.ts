import {e3Request,e3Scope,identifier,integer,rec,requestKey,type AssessmentAccess} from './E3EvaluationClient'
const base='/api/v2/learning/mastery'
export type E5Access=AssessmentAccess
export type E5Weight=number|string
export type E5Criterion={criterionId:string;dimension:string;standard:string;weight?:E5Weight|null;reason?:string|null;score?:number|null;receiptId?:string|null;taskId?:string|null;criterionIndex?:number;state:string;evidenceFingerprint?:string|null}
export type E5LocalPractice={taskId?:string;receiptId?:string;title?:string;knowledgeId?:string;planetId?:string;[key:string]:unknown}
export type E5Knowledge={knowledgeId:string;plotId:string;noteId:string;title:string;planetId:string;weight:E5Weight|null;ruleVersion?:string|number|null;value:number|null;exact?:unknown;state:string;criteria:E5Criterion[];availableCriteria:E5Criterion[];currentState?:string;historicalScore?:number|null;practiceCount?:number;localPractices?:E5LocalPractice[];review?:Record<string,unknown>;risk?:string|number|Record<string,unknown>|null;stage:number;historicalStage?:number;[key:string]:unknown}
export type E5Mastery={status:string;value:number|null;exact?:unknown;ordinary?:number|null;missingWeightIds?:string[];weightedNumerator?:unknown;weightSum?:unknown;[key:string]:unknown}
export type E5Coverage={verified:number;pending:number;total:number;percent:number|null}
export type E5MemberInput={kind:'formal';knowledgeId:string}|{kind:'candidate';graphId:string;graphVersion:number;candidateId:string;planetId:string}|{kind:'manual';title:string;planetId:string}
export type E5StageMember={id:string;kind:'formal'|'candidate'|'manual';title:string;planetId:string;knowledgeId?:string|null;candidateId?:string|null;graphId?:string|null;graphVersion?:number;collected:boolean;actualKnowledgeId?:string|null}
export type E5Stage={id:string;title:string;revision:number;memberIds:string[];members?:E5StageMember[];plannedCount:number;collectedCount:number;percent:number|null;exact?:unknown;status:string;history:Record<string,unknown>[];[key:string]:unknown}
export type E5Exploration={revision:number;currentStageId:string|null;stages:E5Stage[]}
export type E5Candidate={graphId:string;graphVersion:number;candidateId:string;title:string;planetId?:string|null;planetIds:string[]}
export type E5Planet={planetId:string;title:string}
export type E5StageThreshold={stage:2|3|4;minimumMastery:E5Weight;reason:string}
export type E5StageRule={version:string|number;thresholds:E5StageThreshold[]}
export type E5StageEvent={id:string;knowledgeId:string;plotId?:string;before:number;after:number;receiptId?:string|null;receiptIds?:string[];source?:string;sourceEventId?:string;at?:string|number;[key:string]:unknown}
export type E5Snapshot={workspaceId:string;profileInstanceId:string|null;scopeId:string;ruleRevision:number;ruleVersion:string|number|null;weightVersion:string|number|null;mastery:E5Mastery;coverage:E5Coverage;exploration:E5Exploration;knowledgeRows:E5Knowledge[];candidateOptions:E5Candidate[];planetOptions:E5Planet[];defaultDimensionWeights:unknown;ruleHistory:Record<string,unknown>[];stageRule?:E5StageRule|null;stageEvents?:E5StageEvent[];[key:string]:unknown}
export type E5KnowledgeRule={knowledgeId:string;criteria:{criterionId:string;weight:E5Weight;reason:string}[]}
export type E5MemberWeight={knowledgeId:string;weight:E5Weight;reason:string}
export type E5RulePreview={revision:number;previewToken:string;knowledgeRules:E5KnowledgeRule[];memberWeights:E5MemberWeight[];stageThresholds?:E5StageThreshold[];stageRuleBefore?:E5StageRule|null;stageRuleAfter?:E5StageRule|null;stageChanges?:{knowledgeId:string;before:number;after:number}[];before:unknown;after:unknown}
export type E5StageAction='new-stage'|'add-current'|'activate'
export type E5StagePreview={scopeId:string;revision:number;previewToken:string;action:E5StageAction;before:E5Stage|null;after:E5Stage;currentStageIdBefore:string|null;currentStageIdAfter:string|null}
export type E5BindPreview={scopeId:string;revision:number;previewToken:string;stageId:string;memberId:string;knowledgeId:string;before?:E5Stage|null;after?:E5Stage;[key:string]:unknown}
const fail=()=>Error('未取得当前工作区真实掌握与探索回执，请重新读取。')
const strings=(v:unknown):v is string[]=>Array.isArray(v)&&v.every(identifier)&&new Set(v).size===v.length
const maybe=(v:unknown)=>v===undefined||v===null||typeof v==='string'
const version=(v:unknown)=>v===null||v===undefined||identifier(v)||integer(v)
const num=(v:unknown)=>typeof v==='number'&&Number.isFinite(v)
const pct=(v:unknown)=>v===null||num(v)&&Number(v)>=0&&Number(v)<=100
const isWeight=(v:unknown):v is E5Weight=>(typeof v==='number'||typeof v==='string'&&/^\d+(?:\.\d+)?$/.test(v))&&Number.isFinite(Number(v))&&Number(v)>0
const stageIndex=(v:unknown)=>integer(v)&&v<=4
function criterion(v:unknown,requireMetadata=false):E5Criterion{
 if(!rec(v)||!identifier(v.criterionId)||requireMetadata&&(typeof v.dimension!=='string'||typeof v.standard!=='string'||!identifier(v.taskId)||!integer(v.criterionIndex))||typeof v.state!=='string'||
  v.weight!=null&&!isWeight(v.weight)||v.score!=null&&(!num(v.score)||Number(v.score)<0||Number(v.score)>4)||!maybe(v.receiptId))throw fail()
 return {...v,dimension:typeof v.dimension==="string"?v.dimension:"",standard:typeof v.standard==="string"?v.standard:""} as E5Criterion
}
function knowledge(v:unknown):E5Knowledge{
 if(!rec(v)||!identifier(v.knowledgeId)||!identifier(v.plotId)||!identifier(v.noteId)||!identifier(v.planetId)||typeof v.title!=='string'||typeof v.state!=='string'||
  v.weight!=null&&!isWeight(v.weight)||!pct(v.value)||!Array.isArray(v.criteria)||!Array.isArray(v.availableCriteria)||!stageIndex(v.stage)||v.historicalStage!==undefined&&!stageIndex(v.historicalStage)||v.historicalScore!==undefined&&!pct(v.historicalScore))throw fail()
 return {...v,criteria:v.criteria.map(c=>criterion(c)),availableCriteria:v.availableCriteria.map(c=>criterion(c,true))} as E5Knowledge
}
function mastery(v:unknown):E5Mastery{
 if(!rec(v)||typeof v.status!=='string'||!pct(v.value)||v.ordinary!==undefined&&!pct(v.ordinary)||v.missingWeightIds!==undefined&&!strings(v.missingWeightIds))throw fail()
 return v as E5Mastery
}
function coverage(v:unknown):E5Coverage{
 if(!rec(v)||!integer(v.verified)||!integer(v.pending)||!integer(v.total)||v.verified+v.pending!==v.total||!pct(v.percent))throw fail()
 return v as E5Coverage
}
function stageMember(v:unknown):E5StageMember{
 if(!rec(v)||!identifier(v.id)||!['formal','candidate','manual'].includes(String(v.kind))||typeof v.title!=='string'||!identifier(v.planetId)||typeof v.collected!=='boolean'||!maybe(v.actualKnowledgeId))throw fail()
 return v as E5StageMember
}
function stage(v:unknown):E5Stage{
 if(!rec(v)||!identifier(v.id)||typeof v.title!=='string'||!integer(v.revision)||!strings(v.memberIds)||!integer(v.plannedCount)||!integer(v.collectedCount)||v.collectedCount>v.plannedCount||!pct(v.percent)||typeof v.status!=='string'||!Array.isArray(v.history)||v.members!==undefined&&!Array.isArray(v.members))throw fail()
 return {...v,...(Array.isArray(v.members)?{members:v.members.map(stageMember)}:{})} as E5Stage
}
function checkedStageRule(v:unknown):E5StageRule|null{
 if(v===null||v===undefined)return null
 if(!rec(v)||!version(v.version)||v.version==null||!Array.isArray(v.thresholds)||v.thresholds.length!==3||
    !v.thresholds.every((t,i)=>rec(t)&&t.stage===i+2&&isWeight(t.minimumMastery)&&Number(t.minimumMastery)<=100&&typeof t.reason==='string'&&
    (i===0||Number(t.minimumMastery)>Number((v.thresholds as Record<string,unknown>[])[i-1].minimumMastery))))throw fail()
 return v as E5StageRule
}
function checkedEvents(v:unknown):E5StageEvent[]{
 if(v===undefined)return []
 if(!Array.isArray(v)||!v.every(x=>rec(x)&&identifier(x.id)&&identifier(x.knowledgeId)&&identifier(x.plotId)&&stageIndex(x.before)&&stageIndex(x.after)&&x.before!==x.after&&
  (x.fromStage===undefined||x.fromStage===x.before)&&(x.toStage===undefined||x.toStage===x.after)&&typeof x.source==='string'&&identifier(x.sourceEventId)&&Array.isArray(x.receiptIds)&&x.receiptIds.every(identifier)))throw fail()
 return v as E5StageEvent[]
}
function snapshot(v:unknown,a:E5Access,scopeId:string):E5Snapshot{
 const x=e3Scope(v,a),e=x.exploration
 if(x.scopeId!==scopeId||!integer(x.ruleRevision)||!version(x.ruleVersion)||!version(x.weightVersion)||!rec(e)||!integer(e.revision)||(e.currentStageId!==null&&!identifier(e.currentStageId))||!Array.isArray(e.stages)||!Array.isArray(x.knowledgeRows)||!Array.isArray(x.candidateOptions)||!Array.isArray(x.planetOptions)||!Array.isArray(x.ruleHistory))throw fail()
 const stages=e.stages.map(stage),rows=x.knowledgeRows.map(knowledge)
 if(e.currentStageId!==null&&!stages.some(s=>s.id===e.currentStageId)||rows.some((r,i)=>rows.findIndex(q=>q.knowledgeId===r.knowledgeId)!==i)||
  !x.candidateOptions.every(c=>rec(c)&&identifier(c.graphId)&&integer(c.graphVersion)&&identifier(c.candidateId)&&typeof c.title==='string'&&maybe(c.planetId)&&strings(c.planetIds))||
  !x.planetOptions.every(p=>rec(p)&&identifier(p.planetId)&&typeof p.title==='string'))throw fail()
 return {...x,ruleVersion:x.ruleVersion??null,weightVersion:x.weightVersion??null,mastery:mastery(x.mastery),coverage:coverage(x.coverage),knowledgeRows:rows,stageRule:checkedStageRule(x.stageRule),stageEvents:checkedEvents(x.stageEvents),exploration:{...e,stages}} as E5Snapshot
}
async function get(a:E5Access,url:string,params:Record<string,string>){
 const response=await fetch(url+'?'+new URLSearchParams({path:a.path,...params}),{headers:{'X-Session':a.token},cache:'no-store',signal:a.signal})
 if(!response.ok)throw Error(response.status===409?'工作区或规则版本已变化，请重新读取。':'无法读取真实掌握与探索记录。')
 return response.json().catch(()=>{throw fail()}) as Promise<unknown>
}
export async function readMastery(a:E5Access,scopeId='universe'){return snapshot(await get(a,base,{scopeId}),a,scopeId)}
export async function readKnowledgeMastery(a:E5Access,knowledgeId:string,scopeId='universe'){
 const x=e3Scope(await get(a,base+'/knowledge/'+encodeURIComponent(knowledgeId),{scopeId}),a)
 const row=knowledge(x.knowledge??x.knowledgeRow??x.row)
 if(row.knowledgeId!==knowledgeId)throw fail()
 const context=snapshot(x,a,scopeId)
 return {workspaceId:x.workspaceId as string,profileInstanceId:x.profileInstanceId as string|null,knowledge:row,context}
}
const post=async(a:E5Access,url:string,data:object)=>e3Scope(await e3Request(a,base+url,'POST',{...data,...(a.profileInstanceId!==undefined?{expectedProfileInstanceId:a.profileInstanceId}:{})}),a)
export async function previewMasteryRules(a:E5Access,s:E5Snapshot,knowledgeRules:E5KnowledgeRule[],memberWeights:E5MemberWeight[],stageThresholds?:E5StageThreshold[]){
 const x=await post(a,'/rules/preview',{revision:s.ruleRevision,knowledgeRules,memberWeights,...(stageThresholds?{stageThresholds}:{})})
 if(x.revision!==s.ruleRevision||!identifier(x.previewToken)||!Array.isArray(x.knowledgeRules)||!Array.isArray(x.memberWeights)||x.before===undefined||x.after===undefined)throw fail()
 return {...x,...(x.stageRuleBefore!==undefined?{stageRuleBefore:checkedStageRule(x.stageRuleBefore)}:{}),...(x.stageRuleAfter!==undefined?{stageRuleAfter:checkedStageRule(x.stageRuleAfter)}:{})} as E5RulePreview
}
export async function confirmMasteryRules(a:E5Access,s:E5Snapshot,p:E5RulePreview){
 const x=await post(a,'/rules/confirm',{revision:p.revision,previewToken:p.previewToken,requestKey:requestKey()})
 return x.scopeId===s.scopeId&&x.knowledgeRows!==undefined?snapshot(x,a,s.scopeId):readMastery(a,s.scopeId)
}
export async function previewStageChange(a:E5Access,s:E5Snapshot,input:{action:E5StageAction;stageId?:string;title?:string;members:E5MemberInput[]}){
 const x=await post(a,'/stages/preview',{scopeId:s.scopeId,revision:s.exploration.revision,...input})
 if(x.scopeId!==s.scopeId||x.revision!==s.exploration.revision||x.action!==input.action||!identifier(x.previewToken)||(x.currentStageIdBefore!==null&&!identifier(x.currentStageIdBefore))||(x.currentStageIdAfter!==null&&!identifier(x.currentStageIdAfter)))throw fail()
 return {...x,before:x.before===null?null:stage(x.before),after:stage(x.after)} as E5StagePreview
}
export async function confirmStageChange(a:E5Access,s:E5Snapshot,p:E5StagePreview){
 const x=await post(a,'/stages/confirm',{scopeId:s.scopeId,revision:p.revision,previewToken:p.previewToken,requestKey:requestKey()})
 return x.scopeId===s.scopeId&&x.knowledgeRows!==undefined?snapshot(x,a,s.scopeId):readMastery(a,s.scopeId)
}
export async function previewStageBind(a:E5Access,s:E5Snapshot,stageId:string,memberId:string,knowledgeId:string){
 const x=await post(a,'/stages/bind-preview',{scopeId:s.scopeId,revision:s.exploration.revision,stageId,memberId,knowledgeId})
 if(x.scopeId!==s.scopeId||x.revision!==s.exploration.revision||x.stageId!==stageId||x.memberId!==memberId||x.knowledgeId!==knowledgeId||!identifier(x.previewToken))throw fail()
 return {...x,...(x.before!==undefined?{before:x.before===null?null:stage(x.before)}:{}),...(x.after!==undefined?{after:stage(x.after)}:{})} as E5BindPreview
}
export async function confirmStageBind(a:E5Access,s:E5Snapshot,p:E5BindPreview){
 const x=await post(a,'/stages/bind-confirm',{scopeId:s.scopeId,revision:p.revision,previewToken:p.previewToken,requestKey:requestKey()})
 return x.scopeId===s.scopeId&&x.knowledgeRows!==undefined?snapshot(x,a,s.scopeId):readMastery(a,s.scopeId)
}
export function weightValid(s:string){return isWeight(s)}