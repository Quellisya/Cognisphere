import {stableNoteHref} from './StableNoteLink'
import {knownNoteHref} from './F2KnownNote'
import {F2ManagedIndexPanel} from './F2ManagedIndexPanel'
import './f2-title-lookup.css'
import {useEffect,useRef,useState} from 'react'

type Hit={id:string;noteId:string;knowledgeId:string|null;title:string;version:string}
type Request={mode:'title'|'knowledge'|'note';query:string;cursor?:string}
type Props={path:string;token:string;workspaceId:string;name:string;directRead?:boolean;profileInstanceId?:string|null;managedAvailable?:boolean;bulkAvailable?:boolean;publishAvailable?:boolean;activationEpoch?:number;policyRevision?:number;suspended?:boolean;language?:'zh-CN'|'en'}
type Page={items:Hit[];cursor:string|null;revision:string}
function hit(v:unknown):v is Hit {
  if(!v||typeof v!=='object')return false
  const h=v as Hit
  return typeof h.id==='string'&&!!h.id&&typeof h.noteId==='string'&&!!h.noteId&&typeof h.title==='string'&&typeof h.version==='string'&&(h.knowledgeId===null||typeof h.knowledgeId==='string')
}
function page(v:unknown):v is Page {
  if(!v||typeof v!=='object')return false
  const p=v as Page
  return typeof p.revision==='string'&&!!p.revision&&Array.isArray(p.items)&&p.items.length<=20&&p.items.every(hit)&&(p.cursor===null||typeof p.cursor==='string')
}

export function F2TitleLookup(props:Props){
  // Remount on a replaced session without placing the credential in a DOM key or URL.
  const epoch=useRef({token:props.token,serial:0})
  if(epoch.current.token!==props.token)epoch.current={token:props.token,serial:epoch.current.serial+1}
  return <LookupMode key={JSON.stringify([props.path,props.workspaceId,props.profileInstanceId??null,props.activationEpoch,props.policyRevision,props.bulkAvailable,props.publishAvailable,epoch.current.serial])} {...props}/>
}
function LookupMode(p:Props){
  const [managed,choose]=useState(false)
  if(managed&&p.managedAvailable)return <F2ManagedIndexPanel {...p} onBack={()=>choose(false)}/>
  return <TitleDirectory {...p} onManaged={p.managedAvailable?()=>choose(true):undefined}/>
}
function TitleDirectory({path,token,workspaceId,name,directRead,profileInstanceId,onManaged,language}:Props&{onManaged?:()=>void}){
  const en=language==='en',t=(zh:string,eng:string)=>en?eng:zh

  const [query,setQuery]=useState(''),[items,setItems]=useState<Hit[]>([]),[next,setNext]=useState<string|null>(null)
  const [status,setStatus]=useState(''),[busy,setBusy]=useState(false),[restart,setRestart]=useState(false)
  const [located,setLocated]=useState<Hit|null>(null)
  const active=useRef<AbortController|null>(null),timer=useRef<number|undefined>(undefined)
  useEffect(()=>()=>{active.current?.abort();window.clearTimeout(timer.current)},[])
  function clear(){setItems([]);setNext(null);setLocated(null);setRestart(false)}
  function stop(){active.current?.abort();active.current=null;window.clearTimeout(timer.current);setBusy(false);clear()}
  useEffect(()=>{
    function hide(){if(document.visibilityState==='hidden'){active.current?.abort();window.clearTimeout(timer.current);setBusy(false);setItems([]);setNext(null);setLocated(null);setRestart(false);setStatus(t("返回后请重新检索当前目录。","Search this directory again after returning."))}}
    document.addEventListener('visibilitychange',hide)
    return ()=>document.removeEventListener('visibilitychange',hide)
  },[])
  async function run(request:Request){
    stop();const ctl=new AbortController();active.current=ctl
    setBusy(true);setStatus(t("检索中…","Searching\u2026"))
    const started=Date.now()
    async function send(body:Request){
      try{
        const r=await fetch('/api/v2/retrieve',{method:'POST',cache:'no-store',signal:ctl.signal,
          headers:{'Content-Type':'application/json','X-Workspace':encodeURIComponent(path),'X-Session':token},
          body:JSON.stringify({...body,path,limit:20,refresh:false})})
        if(ctl.signal.aborted)return
        if(r.status===202){
          const data=await r.json()
          if(ctl.signal.aborted)return
          if(data?.state!=='indexing')throw Error()
          if(body.cursor){setStatus(t("目录正在更新，旧分页已清除。","Directory updating; old paging cleared."));setRestart(true);setBusy(false);return}
          if(Date.now()-started>180000){setBusy(false);setStatus(t("索引仍在准备。稍后重新检索即可，无需重复建库。","Index still preparing. Search later; no rebuild needed."));return}
          setStatus(t("正在准备标题索引，仍可使用其他功能。","Preparing the title index; other functions remain available."))
          const ms=Number(data.retryAfterMs)||(Number(r.headers.get('Retry-After'))*1000)||1500
          timer.current=window.setTimeout(()=>void send(body),Math.min(5000,Math.max(500,ms)));return
        }
        if(!r.ok){
          setStatus(r.status===409?t("目录或权限已变化，请从第一页重新检索。","Directory or permission changed; start from the first page."):r.status===403||r.status===404?t("知识不存在或当前不可查看。","Knowledge unavailable in the current scope."):t("标题索引暂不可用，请稍后再试。","Title index unavailable; try again later."))
          setRestart(r.status===409);setBusy(false);return
        }
        const data=await r.json()
        if(ctl.signal.aborted)return
        if(!page(data))throw Error()
        if(body.mode==='title'){
          setItems(data.items);setNext(data.cursor);setStatus(data.items.length?t('本页 ','This page: ')+data.items.length+t(' 项',' items'):data.cursor?t("本页没有可显示的标题","No visible titles on this page"):t("没有匹配的标题","No matching titles"))
        }else{
          const h=data.items[0]
          if(data.items.length!==1||!h||(body.mode==='knowledge'&&h.knowledgeId!==body.query))throw Error()
          setLocated(h);setStatus(t("已定位至当前可访问的记录","Located the currently accessible record"))
        }
        setBusy(false)
      }catch{if(!ctl.signal.aborted){clear();setStatus(t("标题索引暂不可用，请稍后再试。","Title index unavailable; try again later."));setBusy(false)}}
    }
    await send(request)
  }
  function first(){if(query.trim())void run({mode:'title',query:query.trim()})}
  return <main className="v2rw-f2-page" aria-label={t('轻量标题目录','Title directory')}>
    <header><a href={directRead?('/?'+new URLSearchParams({view:'compact',summaryWorkspace:workspaceId,summaryProfile:profileInstanceId??''})):'/'}>{t('返回工作台','Back to workbench')}</a><h1>{t('按标题快速定位','Find by title')}</h1><p>{name} · {t('每页最多 20 项。检索原文、别名或来源请使用工作台原有搜索。','Up to 20 items per page. Use the existing workbench search for source text, aliases or sources.')}</p>
      {onManaged&&<div className="f2-managed-entry"><p>{t('当前检索原始 Markdown（默认）。','Searching original Markdown (default).')}</p><button type="button" onClick={onManaged}>{t('本机受管快照（可选）','Managed local snapshots (optional)')}</button></div>}
    </header>
    <form role="search" aria-label={t('按标题前缀检索','Search by title prefix')} onSubmit={e=>{e.preventDefault();first()}}>
      <label>{t('标题开头','Title prefix')}<input type="search" maxLength={240} value={query} onChange={e=>{stop();setQuery(e.target.value);setStatus('')}}/></label>
      <button type="submit" disabled={!query.trim()||busy}>{t('查标题','Search titles')}</button>
    </form>
    <p role="status" aria-live="polite">{status}</p>
    {busy&&<button type="button" onClick={()=>{stop();setStatus(t("已停止等待","Waiting stopped"))}}>{t("停止等待","Stop waiting")}</button>}
    {restart&&<button type="button" onClick={first}>{t("回到第一页","Back to first page")}</button>}
    {!!items.length&&<ul>{items.map(h=>{
      const label=(h.title||t('未命名','Untitled'))+(items.some(other=>other.id!==h.id&&other.title===h.title)?'（'+h.id+'）':'')
      const directHref=directRead?knownNoteHref(workspaceId,profileInstanceId,h.noteId):undefined
      return <li key={h.id}>{directRead?(directHref?<a className="f2-direct-record" href={directHref}>{label} · {t("查看记录","View record")}</a>:<span>{label} · {t("记录标识不可验证","Record ID cannot be verified")}</span>):
        <button type="button" onClick={()=>void run({mode:h.knowledgeId?'knowledge':'note',query:h.knowledgeId||h.noteId})}>{label} · {t(h.knowledgeId?'知识定位':'笔记定位',h.knowledgeId?'Locate knowledge':'Locate note')}</button>}</li>
    })}</ul>}
    {next&&<button type="button" onClick={()=>void run({mode:'title',query:query.trim(),cursor:next})}>{t('下一页','Next page')}</button>}
    {located&&<div><strong>{located.title}</strong> {stableNoteHref(workspaceId,located.noteId)&&<a href={stableNoteHref(workspaceId,located.noteId)}>{t("查看记录","View record")}</a>}</div>}
  </main>
}
