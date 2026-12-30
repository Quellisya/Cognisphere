import {e3Request,e3Scope,rec,identifier,integer,invalidE3,assessmentProvider,scopeTarget,grantFields,prepareAssessmentGrant,requestKey,cliReadiness,
 type AssessmentAccess,type AssessmentProvider,type AssessmentScopeTarget,type AssessmentGrant,type E3CliReadiness,type E3CliSelection,type E3CliAuthorization} from './E3EvaluationClient'
const base='/api/v2/exams'
const mutate=(a:AssessmentAccess,url:string,method:'POST'|'PUT',data:object)=>e3Request(a,url,method,{...data,...(a.profileInstanceId!==undefined?{expectedProfileInstanceId:a.profileInstanceId}:{})})
export type E3Paper={id:string;scope:string;mode:string;kind:string;difficulty?:string;minutes:number;points:number;total:number;questions:string[];modules?:string[];targets?:unknown[];generationReceipt?:{id?:string}}
export type E3Grade={score:number;basis:string;cause?:string;advice?:string;receiptId?:string;receipt?:unknown;state?:string;at?:number|string;version?:number}
export type E3Pdf={index:number;filename:string;digest:string;status:'extracted'|'needs-text';textLength:number;selectedText?:string}
export type E3DiagnosisAction={goalId?:string|null;knowledgeIds:string[];unitIds:string[];reason:string}
export type E3Attempt={workspaceId:string;profileInstanceId:string|null;id:string;paper:E3Paper;answers:string[];marked:boolean[];deadline:number;submitted:boolean;revision:number;
 expired?:boolean;grades?: (E3Grade|null)[];gradeVersions?: E3Grade[][];gradeRevision?:number;assessmentType?:'simulation';pdfAnswers?:E3Pdf[];causes?:string[];credited?:number;planned?:boolean;diagnosisAction?:E3DiagnosisAction;
 scopeTarget?:AssessmentScopeTarget;legacy?:boolean}
export type E3Options={workspaceId:string;profileInstanceId:string|null;scopes:string[];tasks?:{id:string;scope:string}[];materials:Record<string,string>;goals:{id:string;scope:string;outcome:string}[];attempts:E3Attempt[];provider:AssessmentProvider;cliProviders:E3CliReadiness[];galaxies:{id:string;name:string}[];materialTargets?:Record<string,{noteIds:string[];galaxyIds:string[]}>;scopeTarget?:AssessmentScopeTarget}
export type E3Generate={requestKey:string;mode:'模拟卷'|'摸底卷';scope:string;kind:string;difficulty:string;minutes:number;points:number;count:number;materials:string[];goal:string;targetTaskId?:string|null;questionLanguage?:"zh-CN"|"en"}
export type E3AppealPreview={workspaceId:string;profileInstanceId:string|null;previewId:string;revision:number;index:number;before:E3Grade;proposed:E3Grade;reason:string;receipt?:{id?:string}}
const numbers=(v:unknown)=>typeof v==='number'&&Number.isFinite(v)
const strings=(v:unknown):v is string[]=>Array.isArray(v)&&v.every(x=>typeof x==='string')
function paper(v:unknown):E3Paper{
 if(!rec(v)||!identifier(v.id)||typeof v.scope!=='string'||typeof v.mode!=='string'||typeof v.kind!=='string'||!integer(v.minutes)||!integer(v.points)||!integer(v.total)||
  v.points<1||!strings(v.questions)||!v.questions.length||v.questions.length>50||v.total!==v.points*v.questions.length||'keys'in v||
  v.modules!==undefined&&(!strings(v.modules)||v.modules.length!==v.questions.length))throw invalidE3()
 return v as E3Paper
}
function grade(v:unknown,points:number):E3Grade{
 if(!rec(v)||!numbers(v.score)||Number(v.score)<0||Number(v.score)>points||typeof v.basis!=='string'||v.cause!==undefined&&typeof v.cause!=='string'||
  v.advice!==undefined&&typeof v.advice!=='string')throw invalidE3()
 return v as E3Grade
}
function pdf(v:unknown,n:number):E3Pdf{
 if(!rec(v)||!integer(v.index)||v.index>=n||typeof v.filename!=='string'||!identifier(v.digest)||!['extracted','needs-text'].includes(String(v.status))||!integer(v.textLength))throw invalidE3()
 return v as E3Pdf
}
function attempt(v:unknown,a:AssessmentAccess,id?:string):E3Attempt{
 const x=e3Scope(v,a),p=paper(x.paper),n=p.questions.length
 if(!identifier(x.id)||id!==undefined&&x.id!==id||x.id!==p.id||!strings(x.answers)||x.answers.length!==n||!Array.isArray(x.marked)||x.marked.length!==n||
  !x.marked.every(m=>typeof m==='boolean')||!numbers(x.deadline)||typeof x.submitted!=='boolean'||!integer(x.revision)||'keys'in x||
  !x.submitted&&(Array.isArray(x.grades)&&x.grades.some(g=>g!==null)||Array.isArray(x.gradeVersions)&&x.gradeVersions.some(g=>!Array.isArray(g)||g.length>0))||x.assessmentType!==undefined&&x.assessmentType!=='simulation')throw invalidE3()
 const result={...x,paper:p} as E3Attempt
 if(x.grades!==undefined&&x.grades!==null){if(!Array.isArray(x.grades)||x.grades.length!==n)throw invalidE3();result.grades=x.grades.map(g=>g===null?null:grade(g,p.points))}
 if(x.gradeVersions!==undefined&&x.gradeVersions!==null){if(!Array.isArray(x.gradeVersions)||x.gradeVersions.length!==n||!x.gradeVersions.every(Array.isArray))throw invalidE3();result.gradeVersions=x.gradeVersions.map(g=>g.map((v:unknown)=>grade(v,p.points)))}
 if(x.pdfAnswers!==undefined){if(!Array.isArray(x.pdfAnswers))throw invalidE3();result.pdfAnswers=x.pdfAnswers.map(g=>pdf(g,n))}
 if(x.scopeTarget!==undefined)result.scopeTarget=scopeTarget(x.scopeTarget)
 return result
}
export async function examOptions(a:AssessmentAccess):Promise<E3Options>{
 const v=e3Scope(await e3Request(a,base+'/options'),a)
 if(!strings(v.scopes)||v.tasks!==undefined&&(!Array.isArray(v.tasks)||!v.tasks.every(t=>rec(t)&&identifier(t.id)&&typeof t.scope==="string"))||!rec(v.materials)||!Object.values(v.materials).every(x=>typeof x==='string')||
  !Array.isArray(v.goals)||!v.goals.every(g=>rec(g)&&identifier(g.id)&&typeof g.scope==='string'&&typeof g.outcome==='string')||!Array.isArray(v.attempts)||!Array.isArray(v.galaxies)||!v.galaxies.every(g=>rec(g)&&identifier(g.id)&&typeof g.name==="string")||v.materialTargets!==undefined&&(!rec(v.materialTargets)||!Object.values(v.materialTargets).every(t=>rec(t)&&Array.isArray(t.noteIds)&&t.noteIds.every(identifier)&&Array.isArray(t.galaxyIds)&&t.galaxyIds.every(identifier))))throw invalidE3()
 return {...v,provider:assessmentProvider(v.provider),cliProviders:cliReadiness(v.cliProviders),...(v.scopeTarget!==undefined?{scopeTarget:scopeTarget(v.scopeTarget)}:{}),
  attempts:v.attempts.map(x=>{if(!rec(x))throw invalidE3();return attempt({...x,workspaceId:v.workspaceId,profileInstanceId:v.profileInstanceId},a)})} as E3Options
}
export async function generateExam(a:AssessmentAccess,input:E3Generate,grant?:AssessmentGrant){
 const v=e3Scope(await mutate(a,base+'/generate','POST',{...input,...(grant?grantFields(await prepareAssessmentGrant(a,grant)):{})}),a)
 return paper(v.paper??v)
}
const route=(id:string)=>base+'/'+encodeURIComponent(id)
export async function startExam(a:AssessmentAccess,id:string){return attempt(await mutate(a,route(id)+'/start','POST',{}),a,id)}
export async function readExam(a:AssessmentAccess,id:string){return attempt(await e3Request(a,route(id)),a,id)}
export async function saveExam(a:AssessmentAccess,id:string,input:{requestKey:string;answers:string[];marked:boolean[];submit:boolean;revision:number}){
 const result=attempt(await mutate(a,route(id),'PUT',input),a,id)
 if(result.revision<input.revision||input.submit&&!result.submitted)throw invalidE3()
 return result
}
export async function uploadExamPdf(a:AssessmentAccess,id:string,input:{revision:number;index:number;filename:string;data:string}){
 return attempt(await mutate(a,route(id)+'/pdf','POST',input),a,id)
}
export type E3CliExamAuthorization=E3CliAuthorization&{requestKey:string;provider:'codex'|'claude';model:string;feeUnknown:true;maxCalls:1}
export async function authorizeCliExam(a:AssessmentAccess,exam:E3Attempt,selection:E3CliSelection,phase:'grade'|'appeal',index?:number,objection?:string){
 const key=requestKey()
 const v=e3Scope(await mutate(a,base+'/cli/authorize','POST',{...selection,phase,examId:exam.id,revision:exam.revision,index:index??null,objection:objection??'',requestKey:key,ttlSeconds:600}),a)
 if(!identifier(v.scopeId)||!identifier(v.grantId)||!integer(v.grantVersion)||v.requestKey!==key||v.provider!==selection.provider||v.model!==selection.model||v.feeUnknown!==true||v.maxCalls!==1)throw invalidE3()
 return v as E3CliExamAuthorization
}
function examGrantFields(g:AssessmentGrant|E3CliExamAuthorization){
 return 'binding'in g?{...grantFields(g),requestKey:requestKey()}:{scopeId:g.scopeId,grantId:g.grantId,grantVersion:g.grantVersion,requestKey:g.requestKey}
}
export async function assessExam(a:AssessmentAccess,id:string,revision:number,grant:AssessmentGrant|E3CliExamAuthorization|undefined,index?:number,key:string=requestKey()){
 return attempt(await mutate(a,route(id)+'/assess','POST',{...(grant?examGrantFields('binding'in grant?await prepareAssessmentGrant(a,grant):grant):{requestKey:key}),revision,...(index!==undefined?{index}:{})}),a,id)
}
export async function previewExamAppeal(a:AssessmentAccess,exam:E3Attempt,grant:AssessmentGrant|E3CliExamAuthorization|undefined,index:number,objection:string,key:string=requestKey()){
 const v=e3Scope(await mutate(a,route(exam.id)+'/appeal/preview','POST',{...(grant?examGrantFields('binding'in grant?await prepareAssessmentGrant(a,grant):grant):{requestKey:key}),revision:exam.revision,index,objection}),a)
 if(!identifier(v.previewId)||v.revision!==exam.revision||v.index!==index||typeof v.reason!=='string')throw invalidE3()
 if(grant&&!("binding"in grant)&&(!rec(v.receipt)||!identifier(v.receipt.id)||!rec(v.receipt.provider)||v.receipt.provider.mode!=="cli"||v.receipt.provider.provider!==grant.provider||v.receipt.provider.model!==grant.model||v.receipt.feeCents!==null))throw invalidE3()
 return {...v,before:grade(v.before,exam.paper.points),proposed:grade(v.proposed,exam.paper.points)} as E3AppealPreview
}
export async function confirmExamAppeal(a:AssessmentAccess,id:string,preview:E3AppealPreview){
 return attempt(await mutate(a,route(id)+'/appeal/confirm','POST',{previewId:preview.previewId,revision:preview.revision}),a,id)
}
export async function diagnoseExam(a:AssessmentAccess,id:string,revision:number,causes:string[],confirm:boolean){
 return attempt(await mutate(a,route(id)+'/diagnosis','POST',{revision,causes,confirm}),a,id)
}
export async function fileAsPdfData(file:File){
 if(file.size<1||file.size>4*1024*1024||!file.name.toLowerCase().endsWith('.pdf'))throw Error('仅接受实际 PDF 文件，最大 4MiB。')
 const bytes=new Uint8Array(await file.arrayBuffer())
 if(bytes.length<5||String.fromCharCode(...bytes.slice(0,5))!=='%PDF-')throw Error('无法识别真实 PDF 文件。')
 let binary='';for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192))
 return btoa(binary)
}
