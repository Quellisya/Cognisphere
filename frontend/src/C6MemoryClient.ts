import type {C3NoteLocation} from './C3ApprovalFlow'
export type C6Access={path:string;token:string;signal?:AbortSignal}
export type C6TaskKind='approval'|'domain'|'analysis'|'maintenance'
export type C6TaskStatus='running'|'paused'|'pending'|'committed'|'failed'|'cancelled'|'invalidated'
export type C6SourceRef={noteId:string;sourceVersion:string;offset:number;length:number;itemId?:string;title?:string;excerpt?:string;[key:string]:unknown}
export type C6Usage={calls?:number|null;inputChars?:number|null;outputTokens?:number|null;feeUnknown?:boolean;estimatedFeeCents?:number|null;outputEstimated?:boolean}
export type C6Budget={maxCalls?:number|null;maxConcurrent?:number|null;maxInputChars?:number|null;maxOutputTokens?:number|null;maxFeeCents?:number|null;scopeShared?:boolean}
export type C6Branch={id:string;label?:string|null;model?:string|null;status?:string|null;reason?:string|null;usage?:C6Usage|null;candidateIds?:string[]|null}
export type C6Receipt={changeId:string;proposalId?:string;version?:number;focusId?:string;relations?:{id?:string;node?:string;target?:string;kind?:string;status?:string}[];createdKnowledge?:{itemId?:string;noteId?:string;knowledgeId?:string;plotId?:string;planetId?:string}[];reusedKnowledge?:{itemId?:string;noteId?:string;knowledgeId?:string;plotId?:string;planetId?:string}[];mappings?:{itemId?:string;noteId?:string;knowledgeId?:string;planetId?:string}[];selected?:string[];taskId?:string;noteId?:string}
export type C6Task={id:string;kind:C6TaskKind;status:C6TaskStatus;version:number;label:string;origin?:string;scopeId?:string|null;candidateCount?:number;receiptIds?:string[];sourceRefs?:C6SourceRef[];requiresReapproval?:boolean;historical?:boolean;priorStatus?:string;canResume?:boolean;updatedAt?:number|string;checkpoint?:unknown;skillId?:string|null;skillVersion?:number|null;model?:string|null;service?:string|null;usage?:C6Usage|null;budget?:C6Budget|null;branches?:C6Branch[];missing?:unknown[];receipts?:C6Receipt[];[key:string]:unknown}
export type C6Settings={revision:number|string;name:string;style:string;retentionDays:number|null;[key:string]:unknown}
export type C6Recording='allow'|'exclude'
export type C6Conversation={id:string;title:string;recording:C6Recording;createdAt:number|string;updatedAt:number|string;turnCount:number;version?:number;[key:string]:unknown}
export type C6Turn={id:string;prompt:string;reply:string;at:number|string;[key:string]:unknown}
export type C6Summary={turnId:string;classification:string;text:string;[key:string]:unknown}
export type C6Index={turnId:string;tokens:string[];[key:string]:unknown}
export type C6Detail={conversation:C6Conversation;turns:C6Turn[];summary:C6Summary[];index:C6Index[]}
export type C6MemoryKind='fact'|'goal'|'evidence'|'suggestion'
export type C6Memory={id:string;kind:C6MemoryKind;text:string;version:number;conversationId?:string|null;turnId?:string|null;createdAt?:string|number;sourceCleared?:boolean;sourceStatus?:'available'|'source-cleared'|'independent';[key:string]:unknown}
export type C6SearchTurn=C6Turn&{conversationId:string;title:string;kind?:string;proposalId?:string};
export type C6Search={query?:string;memories?:C6Memory[];turns?:C6SearchTurn[];confirmedGoals?:C6Memory[];pendingSuggestions?:C6Memory[];message?:string;found?:boolean;[key:string]:unknown}
export type C6CleanupQuery={conversationIds?:string[];before?:number|string;query?:string;memoryIds?:string[]}
export type C6CleanupPreview={previewToken:string;conversationIds?:string[];turnIds?:string[];turnCount?:number;summaryCount?:number;indexCount?:number;expiresAt?:number;summaryIds?:string[];indexIds?:string[];memories?:C6Memory[];[key:string]:unknown}
export class C6Error extends Error{constructor(message:string,readonly status:number){super(message);this.name='C6Error'}}
const base='/api/v2/journal',segment=(id:string)=>'/'+encodeURIComponent(id)
async function req<T>(a:C6Access,endpoint:string,method:'GET'|'POST'|'PUT'='GET',body?:object,root=base){const response=await fetch(root+endpoint+(method==='GET'?(endpoint.includes('?')?'&':'?')+new URLSearchParams({path:a.path}):''),{method,signal:a.signal,cache:'no-store',headers:{'X-Session':a.token,...(body?{'Content-Type':'application/json'}:{})},...(body?{body:JSON.stringify({path:a.path,...body})}:{})});const value=await response.json().catch(()=>null),detail=value?.detail;if(!response.ok)throw new C6Error(typeof detail==='string'?detail:typeof detail?.message==='string'?detail.message:Array.isArray(detail)?detail.map(x=>x?.msg).filter(Boolean).join('；'):'当前工作区操作没有完成。',response.status);if(!value||typeof value!=='object')throw new C6Error('服务没有返回真实结构化回执。',502);return value as T}
const listOf=<T,>(data:T[]|Record<string,T[]>,key:string)=>{const rows=Array.isArray(data)?data:data[key];if(!Array.isArray(rows))throw new C6Error('本地目录结构不完整。',502);return rows}
function taskCheck(t:C6Task,id?:string,kind?:C6TaskKind){if(!t||typeof t.id!=='string'||!Number.isInteger(t.version)||!['approval','domain','analysis','maintenance'].includes(t.kind)||(id&&t.id!==id)||(kind&&t.kind!==kind))throw new C6Error('任务身份或版本不匹配。',502);return t}
export async function readC6Tasks(a:C6Access){return listOf(await req<C6Task[]|{tasks:C6Task[]}>(a,'/tasks'),'tasks').map(t=>taskCheck(t))}
export async function readC6Task(a:C6Access,kind:C6TaskKind,id:string){const raw=await req<C6Task|{task:C6Task}>(a,'/tasks'+segment(kind)+segment(id));return taskCheck('task'in raw?raw.task as C6Task:raw,id,kind)}
export async function changeC6Task(a:C6Access,t:C6Task,action:'pause'|'resume'|'cancel',previewToken?:string){if(t.historical||t.kind==='maintenance')throw new C6Error('迁移的历史任务只可查看，不能恢复执行。',409);const raw=await req<C6Task|{task:C6Task}>(a,'/tasks'+segment(t.kind)+segment(t.id)+'/'+action,'POST',{version:t.version,...(previewToken?{previewToken}:{})});return taskCheck('task'in raw?raw.task as C6Task:raw,t.id,t.kind)}
export const readC6Settings=(a:C6Access)=>req<C6Settings>(a,'/settings')
export const updateC6Settings=(a:C6Access,s:Partial<Pick<C6Settings,'name'|'style'|'retentionDays'>> &{expectedRevision:number|string})=>req<C6Settings>(a,'/settings','PUT',s)
export async function readC6Conversations(a:C6Access){return listOf(await req<C6Conversation[]|{conversations:C6Conversation[]}>(a,'/conversations'),'conversations')}
export const createC6Conversation=(a:C6Access,input:{title:string;recording:C6Recording})=>req<C6Conversation>(a,'/conversations','POST',input)
export const updateC6Conversation=(a:C6Access,id:string,recording:C6Recording)=>req<C6Conversation>(a,'/conversations'+segment(id),'PUT',{recording})
export async function readC6Detail(a:C6Access,id:string){const d=await req<C6Detail>(a,'/conversations'+segment(id));if(d.conversation?.id!==id||!Array.isArray(d.turns)||!Array.isArray(d.summary)||!Array.isArray(d.index))throw new C6Error('会话原始记录身份或层次不一致。',502);return d}
export async function readC6Memories(a:C6Access){return listOf(await req<C6Memory[]|{memories:C6Memory[]}>(a,'/memories'),'memories')}
export const createC6Memory=(a:C6Access,input:{conversationId?:string;turnId?:string;kind:C6MemoryKind;text:string})=>req<C6Memory>(a,'/memories','POST',input)
export const updateC6Memory=(a:C6Access,id:string,input:{kind:C6MemoryKind;text:string;expectedVersion:number})=>req<C6Memory>(a,'/memories'+segment(id),'PUT',input)
export const searchC6=(a:C6Access,q:string)=>req<C6Search>(a,'/search?'+new URLSearchParams({q}))
export const recallC6=(a:C6Access,query:string)=>req<C6Search>(a,'/recall','POST',{query})
export async function previewC6Cleanup(a:C6Access,input:C6CleanupQuery){const p=await req<C6CleanupPreview>(a,'/cleanup-preview','POST',input);if(typeof p.previewToken!=='string')throw new C6Error('清理预览未返回有效审批。',502);return p}
export const confirmC6Cleanup=(a:C6Access,p:C6CleanupPreview,selectedMemoryIds:string[])=>req<Record<string,unknown>>(a,'/cleanup-confirm','POST',{previewToken:p.previewToken,selectedMemoryIds})
export const cleanupC6Due=(a:C6Access)=>req<Record<string,unknown>>(a,'/cleanup-due','POST',{})
export async function resolveC6Source(a:C6Access,taskId:string,scopeId:string,ref:C6SourceRef):Promise<{noteId:string;anchor:C3NoteLocation}>{if(!ref.itemId)throw new C6Error('缺少原候选身份。',422);const result=await req<C6SourceRef>(a,'/tasks'+segment(taskId)+'/evidence','POST',{scopeId,itemId:ref.itemId,noteId:ref.noteId,sourceVersion:ref.sourceVersion,offset:ref.offset,length:ref.length},'/api/v2/analysis');if(result.noteId!==ref.noteId||result.sourceVersion!==ref.sourceVersion||result.offset!==ref.offset||result.length!==ref.length||typeof result.excerpt!=='string'||Array.from(result.excerpt).length!==ref.length)throw new C6Error('未取得与历史来源指针一致的实际原片段。',502);return {noteId:ref.noteId,anchor:{version:ref.sourceVersion,offset:ref.offset,length:ref.length,excerpt:result.excerpt}}}
export type C6CandidateStructure={id:string;kind:string;level?:string|null;branchId:string;status:string;dependsOn:string[];sourceId?:string|null;targetId?:string|null;binding?:string|null;matchIds:string[];basisStatus?:string;requiresReapproval:true;historicalStatus?:string;availability?:'current-source'|'requires-reanalysis'|'source-unavailable';resolvedTitle?:string}
export type C6StructureReceipt={taskId:string;candidateStructure:C6CandidateStructure[];requiresReapproval:true}
export async function restoreC6Structure(a:C6Access,taskId:string,scopeId:string){const r=await req<C6StructureReceipt>(a,'/tasks'+segment(taskId)+'/restore-structure','POST',{scopeId},'/api/v2/analysis');if(r.taskId!==taskId||r.requiresReapproval!==true||!Array.isArray(r.candidateStructure))throw new C6Error('历史结构核对回执不匹配。',502);return r}
export const c6Kinds:Record<C6MemoryKind,string>={fact:'已确认事实',goal:'学习目标',evidence:'学习依据',suggestion:'待审建议（未批准）'}
export const c6TaskKinds:Record<C6TaskKind,string>={approval:'正式变更审批',domain:'建星 / 建域 / 资料审批',analysis:'分支分析任务',maintenance:'历史巡检'}
export const c6Statuses:Record<string,string>={running:'运行中',paused:'已暂停 · 待重新核对',pending:'待审候选 · 尚未批准',committed:'已批准 · 实际提交',failed:'失败',cancelled:'已取消',invalidated:'已失效 · 不得批准'}
export function c6Date(value?:string|number){if(value===undefined||value===null)return '时间未记录';const d=new Date(typeof value==='number'&&value<1e12?value*1000:value);return Number.isNaN(+d)?String(value):d.toLocaleString('zh-CN',{hour12:false})}




