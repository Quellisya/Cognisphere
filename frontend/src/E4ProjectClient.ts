import {e3Request,e3Scope,identifier,integer,rec,requestKey,type AssessmentAccess} from './E3EvaluationClient'
const base='/api/v2/learning/projects'
export type E4Access=AssessmentAccess
export type E4Purpose='material'|'outcome'|'undecided'
export type E4Classification='historical'|'new'|'uncertain'
export type E4ArtifactKind='text'|'code'|'image'|'document'|'repository'|'exam'|'link'
export type E4ArtifactRole='evidence'|'background'|'material'|'certificate'
export type E4ReadStatus='readable'|'unreadable'|'reference-only'|'needs-vision'
export type E4ReadRange={part:string;label:string;kind:string;characters:number;digest:string}
export type E4Locator={part:string;offset:number;length:number}
export type E4Artifact={artifactId:string;versionId:string;revision:number;previousVersionId?:string|null;kind:E4ArtifactKind;role:E4ArtifactRole;title:string;filename?:string|null;mediaType?:string|null;digest:string;readStatus:E4ReadStatus;reason?:string|null;withdrawn:boolean;sourceCurrent?:boolean;sourceState?:string;readRanges:E4ReadRange[];url?:string|null;repositoryRevision?:string|null;repositoryPath?:string|null;examId?:string|null}
export type E4ArtifactInput={kind:E4ArtifactKind;role:E4ArtifactRole;title:string;filename?:string;mediaType?:string;data?:string;text?:string;url?:string;repositoryRevision?:string;repositoryPath?:string;examId?:string;expectedExamRevision?:number;artifactId?:string;previousVersionId?:string}
export type E4Version={id:string;label:string;purpose:E4Purpose;classification:E4Classification;team:boolean;personalContribution:string;deltaDescription:string;previousVersionId?:string|null;artifactVersionIds:string[];createdAt?:string|number;digest?:string}
export type E4VersionInput=Omit<E4Version,'id'|'createdAt'|'digest'>
export type E4ClaimMethod='original'|'derivative'|'context'|'unknown'
export type E4ClaimInput={conclusionKey:string;conditions:string;statement:string;artifactVersionId:string;locator:E4Locator|null;method:E4ClaimMethod;originClaimIds:string[];stance:'support'|'contradict'}
export type E4Claim=E4ClaimInput&{claimId:string;versionId?:string;anchorDigest:string|null;state:string;rootIds:string[];independent:boolean;valid:boolean}
export type E4Criterion={dimension:string;standard:string}
export type E4ItemKind='understanding'|'practice'|'relation'
export type E4ItemInput={knowledgeId?:string|null;candidateTitle?:string;planetId?:string|null;relationId?:string|null;kind:E4ItemKind;criterion:E4Criterion;classification:E4Classification;conclusionKey:string;conditions:string;claimIds:string[];relatedKnowledgeId?:string|null;practiceMode?:'personal-work'|'equivalent-task'}
export type E4Verification={status:'pending'|'verified'|'not-met'|'needs-evidence';historyCount:number;receiptId?:string|null;currentEvidenceRoots:string[];reason?:string|null;nextAction?:string;formalEligible?:boolean;score?:number|null;assessmentVersion?:number|null;criterionIndex?:number;taskRevision?:number;reused?:boolean}
export type E4Item=E4ItemInput&{itemId:string;versionId:string;versionIds?:string[];taskId?:string|null;verification:E4Verification}
export type E4ProjectSummary={id:string;title:string;revision:number;createdAt?:number|string;versionCount?:number;itemCount?:number}
export type E4Project=E4ProjectSummary&{versions:E4Version[];artifacts:E4Artifact[];claims:E4Claim[];items:E4Item[]}
export type E4KnowledgeOption={knowledgeId:string;title:string;planetId?:string;galaxyId?:string}
export type E4PlanetOption={planetId:string;title:string}
export type E4RelationOption={relationId:string;title:string;fromKnowledgeId?:string;toKnowledgeId?:string}
export type E4ExamOption={examId:string;title:string;revision:number;submitted:boolean}
export type E4Options={knowledgeOptions:E4KnowledgeOption[];planetOptions:E4PlanetOption[];relationOptions:E4RelationOption[];examOptions:E4ExamOption[]}
export type E4List=E4Options&{workspaceId:string;profileInstanceId:string|null;projects:E4ProjectSummary[]}
export type E4Detail=E4Options&{workspaceId:string;profileInstanceId:string|null;project:E4Project}
export type E4ItemPreview={previewToken:string;revision:number;items:(E4ItemInput&{selectionId:string;action:"create"|"reuse";existingItemId?:string;status?:string;reason?:string|null})[];versionId?:string}
export type E4SourcePreview={previewToken:string;revision:number;artifactVersionId:string;withdrawn:boolean;affectedItemIds?:string[];retainedRootIds?:string[];reason?:string}
export type E4AttachPreview={previewToken:string;revision:number;itemId:string;knowledgeId:string;reason?:string}
const kinds=['text','code','image','document','repository','exam','link']
const roles=['evidence','background','material','certificate']
const readStates=['readable','unreadable','reference-only','needs-vision']
const purposes=['material','outcome','undecided'], classifications=['historical','new','uncertain']
const invalid=()=>Error('未取得当前工作区完整、真实的项目证据回执，请重新读取。')
const strings=(v:unknown):v is string[]=>Array.isArray(v)&&v.every(identifier)
const maybe=(v:unknown)=>v===undefined||v===null||typeof v==='string'
const member=(v:unknown,choices:string[])=>typeof v==='string'&&choices.includes(v)
function summary(v:unknown):E4ProjectSummary{
 if(!rec(v)||!identifier(v.id)||typeof v.title!=='string'||!integer(v.revision))throw invalid()
 return v as E4ProjectSummary
}
function range(v:unknown):v is E4ReadRange{return rec(v)&&identifier(v.part)&&typeof v.label==='string'&&typeof v.kind==='string'&&integer(v.characters)&&identifier(v.digest)}
function locator(v:unknown):v is E4Locator{return rec(v)&&identifier(v.part)&&integer(v.offset)&&integer(v.length)&&v.length>=1&&v.length<=12000}
function artifact(v:unknown):E4Artifact{
 if(!rec(v)||!identifier(v.artifactId)||!identifier(v.versionId)||!integer(v.revision)||!member(v.kind,kinds)||!member(v.role,roles)||typeof v.title!=='string'||!identifier(v.digest)||
  !member(v.readStatus,readStates)||typeof v.withdrawn!=='boolean'||!Array.isArray(v.readRanges)||!v.readRanges.every(range)||!maybe(v.reason))throw invalid()
 return v as E4Artifact
}
function version(v:unknown):E4Version{
 if(!rec(v)||!identifier(v.id)||typeof v.label!=='string'||!member(v.purpose,purposes)||!member(v.classification,classifications)||typeof v.team!=='boolean'||
  typeof v.personalContribution!=='string'||typeof v.deltaDescription!=='string'||!strings(v.artifactVersionIds)||!maybe(v.previousVersionId))throw invalid()
 return v as E4Version
}
function claim(v:unknown):E4Claim{
 if(!rec(v)||!identifier(v.claimId)||!identifier(v.artifactVersionId)||typeof v.conclusionKey!=='string'||typeof v.conditions!=='string'||typeof v.statement!=='string'||v.locator!==null&&!locator(v.locator)||
  !member(v.method,['original','derivative','context','unknown'])||!member(v.stance,['support','contradict'])||!strings(v.originClaimIds)||v.anchorDigest!==null&&!identifier(v.anchorDigest)||!strings(v.rootIds)||typeof v.independent!=='boolean'||typeof v.valid!=='boolean'||typeof v.state!=='string')throw invalid()
 return v as E4Claim
}
function item(v:unknown):E4Item{
 if(!rec(v)||!identifier(v.itemId)||!identifier(v.versionId)||!maybe(v.taskId)||!maybe(v.knowledgeId)||!member(v.kind,['understanding','practice','relation'])||
  !member(v.classification,classifications)||!rec(v.criterion)||typeof v.criterion.dimension!=='string'||typeof v.criterion.standard!=='string'||!strings(v.claimIds)||
  !rec(v.verification)||!member(v.verification.status,['pending','verified','not-met','needs-evidence'])||!integer(v.verification.historyCount)||!strings(v.verification.currentEvidenceRoots)||!maybe(v.verification.receiptId))throw invalid()
 return v as E4Item
}
function options(v:Record<string,unknown>):E4Options{
 const list=(name:string,id:string)=>{const rows=v[name]??[];if(!Array.isArray(rows)||!rows.every(r=>rec(r)&&identifier(r[id])&&typeof r.title==='string'))throw invalid();return rows}
 return {knowledgeOptions:list('knowledgeOptions','knowledgeId') as E4KnowledgeOption[],planetOptions:list('planetOptions','planetId') as E4PlanetOption[],
  relationOptions:list('relationOptions','relationId') as E4RelationOption[],examOptions:list('examOptions','examId') as E4ExamOption[]}
}
function detail(v:unknown,a:E4Access,id?:string):E4Detail{
 const envelope=e3Scope(v,a),p=envelope.project
 if(!rec(p))throw invalid()
 const s=summary(p)
 if(id&&s.id!==id||!Array.isArray(p.versions)||!Array.isArray(p.artifacts)||!Array.isArray(p.claims)||!Array.isArray(p.items))throw invalid()
 return {...envelope,...options(envelope),project:{...s,versions:p.versions.map(version),artifacts:p.artifacts.map(artifact),claims:p.claims.map(claim),items:p.items.map(item)}} as E4Detail
}
const route=(id:string)=>base+'/'+encodeURIComponent(id)
const post=(a:E4Access,url:string,data:object)=>e3Request(a,url,'POST',{...data,...(a.profileInstanceId!==undefined?{expectedProfileInstanceId:a.profileInstanceId}:{})})
const mutation=(a:E4Access,url:string,revision:number,data:object={})=>post(a,url,{revision,requestKey:requestKey(),...data})
export async function listProjects(a:E4Access):Promise<E4List>{
 const v=e3Scope(await e3Request(a,base),a)
 if(!Array.isArray(v.projects))throw invalid()
 return {...v,...options(v),projects:v.projects.map(summary)} as E4List
}
export async function readProject(a:E4Access,id:string){return detail(await e3Request(a,route(id)),a,id)}
export async function createProject(a:E4Access,title:string){return detail(await post(a,base,{requestKey:requestKey(),title}),a)}
export async function saveProjectVersion(a:E4Access,p:E4Project,input:E4VersionInput){return detail(await mutation(a,route(p.id)+'/versions',p.revision,input),a,p.id)}
export async function addProjectArtifact(a:E4Access,p:E4Project,input:E4ArtifactInput){return detail(await mutation(a,route(p.id)+'/artifacts',p.revision,{artifact:input}),a,p.id)}
export async function readArtifactRange(a:E4Access,p:E4Project,artifactVersionId:string,l:E4Locator){
 const v=e3Scope(await post(a,route(p.id)+'/artifacts/'+encodeURIComponent(artifactVersionId)+'/read',{locator:l}),a),source=v.source
 if(!rec(source)||typeof source.content!=='string'||!identifier(source.anchorDigest)||source.artifactVersionId!==artifactVersionId||source.part!==l.part||source.offset!==l.offset||source.length!==l.length)throw invalid()
 return {artifactVersionId,text:source.content,digest:source.anchorDigest,locator:l}
}
export async function createProjectClaim(a:E4Access,p:E4Project,versionId:string,input:E4ClaimInput){return detail(await mutation(a,route(p.id)+'/claims',p.revision,{versionId,claim:input}),a,p.id)}
export async function previewProjectItems(a:E4Access,p:E4Project,versionId:string,items:E4ItemInput[]){
 const v=e3Scope(await post(a,route(p.id)+'/items/preview',{revision:p.revision,versionId,items}),a)
 if(v.projectId!==p.id||!identifier(v.previewToken)||v.revision!==p.revision||!Array.isArray(v.items)||!v.items.every(i=>rec(i)&&identifier(i.selectionId)&&rec(i.criterion)&&strings(i.claimIds)))throw invalid()
 return v as E4ItemPreview
}
export async function confirmProjectItems(a:E4Access,p:E4Project,preview:E4ItemPreview,selectedIds:string[]){
 return detail(await mutation(a,route(p.id)+'/items/confirm',p.revision,{previewToken:preview.previewToken,selectedIds}),a,p.id)
}
export async function previewSourceChange(a:E4Access,p:E4Project,artifactVersionId:string,withdrawn:boolean){
 const v=e3Scope(await post(a,route(p.id)+'/artifacts/'+encodeURIComponent(artifactVersionId)+'/withdraw-preview',{revision:p.revision,withdrawn}),a)
 if(v.projectId!==p.id||!identifier(v.previewToken)||v.revision!==p.revision||v.artifactVersionId!==artifactVersionId||v.withdrawn!==withdrawn||!strings(v.affectedItemIds)||!strings(v.retainedRootIds))throw invalid()
 return v as E4SourcePreview
}
export async function confirmSourceChange(a:E4Access,p:E4Project,preview:E4SourcePreview){
 return detail(await mutation(a,route(p.id)+'/artifacts/'+encodeURIComponent(preview.artifactVersionId)+'/withdraw',p.revision,{withdrawn:preview.withdrawn,previewToken:preview.previewToken}),a,p.id)
}
export async function previewAttachKnowledge(a:E4Access,p:E4Project,i:E4Item,knowledgeId:string){
 const v=e3Scope(await post(a,route(p.id)+'/items/'+encodeURIComponent(i.itemId)+'/attach-preview',{revision:p.revision,knowledgeId}),a)
 if(v.projectId!==p.id||!identifier(v.previewToken)||v.revision!==p.revision||v.itemId!==i.itemId||v.knowledgeId!==knowledgeId)throw invalid()
 return v as E4AttachPreview
}
export async function confirmAttachKnowledge(a:E4Access,p:E4Project,preview:E4AttachPreview){
 return detail(await mutation(a,route(p.id)+'/items/'+encodeURIComponent(preview.itemId)+'/attach-confirm',p.revision,{previewToken:preview.previewToken}),a,p.id)
}
export {requestKey}
export async function fileData(file:File){
 if(file.size<1||file.size>4*1024*1024)throw Error('请选择真实本地文件（最大 4MiB）。')
 const bytes=new Uint8Array(await file.arrayBuffer())
 let data='';for(let i=0;i<bytes.length;i+=8192)data+=String.fromCharCode(...bytes.slice(i,i+8192))
 return btoa(data)
}