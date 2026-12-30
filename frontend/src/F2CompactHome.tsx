import {useEffect,useLayoutEffect,useRef,useState} from 'react'
import type {V2RWorkbenchProps} from './V2RWorkbench'
import {activeWorkbenchBodies} from './V2RActiveCelestials'
import {compactCatalogHref} from './F2KnownNote'
import './f2-compact-home.css'

type Props=V2RWorkbenchProps & {workspaceId:string}
type Row={id:string;name:string;planetId?:string;plotId?:string}
type Step={number:number;name:string;knowledgeId?:string}
type Summary={revision:string;asOf:string;knowledge:number;stages:number[];uncertain:number;due?:number;
  routeCount?:number;routes:{id:string;label:string;steps:Step[];stepCount:number}[];nodes:Row[];edges:{id:string;a:string;b:string;kind:string}[];next?:string;kind:'nodes'|'edges'}
const obj=(v:unknown):v is Record<string,unknown>=>!!v&&typeof v==='object'&&!Array.isArray(v)
const id=(v:unknown):v is string=>typeof v==='string'&&v.length>0&&v.length<=1024
const num=(v:unknown):v is number=>Number.isSafeInteger(v)&&Number(v)>=0
const arr=(v:unknown,max:number):v is unknown[]=>Array.isArray(v)&&v.length<=max
function unpack(v:unknown,workspace:string,profile:string|null,scope:string):Summary {
  const bad=():never=>{throw Error('summary mismatch')}
  if(!obj(v)||v.status!=='ready'||v.workspaceId!==workspace||v.profileInstanceId!==profile||v.scopeId!==scope||!id(v.snapshotRevision)||!id(v.asOf)||!obj(v.sections)||v.sections.macro!=='ready'||!obj(v.counts)||!obj(v.macro))return bad()
  const c=v.counts,m=v.macro,s=v.sections
  if(!num(c.knowledge)||!num(c.uncertain)||!arr(c.stageCounts,5)||c.stageCounts.length!==5||!c.stageCounts.every(num)||!arr(m.nodes,256)||!arr(m.edges,128)||!['nodes','edges'].includes(String(m.kind))||!(m.nextPageToken===null||id(m.nextPageToken)))return bad()
  const nodes=m.nodes.map(n=>{if(!obj(n)||!id(n.id)||typeof n.name!=='string')return bad();return {id:n.id,name:n.name,planetId:id(n.planetId)?n.planetId:undefined,plotId:id(n.plotId)?n.plotId:undefined}})
  const nodeIds=new Set(nodes.map(n=>n.id));if(nodeIds.size!==nodes.length)return bad()
  const edges=m.edges.map(e=>{if(!obj(e)||!id(e.id)||!id(e.node)||!id(e.target)||!id(e.kind)||!nodeIds.has(e.node)||!nodeIds.has(e.target))return bad();return {id:e.id,a:e.node,b:e.target,kind:e.kind}})
  let due:number|undefined;let routeCount:number|undefined;let routes:Summary['routes']=[]
  if(scope==='universe'&&s.learning==='ready'){if(!obj(v.learning)||!num(v.learning.reviewDueCount))return bad();due=v.learning.reviewDueCount}
  if(scope==='universe'&&s.routes==='ready'){
    if(!num(v.routeCount)||!arr(v.routes,5))return bad()
    routeCount=v.routeCount
    routes=v.routes.map(r=>{if(!obj(r)||!id(r.id)||typeof r.scope!=='string'||!num(r.stepCount)||!arr(r.steps,5))return bad()
      return {id:r.id,label:r.scope,stepCount:r.stepCount,steps:r.steps.map(k=>{
        if(!obj(k)||!num(k.number)||typeof k.name!=='string')return bad()
        // Only formal assessment identifiers become actions. Ignore note IDs, paths and all server-provided links.
        return {name:k.name,number:k.number,knowledgeId:id(k.knowledgeId)?k.knowledgeId:undefined}
      })}})
  }
  return {revision:v.snapshotRevision,asOf:v.asOf,knowledge:c.knowledge,stages:c.stageCounts,uncertain:c.uncertain,
    due,routeCount,routes,nodes,edges,next:m.nextPageToken||undefined,kind:m.kind as 'nodes'|'edges'}
}
export function compactHref(workspaceId:string,profile?:string|null){
  return '/?'+new URLSearchParams({view:'compact',summaryWorkspace:workspaceId,summaryProfile:profile??''})
}
type State={kind:'loading'|'building'|'expired'|'denied'|'error'|'stale'|'paused'}|{kind:'ready';data:Summary}
export function F2CompactHome(props:Props){
  const [scope,setScope]=useState('universe'),[revision,bump]=useState(0),[paused,pause]=useState(Boolean(document.hidden))
  const tokenGeneration=useRef({token:props.token,n:0})
  if(tokenGeneration.current.token!==props.token)tokenGeneration.current={token:props.token,n:tokenGeneration.current.n+1}
  useEffect(()=>{
    const invalidate=()=>bump(n=>n+1),visibility=()=>{pause(document.hidden);invalidate()}
    const lost=()=>{pause(true);invalidate()},returned=()=>{pause(document.hidden);invalidate()}
    window.addEventListener('memory-change',invalidate);document.addEventListener('visibilitychange',visibility)
    window.addEventListener('blur',lost);window.addEventListener('focus',returned)
    window.addEventListener('pagehide',lost);window.addEventListener('pageshow',returned)
    return ()=>{window.removeEventListener('memory-change',invalidate);document.removeEventListener('visibilitychange',visibility)
      window.removeEventListener('blur',lost);window.removeEventListener('focus',returned)
      window.removeEventListener('pagehide',lost);window.removeEventListener('pageshow',returned)}
  },[])
  const key=JSON.stringify([props.workspace.path,props.workspaceId,props.profileInstanceId??null,tokenGeneration.current.n,
    props.compactPolicyRevision,props.notesRevision,props.dashboardRevision,paused,!!props.compactSuspended,scope,revision])
  return <Home key={key} {...props} scope={scope} selectScope={setScope} paused={paused||!!props.compactSuspended}/>
}
function Home(p:Props & {scope:string;selectScope:(v:string)=>void;paused:boolean}){
  const {workspace,workspaceId,profileInstanceId,token,scope,paused}=p
  const [state,set]=useState<State>({kind:paused?'paused':'loading'})
  const [req,request]=useState<{page?:string;revision?:string}>({})
  const active=useRef<AbortController|null>(null),timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined)
  const cancel=()=>{active.current?.abort();clearTimeout(timer.current)}
  const start=(page?:string,revision?:string)=>{cancel();set({kind:'loading'});request({page,revision})}
  useLayoutEffect(()=>{
    if(paused||document.hidden||!token)return
    const c=new AbortController();active.current=c;let tries=0
    const live=()=>active.current===c&&!c.signal.aborted&&!document.hidden
    const params=new URLSearchParams({path:workspace.path,workspaceId,scopeId:scope})
    if(profileInstanceId!=null)params.set('profileInstanceId',profileInstanceId)
    if(req.page)params.set('pageToken',req.page)
    const deadline=Date.now()+180000
    async function load(){
      if(!live())return
      try{const r=await fetch('/api/v2/workbench/summary?'+params,{headers:{'X-Session':token},cache:'no-store',signal:c.signal})
        if(!live())return
        if(r.status===202){
          const v=await r.json();if(!live())return
          if(!obj(v)||v.status!=='building')throw Error()
          if(req.page){set({kind:'stale'});return}
          if(Date.now()>=deadline){set({kind:'expired'});return}
          set({kind:'building'});timer.current=setTimeout(()=>void load(),Math.min(8000,Math.max(1000,Number(r.headers.get('Retry-After'))*1000||0,1000*2**Math.min(tries++,3))));return
        }
        if(!r.ok){set({kind:r.status===401||r.status===403?'denied':r.status===409?'stale':'error'});return}
        const d=unpack(await r.json(),workspaceId,profileInstanceId??null,scope)
        if(!live())return
        if(req.revision&&req.revision!==d.revision){set({kind:'stale'});return}
        set({kind:'ready',data:d})
        // No saved content or background polling. Retire displayed values even when external changes emit no browser event.
        timer.current=setTimeout(()=>{if(live())set({kind:'expired'})},30000)
      }catch{if(live())set({kind:'error'})}
    }
    void load();return ()=>{c.abort();clearTimeout(timer.current)}
  },[workspace.path,workspaceId,profileInstanceId,token,scope,paused,req])
  const data=state.kind==='ready'?state.data:undefined
  const t=(zh:string,en:string)=>p.language==='en'?en:zh
  const message={loading:t('正在读取本机摘要…','Reading local overview…'),building:t('正在整理知识索引。可以先复习或查找知识。','Preparing the index. You can still review or search.'),denied:t('当前权限不允许查看这个范围。','You do not have access to this scope.'),error:t('轻量摘要暂不可用。可重试或返回完整工作台。','Overview unavailable. Retry or open the full workbench.'),stale:t('范围或版本已变更，请重新读取。','Scope or version changed. Reload the overview.'),expired:t('请重新读取最新状态。','Refresh to see the current state.'),paused:t('摘要已收起。','Overview hidden.'),ready:t('已按当前范围读取。','Current scope loaded.')}[state.kind]
  const label=new Map(data?.nodes.map(n=>[n.id,n.name]))
  const stageNames=[t('待建','Planned'),t('框架','Frame'),t('主体','Structure'),t('落成','Complete'),t('升级','Upgraded')]
  return <main className="v2rw f2-compact" data-v2r-workbench data-workbench-section="workbench" aria-label={t('轻量工作台','Compact workbench')}>
    <div className="v2rw-shell">
      <header className="v2rw-top"><div className="v2rw-brand"><span className="v2rw-wordmark">知穹 · COGNISPHERE</span><h1>{t('我的知识宇宙','My knowledge universe')}</h1><p>{workspace.name}</p></div>
        <nav className="v2rw-row"><a href="/">{t('完整工作台','Full workbench')}</a>{p.onOpenGuide&&<button onClick={p.onOpenGuide}>{t('AI 向导','AI guide')}</button>}</nav>
      </header>
      <section className="v2rw-card"><div className="v2rw-kicker">TODAY</div><h2>{t('今天先做什么？','What’s next?')}</h2>
        <p>{data?.due!==undefined?(data.due?t('有 '+data.due+' 项复习待核验。',data.due+' reviews are due.'):t('当前没有到期复习。','No reviews are due.')):t('进入复习队列，或单独查找某个知识点。','Open your review queue or find a specific concept.')}</p>
        <div className="v2rw-row">{p.onOpenAssessment&&<button className="v2rw-primary" onClick={()=>p.onOpenAssessment?.({reviewQueue:true})}>{t('今日复习','Review today')}</button>}
        <a href={compactCatalogHref(workspaceId,profileInstanceId)}>{t('查找知识','Find knowledge')}</a>
        {p.onOpenToday&&<button onClick={p.onOpenToday}>{t('学习计划','Study plan')}</button>}</div>
      </section>
      <section className="v2rw-card"><div className="v2rw-kicker">KNOWLEDGE MAP</div><h2>{t('建设进展','Construction progress')}</h2>
      <div className="v2rw-row"><label>{t('摘要范围','Scope')} <select value={scope} onChange={e=>{cancel();p.selectScope(e.target.value)}}>
        <option value="universe">{t('全宇宙','Universe')}</option>
        {data?activeWorkbenchBodies(p.bodies).filter(b=>b.kind==='星系'||b.celestial==='行星'||p.bodies.some(a=>a.id===b.parent&&a.kind==='星系')).map(b=><option key={b.id} value={b.id}>{b.name}</option>):scope!=='universe'&&<option value={scope}>{t('所选范围','Selected scope')}</option>}
      </select></label><button disabled={paused} onClick={()=>start()}>{t('重新读取','Refresh')}</button>
      {state.kind==='building'&&<button onClick={()=>{cancel();set({kind:'expired'})}}>{t('停止等待','Stop waiting')}</button>}</div>
      <p role="status">{message}</p>
      {data&&<><p>{t('已收录 '+data.knowledge+' 个知识点。',data.knowledge+' knowledge items.')} {data.uncertain>0&&t(data.uncertain+' 项待补证。',data.uncertain+' need evidence.')}</p>
        <ul className="f2-stages">{data.stages.map((n,i)=><li key={i}>{stageNames[i]} <meter aria-label={stageNames[i]} min={0} max={Math.max(1,data.knowledge)} value={n}/> <strong>{n}</strong></li>)}</ul>
        <details><summary>{t('浏览本页知识与关系','Browse this page of knowledge and relations')}</summary>
        {data.kind==='nodes'?<ul>{data.nodes.map(n=><li key={n.id}>{n.name}{n.planetId&&n.plotId&&p.onOpenPlot&&<button onClick={()=>p.onOpenPlot?.(n.planetId!,n.plotId!)}>{t('星图定位','Locate in map')}</button>}</li>)}</ul>:
          <ul>{data.edges.map(e=><li key={e.id}>{label.get(e.a)} → {e.kind} → {label.get(e.b)}</li>)}</ul>}
        {data.next&&<button onClick={()=>start(data.next,data.revision)}>{t('下一页','Next page')}</button>}{req.page&&<button onClick={()=>start()}>{t('回到第一页','First page')}</button>}</details></>}
      </section>
      {data&&scope==='universe'&&<section className="v2rw-card"><div className="v2rw-kicker">ASSESSMENT ROUTES</div><h2>{t('学习路线与核验','Routes and assessments')}</h2>
        {data.routeCount===undefined?<p>{t('路线暂不可用。','Routes unavailable.')}</p>:!data.routeCount?<p>{t('还没有保存的路线。','No saved routes.')}</p>:<>
        {data.routes.map(r=><article key={r.id}><h3>{r.label}</h3><ol>{r.steps.map(k=><li key={k.number} value={k.number}>{k.name} {k.knowledgeId&&p.onOpenAssessment&&<button onClick={()=>p.onOpenAssessment?.({goalId:r.id,knowledgeId:k.knowledgeId})}>{t('查看核验','View assessment')}</button>}</li>)}</ol>
          {r.stepCount>r.steps.length&&<small>{t('完整路线请进入学习计划。','Open the plan for the full route.')}</small>}</article>)}
          {data.routeCount>data.routes.length&&<p>{t('仅显示前五条路线。','Showing the first five routes.')}</p>}</>}</section>}
    </div></main>
}
