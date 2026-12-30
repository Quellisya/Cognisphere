import type {C5Access,C5Preview,C5Task} from './C5Client'
import type {C4Plan} from './C4DomainClient'

export type KnowledgeMapKind='包含'|'先修'|'应用'|'类比'|'对比'|'相关'
type KnowledgeMapBasis={id:string;taskId:string;version:number;modelSuggested:true;source:string;reason:string;uncertainty:string}
export type KnowledgeMapNode=KnowledgeMapBasis&{title:string}
export type KnowledgeMapEdge=KnowledgeMapBasis&{sourceId:string;targetId:string;kind:KnowledgeMapKind}
export type KnowledgeMapRevision={version:number;taskId:string;model:string;skillId:string;skillVersion:number;focus:string[];at:number;changes:(KnowledgeMapNode|KnowledgeMapEdge)[]}
export type KnowledgeMapGraph={id:string;goal:string;galaxyIds:string[];version:number;nodes:KnowledgeMapNode[];edges:KnowledgeMapEdge[];history:KnowledgeMapRevision[]}
export type G3KnowledgeMapTarget={goal?:string;scopeId?:string;graphId?:string;version?:number;focus?:string[];selected?:string[];grantId?:string;preparedExpansion?:G3ExpansionPreview;expansionInput?:G3ExpansionInput}
export type G3ExpansionInput={scopeId:string;goal:string;version:number;focus:string[];maxInputChars:number;maxOutputTokens:number;timeoutSeconds:number;allowPaid:boolean;maxFeeCents?:number|null;skillId:string;skillVersion:number}
/** Optional server-derived batch limits; a batch is not proof of complete coverage. */
export type G3GraphBatch={outputCap:number;minNodes:number;maxNodes:number;maxEdges:number;sourceMaxChars:number;reasonMaxChars:number;uncertaintyMaxChars:number;focusCount:number;coverage:'incremental';message:string}
export type G3ExpansionPreview=C5Preview&{graphId:string;version:number;feeUnknown?:boolean;graphBatch?:G3GraphBatch}
/** Presentation-only, optional metadata. Older or malformed responses keep the existing budget UI. */
export function readG3GraphBatch(value:unknown):G3GraphBatch|undefined{
 if(!value||typeof value!=='object'||Array.isArray(value))return
 const v=value as Record<string,unknown>
 const integer=(n:unknown,min=0):n is number=>typeof n==='number'&&Number.isSafeInteger(n)&&n>=min
 if(v.coverage!=='incremental'||!integer(v.outputCap,1)||v.outputCap>50000||!integer(v.minNodes,1)||!integer(v.maxNodes,1)||v.maxNodes>50||v.minNodes>v.maxNodes||
  !integer(v.maxEdges,1)||v.maxEdges>100||!integer(v.sourceMaxChars,1)||v.sourceMaxChars>500||
  !integer(v.reasonMaxChars,1)||v.reasonMaxChars>500||!integer(v.uncertaintyMaxChars,1)||v.uncertaintyMaxChars>500||
  !integer(v.focusCount)||v.focusCount>10||v.focusCount>v.maxEdges||
  typeof v.message!=='string'||!v.message.trim()||v.message.length>1024)return
 return {outputCap:v.outputCap,minNodes:v.minNodes,maxNodes:v.maxNodes,maxEdges:v.maxEdges,sourceMaxChars:v.sourceMaxChars,
  reasonMaxChars:v.reasonMaxChars,uncertaintyMaxChars:v.uncertaintyMaxChars,focusCount:v.focusCount,coverage:'incremental',message:v.message}
}
export type G3ImportInput={scopeId:string;graphId:string;version:number;selected:string[];planetId:string}
export class G3KnowledgeMapError extends Error{constructor(message:string,readonly status:number){super(message);this.name='G3KnowledgeMapError'}}
const base='/api/v2/knowledge-map'
const nonempty=(s:unknown):s is string=>typeof s==='string'&&s.length>0
const count=(v:unknown):v is number=>Number.isSafeInteger(v)&&Number(v)>=0
const kinds:readonly KnowledgeMapKind[]=['包含','先修','应用','类比','对比','相关']
const ids=(x:unknown):x is string[]=>Array.isArray(x)&&x.every(nonempty)&&new Set(x).size===x.length
const basis=(x:KnowledgeMapBasis)=>!!x&&nonempty(x.id)&&nonempty(x.taskId)&&count(x.version)&&x.modelSuggested===true&&nonempty(x.source)&&nonempty(x.reason)&&nonempty(x.uncertainty)
const node=(x:KnowledgeMapNode)=>basis(x)&&nonempty(x.title)
const edge=(x:KnowledgeMapEdge)=>basis(x)&&nonempty(x.sourceId)&&nonempty(x.targetId)&&x.sourceId!==x.targetId&&kinds.includes(x.kind)
const fail=(text='未取得真实、完整的知识拓展记录。')=>new G3KnowledgeMapError(text,502)

function checkedGraph(graph:KnowledgeMapGraph){
 if(!graph||!nonempty(graph.id)||!nonempty(graph.goal)||!ids(graph.galaxyIds)||!count(graph.version)||!Array.isArray(graph.nodes)||!Array.isArray(graph.edges)||!Array.isArray(graph.history)||
   !graph.nodes.every(node)||!graph.edges.every(edge)||!ids(graph.nodes.map(n=>n.id))||!ids(graph.edges.map(e=>e.id)))throw fail()
 const nodeIds=new Set(graph.nodes.map(n=>n.id))
 if(graph.nodes.some(n=>n.version>graph.version)||graph.edges.some(e=>e.version>graph.version||!nodeIds.has(e.sourceId)||!nodeIds.has(e.targetId))||
   graph.history.some(h=>!h||!count(h.version)||h.version>graph.version||!nonempty(h.taskId)||!nonempty(h.model)||!nonempty(h.skillId)||!count(h.skillVersion)||!ids(h.focus)||!count(h.at)||!Array.isArray(h.changes)||!h.changes.every(c=>'title'in c?node(c):edge(c))))throw fail()
 return graph
}
async function request<T>(access:C5Access,url:string,data?:object){
 const response=await fetch(url,{method:'POST',signal:access.signal,cache:'no-store',headers:{'X-Session':access.token,...(data?{'Content-Type':'application/json'}:{})},...(data?{body:JSON.stringify({path:access.path,...data})}:{})})
 const result=await response.json().catch(()=>null),detail=result?.detail
 if(!response.ok)throw new G3KnowledgeMapError(typeof detail==='string'?detail:typeof detail?.message==='string'?detail.message:Array.isArray(detail)?detail.map(d=>d?.msg).filter(Boolean).join('；'):'拓展请求未完成；请检查当前权限、服务与预算。',response.status)
 if(!result||typeof result!=='object')throw fail()
 return result as T
}
/** POST query avoids an Origin-less browser GET. Never load graphs from a cache. */
export async function readKnowledgeMaps(path:string,token:string,scopeId:string,signal?:AbortSignal){
 const result=await request<KnowledgeMapGraph[]>({path,token,signal},base+'/graphs?'+new URLSearchParams({path,scopeId}))
 if(!Array.isArray(result)||!ids(result.map(g=>g?.id)))throw fail()
 return result.map(checkedGraph)
}
export function validateKnowledgeExpansionPreview(result:G3ExpansionPreview,input:G3ExpansionInput){
 if(!nonempty(result.previewToken)||!nonempty(result.graphId)||result.version!==input.version||result.scopeId!==input.scopeId||result.skillId!==input.skillId||result.skillVersion!==input.skillVersion||result.mode!=='planning'||result.maxCalls!==2||result.maxConcurrent!==1||result.allowPaid!==input.allowPaid||result.maxInputChars!==input.maxInputChars||result.maxOutputTokens!==input.maxOutputTokens||result.timeoutSeconds!==input.timeoutSeconds||result.maxFeeCents!=null&&result.maxFeeCents!==input.maxFeeCents||input.maxFeeCents!==undefined&&result.maxFeeCents!==input.maxFeeCents||!nonempty(result.prompt)||!nonempty(result.model)||!nonempty(result.service)||!Number.isFinite(result.expiresAt)||!Array.isArray(result.branches)||result.branches.length!==1||!Array.isArray(result.branches[0]?.fragments)||result.branches[0].fragments.length!==0)throw fail('外发预览未匹配本次任务、版本、零原文范围或预算。')
 return result
}
export async function previewKnowledgeExpansion(access:C5Access,input:G3ExpansionInput){return validateKnowledgeExpansionPreview(await request<G3ExpansionPreview>(access,base+'/preview',input),input)}
export async function mergeKnowledgeExpansion(access:C5Access,task:C5Task,expectedGraphId:string){
 if(task.status!=='ready')throw fail('仅真实完成的任务可以保存候选图。')
 const graph=checkedGraph(await request<KnowledgeMapGraph>(access,base+'/merge',{taskId:task.id,version:task.version}))
 if(graph.id!==expectedGraphId||!graph.history.some(h=>h.taskId===task.id))throw fail('保存回执不属于本次拓展。')
 return graph
}
export async function readDirectMaps(a:C5Access){const rows=await request<KnowledgeMapGraph[]>(a,base+'/direct/catalog',{});if(!Array.isArray(rows))throw fail();return rows.map(checkedGraph)}
export async function expandDirectMap(a:C5Access,input:{graphId:string;version:number;focus:string[];requestKey:string}){
 const result=await request<{task:C5Task;graphId:string;version:number}>(a,base+'/direct/expand',input)
 if(result.graphId!==input.graphId||result.version!==input.version||!result.task||!nonempty(result.task.id)||!count(result.task.version)||!Array.isArray(result.task.branches)||!Array.isArray(result.task.items)||!Array.isArray(result.task.missing))throw fail()
 return result.task
}
export async function importDirectMap(a:C5Access,input:Omit<G3ImportInput,'scopeId'>){
 const result=await request<C4Plan>(a,base+'/direct/import-preview',input)
 if(!nonempty(result.proposalId)||!count(result.version)||!Array.isArray(result.items)||!Array.isArray(result.selected)||result.mode!=='domain'||result.origin!=='native'||result.status!=='preview'||!input.selected.every(id=>result.selected.includes(id))||result.selected.some(id=>!input.selected.includes(id)&&id!=='planet'&&id!=='galaxy'))throw fail('实际收录预览未匹配选择。')
 return result
}
/** Explicit authorization to PREVIEW a domain import, never automatic commit. */
export async function grantKnowledgeImport(access:C5Access,scopeId:string,allowed:boolean){
 const result=await request<{scopeId:string;active:boolean;actions:string[]}>(access,'/api/v2/changes/scope-grant',{scopeId,actions:['domain'],allowed})
 if(result.scopeId!==scopeId||!Array.isArray(result.actions)||result.actions.includes('domain')!==allowed||result.active!==!!result.actions.length)throw fail('收录授权回执未匹配当前父任务。')
 return result
}
export async function previewKnowledgeImport(access:C5Access,input:G3ImportInput){
 const result=await request<C4Plan>(access,base+'/import-preview',input)
 if(!nonempty(result.proposalId)||!count(result.version)||!Array.isArray(result.items)||!Array.isArray(result.selected)||result.scopeId!==input.scopeId||result.mode!=='domain'||result.origin!=='native'||result.status!=='preview'||!input.selected.every(id=>result.selected.includes(id))||result.selected.some(id=>!input.selected.includes(id)&&id!=='planet'&&id!=='galaxy'))throw fail('未取得同一父范围与选择集合的真实 C4 收录预览。')
 return result
}
// Stable public types are also named for the Guide implementation.
export type G3MapGraph=KnowledgeMapGraph
export type G3MapNode=KnowledgeMapNode
export type G3MapEdge=KnowledgeMapEdge
export type G3MapTarget=G3KnowledgeMapTarget
export const readG3Graphs=readKnowledgeMaps
