import {useEffect,useLayoutEffect,useRef,useState} from 'react'
import {stableNoteHref,validNoteId} from './StableNoteLink'
import {V2RNoteReader,type ReaderNote} from './V2RNoteReader'
import './f2-title-lookup.css'

export const canonicalKnownId=(v:unknown):v is string=>typeof v==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v)
export function knownNoteHref(workspaceId:string,profile:string|null|undefined,id:string){
  if(!validNoteId(workspaceId)||!canonicalKnownId(id))return undefined
  return '/?'+new URLSearchParams({view:'known-note',summaryWorkspace:workspaceId,summaryProfile:profile??'',knownNote:id})
}
export function compactCatalogHref(workspaceId:string,profile?:string|null){
  return '/?'+new URLSearchParams({view:'title-index',catalogWorkspace:workspaceId,compactCatalog:'1',catalogProfile:profile??''})
}
const object=(v:unknown):v is Record<string,unknown>=>!!v&&typeof v==='object'&&!Array.isArray(v)
function unpack(v:unknown,id:string):ReaderNote{
  if(!object(v)||v.requestedId!==id||v.resolvedId!==id||v.snapshotRevision!==null||v.sourceState!=='verified-direct'||
    !(v.plotId===null||typeof v.plotId==='string'&&v.plotId.startsWith('plot:')&&validNoteId(v.plotId.slice(5)))||!object(v.note))throw Error()
  const n=v.note
  if(n.id!==id||typeof n.body!=='string'||typeof n.source!=='string'||typeof n.expected_version!=='string'||
    !/^[0-9a-f]{64}$/.test(n.expected_version)||n.body.length+n.source.length>256*1024)throw Error()
  if(n.metadata!==undefined&&(!object(n.metadata)||n.metadata.kind!=='ai'||n.metadata.origin!=='guide-reply'))throw Error()
  // Project only native immutable fields; ignore server links, paths, attachments,
  // metadata beyond the two verified classification tags, and any action hints.
  return {id,body:n.body,source:n.source,expected_version:n.expected_version,
    ...(n.metadata===undefined?{}:{metadata:{kind:'ai',origin:'guide-reply'}})}
}
type Props={path:string;token:string;workspaceId:string;profileInstanceId?:string|null;noteId:string;language?:'zh-CN'|'en';
  suspended?:boolean;policyRevision?:number;notesRevision?:number;dashboardRevision?:number}
type Status='loading'|'building'|'denied'|'changed'|'unavailable'|'paused'|'expired'
type State={kind:Status}|{kind:'ready';note:ReaderNote}

export function F2KnownNote(props:Props){
  const epoch=useRef({token:props.token,serial:0})
  if(epoch.current.token!==props.token)epoch.current={token:props.token,serial:epoch.current.serial+1}
  const [revision,bump]=useState(0),[paused,pause]=useState(Boolean(document.hidden))
  useEffect(()=>{
    const invalidate=()=>bump(n=>n+1),lost=()=>{pause(true);invalidate()},returned=()=>{pause(document.hidden);invalidate()}
    window.addEventListener('blur',lost);window.addEventListener('focus',returned)
    window.addEventListener('pagehide',lost);window.addEventListener('pageshow',returned)
    window.addEventListener('memory-change',invalidate);document.addEventListener('visibilitychange',returned)
    return()=>{window.removeEventListener('blur',lost);window.removeEventListener('focus',returned)
      window.removeEventListener('pagehide',lost);window.removeEventListener('pageshow',returned)
      window.removeEventListener('memory-change',invalidate);document.removeEventListener('visibilitychange',returned)}
  },[])
  const key=JSON.stringify([props.path,props.workspaceId,props.profileInstanceId??null,props.noteId,epoch.current.serial,
    props.policyRevision,props.notesRevision,props.dashboardRevision,!!props.suspended,paused,revision])
  return <Reader key={key} {...props} paused={paused||!!props.suspended}/>
}
function Reader(p:Props&{paused:boolean}){
  const [attempt,retry]=useState(0),[state,setState]=useState<State>({kind:p.paused?'paused':'loading'})
  useLayoutEffect(()=>{
    if(p.paused||document.hidden)return
    let timer:ReturnType<typeof setTimeout>|undefined
    const ctl=new AbortController()
    const live=()=>!ctl.signal.aborted&&!document.hidden
    setState({kind:'loading'})
    const q=new URLSearchParams({path:p.path,workspaceId:p.workspaceId,noteId:p.noteId})
    if(p.profileInstanceId!=null)q.set('profileInstanceId',p.profileInstanceId)
    async function load(){
      try{
        const response=await fetch('/api/v2/workbench/known-note?'+q,{headers:{'X-Session':p.token},cache:'no-store',signal:ctl.signal})
        if(!live())return
        if(response.status===202){const v=await response.json();if(!live())return;if(!object(v)||v.status!=='building')throw Error();setState({kind:'building'});return}
        if(!response.ok){setState({kind:response.status===401||response.status===403||response.status===404?'denied':response.status===409?'changed':'unavailable'});return}
        const note=unpack(await response.json(),p.noteId)
        if(!live())return
        setState({kind:'ready',note})
        timer=setTimeout(()=>{if(live())setState({kind:'expired'})},30000)
      }catch{if(live())setState({kind:'unavailable'})}
    }
    void load()
    return()=>{ctl.abort();clearTimeout(timer)}
  },[attempt,p.paused])
  const t=(zh:string,en:string)=>p.language==='en'?en:zh
  const note=state.kind==='ready'?state.note:undefined
  const message={loading:t('正在独立读取当前记录…','Reading current record…'),building:t('记录仍在准备，请稍后重新读取。','Record is preparing. Retry shortly.'),
    denied:t('记录不存在或当前权限不允许查看。','Record unavailable or access denied.'),changed:t('工作区、权限或记录已变化。请重新读取。','Workspace, permissions or record changed. Retry.'),
    unavailable:t('暂无法核实记录，不显示旧内容。','Unable to verify the record. No previous content is shown.'),paused:t('读取已收起。','Reader hidden.'),
    expired:t('请重新读取最新版本。','Reload the current version.'),ready:t('已核实当前记录 · 只读','Current record verified · read only')}[state.kind]
  return <main className="v2rw-f2-page" aria-label={t('轻量记录阅读','Compact record reader')}>
    <header><a href={compactCatalogHref(p.workspaceId,p.profileInstanceId)}>{t('返回知识查找','Back to knowledge search')}</a><h1>{t('记录阅读','Record reader')}</h1>
      <p>{t('独立读取原记录，不创建成果或变更学习路线。','Reads only the selected record, without changing learning outcomes or routes.')}</p></header>
    <p role="status">{message}</p>
    {!p.paused&&state.kind!=='loading'&&<button onClick={()=>{setState({kind:'loading'});retry(n=>n+1)}}>{t('重新读取','Reload')}</button>}
    {note&&<><V2RNoteReader note={note} workspaceId={p.workspaceId} language={p.language}/>
      <p><a href={stableNoteHref(p.workspaceId,p.noteId)}>{t('打开完整档案','Open full archive')}</a> · {t('编辑、历史及附件在完整档案中处理。','Use the full archive for editing, history and attachments.')}</p></>}
  </main>
}
