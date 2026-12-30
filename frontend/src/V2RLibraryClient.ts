/** C2 local library reads and guarded explicit historical restore. No model or
 * network provider is invoked by these APIs. */
export type LibraryNote={id:string;body:string;source:string;expected_version:string;metadata?:{kind?:string;origin?:string;[key:string]:unknown}}
export type LibraryPrivacy={strict:boolean;agentReadable:boolean;shareEligible:boolean}
export type LibraryAttachment={id:string;source:string;size:number;digest:string;mediaType:string}
export type LibraryVersion={version:string;at:string;operation:string;current:boolean}
export type LibraryReference={plotId:string;knowledgeId:string;planetId:string;name:string;primary:boolean}
export type LibraryDetail=LibraryPrivacy&{note:LibraryNote;resolvedId:string;references:LibraryReference[];attachments:LibraryAttachment[];versions:LibraryVersion[];galaxyIds:string[];planetIds:string[]}
export type LibraryHit=LibraryPrivacy&{noteId:string;title:string;excerpt:string;source:string;kind:'personal'|'ai';version:string;galaxyIds:string[];planetIds:string[];plotIds:string[];matchOffset?:number|null;excerptOffset?:number;matchLength?:number;matchField?:'id'|'title'|'source'|'body'|'none'}
export type LibrarySearch={results:LibraryHit[];omitted:number}
const root='/api/v2/library'
const endpoint=(noteId:string)=>root+'/note/'+encodeURIComponent(noteId)
const query=(path:string,plotId?:string)=>'?'+new URLSearchParams({path,...(plotId?{plotId}:{})})
function errorMessage(data:unknown){
  if(data&&typeof data==='object'&&'detail' in data){const detail=data.detail;if(typeof detail==='string')return detail;if(detail&&typeof detail==='object'&&'message' in detail&&typeof detail.message==='string')return detail.message}
  return '当前工作区的资料请求未能完成。'
}
async function checked<T>(response:Response):Promise<T>{
  if(!response.ok)throw Error(errorMessage(await response.json().catch(()=>null)))
  return response.json()
}
export async function readLibraryNote(path:string,noteId:string,signal?:AbortSignal,plotId?:string):Promise<LibraryDetail>{
  const data=await checked<LibraryDetail>(await fetch(endpoint(noteId)+query(path,plotId),{signal,cache:'no-store'}))
  if(!data.note||data.note.id!==data.resolvedId||!Array.isArray(data.versions)||!Array.isArray(data.attachments)||!Array.isArray(data.references)||typeof data.strict!=='boolean'||typeof data.agentReadable!=='boolean'||typeof data.shareEligible!=='boolean')throw Error('资料记录不一致，请重新读取。')
  return data
}
export async function searchLibrary(path:string,search:string,scopeId:string|undefined,signal?:AbortSignal,token?:string,kind:'all'|'personal'|'ai'='all',offset=0){
 const result=await checked<LibrarySearch>(await fetch(root+'/search',{method:'POST',headers:{'Content-Type':'application/json',...(token?{'X-Session':token}:{})},body:JSON.stringify({path,query:search,...(scopeId?{scopeId}:{}),kind,offset,limit:100}),signal,cache:'no-store'}))
 if(!Array.isArray(result.results)||!Number.isFinite(result.omitted))throw Error('检索结果格式不一致。')
 return result
}
export async function readLibraryVersion(path:string,noteId:string,version:string,signal?:AbortSignal){
 const result=await checked<LibraryNote|{note:LibraryNote}>(await fetch(endpoint(noteId)+'/version/'+encodeURIComponent(version)+query(path),{signal,cache:'no-store'}))
 const note='note' in result?result.note:result
 if(note.id!==noteId||note.expected_version!==version)throw Error('历史版本不匹配，请重试。')
 return note
}
export async function restoreLibraryVersion(path:string,noteId:string,version:string,expectedVersion:string,token:string,key:string){
 const result=await checked<LibraryNote|{note:LibraryNote}>(await fetch(endpoint(noteId)+'/restore',{method:'POST',headers:{'Content-Type':'application/json','X-Session':token,'Idempotency-Key':key},body:JSON.stringify({path,version,expectedVersion})}))
 const note='note' in result?result.note:result
 if(note.id!==noteId||typeof note.expected_version!=='string')throw Error('恢复回执与笔记不一致，请刷新。')
 return note
}
export function readerAttachments(path:string,detail:LibraryDetail|undefined){
 return (detail?.attachments??[]).map(item=>({id:item.id,source:item.source,name:item.source,size:item.size,digest:item.digest,mediaType:item.mediaType,href:endpoint(detail!.resolvedId)+'/attachment/'+encodeURIComponent(item.id)+query(path)}))
}

/** Trigger only an explicit user attachment click, and only on the validated
 * same-origin library download path supplied by our own scoped client. */
export function downloadLocalAttachment(item:{href?:string;name?:string;source:string}){
 if(!item.href)return
 const url=new URL(item.href,window.location.origin)
 if(url.origin!==window.location.origin||!url.pathname.startsWith(root+'/note/')||!url.pathname.includes('/attachment/'))return
 const anchor=document.createElement('a');anchor.href=url.href;anchor.download=item.name??item.source;anchor.rel='noopener';document.body.append(anchor);anchor.click();anchor.remove()
}

export type ReaderMatch={offset:number;length:number}
/** Backend offsets are Unicode code points, not UTF-16 code units. Never apply
 * an old hit to another note/version or an out-of-range offset. */
export function matchForReader(hit:LibraryHit|undefined,note:Pick<LibraryNote,'id'|'expected_version'|'body'>|undefined):ReaderMatch|undefined{
 if(!hit||!note||hit.noteId!==note.id||hit.version!==note.expected_version||hit.matchField!=='body'||!Number.isInteger(hit.matchOffset)||!Number.isInteger(hit.matchLength)||!Number.isInteger(hit.excerptOffset))return
 const offset=hit.matchOffset!,length=hit.matchLength!,start=hit.excerptOffset!,raw=Array.from(note.body),excerpt=Array.from(hit.excerpt)
 if(offset<0||length<1||offset+length>raw.length||start<0||offset<start||offset>=start+excerpt.length||start+excerpt.length>raw.length)return
 if(raw.slice(start,start+excerpt.length).join('')!==hit.excerpt)return
 return {offset,length}
}
