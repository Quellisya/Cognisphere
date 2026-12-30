import {useEffect,useMemo,useState,type ReactNode} from 'react'
import {readNavigation,type NavigationSnapshot} from './V2RNavigationClient'
import type {KnowledgePlot} from './V2RSurfaceClient'

type ScheduledTask={title:string;goal:string;day:string;minutes:number;done:boolean}
type PlannerData={tasks:ScheduledTask[]}
type ReviewData={dueCount:number}
type ReadState<T>={state:'loading'|'unavailable'}|{state:'ready';data:T}
const loading={state:'loading'} as const
const unavailable={state:'unavailable'} as const
export const localDay=(day=new Date())=>new Date(day.getTime()-day.getTimezoneOffset()*60000).toISOString().slice(0,10)

/** The actual surface records are unique formal knowledge IDs. References are never counted again.
 * Missing/contradictory state is kept separate instead of upgrading a building by assumption. */
function growthModel(plots:readonly KnowledgePlot[],planetIds?:ReadonlySet<string>){
  const groups=new Map<string,KnowledgePlot[]>(), plotIds=new Set<string>(), districts=new Set<string>()
  for(const plot of plots){
    if(planetIds&&!planetIds.has(plot.planetId))continue
    if(!plot.knowledgeId||!plot.id)continue
    plotIds.add(plot.id)
    if(plot.districtId)districts.add(plot.planetId+'\0'+plot.districtId)
    const group=groups.get(plot.knowledgeId)
    if(group)group.push(plot);else groups.set(plot.knowledgeId,[plot])
  }
  const pending:KnowledgePlot[]=[],construction:KnowledgePlot[]=[],uncertain:KnowledgePlot[]=[],completed:KnowledgePlot[]=[]
  const stageCounts=[0,0,0,0,0],stageRuleDefined=plots.some(p=>(!planetIds||planetIds.has(p.planetId))&&!!p.stageRuleVersion)
  const evidence=new Set<string>()
  let missingEvidence=false
  for(const group of groups.values()){
    const first=group[0]
    if(group.some(p=>p.sourceMissing||!p.noteId||!p.planetId)){uncertain.push(first);continue}
    if(group.every(p=>p.status==='pending'&&p.stage===0&&!p.evidenceTaskIds?.length)){pending.push(first);stageCounts[0]++}
    else if(Number.isInteger(first.stage)&&first.stage>=1&&first.stage<=4&&group.every(p=>p.status==='unlocked'&&p.stage===first.stage&&(!p.evidenceTaskIds||p.evidenceTaskIds.some(Boolean)))){
      stageCounts[first.stage]++;if(first.stage===1)construction.push(first);else completed.push(first)
      for(const p of group){
        if(!p.evidenceTaskIds)missingEvidence=true
        p.evidenceTaskIds?.forEach(id=>{if(id)evidence.add(id)})
      }
    }
    else uncertain.push(first)
  }
  return {counts:{knowledge:groups.size,plots:plotIds.size,districts:districts.size,pending:pending.length,construction:construction.length,uncertain:uncertain.length},
    pending,construction,uncertain,completed,stageCounts,stageRuleDefined:stageRuleDefined||completed.length>0,evidence:missingEvidence?undefined:evidence.size}
}
export function summarizeGrowth(plots:readonly KnowledgePlot[],planetIds?:ReadonlySet<string>){
  return growthModel(plots,planetIds).counts
}
export function summarizeToday(tasks:readonly ScheduledTask[],today=localDay()){
  const due=tasks.filter(task=>!task.done&&task.day<=today)
  const todayTasks=tasks.filter(task=>task.day===today)
  return {due:[...due].sort((a,b)=>a.day.localeCompare(b.day)),today:todayTasks.length,
    done:todayTasks.filter(task=>task.done).length,minutes:due.reduce((sum,task)=>sum+task.minutes,0)}
}
function validPlanner(value:unknown):value is PlannerData {
  return !!value&&typeof value==='object'&&'tasks' in value&&Array.isArray(value.tasks)&&value.tasks.every(t=>t&&typeof t.title==='string'&&typeof t.goal==='string'&&typeof t.day==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(t.day)&&Number.isFinite(t.minutes)&&t.minutes>=0&&typeof t.done==='boolean')
}
export function useWorkbenchStatus(path:string,workspaceId?:string,revision?:number,dashboardRevision?:number){
  const [navigation,setNavigation]=useState<ReadState<NavigationSnapshot>>(loading)
  const [planner,setPlanner]=useState<ReadState<PlannerData>>(loading)
  const [retry,setRetry]=useState(0)
  useEffect(()=>{
    const controller=new AbortController(), scoped='?'+new URLSearchParams({path})
    const active=()=>!controller.signal.aborted
    setNavigation(loading);setPlanner(loading)
    void readNavigation(path,controller.signal).then(data=>{
      if(workspaceId&&workspaceId!==data.workspaceId)throw Error('工作区已切换')
      if(active())setNavigation({state:'ready',data})
    }).catch(()=>{if(active())setNavigation(unavailable)})
    async function read<T>(url:string,validate:(value:unknown)=>value is T,update:(state:ReadState<T>)=>void){
      try{
        const result=await fetch(url+scoped,{signal:controller.signal,cache:'no-store'})
        if(!result.ok)throw Error('read failed')
        const value:unknown=await result.json()
        if(!validate(value))throw Error('invalid snapshot')
        if(active())update({state:'ready',data:value})
      } catch {if(active())update(unavailable)}
    }
    void read('/api/v1/planner',validPlanner,setPlanner)
    return ()=>controller.abort()
  },[path,workspaceId,revision,dashboardRevision,retry])
  useEffect(()=>{
    const refresh=()=>setRetry(r=>r+1)
    window.addEventListener('memory-change',refresh)
    return ()=>window.removeEventListener('memory-change',refresh)
  },[])
  return {navigation,planner,refresh:()=>setRetry(r=>r+1)}
}

export function BuildingIcon({kind}:{kind:'pending'|'construction'|'unrecorded'|'uncertain'}){
  return <svg aria-hidden="true" focusable="false" viewBox="0 0 64 54" className={'v2rw-building-icon v2rw-building-'+kind} fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round">
    <path d="M4 40 32 23 60 40 32 53z" fill="currentColor" fillOpacity=".09"/>
    {kind==='pending'?<><path d="m14 35 18-11 18 11v7L32 53 14 42z" strokeDasharray="4 3"/><path d="M14 35V19l18-11 18 11v16M32 8v16M14 19l18 11 18-11" strokeDasharray="4 3"/><path d="M8 40v-8m48 8v-8"/></>
    :kind==='construction'?<><path d="M15 39V16l17-10 18 10v23M32 6v35M15 16l17 11 18-11M15 27l17 11 18-11M15 39l17 11 18-11M15 16l17 22m0-11 18 12M32 27l18-11"/><path d="M8 36V7h28m-28 8 11-8m11 0v12m-3 0h6" strokeWidth="2"/></>
    :kind==='uncertain'?<><path d="M18 39V21l14-8 14 8v18l-14 8z" strokeDasharray="2 3"/><path d="M32 23v9m0 5v.5" strokeWidth="3"/></>
    :<><path d="M18 39V20l14-8 14 8v19l-14 8z" strokeDasharray="2 3"/><path d="M15 10l34 32" strokeOpacity=".55"/></>}
  </svg>
}

type Text=(s:string)=>string
type GrowthActions={
  selected?:string
  select:(id:string)=>void
  onRead:(id:string,plotId:string,origin:HTMLElement)=>void
  onLocate?:(planetId:string,plotId:string)=>void
  hasNotes:boolean|undefined
  onStart?:()=>void
  onCore?:()=>void
}
export function GrowthSummary({selected,select,navigation,scopeIds,scopeName,t,onDetails,onLocate,onRead,hasNotes,onStart,onCore,constructionAction}:GrowthActions&{navigation:ReadState<NavigationSnapshot>;scopeIds?:ReadonlySet<string>;scopeName?:string;t:Text;onDetails?:(origin:HTMLElement)=>void;constructionAction?:ReactNode}){
  const data=navigation.state==='ready'?navigation.data:undefined
  const model=useMemo(()=>data&&growthModel(data.plots,scopeIds),[data,scopeIds])
  const growth=model?.counts
  // If a deliberately chosen plot unlocks while this desk is open, follow
  // that same plot rather than silently switching to another pending one.
  const grown=model?[...model.construction,...model.completed]:undefined
  const previousSelection=grown?.find(plot=>plot.id===selected)
  const candidates=model?.pending.length
    ?previousSelection?[previousSelection,...model.pending]:model.pending
    :grown
  const target=candidates?.find(p=>p.id===selected)??candidates?.[0]
  const planetNames=new Map(data?.planets.map(p=>[p.id,p.name])??[])
  const planet=target&&planetNames.get(target.planetId)
  const waiting=target?.status==='pending'
  const label=(plot:KnowledgePlot)=>plot.name||t('未命名地块')
  return <section className="v2rw-growth v2rw-card" data-v2r-growth data-status={navigation.state} aria-labelledby="v2rw-growth-title">
    <div className="v2rw-kicker">CIVILIZATION</div><h2 id="v2rw-growth-title">{t('文明成长')}</h2>
    <p className="v2rw-caption">{scopeName??t('全宇宙')} · {t('仅统计实际知识地块')}</p>
    {constructionAction}
    <details className="r08-fold" open={!constructionAction}><summary>建设分布与地块定位</summary>
    <div className="v2rw-growth-total"><span>{t('已收录知识（去重）')}</span><strong>{growth?.knowledge??'—'}</strong><small>{growth?`${growth.plots} ${t('地块')} · ${growth.districts} ${t('实际街区')}`:t(navigation.state==='loading'?'正在读取…':'读取失败')}</small></div>
    <ul className="v2rw-growth-list" aria-label={t('实际建设状态')}>
      <li data-growth-stage="pending"><BuildingIcon kind="pending"/><div><strong>{growth?.pending??'—'}</strong><span>{t('待建地块')}</span></div></li>
      <li data-growth-stage="construction"><BuildingIcon kind="construction"/><div><strong>{growth?.construction??'—'}</strong><span>{t('核验解锁 · 建设中')}</span></div></li>
      {!!growth?.uncertain&&<li data-growth-stage="uncertain"><BuildingIcon kind="uncertain"/><div><strong>{growth.uncertain}</strong><span>{t('来源或状态待复核')}</span></div></li>}
      <li data-growth-stage="complete"><BuildingIcon kind={model?.stageRuleDefined?'construction':'unrecorded'}/><div><strong className={!model?.stageRuleDefined?'v2rw-unrecorded':undefined}>{model?.stageRuleDefined?model.completed.length:t('尚未记录')}</strong><span>{t('已建与升级')}</span>{model?.stageRuleDefined&&<small data-growth-stage-breakdown>阶段 2：{model.stageCounts[2]} · 3：{model.stageCounts[3]} · 4：{model.stageCounts[4]}</small>}</div></li>
    </ul>
    {growth&&<section className="v2rw-goal" data-growth-target={target?.id} aria-label={t('成长的下一步')}>
      <h3>{t(waiting?'下一步 · 解锁建设':target?'下一步 · 跟进在建地块':growth.uncertain?'先复核地块':'从知识地块开始')}</h3>
      {target?<><strong>{planet?planet+' · ':''}{label(target)}</strong>
        {!constructionAction&&<p>{waiting?t('需通过本知识核验任务的全部标准，才解锁建设。'):target.stage>1?'根据有效核验证据，当前建设阶段 '+target.stage+' / 4。':t('已解锁建设。建成条件需确认正式规则。')}</p>}
        {candidates&&candidates.length>1&&<select aria-label={t('选择目标地块')} value={target.id} onChange={event=>select(event.currentTarget.value)}>
          {candidates.map(p=><option key={p.id} value={p.id}>{label(p)}{planetNames.has(p.planetId)?' · '+planetNames.get(p.planetId):''}</option>)}
        </select>}
        <div className="v2rw-row">
          <button type="button" onClick={event=>onRead(target.noteId,target.id,event.currentTarget)}>{t('阅读源笔记')}</button>
          {onLocate&&planet&&<button type="button" className="v2rw-text-button" onClick={()=>onLocate(target.planetId,target.id)}>{t('在三维中定位')}</button>}
        </div>
      </>:growth.uncertain?<p>{t('来源缺失或状态不一致，请先检查地块记录。')}</p>:<>
        <p>{t(!data?.planets.length?'放置地块前须先创建行星。也可以先在知识库整理笔记。':hasNotes===undefined?'打开知识库查看当前可用笔记。':hasNotes?'从知识库打开笔记，在知识地块操作中确认放置。':'先记录想法，再从知识库打开笔记，确认放置地块。')}</p>
        {onStart&&<button type="button" onClick={onStart}>{t(hasNotes===undefined?'打开知识库':hasNotes?'选择笔记':'新建笔记')}</button>}
      </>}
    </section>}
    </details>
    <p className="v2rw-caption v2rw-town-threshold"><strong>{t('距城镇升级')}</strong> · {t('无已批准的量化条件，暂不能计算差额。')}</p>
    {onCore&&<button type="button" className="v2rw-text-button" onClick={onCore}>{t('核心与资源')}</button>}
    {onDetails&&<button type="button" className="v2rw-text-button" onClick={e=>onDetails(e.currentTarget)}>{t('查看知识地块')} <span aria-hidden="true">↗</span></button>}
  </section>
}

export function CoreLedger({navigation,t,onHistory}:{onHistory:(origin:HTMLElement)=>void;navigation:ReadState<NavigationSnapshot>;t:Text}){
  const model=useMemo(()=>navigation.state==='ready'?growthModel(navigation.data.plots):undefined,[navigation])
  return <section className="v2rw-card v2rw-ledger" data-core-ledger>
    <div className="v2rw-kicker">CORE RECORDS</div><h2>{t('核验与资源')}</h2>
    <p>{t('关联独立核验任务（去重）')} <strong>{model?.evidence??t(navigation.state==='loading'?'正在读取…':navigation.state==='unavailable'?'读取失败':'尚未记录')}</strong></p>
    <p className="v2rw-caption">{t('仅统计来源有效、状态一致的已核验地块。核心等级与升级条件待确认。')}</p>
    <p>{t('历史学习贡献单独记录，不计作可用资源。')}</p>
    <button type="button" className="v2rw-text-button" onClick={event=>onHistory(event.currentTarget)}>{t('查看历史贡献')}</button>
    <dl data-core-resource-status="unrecorded" aria-label={t('认知核心资源记录')}>{['资源余额','资源产出','能量储存','能量转化'].map(label=><div key={label}><dt>{t(label)}</dt><dd>{t('尚未记录')}</dd></div>)}</dl>
    <p className="v2rw-caption">{t('产出和转化规则尚未接入；未记录不等于零。')}</p>
  </section>
}

export function TodaySummary({planner,review,t,onReview,onPlan}: {planner:ReadState<PlannerData>;review:ReadState<ReviewData>;t:Text;onReview:(origin:HTMLElement)=>void;onPlan?:()=>void}){
  const today=localDay()
  const summary=useMemo(()=>planner.state==='ready'?summarizeToday(planner.data.tasks,today):undefined,[planner,today])
  const reviewCount=review.state==='ready'?review.data.dueCount:undefined
  return <section className="v2rw-today v2rw-card" data-v2r-next-tasks aria-labelledby="v2rw-today-title">
    <div className="v2rw-kicker">TODAY · {today}</div><h2 id="v2rw-today-title">{t('今日继续')}</h2>
    <div className="v2rw-today-total"><strong data-due-reviews={reviewCount}>{reviewCount??'—'}</strong><span>{t('待复习')}</span></div>
    <button type="button" className="v2rw-primary" onClick={e=>onReview(e.currentTarget)}>{t('今日复习')} <span aria-hidden="true">→</span></button>
    {review.state!=='ready'&&<p className="v2rw-caption">{t(review.state==='loading'?'正在读取复习队列…':'复习队列读取失败')}</p>}
    <div className="v2rw-day-plan"><h3>{t('下一步任务')}</h3>
      {!summary?<p className="v2rw-caption">{t(planner.state==='loading'?'正在读取…':'安排读取失败')}</p>:<>
        <p className="v2rw-caption">{t('今日已完成')} {summary.done}/{summary.today} · {summary.minutes} {t('分钟待办（含逾期）')}</p>
        {summary.due.length?<ol>{summary.due.slice(0,3).map((task,index)=><li key={task.goal+'|'+task.day+'|'+index}>
          <span>{task.title}</span><small>{task.minutes} {t('分钟')}{task.day<today?' · '+t('逾期'):''}</small>
        </li>)}</ol>:<p className="v2rw-caption">{t('没有到期的计划任务')}</p>}
      </>}
      {onPlan&&<button type="button" className="v2rw-text-button" onClick={onPlan}>{t('今日安排')} <span aria-hidden="true">↗</span></button>}
    </div>
  </section>
}


type Contribution={id:string;kind:string;name?:string;raw:number;at:string}
export function ContributionHistory({path,t}:{path:string;t:Text}){
  const [records,setRecords]=useState<ReadState<Contribution[]>>(loading)
  const [limit,setLimit]=useState(24)
  useEffect(()=>{
    const controller=new AbortController()
    async function read(){
      try{
        const response=await fetch('/api/v1/contributions?'+new URLSearchParams({path}),{signal:controller.signal,cache:'no-store'})
        if(!response.ok)throw Error()
        const rows:unknown=await response.json()
        if(!Array.isArray(rows)||!rows.every(row=>row&&typeof row.id==='string'&&row.id&&typeof row.kind==='string'&&Number.isFinite(row.raw)&&typeof row.at==='string'&&(!row.name||typeof row.name==='string')))throw Error()
        const unique=new Map<string,Contribution>(rows.map(row=>[row.id,row]))
        if(!controller.signal.aborted)setRecords({state:'ready',data:Array.from(unique.values())})
      }catch{if(!controller.signal.aborted)setRecords(unavailable)}
    }
    void read()
    return ()=>controller.abort()
  },[path])
  if(records.state!=='ready')return <p role="status">{t(records.state==='loading'?'正在读取…':'贡献记录读取失败')}</p>
  if(!records.data.length)return <p>{t('暂无历史贡献记录')}</p>
  return <div data-contribution-history>
    <p>{t('历史贡献按事件去重，原始单位不计作可用资源。')}</p>
    <ol>{records.data.slice(0,limit).map(row=><li key={row.id}>
      <strong>{row.name||row.kind}</strong> · {row.kind} · {t('原始单位')} {row.raw}
      <p className="v2rw-caption"><time dateTime={row.at}>{row.at}</time></p>
    </li>)}</ol>
    {limit<records.data.length&&<button type="button" onClick={()=>setLimit(n=>n+24)}>{t('加载更多')}</button>}
  </div>
}
