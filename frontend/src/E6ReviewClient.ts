import {e3Request,e3Scope,identifier,integer,rec,assessmentProvider,scopeTarget,cliReadiness,requestKey,grantFields,prepareAssessmentGrant,cliTurn,
 type AssessmentAccess,type AssessmentProvider,type AssessmentScopeTarget,type AssessmentGrant,type E3CliReadiness,type E3CliSelection} from './E3EvaluationClient'
const base='/api/v2/learning/reviews'
export type E6Access=AssessmentAccess
export type E6Mode='独立'|'提示后'|'开卷'|'自评'
export type E6BatchMode='scheduled'|'sample'|'exam-prep'
export type E6Intent='仅收录'|'了解'|'短期'|'长期'|'核心'
export type E6Frequency='活跃'|'低频'|'暂停'
export type E6ScopePolicy={intent:E6Intent;frequency:E6Frequency}
export type E6Policy={revision:number;budgetMinutes:number;scopes:Record<string,E6ScopePolicy>}
export type E6Prediction={independent:boolean;trusted?:boolean;sampled?:boolean;variant?:string;provisional?:{state?:string;[key:string]:unknown}|null;state?:string;at?:string;[key:string]:unknown}
export type E6Event={result:string;stage?:number|null;days?:number|null;due?:string|null;next?:string|null;at?:string;score?:number|null;reason?:string;mode?:E6Mode;confidence?:string;critical_error?:boolean;sufficient?:boolean;consumesCycle?:boolean;rewardEligible?:boolean;early?:boolean;receiptId?:string|null;attemptId?:string;revival?:unknown;[key:string]:unknown}
export type E6Unit={id:string;unitId:string;cycle:string;revision:number;knowledgeId?:string|null;plotId?:string|null;taskId?:string|null;criterionIndex?:number|null;relationId?:string|null;scopeBodyIds:string[];scope:string;question:string;standard:string;dimension:string;due:string;stage:number;minutes:number;risk:string|number|Record<string,unknown>|null;actualState:string;prediction:E6Prediction|null;scopeTarget:AssessmentScopeTarget;history:E6Event[];isDue?:boolean;dueNow?:boolean;earlyAllowed?:boolean;eligible?:boolean;reviewPaused?:boolean;activeGoalIds?:string[];[key:string]:unknown}
export type E6Goal={id:string;scope:string;outcome?:string;title?:string;effectiveActive?:boolean;active?:boolean;state?:string;[key:string]:unknown}
export type E6Region={id:string;title:string;[key:string]:unknown}
export type E6Trust={scope?:string;domainId?:string;dimension:string;hits?:number;total?:number;level?:number;misses?:number;proposedTier?:string|number;suggestedTier?:number;consecutiveMisses?:number;trialOnly?:boolean;provisionalAllowed?:boolean;approved?:boolean;[key:string]:unknown}
export type E6Queue={workspaceId:string;profileInstanceId:string|null;scopeId?:string;goalId?:string|null;units:E6Unit[];due:string[];future:string[];goals:E6Goal[];regions:E6Region[];policy:E6Policy;trust:E6Trust[];provider:AssessmentProvider;cliProviders:E3CliReadiness[];availableBudgetMinutes?:number;[key:string]:unknown}
export type E6UnitView={workspaceId:string;profileInstanceId:string|null;unit:E6Unit;provider:AssessmentProvider;cliProviders:E3CliReadiness[]}
export type E6Batch={workspaceId:string;profileInstanceId:string|null;selected:string[];uncovered:string[];selectedRows?:{unitId:string;scope?:string;reason?:string}[];uncoveredRows?:{unitId:string;scope?:string;reason?:string}[];plannedMinutes:number;remainingMinutes:number;availableBudgetMinutes:number;mode?:E6BatchMode;[key:string]:unknown}
export type E6TurnReceipt={workspaceId:string;profileInstanceId:string|null;unitId:string;event:E6Event;unit:E6Unit|null;attemptId:string;receiptId:string|null;usage?:unknown;authorization?:unknown;replayed?:boolean}
export type E6Authority={native:AssessmentGrant}|{cli:E3CliSelection}|{direct:true}
export type E6ExamSource={examId:string;examRevision:number;itemIndex:number;sourceDigest:string;independent:true;contextNoteIds?:string[]}
export type E6ExamCandidate=Omit<E6ExamSource,'independent'>&{unitId:string;unitRevision:number;cycle:string;criterion:{dimension:string;standard:string};scopeTarget:{galaxyIds:string[];noteIds:string[]};dueAt:string}
export type E6ExamPreview={workspaceId:string;profileInstanceId:string|null;examId:string;examRevision:number;dueCount:number;coveredCount:number;candidates:E6ExamCandidate[];uncovered:{unitId:string}[];unavailableItems:{itemIndex:number;reason:string}[]}
const fail=()=>Error('未取得当前工作区完整、真实的复习回执，请重新读取。')
const ids=(v:unknown):v is string[]=>Array.isArray(v)&&v.every(identifier)&&new Set(v).size===v.length
const maybe=(v:unknown)=>v===undefined||v===null||typeof v==='string'
const number=(v:unknown)=>typeof v==='number'&&Number.isFinite(v)&&v>=0
const cycleStage=(v:unknown)=>integer(v)&&v<=7
const intent=(v:unknown)=>['仅收录','了解','短期','长期','核心'].includes(String(v))
const frequency=(v:unknown)=>['活跃','低频','暂停'].includes(String(v))
function event(v:unknown):E6Event{
 if(!rec(v)||typeof v.result!=='string'||v.stage!=null&&!cycleStage(v.stage)||v.days!=null&&!integer(v.days)||!maybe(v.due)||!maybe(v.next)||v.score!=null&&(!integer(v.score)||v.score>4)||!maybe(v.receiptId)||
  v.consumesCycle!==undefined&&typeof v.consumesCycle!=='boolean'||v.rewardEligible!==undefined&&typeof v.rewardEligible!=='boolean')throw fail()
 return v as E6Event
}
function prediction(v:unknown):E6Prediction|null{
 if(v===null||v===undefined)return null
 if(!rec(v)||typeof v.independent!=='boolean'||v.trusted!==undefined&&typeof v.trusted!=='boolean'||v.sampled!==undefined&&typeof v.sampled!=='boolean'||v.provisional!=null&&!rec(v.provisional))throw fail()
 return v as E6Prediction
}
function unit(v:unknown):E6Unit{
 if(!rec(v)||!identifier(v.unitId??v.id)||v.id!==undefined&&v.unitId!==undefined&&v.id!==v.unitId||!identifier(v.cycle)||!integer(v.revision)||!maybe(v.knowledgeId)||!maybe(v.taskId)||v.criterionIndex!=null&&!integer(v.criterionIndex)||!maybe(v.relationId)||
 !ids(v.scopeBodyIds)||typeof v.scope!=='string'||typeof v.question!=='string'||typeof v.standard!=='string'||typeof v.dimension!=='string'||typeof v.due!=='string'||!cycleStage(v.stage)||!number(v.minutes)||typeof v.actualState!=='string'||
 !(v.risk===null||typeof v.risk==='string'||number(v.risk)||rec(v.risk))||!Array.isArray(v.history))throw fail()
 const id=(v.unitId??v.id) as string
 return {...v,id,unitId:id,prediction:prediction(v.prediction),scopeTarget:scopeTarget(v.scopeTarget),history:v.history.map(event)} as E6Unit
}
function refs(v:unknown):string[]{
 if(!Array.isArray(v))throw fail()
 const rows=v.map(x=>typeof x==='string'?x:rec(x)?x.unitId??x.id:null)
 if(!ids(rows))throw fail()
 return rows
}
function policy(v:unknown):E6Policy{
 if(!rec(v)||!integer(v.revision)||!integer(v.budgetMinutes)||v.budgetMinutes>1440||!rec(v.scopes)||!Object.values(v.scopes).every(x=>rec(x)&&intent(x.intent)&&frequency(x.frequency)))throw fail()
 return v as E6Policy
}
function goal(v:unknown):E6Goal{
 if(!rec(v)||!identifier(v.goalId??v.id)||typeof (v.scope??v.title)!=='string')throw fail()
 return {...v,id:v.goalId??v.id,scope:v.scope??v.title} as E6Goal
}
function region(v:unknown):E6Region{
 if(!rec(v)||!identifier(v.scopeId??v.id)||typeof (v.title??v.name??v.scope)!=='string')throw fail()
 return {...v,id:v.scopeId??v.id,title:v.title??v.name??v.scope} as E6Region
}
function queue(v:unknown,a:E6Access):E6Queue{
 const x=e3Scope(v,a)
 if(!Array.isArray(x.units)||!Array.isArray(x.goals)||!Array.isArray(x.regions)||!Array.isArray(x.trust))throw fail()
 const units=x.units.map(unit),due=refs(x.due),future=refs(x.future)
 if(!ids(units.map(u=>u.unitId))||[...due,...future].some(id=>!units.some(u=>u.unitId===id)))throw fail()
 return {...x,units,due,future,goals:x.goals.map(goal),regions:x.regions.map(region),policy:policy(x.policy),provider:assessmentProvider(x.provider),cliProviders:cliReadiness(x.cliProviders)} as E6Queue
}
async function get(a:E6Access,url:string,params:Record<string,string>={}){
 const response=await fetch(base+url+'?'+new URLSearchParams({path:a.path,...params}),{headers:{'X-Session':a.token},cache:'no-store',signal:a.signal})
 if(!response.ok)throw Error(response.status===404?'实际复习对象已失效。':'无法读取当前工作区的真实复习记录。')
 return response.json().catch(()=>{throw fail()}) as Promise<unknown>
}
const post=async(a:E6Access,url:string,data:object)=>e3Scope(await e3Request(a,base+url,'POST',{...data,...(a.profileInstanceId!==undefined?{expectedProfileInstanceId:a.profileInstanceId}:{})}),a)
const path=(unitId:string)=>'/units/'+encodeURIComponent(unitId)
export async function readReviewQueue(a:E6Access,scopeId?:string,goalId?:string){
 return queue(await get(a,'',{...(scopeId?{scopeId}:{}),...(goalId?{goalId}:{})}),a)
}
export async function readExamReviewPreview(a:E6Access,examId:string,revision:number):Promise<E6ExamPreview>{
 const x=e3Scope(await get(a,'/exams/'+encodeURIComponent(examId)+'/preview',{revision:String(revision)}),a)
 if(x.examId!==examId||x.examRevision!==revision||x.previewOnly!==true||x.requiresIndependentAdjudication!==true||!integer(x.dueCount)||!integer(x.coveredCount)||!Array.isArray(x.candidates)||x.coveredCount!==x.candidates.length||x.coveredCount>x.dueCount||!Array.isArray(x.uncovered)||!Array.isArray(x.unavailableItems))throw fail()
 const candidates=x.candidates
 if(!candidates.every(c=>rec(c)&&c.examId===examId&&c.examRevision===revision&&integer(c.itemIndex)&&identifier(c.unitId)&&identifier(c.cycle)&&integer(c.unitRevision)&&typeof c.sourceDigest==='string'&&/^[a-f0-9]{64}$/i.test(c.sourceDigest)&&rec(c.criterion)&&typeof c.criterion.dimension==='string'&&typeof c.criterion.standard==='string'&&rec(c.scopeTarget)&&ids(c.scopeTarget.galaxyIds)&&ids(c.scopeTarget.noteIds)&&typeof c.dueAt==='string'&&!('answer' in c)&&!('question' in c))||!ids(candidates.map(c=>c.unitId))||!x.uncovered.every(c=>rec(c)&&identifier(c.unitId))||!x.unavailableItems.every(c=>rec(c)&&integer(c.itemIndex)&&typeof c.reason==='string'))throw fail()
 return x as unknown as E6ExamPreview
}
export async function readReviewUnit(a:E6Access,id:string):Promise<E6UnitView>{
 const x=e3Scope(await get(a,path(id)),a),u=unit(x.unit??x)
 if(u.unitId!==id)throw fail()
 return {...x,unit:u,provider:assessmentProvider(x.provider),cliProviders:cliReadiness(x.cliProviders)} as E6UnitView
}
export async function saveReviewPolicy(a:E6Access,current:E6Queue,input:{scopeId:string;intent:E6Intent;frequency:E6Frequency;budgetMinutes?:number}){
 const x=await post(a,'/policy',{revision:current.policy.revision,requestKey:requestKey(),...input})
 return x.units?queue(x,a):readReviewQueue(a,current.scopeId,current.goalId??undefined)
}
export async function previewReviewBatch(a:E6Access,input:{scopeId?:string;goalId?:string;budgetMinutes?:number;mode:E6BatchMode}){
 const x=await post(a,'/batch/preview',input)
 const selected=refs(x.selected),uncovered=refs(x.uncovered)
 if(!integer(x.plannedMinutes)||!integer(x.remainingMinutes)||!integer(x.availableBudgetMinutes)||x.plannedMinutes>x.availableBudgetMinutes||x.mode!==undefined&&x.mode!==input.mode)throw fail()
 const metadata=(rows:unknown[],keys:string[])=>rows.map((r,i)=>({unitId:keys[i],...(rec(r)&&typeof r.scope==="string"?{scope:r.scope}:{}),...(rec(r)&&typeof r.reason==="string"?{reason:r.reason}:{})}))
 return {...x,selected,uncovered,selectedRows:metadata(x.selected as unknown[],selected),uncoveredRows:metadata(x.uncovered as unknown[],uncovered)} as E6Batch
}
export async function predictReview(a:E6Access,u:E6Unit,independent:boolean,key=requestKey()){
 const x=await post(a,path(u.unitId)+'/prediction',{cycle:u.cycle,revision:u.revision,requestKey:key,independent})
 const next=unit(x.unit??x);if(next&&next.unitId!==u.unitId||next.cycle!==u.cycle||!next.prediction||next.prediction.independent!==independent)throw fail()
 return next
}
export function reviewTargetCovers(approved:AssessmentScopeTarget|undefined,target:AssessmentScopeTarget){
 return !!approved?.eligible&&target.eligible&&target.galaxyIds.every(id=>approved.galaxyIds.includes(id))&&target.noteIds.every(id=>approved.noteIds.includes(id))
}
export function reviewAuthority(authority:E6Authority,target:AssessmentScopeTarget){
 if('direct'in authority)return {}
 if('native'in authority)return grantFields(authority.native)
 return {cli:cliTurn({...authority.cli,galaxyIds:[...target.galaxyIds],noteIds:[...target.noteIds]})}
}
export async function turnReview(a:E6Access,u:E6Unit,input:{answer:string;mode:E6Mode;early:boolean;requestKey:string;goalId?:string;examSource?:E6ExamSource},auth:E6Authority){
 const verified='native'in auth?{native:await prepareAssessmentGrant(a,auth.native,u.scopeTarget)}:auth
 const x=await post(a,path(u.unitId)+'/turn',{cycle:u.cycle,revision:u.revision,...input,...reviewAuthority(verified,u.scopeTarget)})
 const next=x.unit===null?null:unit(x.unit),out=event(x.event)
 if(input.examSource){const source=out.examSource;if(!rec(source)||source.examId!==input.examSource.examId||source.examRevision!==input.examSource.examRevision||source.itemIndex!==input.examSource.itemIndex||source.sourceDigest!==input.examSource.sourceDigest)throw fail()}
 if(x.unitId!==u.unitId||next&&next.unitId!==u.unitId||!identifier(x.attemptId)||!identifier(x.receiptId)||typeof out.consumesCycle!=="boolean"||typeof out.rewardEligible!=="boolean"||out.consumesCycle&&input.early||out.rewardEligible&&!out.consumesCycle)throw fail()
 if('cli'in auth){
  const usage=x.usage,authorization=x.authorization
  if(!rec(usage)||!rec(usage.provider)||usage.provider.mode!=='cli'||usage.provider.model!==auth.cli.model||usage.provider.runnerId!==auth.cli.provider+'-cli-evaluation-v1'||usage.receiptId!==x.receiptId||usage.feeCents!==null||!rec(authorization)||!identifier(authorization.grantId)||!identifier(authorization.scopeId))throw fail()
 }
 return {...x,event:out,unit:next} as E6TurnReceipt
}
export async function skipReview(a:E6Access,u:E6Unit,input:{requestKey:string;goalId?:string}){
 const x=await post(a,path(u.unitId)+'/turn',{cycle:u.cycle,revision:u.revision,requestKey:input.requestKey,action:'skip',answer:'',mode:'独立',early:false,...(input.goalId?{goalId:input.goalId}:{})})
 const next=x.unit===null?null:unit(x.unit),out=event(x.event)
 if(x.unitId!==u.unitId||next&&next.unitId!==u.unitId||out.consumesCycle||out.rewardEligible)throw fail()
 return {...x,event:out,unit:next} as E6TurnReceipt
}
export async function cancelReview(a:E6Access,u:E6Unit,key:string){
 const x=await post(a,path(u.unitId)+'/cancel',{requestKey:key})
 if(x.unitId!==u.unitId)throw fail()
 return x
}
export type E6InitialAssessment={taskId:string;criterionIndex:number;criterion:{dimension:string;standard:string};independent:boolean;state:'pending-independent';at:string;formalScoreChanged:false;rewardEligible:false}
export type E6InitialView={workspaceId:string;profileInstanceId:string|null;taskId?:string;criterionIndex?:number;revision?:number;eligible?:boolean;currentlyVerified?:boolean;assessment:E6InitialAssessment|null}
function initialAssessment(v:unknown,taskId:string,index:number):E6InitialAssessment|null{
 if(v===null)return null
 if(!rec(v)||v.taskId!==taskId||v.criterionIndex!==index||v.state!=="pending-independent"||typeof v.independent!=="boolean"||v.formalScoreChanged!==false||v.rewardEligible!==false||!rec(v.criterion)||typeof v.criterion.dimension!=="string"||typeof v.criterion.standard!=="string")throw fail()
 return v as E6InitialAssessment
}
export async function readInitialSelf(a:E6Access,taskId:string,index:number){
 const x=e3Scope(await get(a,"/initial-self",{taskId,criterionIndex:String(index)}),a)
 if(x.taskId!==undefined&&x.taskId!==taskId||x.criterionIndex!==undefined&&x.criterionIndex!==index||x.revision!==undefined&&!integer(x.revision)||x.currentlyVerified!==undefined&&typeof x.currentlyVerified!=="boolean")throw fail()
 return {...x,assessment:initialAssessment(x.assessment,taskId,index)} as E6InitialView
}
export async function saveInitialSelf(a:E6Access,taskId:string,index:number,revision:number,independent:boolean,key=requestKey()){
 const x=await post(a,"/initial-self",{taskId,criterionIndex:index,revision,requestKey:key,independent})
 const saved=initialAssessment(x.assessment,taskId,index)
 if(!saved||saved.independent!==independent)throw fail()
 return saved
}
export {requestKey}