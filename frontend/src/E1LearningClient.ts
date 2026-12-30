/** E1 is an evaluation ledger, not an inferred learning score. The backend
 * owns goal and task identity, constraints, evidence, revisions and preview
 * receipts. No UI operation falls back to legacy bulk writes. */
export type E1GoalType='考试'|'实践'|'知识'|'能力'|'探索'
export type E1GoalStatus='unconfigured'|'pending'|'met'|'not-met'|'needs-evidence'
export type E1GoalState='active'|'paused'|'completed'|'legacy-review-required'
export type E1ConditionKind='mock-score'|'official-score'|'independent-criterion'|'personal-artifact'
export type E1Condition={id?:string;kind:E1ConditionKind;label:string;operator:'at-least'|'pass'|'verified';threshold?:number;scale?:number;knowledgeId?:string;taskId?:string;criterionIndex?:number;personalScope?:string}
export type E1Stage={id?:string;title:string;knowledgeId?:string|null;taskId?:string|null;nodeId?:string|null;done?:boolean;skipped?:string}
export type E1GoalDraft={types:E1GoalType[];scope:string;deadline:string;outcome:string;dayBudgetMinutes:number|null;restDays:number[];stageRecords:E1Stage[];conditionMode:'all'|'any';conditions:E1Condition[]}
export type E1Evidence={id:string;conditionId:string;kind:string;state:string;examId?:string;result?:{score?:number;maxScore?:number;passed?:boolean}|string;source?:string;proofStatus?:string;version:number;recordedAt:string|number}
export type E1MockMetric={conditionId:string;score:number;maxScore:number;examId:string;revision?:number|string}
export type E1OfficialMetric={conditionId:string;evidenceId:string;score?:number;maxScore?:number;passed?:boolean;provenance:'user-attested-external'}
export type E1IndependentMetric={conditionId:string;knowledgeId?:string;taskId?:string;criterionIndex?:number;qualified:boolean;score:null;dimension?:string}
export type E1Assessment={status:E1GoalStatus;conditions:({conditionId?:string;id?:string;status?:string;met?:boolean;reason?:string;label?:string;[key:string]:unknown})[];metrics:{mock:E1MockMetric[];official:E1OfficialMetric[];independent:E1IndependentMetric[]}}
export type E1Goal=E1GoalDraft&{id:string;revision:number|string;state:E1GoalState;currentStatus:E1GoalStatus;effectiveActive:boolean;evidence:E1Evidence[];assessment:E1Assessment;history:({operation?:string;kind?:string;type?:string;at?:string|number;reason?:string;[key:string]:unknown})[];legacyBudget?:string}
export type E1GoalOperation='create'|'edit'|'adopt'|'pause'|'resume'|'record-completion'|'reopen'|'bind-exam'|'bind-task'|'record-official'|'withdraw-evidence'
export type E1GoalRequest={operation:E1GoalOperation;goalId?:string;expectedRevision?:number|string;draft?:E1GoalDraft;reason?:string;conditionId?:string;examId?:string;taskId?:string;criterionIndex?:number;result?:{score?:number;maxScore?:number;passed?:boolean};source?:string;proofText?:string;attested?:true;replaceEvidenceId?:string;evidenceId?:string}
export type E1GoalPreview={previewToken:string;operation:E1GoalOperation;before:E1Goal|null;after:E1Goal;impact:{scheduleChanged:boolean;knowledgeChanged:boolean;rewardsChanged:boolean;historyRetained:boolean;affectedGoalId?:string};blocking:string[]}
export type E1Option={id:string;title:string;knowledgeId?:string;noteId?:string;taskId?:string;criteria?:{index:number;dimension:string;text:string}[];examId?:string;score?:number;maxScore?:number}
export type E1Options={kind:'knowledge'|'task'|'exam';items:E1Option[];total:number;workspaceId:string}
export type E1PlanTask={id:string;kind:'manual'|'review';title:string;goal:string;shared:string[];day:string;minutes:number;done:boolean;locked:boolean;stageId?:string;reviewUnitId?:string;reviewCycle?:string;knowledgeId?:string;status?:'inactive'|'unavailable'}
export type E1PlanConfig={budget:number;rest:number[];startup:boolean;autoReplan:boolean}
export type E1Plan=E1PlanConfig&{version:number;tasks:E1PlanTask[];latestFeedback?:{id:string;status:'adjusted'|'unchanged'|'conflict';reason:string;at?:string;beforeVersion:number;version:number;changes:{id:string;kind:'added'|'removed'|'changed';before:E1PlanTask|null;after:E1PlanTask|null}[];conflicts:E1PlanConflict[]};[key:string]:unknown}
export type E1PlanInput=Omit<E1PlanTask,'id'|'kind'|'reviewUnitId'|'reviewCycle'|'knowledgeId'|'status'>&{id?:string}
export type E1PlanRequest={version:number;action:'configure'|'upsert'|'remove'|'replan';config?:E1PlanConfig;task?:E1PlanInput;taskId?:string;startDay?:string;horizonDays?:number}
export type E1PlanConflict=string|{code?:string;message?:string;reason?:string;taskId?:string;day?:string;[key:string]:unknown}
export type E1PlanPreview={previewToken:string;version:number;after:E1Plan;changes:unknown[];conflicts:E1PlanConflict[];canConfirm:boolean}
export type E1Access={path:string;token:string;workspaceId?:string;signal?:AbortSignal}

const base='/api/v2/learning'
const validId=(v:unknown):v is string=>typeof v==='string'&&!!v
const revision=(v:unknown):v is number=>Number.isSafeInteger(v)&&Number(v)>=0
const validDate=(v:unknown):v is string=>typeof v==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(v)
export class E1LearningError extends Error{constructor(message:string,readonly status:number){super(message);this.name='E1LearningError'}}
const mismatch=(msg='未取得真实且完整的学习计划回执。')=>new E1LearningError(msg,502)
async function request<T>(a:E1Access,route:string,method:'GET'|'POST'='GET',body?:object,query?:Record<string,string>){
 const response=await fetch(base+route+(method==='GET'?'?'+new URLSearchParams({path:a.path,...query}):''),{method,cache:'no-store',signal:a.signal,headers:{'X-Session':a.token,...(method==='POST'?{'Content-Type':'application/json'}:{})},...(method==='POST'?{body:JSON.stringify({path:a.path,...body})}:{})})
 const value=await response.json().catch(()=>null),detail=value?.detail
 if(!response.ok)throw new E1LearningError(typeof detail==='string'?detail:typeof detail?.message==='string'?detail.message:Array.isArray(detail)?detail.map(x=>x?.msg).filter(Boolean).join('；'):'当前工作区的计划或证据已变化，请重新读取。',response.status)
 if(!value||typeof value!=='object')throw mismatch()
 if(a.workspaceId&&value.workspaceId!==undefined&&a.workspaceId!==value.workspaceId)throw mismatch('数据不属于当前工作区。')
 return value as T
}
function checkGoal(value:E1Goal){
 if(!value||!validId(value.id)||!(revision(value.revision)||typeof value.revision==='string'&&/^legacy:[a-f0-9]{64}$/.test(value.revision))||!['active','paused','completed','legacy-review-required'].includes(value.state)||!['unconfigured','pending','met','not-met','needs-evidence'].includes(value.currentStatus)||!Array.isArray(value.types)||!Array.isArray(value.conditions)||!Array.isArray(value.stageRecords)||!Array.isArray(value.evidence)||!Array.isArray(value.history)||!value.assessment?.metrics||!Array.isArray(value.assessment.conditions)||!Array.isArray(value.assessment.metrics.mock)||!Array.isArray(value.assessment.metrics.official)||!Array.isArray(value.assessment.metrics.independent))throw mismatch('实际目标、条件或证据版本不完整。')
 return value
}
export async function readE1Goals(a:E1Access,goalId?:string){const value=await request<{workspaceId:string;goals:E1Goal[]}>(a,'/goals','GET',undefined,goalId?{goalId}:undefined);if(!Array.isArray(value.goals)||!validId(value.workspaceId))throw mismatch();return {...value,goals:value.goals.map(checkGoal)}}
export async function readE1Options(a:E1Access,kind:E1Options['kind'],query='',limit=100){const data=await request<E1Options>(a,'/goals/options','GET',undefined,{kind,query,limit:String(limit)});if(data.kind!==kind||!Array.isArray(data.items)||!data.items.every(item=>validId(item.id)&&typeof item.title==='string')||!revision(data.total))throw mismatch('未取得真实候选目录。');return data}
export async function previewE1Goal(a:E1Access,input:E1GoalRequest){const value=await request<E1GoalPreview>(a,'/goals/preview','POST',input);if(!validId(value.previewToken)||value.operation!==input.operation||!Array.isArray(value.blocking)||!value.impact)throw mismatch('目标预览不匹配。');checkGoal(value.after);if(input.goalId&&value.after.id!==input.goalId)throw mismatch();return value}
export async function confirmE1Goal(a:E1Access,preview:E1GoalPreview,requestKey:string){const value=await request<{changeId:string;goal:E1Goal;operation:E1GoalOperation;workspaceId:string}>(a,'/goals/confirm','POST',{previewToken:preview.previewToken,requestKey});if(!validId(value.changeId)||value.operation!==preview.operation||value.goal?.id!==preview.after.id)throw mismatch();return {...value,goal:checkGoal(value.goal)}}
export async function cancelE1Goal(a:E1Access,previewToken:string){const receipt=await request<{cancelled:boolean}>(a,'/goals/cancel','POST',{previewToken});if(receipt.cancelled!==true)throw mismatch('未获得取消回执。');return receipt}
export async function readE1EvidenceDetail(a:E1Access,goalId:string,evidenceId:string){const result=await request<{goalId:string;evidence:{id:string;proofText?:string;source?:string}}>(a,'/goals/evidence-detail','POST',{goalId,evidenceId});if(result.goalId!==goalId||result.evidence?.id!==evidenceId)throw mismatch('实际凭据身份变化。');return {goalId,evidenceId,proofText:result.evidence.proofText,source:result.evidence.source}}
function checkPlan(value:E1Plan){if(!value||!revision(value.version)||!Number.isInteger(value.budget)||!Array.isArray(value.rest)||typeof value.startup!=='boolean'||typeof value.autoReplan!=='boolean'||!Array.isArray(value.tasks)||!value.tasks.every(t=>validId(t.id)&&typeof t.title==='string'&&validId(t.goal)&&Array.isArray(t.shared)&&validDate(t.day)&&Number.isInteger(t.minutes)&&typeof t.done==='boolean'&&typeof t.locked==='boolean'&&['manual','review'].includes(t.kind)))throw mismatch('实际排程版本、任务身份或约束不完整。');return value}
/** Accept the authoritative flat planner snapshot or its workspace envelope. */
export async function readE1Plan(a:E1Access){const value=await request<E1Plan|{plan:E1Plan}>(a,'/plan');return checkPlan('plan'in value?value.plan as E1Plan:value as E1Plan)}
export async function previewE1Plan(a:E1Access,input:E1PlanRequest){const value=await request<E1PlanPreview>(a,'/plan/preview','POST',input);if(!validId(value.previewToken)||value.version!==input.version||!Array.isArray(value.conflicts)||!Array.isArray(value.changes)||typeof value.canConfirm!=='boolean')throw mismatch('排程预览不是当前版本。');checkPlan(value.after);return value}
export async function confirmE1Plan(a:E1Access,preview:E1PlanPreview,requestKey:string){const value=await request<{plan:E1Plan;receiptId:string}>(a,'/plan/confirm','POST',{previewToken:preview.previewToken,version:preview.version,requestKey});if(!validId(value.receiptId)||value.plan?.version<=preview.version)throw mismatch('实际排程确认回执不完整。');return {...value,plan:checkPlan(value.plan)}}
export const e1StatusText:Record<E1GoalStatus,string>={unconfigured:'未约定达标条件',pending:'等待实际证据',met:'已满足约定条件','not-met':'未达到约定条件','needs-evidence':'依据待补证'}
export const e1StateText:Record<E1GoalState,string>={active:'进行中',paused:'已暂停',completed:'历史已完成','legacy-review-required':'旧目标待复核'}
export const e1KindText:Record<E1ConditionKind,string>={'mock-score':'模拟成绩','official-score':'正式外部成绩','independent-criterion':'独立核验','personal-artifact':'本人贡献与独立实践'}

export type StageVerification='met'|'not-met'|'pending'|'unbound'
export const stageVerificationText:Record<StageVerification,string>={met:'已核验','not-met':'核验未达标',pending:'待核验',unbound:'待选择核验对象'}
/** Display current agreed evidence only. Never infer from name, plan done or score. */
export function stageVerification(goal:E1Goal,stage:E1Stage):StageVerification{
 if(!stage.knowledgeId&&!stage.taskId)return 'unbound'
 const matching=goal.conditions.filter(c=>c.kind==='independent-criterion'&&c.operator==='verified'&&
  (stage.taskId?c.taskId===stage.taskId:!!stage.knowledgeId&&c.knowledgeId===stage.knowledgeId&&c.criterionIndex==null))
 if(!matching.length)return 'pending'
 const statuses=matching.map(c=>goal.assessment.conditions.find(a=>(a.id??a.conditionId)===c.id)?.status)
 return statuses.includes('not-met')?'not-met':statuses.every(v=>v==='met')?'met':'pending'
}
