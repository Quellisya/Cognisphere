import {cliReady} from './S10ExternalAgentClient'
import {createAgentGrant,queryAgentGrant,revokeAgentGrant,type AgentGrantBinding} from './S10AgentClient'
export type AssessmentAccess={path:string;token:string;workspaceId?:string;profileInstanceId?:string|null;signal?:AbortSignal}
export type AssessmentProvider={directEnabled?:boolean;mode:string;model:string;nativeTools?:string}
export type AssessmentScopeTarget={galaxyIds:string[];noteIds:string[];eligible:boolean;reason?:string|null}
export type AssessmentBudget={calls:number;chars:number;tokens:number;ttlSeconds:number;allowPaid:boolean;feeCents:number|null}
export type AssessmentGrant={scopeId:string;binding:AgentGrantBinding;provider:AssessmentProvider;target:AssessmentScopeTarget;reusable?:true}
export type E3Execution="native"|"cli"
export type E3CliProviderName="codex"|"claude"
export type E3CliReadiness={provider:E3CliProviderName;models:string[];configured?:boolean;canStart:boolean;status?:string;actualMcp?:unknown}
export type E3CliSelection={provider:E3CliProviderName;model:string;galaxyIds:string[];noteIds:string[];maxInputChars:number;maxOutputTokens:number;allowPaid:true;allowSubscriptionQuota:true}
export type E3CliTurn=Omit<E3CliSelection,"noteIds">
export type E3CliAuthorization={scopeId:string;grantId:string;grantVersion:number}
export type E3CliUsage={provider:{mode:"cli";model:string;runnerId?:string};receiptId:string;billing:string;feeCents:number|null;calls:number}
export class E3Error extends Error{constructor(readonly status:number,message:string,readonly retryFresh=false){super(message);this.name='E3Error'}}
export const rec=(v:unknown):v is Record<string,unknown>=>typeof v==='object'&&v!==null&&!Array.isArray(v)
export const identifier=(v:unknown):v is string=>typeof v==='string'&&v.length>0&&v.length<=260
export const integer=(v:unknown):v is number=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0
const ids=(v:unknown):v is string[]=>Array.isArray(v)&&v.every(identifier)&&new Set(v).size===v.length
export const invalidE3=()=>new E3Error(502,'未取得同一工作区的完整真实评估回执，请重新读取。')
function message(status:number){
 if(status===403||status===401)return '当前范围或实际评估服务未获授权。'
 if(status===404)return '该实际评估对象已不可用。'
 if(status===409)return '评估对象、草稿版本或授权已变化。请重新读取；未确认的分数不会自动生效。'
 if(status===422)return '参数或评估证据不符合要求。'
 if(status===429)return '模型用量或费用已达上限，请稍后重试或查看 AI 服务设置。'
 return '评估请求未完成，请稍后重新读取。'
}
export async function e3Request(a:AssessmentAccess,path:string,method:'GET'|'POST'|'PUT'='GET',data?:object){
 const response=await fetch(path+(method==='GET'?'?'+new URLSearchParams({path:a.path}):''),{method,signal:a.signal,cache:'no-store',
  headers:{'X-Session':a.token,...(method!=='GET'?{'Content-Type':'application/json'}:{})},...(method!=='GET'?{body:JSON.stringify({path:a.path,...data})}:{})})
 if(!response.ok){
  if(method==='POST'&&/^\/api\/v2\/exams\/(generate|[^/]+\/(assess|appeal\/preview))$/.test(path)){
   const e:unknown=await response.json().catch(()=>null)
   if(rec(e)&&rec(e.detail)&&e.detail.code==='exam-attempt-failed')throw new E3Error(response.status,'本次没有取得有效评估结果，原试卷和答卷已保留。可重新发起本次操作，可能再次计费。',true)
  }
  if(method==='POST'&&/^\/api\/v2\/learning\/evaluation\/tasks\/[^/]+\/turn$/.test(path)){
   const error:unknown=await response.json().catch(()=>null)
   if(rec(error)&&rec(error.detail)){
    if(error.detail.code==='evaluation-attempt-failed')throw new E3Error(response.status,'本次核验未取得有效结果，原作答已保留。可重新发起本次操作，可能再次计费。',true)
    if(response.status===422&&rec(data)&&(data.action==='answer'||data.action==='appeal')&&error.detail.code==='explanation-evidence-required'){
     throw new E3Error(422,'这道题要说明原理或理由。只给数字、选项或简短判断不能证明掌握；请补充依据，再提交。',error.detail.retryFresh===true)
    }
   }
  }
  if(method==='POST'&&/^\/api\/v2\/learning\/reviews\/units\/[^/]+\/turn$/.test(path)){
   const error:unknown=await response.json().catch(()=>null)
   if(rec(error)&&rec(error.detail)&&error.detail.code==='review-attempt-failed')throw new E3Error(response.status,'本次复习未取得有效评分，原作答已保留。可重新发起本次操作，可能再次计费。',true)
  }
  throw new E3Error(response.status,message(response.status))
 }
 try{return await response.json() as unknown}catch{throw invalidE3()}
}
export function e3Scope(v:unknown,a:AssessmentAccess){
 if(!rec(v)||!identifier(v.workspaceId)||(v.profileInstanceId!==null&&!identifier(v.profileInstanceId))||
  a.workspaceId!==undefined&&v.workspaceId!==a.workspaceId||a.profileInstanceId!==undefined&&v.profileInstanceId!==a.profileInstanceId)throw invalidE3()
 return v
}
export function assessmentProvider(v:unknown):AssessmentProvider{
 if(!rec(v)||typeof v.mode!=='string'||typeof v.model!=='string'||v.nativeTools!==undefined&&typeof v.nativeTools!=='string')throw invalidE3()
 return v as AssessmentProvider
}
export function scopeTarget(v:unknown):AssessmentScopeTarget{
 if(!rec(v)||!ids(v.galaxyIds)||!ids(v.noteIds)||typeof v.eligible!=='boolean'||v.reason!=null&&typeof v.reason!=='string')throw invalidE3()
 return v as AssessmentScopeTarget
}
export function cliReadiness(v:unknown):E3CliReadiness[]{
 if(v===undefined||v===null)return []
 if(!Array.isArray(v)||!v.every(x=>rec(x)&&['codex','claude'].includes(String(x.provider))&&Array.isArray(x.models)&&x.models.every(identifier)))throw invalidE3()
 return v.map(x=>({...x,canStart:x.canStart===true&&(x.status==='probe_passed'||x.status==='mcp_observed')&&x.models.length>0})) as E3CliReadiness[]
}
export function cliSelectionReady(s:E3CliSelection|undefined,rows:E3CliReadiness[]|undefined,target?:AssessmentScopeTarget,allowNotes=false){
 return !!s&&!!target?.eligible&&(allowNotes||target.noteIds.length===0)&&s.galaxyIds.length===target.galaxyIds.length&&s.noteIds.length===target.noteIds.length&&
  target.galaxyIds.every(x=>s.galaxyIds.includes(x))&&target.noteIds.every(x=>s.noteIds.includes(x))&&
  !!rows?.some(r=>r.provider===s.provider&&r.canStart&&r.models.includes(s.model))&&s.allowPaid===true&&s.allowSubscriptionQuota===true
}
export function cliTurn(s:E3CliSelection):E3CliTurn{const {noteIds:_notes,...v}=s;return v}
export async function probeEvaluationCli(a:AssessmentAccess,rows:E3CliReadiness[]){
 const v=await cliReady(a)
 return rows.map(row=>{
  const actual=v.find(r=>r.provider===row.provider)
  const models=row.models.filter(m=>actual?.models?.includes(m))
  return {...row,models,canStart:!!actual?.canStart&&row.configured!==false&&models.length>0,status:actual?.status??'unverified',actualMcp:actual?.actualMcp??null}
 })
}
export function providerReady(p?:AssessmentProvider){return !!p&&['local','online'].includes(p.mode)&&!!p.model&&p.nativeTools==='supported'}
export function grantReady(a:AssessmentGrant|undefined,p?:AssessmentProvider){
 return !!a&&!!p&&a.provider.mode===p.mode&&a.provider.model===p.model&&providerReady(p)&&a.binding.receipt.state==='active'&&a.binding.receipt.expiresAt*1000>Date.now()&&
  a.binding.receipt.remaining.calls>0&&a.binding.receipt.remaining.inputChars>0&&a.binding.receipt.remaining.outputTokens>=(a.binding.receipt.outputPerCall??1)
}
/** Scope creation is explicit; the actual evaluation sends only frozen sources,
 * never an arbitrary raw endpoint, model secret or automatically attached note. */
export async function authorizeAssessment(a:AssessmentAccess,provider:AssessmentProvider,target:AssessmentScopeTarget,budget:AssessmentBudget,label:string){
 if(!providerReady(provider)||!target.eligible||provider.mode==='online'&&!budget.allowPaid)throw new E3Error(403,'没有符合当前评估对象的可用授权。')
 const s=await e3Request(a,'/api/v2/guide/scopes','POST',{label,galaxyIds:target.galaxyIds,noteIds:target.noteIds,maxCalls:budget.calls,maxInputChars:budget.chars})
 if(!rec(s)||!identifier(s.id)||s.parentId!==null||s.model!==provider.model||s.transport!==undefined&&s.transport!=='native'||!ids(s.galaxyIds)||
  target.galaxyIds.length!==s.galaxyIds.length||!target.galaxyIds.every(id=>Array.isArray(s.galaxyIds)&&s.galaxyIds.includes(id))||
  !Array.isArray(s.noteIds)||s.noteIds.length!==target.noteIds.length||!s.noteIds.every(id=>target.noteIds.includes(id)))throw invalidE3()
 const binding=await createAgentGrant(a,{scopeId:s.id,purpose:'task',maxCalls:budget.calls,maxInputChars:budget.chars,maxOutputTokens:budget.tokens,
  ttlSeconds:budget.ttlSeconds,maxFeeCents:budget.feeCents,allowPaid:budget.allowPaid,capabilities:['learning-eval']})
 return {scopeId:s.id,binding,provider,target} satisfies AssessmentGrant
}
export async function refreshAssessmentGrant(a:AssessmentAccess,grant:AssessmentGrant):Promise<AssessmentGrant>{
 return {...grant,binding:await queryAgentGrant(a,grant.binding)}
}
type SessionCandidate={id:string;scopeId:string;version:number;expiresAt:number;calls:number;galaxies:number;notes:number}
export function assessmentCovers(approved:AssessmentScopeTarget,target:AssessmentScopeTarget){
 return approved.eligible&&target.eligible&&target.galaxyIds.every(x=>approved.galaxyIds.includes(x))&&target.noteIds.every(x=>approved.noteIds.includes(x))
}
export async function listAssessmentSessions(a:AssessmentAccess,target:AssessmentScopeTarget):Promise<SessionCandidate[]>{
 if(!a.workspaceId||!a.profileInstanceId||!target.eligible)return []
 const data=await e3Request(a,'/api/v2/agent/grants/summary','POST',{})
 if(!rec(data)||!Array.isArray(data.grants)||!Array.isArray(data.scopes))throw invalidE3()
 return data.grants.flatMap((g:unknown)=>{
  if(!rec(g)||g.assessmentReuse!=='scoped-session'||g.purpose!=='task'||g.state!=='active'||!identifier(g.id)||!identifier(g.scopeId)||!integer(g.version)||typeof g.expiresAt!=='number'||g.expiresAt*1000<=Date.now()||!rec(g.remaining)||typeof g.remaining.calls!=='number'||g.remaining.calls<=0||!Array.isArray(g.capabilities)||g.capabilities.length!==1||g.capabilities[0]!=='learning-eval')return []
  const scope=(data.scopes as unknown[]).find(s=>rec(s)&&s.id===g.scopeId)
  if(!rec(scope)||scope.state!=='active'||scope.transport!=='native'||!ids(scope.galaxyIds)||!integer(scope.noteCount)||!target.galaxyIds.every(x=>(scope.galaxyIds as string[]).includes(x))||target.noteIds.length>scope.noteCount)return []
  return [{id:g.id,scopeId:g.scopeId,version:g.version,expiresAt:g.expiresAt,calls:g.remaining.calls,galaxies:scope.galaxyIds.length,notes:scope.noteCount}]
 })
}
export async function resumeAssessmentSession(a:AssessmentAccess,p:AssessmentProvider,t:AssessmentScopeTarget,c:SessionCandidate):Promise<AssessmentGrant>{
 if(!a.workspaceId||!a.profileInstanceId||!providerReady(p)||!t.eligible)throw invalidE3()
 const fresh=(await listAssessmentSessions(a,t)).find(r=>r.id===c.id&&r.scopeId===c.scopeId)
 if(!fresh)throw new E3Error(403,'原评估许可已经失效或不覆盖当前对象，请重新授权。')
 const v=await e3Request(a,'/api/v2/agent/grants/'+encodeURIComponent(fresh.id)+'/assessment-resume','POST',{scopeId:fresh.scopeId,version:fresh.version})
 if(!rec(v)||!rec(v.grant)||!rec(v.scope))throw invalidE3()
 const {grant:g,scope:s}=v
 if(g.id!==fresh.id||g.scopeId!==fresh.scopeId||g.version!==fresh.version||g.assessmentReuse!=='scoped-session'||g.state!=='active'||g.purpose!=='task'||!Array.isArray(g.capabilities)||g.capabilities.length!==1||g.capabilities[0]!=='learning-eval'||s.id!==fresh.scopeId||s.parentId!==null||s.active!==true||s.transport!=='native'||s.model!==p.model||!ids(s.galaxyIds)||!ids(s.noteIds)||!rec(g.limits)||!rec(g.remaining)||typeof g.expiresAt!=='number'||g.expiresAt*1000<=Date.now())throw invalidE3()
 const approvedTarget={eligible:true,galaxyIds:s.galaxyIds,noteIds:s.noteIds}
 if(!assessmentCovers(approvedTarget,t))throw new E3Error(403,'此许可不包含当前明确选择的证据。')
 const l=g.limits
 if(!integer(l.maxCalls)||!integer(l.maxInputChars)||!integer(l.maxOutputTokens)||!integer(l.ttlSeconds)||l.maxFeeCents!==null&&!integer(l.maxFeeCents)||typeof g.allowPaid!=='boolean')throw invalidE3()
 const binding:AgentGrantBinding={receipt:g as unknown as AgentGrantBinding['receipt'],approved:{scopeId:fresh.scopeId,purpose:'task',maxCalls:l.maxCalls,maxInputChars:l.maxInputChars,maxOutputTokens:l.maxOutputTokens,maxFeeCents:l.maxFeeCents as number|null,ttlSeconds:l.ttlSeconds,allowPaid:g.allowPaid,capabilities:['learning-eval']}}
 const result:AssessmentGrant={scopeId:fresh.scopeId,binding,provider:p,target:approvedTarget,reusable:true}
 if(!grantReady(result,p))throw invalidE3()
 return result
}
export async function prepareAssessmentGrant(a:AssessmentAccess,g:AssessmentGrant,t:AssessmentScopeTarget=g.target){
 if(!assessmentCovers(g.target,t))throw new E3Error(403,'当前对象超出已选授权范围。')
 if(!g.reusable)return g
 return resumeAssessmentSession(a,g.provider,t,{id:g.binding.receipt.id,scopeId:g.scopeId,version:g.binding.receipt.version,expiresAt:g.binding.receipt.expiresAt,calls:g.binding.receipt.remaining.calls,galaxies:g.target.galaxyIds.length,notes:g.target.noteIds.length})
}
export async function revokeAssessmentGrant(a:AssessmentAccess,grant:AssessmentGrant):Promise<AssessmentGrant>{
 return {...grant,binding:await revokeAgentGrant(a,grant.binding)}
}
export function grantFields(grant:AssessmentGrant){return {scopeId:grant.scopeId,grantId:grant.binding.receipt.id,grantVersion:grant.binding.receipt.version}}
export function requestKey(){return crypto.randomUUID()}


export type EvaluationCriterion={dimension:string;standard:string}
export type EvaluationQuestion={index:number;question:string}
export type EvaluationReceipt={id:string;attemptId?:string;resultDigest?:string;usedEvidence?:unknown[]}
export type EvaluationGrade={score?:number;reason?:string;confidence?:string|number;critical_error?:boolean;sufficient?:boolean;passed?:boolean;at?:string|number;objection?:string;supplement?:string;evaluationReceipt?:EvaluationReceipt}
export type EvaluationHistory=EvaluationQuestion&EvaluationGrade&{mode:string;answer?:string;passed:boolean;versions?:EvaluationGrade[]}
export type EvaluationState={revision:number;count:number;limit?:number;credited?:number;current:EvaluationQuestion|null;history:EvaluationHistory[]}
export type EvaluationProjectOutcome={projectId:string;itemId:string;status:"pending"|"verified"|"needs-evidence"|"not-met";formalEligible:boolean;currentEvidenceRoots:string[];reason?:string|null;nextAction?:string;requiresArtifact:boolean;artifactAvailable:boolean;receiptId?:string|null;historyCount?:number;score?:number|null;assessmentVersion?:number|null}
export type EvaluationRecord={plotBound?:boolean;workspaceId:string;profileInstanceId:string|null;taskId:string;state:EvaluationState;criteria:EvaluationCriterion[];provider:AssessmentProvider;scopeTarget:AssessmentScopeTarget;managed:boolean;cliProviders:E3CliReadiness[];projectOutcome?:EvaluationProjectOutcome|null}
export type EvaluationAction='ask'|'answer'|'skip'|'end'|'appeal'
export type QuestionLanguage='zh-CN'|'en'
export type EvaluationTurnInput={revision:number;action:EvaluationAction;requestKey:string;questionLanguage?:QuestionLanguage;scopeId?:string;grantId?:string;grantVersion?:number;cli?:E3CliTurn;answer?:string;mode?:'独立'|'提示后'|'开卷'|'自评';target?:number;objection?:string;includeArtifact?:boolean;timeoutSeconds?:number}
function question(v:unknown,n?:number){return rec(v)&&integer(v.index)&&(n===undefined||v.index<n)&&typeof v.question==='string'}
function grade(v:unknown){return rec(v)&&(v.score==null||Number.isFinite(v.score)&&Number(v.score)>=0&&Number(v.score)<=4)&&
 (v.reason==null||typeof v.reason==='string')&&(v.passed==null||typeof v.passed==='boolean')&&
 (v.evaluationReceipt==null||rec(v.evaluationReceipt)&&identifier(v.evaluationReceipt.id))}
export function evalState(v:unknown,n?:number):EvaluationState{
 if(!rec(v)||!integer(v.revision)||!integer(v.count)||v.limit!==undefined&&!integer(v.limit)||v.credited!==undefined&&!integer(v.credited)||
  v.current!==null&&!question(v.current,n)||!Array.isArray(v.history)||!v.history.every(h=>question(h,n)&&grade(h)&&typeof h.mode==='string'&&typeof h.passed==='boolean'&&
  (h.answer==null||typeof h.answer==='string')&&(h.versions==null||Array.isArray(h.versions)&&h.versions.every(grade))))throw invalidE3()
 return v as EvaluationState
}
const taskPath=(id:string)=>'/api/v2/learning/evaluation/tasks/'+encodeURIComponent(id)
export function projectOutcome(v:unknown):EvaluationProjectOutcome|null{
 if(v===undefined||v===null)return null
 if(!rec(v)||!identifier(v.projectId)||!identifier(v.itemId)||!['pending','verified','needs-evidence','not-met'].includes(String(v.status))||
  typeof v.formalEligible!=='boolean'||!ids(v.currentEvidenceRoots)||typeof v.requiresArtifact!=='boolean'||typeof v.artifactAvailable!=='boolean'||
  v.reason!=null&&typeof v.reason!=='string'||v.nextAction!==undefined&&typeof v.nextAction!=='string'||v.receiptId!=null&&!identifier(v.receiptId))throw invalidE3()
 return v as EvaluationProjectOutcome
}
export async function loadEvaluation(a:AssessmentAccess,taskId:string):Promise<EvaluationRecord>{
 const v=e3Scope(await e3Request(a,taskPath(taskId)),a)
 if(v.taskId!==taskId||!Array.isArray(v.criteria)||!v.criteria.length||!v.criteria.every(c=>rec(c)&&typeof c.dimension==='string'&&typeof c.standard==='string')||typeof v.managed!=='boolean')throw invalidE3()
 return {...v,state:evalState(v.state,v.criteria.length),provider:assessmentProvider(v.provider),scopeTarget:scopeTarget(v.scopeTarget),cliProviders:cliReadiness(v.cliProviders),projectOutcome:projectOutcome(v.projectOutcome)} as EvaluationRecord
}
export async function evaluationTurn(a:AssessmentAccess,taskId:string,input:EvaluationTurnInput,criteriaCount:number){
 const v=e3Scope(await e3Request(a,taskPath(taskId)+'/turn','POST',{...input,...(a.profileInstanceId!==undefined?{expectedProfileInstanceId:a.profileInstanceId}:{})}),a)
 if(v.taskId!==taskId||!identifier(v.receiptId))throw invalidE3()
 let cliReceipt:{authorization:E3CliAuthorization;usage:E3CliUsage}|undefined
 if(input.cli){
  const auth=v.authorization,u=v.usage
  if(!rec(auth)||!identifier(auth.scopeId)||!identifier(auth.grantId)||!integer(auth.grantVersion)||!rec(u)||!rec(u.provider)||
    u.provider.mode!=="cli"||u.provider.model!==input.cli.model||u.provider.runnerId!==input.cli.provider+"-cli-evaluation-v1"||u.receiptId!==v.receiptId||
    !integer(u.calls)||typeof u.billing!=="string"||u.feeCents!==null)throw invalidE3()
  cliReceipt={authorization:auth as E3CliAuthorization,usage:u as E3CliUsage}
 }
 return {state:evalState(v.state,criteriaCount),receiptId:v.receiptId,replayed:v.replayed===true,cliReceipt}
}
export async function cancelEvaluation(a:AssessmentAccess,taskId:string,key:string){
 const v=e3Scope(await e3Request(a,taskPath(taskId)+'/cancel','POST',{requestKey:key,...(a.profileInstanceId!==undefined?{expectedProfileInstanceId:a.profileInstanceId}:{})}),a)
 if(v.taskId!==taskId||v.requestKey!==undefined&&v.requestKey!==key)throw invalidE3()
 return v
}
