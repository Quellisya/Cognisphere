import {useEffect,useRef,useState} from 'react'
import {V2RNoteReader} from './V2RNoteReader'
import {downloadLocalAttachment,readLibraryNote,readLibraryVersion,readerAttachments,type LibraryDetail,type LibraryNote,type ReaderMatch} from './V2RLibraryClient'

export type C3EvidenceSource={version:string;offset:number;length:number;excerpt?:string}
export function matchForEvidence(source:C3EvidenceSource|undefined,note:LibraryNote|undefined):ReaderMatch|undefined{
 if(!source||!note||source.version!==note.expected_version||!Number.isSafeInteger(source.offset)||!Number.isSafeInteger(source.length)||source.offset<0||source.length<1)return
 const raw=Array.from(note.body),end=source.offset+source.length
 if(end>raw.length||source.excerpt!==undefined&&raw.slice(source.offset,end).join('')!==source.excerpt)return
 return {offset:source.offset,length:source.length}
}
type Loaded={note:LibraryNote;detail:LibraryDetail;historical:boolean}
export function C3EvidenceReader({path,noteId,source,workspaceId}:{path:string;noteId:string;source?:C3EvidenceSource;workspaceId?:string}){
 const [loaded,setLoaded]=useState<Loaded>(),[error,setError]=useState(''),[retry,refresh]=useState(0)
 const heading=useRef<HTMLHeadingElement>(null),requestVersion=source?.version
 useEffect(()=>{
  const controller=new AbortController()
  setLoaded(undefined);setError('')
  void readLibraryNote(path,noteId,controller.signal).then(async detail=>{
   if(detail.resolvedId!==noteId)throw Error('原始依据身份已变化，没有用其他笔记替换。')
   const historical=!!requestVersion&&detail.note.expected_version!==requestVersion
   let note=detail.note
   if(historical){
    try{note=await readLibraryVersion(path,noteId,requestVersion!,controller.signal)}
    catch{throw Error('证据引用的历史版本不可读；没有用当前笔记替换原始依据。')}
   }
   if(!controller.signal.aborted)setLoaded({note,detail,historical})
  }).catch(e=>{if(!controller.signal.aborted)setError(e instanceof Error?e.message:'无法读取原始依据。')})
  return()=>controller.abort()
 },[path,noteId,requestVersion,retry])
 useEffect(()=>{heading.current?.focus({preventScroll:true})},[loaded?.note.id,error])
 const match=matchForEvidence(source,loaded?.note)
 return <article className="cg-c3-source-reader" aria-label="原始依据阅读" data-testid="v2r-c3-evidence-reader" data-note-id={noteId}>
  <h3 tabIndex={-1} ref={heading}>原始依据 · 只读</h3>
  {!loaded?<p role={error?'alert':'status'}>{error||'正在核对源笔记及版本…'}{error&&<button type="button" onClick={()=>refresh(n=>n+1)}>重试读取</button>}</p>:<>
   <p>笔记 ID · <code>{loaded.note.id}</code></p>
   <p>原文版本 · <code>{loaded.note.expected_version}</code></p>
   {loaded.historical&&<p role="status">正在查看证据引用的历史原文，仅供核对，未恢复或改写当前笔记。</p>}
   {source&&!match&&<p role="alert">原文已按证据指定版本读取，但片段位置无法核对，未标记。</p>}
   <V2RNoteReader key={loaded.note.expected_version} note={loaded.note} workspaceId={workspaceId}
    privacy={loaded.detail} match={match} attachments={loaded.historical?[]:readerAttachments(path,loaded.detail)} onAttachment={downloadLocalAttachment}/>
  </>}
 </article>
}
