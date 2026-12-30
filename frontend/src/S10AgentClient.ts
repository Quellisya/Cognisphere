import type {E1Plan,E1PlanPreview,E1GoalDraft} from './E1LearningClient'
import type {C4Plan} from './C4DomainClient'
import type {G3ExpansionInput,G3ExpansionPreview} from './G3KnowledgeMapClient'

export type AgentGrantCapability='chat'|'skill-preview'|'relation-draft'|'domain-draft'|'knowledge-expand'|'memory-read'|'learning-eval'|'plan-preview'
export type AgentGrantPurpose='conversation'|'task'
export type AgentGrantInput={assessmentReuse?:'scoped-session';scopeId?:string;conversationId?:string;purpose:AgentGrantPurpose;maxCalls:number;maxInputChars:number;maxOutputTokens:number;maxFeeCents:number|null;ttlSeconds:number;allowPaid:boolean;capabilities:AgentGrantCapability[]}
export type AgentGrant={direct?:boolean;assessmentReuse?:'scoped-session'|null;limits?:{maxCalls:number;maxInputChars:number;maxOutputTokens:number;maxFeeCents:number|null;ttlSeconds:number};id:string;version:number;state:'active'|'revoked'|'expired'|'scope-changed';profileRevision:number|string;expiresAt:number;remaining:{calls:number;inputChars:number;outputTokens:number;feeCents:number|null};scopeId?:string|null;conversationId?:string|null;purpose?:AgentGrantPurpose;capabilities?:AgentGrantCapability[];allowPaid?:boolean;feeUnknown?:boolean;outputPerCall?:number}
/** Store the actual grant together with only the exact user-approved input;
 * the server's receipt remains authoritative and all writes are scoped. */
export type AgentGrantBinding={receipt:AgentGrant;approved:AgentGrantInput}
export type AgentAccess={path:string;token:string;signal?:AbortSignal}
export type AgentActionReceipt={tool?:string;callId?:string;status?:string;confirmationRequired?:boolean;writesPerformed?:number;[key:string]:unknown}
export type AgentAction={kind:'domain-preview'|'knowledge-expansion-preview'|'clarification'|'chat'|'plan-preview'|'route-draft';routeDraft?:E1GoalDraft;toolReceipt:AgentActionReceipt;planPreview?:(E1PlanPreview&{before:E1Plan});domainProposal?:C4Plan;analysisPreview?:G3ExpansionPreview;expansionInput?:G3ExpansionInput;message?:string}
export class S10AgentError extends Error{constructor(message:string,readonly status:number){super(message);this.name='S10AgentError'}}
const base='/api/v2/agent'
const finite=(n:unknown)=>typeof n==='number'&&Number.isFinite(n)&&n>=0
async function request<T>(access:AgentAccess,route:string,data:object){
 const r=await fetch(base+route,{method:'POST',cache:'no-store',signal:access.signal,headers:{'Content-Type':'application/json','X-Session':access.token},body:JSON.stringify({path:access.path,...data})})
 const v=await r.json().catch(()=>null),d=v?.detail
 if(!r.ok)throw new S10AgentError(typeof d==='string'?d:typeof d?.message==='string'?d.message:Array.isArray(d)?d.map(x=>x?.msg).filter(Boolean).join('；'):'实际授权或工具请求未完成；请检查范围、模型和余额。',r.status)
 if(!v||typeof v!=='object')throw new S10AgentError('未取得真实授权或工具回执。',502)
 return v as T
}
function checkGrant(v:AgentGrant,id?:string){
 if(!v||typeof v.id!=='string'||!v.id||id&&v.id!==id||!Number.isInteger(v.version)||!['active','revoked','expired','scope-changed'].includes(v.state)||!Number.isFinite(v.expiresAt)||!v.remaining||![v.remaining.calls,v.remaining.inputChars,v.remaining.outputTokens].every(finite)||v.remaining.feeCents!==null&&!finite(v.remaining.feeCents))throw new S10AgentError('授权身份、状态或剩余预算回执不完整。',502)
 return v
}
export async function createAgentGrant(a:AgentAccess,input:AgentGrantInput){const value=checkGrant(await request<AgentGrant>(a,'/grants',input));if(value.state!=='active'||(value.scopeId??null)!==(input.scopeId??null)||value.conversationId!==undefined&&(value.conversationId??null)!==(input.conversationId??null)||value.purpose!==undefined&&value.purpose!==input.purpose||value.capabilities!==undefined&&(value.capabilities.length!==input.capabilities.length||value.capabilities.some(c=>!input.capabilities.includes(c))))throw new S10AgentError('授权回执不匹配本次明确范围。',502);return {receipt:value,approved:{...input}} as AgentGrantBinding}
export async function queryAgentGrant(a:AgentAccess,grant:AgentGrantBinding){const receipt=checkGrant(await request<AgentGrant>(a,'/grants/'+encodeURIComponent(grant.receipt.id)+'/query',{}),grant.receipt.id);return {...grant,receipt}}
export async function revokeAgentGrant(a:AgentAccess,grant:AgentGrantBinding){const receipt=checkGrant(await request<AgentGrant>(a,'/grants/'+encodeURIComponent(grant.receipt.id)+'/revoke',{version:grant.receipt.version}),grant.receipt.id);if(receipt.state==='active')throw new S10AgentError('撤销尚未确认，请重新读取实际授权。',502);return {...grant,receipt}}
export const isAgentGrantActive=(grant:AgentGrantBinding|undefined,profileRevision:number|string|undefined,scopeId?:string,conversationId?:string,allowReplay=false)=>!!grant&&grant.receipt.state==='active'&&grant.receipt.expiresAt*1000>Date.now()&&(profileRevision===undefined||String(grant.receipt.profileRevision)===String(profileRevision))&&(grant.approved.scopeId??null)===(scopeId??null)&&(!grant.approved.conversationId||grant.approved.conversationId===conversationId)&&(allowReplay||grant.receipt.remaining.calls>0&&grant.receipt.remaining.inputChars>0&&grant.receipt.remaining.outputTokens>=(grant.receipt.outputPerCall??1))
export type DirectSession={grant:AgentGrantBinding|null;scope:import('./V2RGuideAccess').GuideScope|null;preparing?:boolean}
export async function directSession(a:AgentAccess,conversationId?:string,enable?:{enableId:string;previousId?:string;previousFeeCap?:number;expectedRevision:number;allowPaid:boolean;maxFeeCents:number|null}){
 const d=await request<DirectSession>(a,'/grants/direct/'+(enable?'enable':'status'),{...(conversationId?{conversationId}:{}),...enable})
 if(d.grant){const v=checkGrant(d.grant.receipt);if(!v.direct||(v.conversationId??null)!==(conversationId??null)||v.scopeId!==d.grant.approved.scopeId||d.scope&&(d.scope.id!==v.scopeId||d.scope.parentId||d.scope.galaxyIds.length||d.scope.noteIds?.length))throw new Error('直接向导授权回执与当前会话不一致。')}
 return d
}
export async function previewAgentAction(a:AgentAccess,data:{scopeId:string;grantId:string;conversationId?:string;prompt:string;timeoutSeconds?:number;requestKey?:string}){
 const response=await request<AgentAction>(a,'/actions/preview',data)
 if(!['domain-preview','knowledge-expansion-preview','clarification','chat','plan-preview','route-draft'].includes(response.kind)||!response.toolReceipt||typeof response.toolReceipt!=='object'||typeof response.toolReceipt.callId!=='string'||!response.toolReceipt.callId||response.toolReceipt.writesPerformed!==0)throw new S10AgentError('未取得真实只预览的产品工具回执。',502)
 if(response.kind==='domain-preview'&&(!response.domainProposal?.proposalId||response.domainProposal.origin!=='native'||response.domainProposal.scopeId!==data.scopeId||response.domainProposal.status!=='preview'||!response.domainProposal.draft||response.toolReceipt.confirmationRequired!==true||response.toolReceipt.tool!=='universe.draft.create'||response.toolReceipt.status!=='preview-only'||response.toolReceipt.proposalId!==response.domainProposal.proposalId||response.toolReceipt.version!==response.domainProposal.version))throw new S10AgentError('建星建域未返回同一范围内完整真实预览。',502)
 if(response.kind==='route-draft'&&(!response.routeDraft?.scope||!response.routeDraft.outcome||!response.routeDraft.stageRecords?.length||response.toolReceipt.tool!=='learning.goal.draft'||response.toolReceipt.confirmationRequired!==true))throw new S10AgentError('路线草案不完整，没有写入。',502)
 if(response.kind==='plan-preview'&&(!response.planPreview?.previewToken||!response.planPreview.before||!response.planPreview.after||!Array.isArray(response.planPreview.conflicts)||response.toolReceipt.tool!=='learning.plan.preview'||response.toolReceipt.version!==response.planPreview.version||response.toolReceipt.confirmationRequired!==true))throw new S10AgentError('Invalid real learning plan receipt',502)
 if(response.kind==='knowledge-expansion-preview'&&(!response.analysisPreview?.previewToken||!response.analysisPreview.graphId||response.analysisPreview.scopeId!==data.scopeId||!response.expansionInput||response.expansionInput.scopeId!==data.scopeId||response.expansionInput.version!==response.analysisPreview.version||response.toolReceipt.confirmationRequired!==true||response.toolReceipt.tool!=='knowledge.expand'||response.toolReceipt.status!=='preview-only'||response.toolReceipt.graphId!==response.analysisPreview.graphId||response.toolReceipt.version!==response.analysisPreview.version))throw new S10AgentError('未取得同一范围的实际知识拓展预览。',502)
 return response
}
