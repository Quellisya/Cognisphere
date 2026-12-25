import {useEffect,useMemo,useState} from 'react'
import {readNavigation,type NavigationSnapshot} from './V2RNavigationClient'
import type {KnowledgePlot} from './V2RSurfaceClient'

type ScheduledTask={title:string;goal:string;day:string;minutes:number;done:boolean}
type PlannerData={tasks:ScheduledTask[]}
type ReviewData={due:unknown[];upcoming:string|null}
type ReadState<T>={state:'loading'|'unavailable'}|{state:'ready';data:T}
const loading={state:'loading'} as const
const unavailable={state:'unavailable'} as const
export const localDay=(day=new Date())=>new Date(day.getTime()-day.getTimezoneOffset()*60000).toISOString().slice(0,10)

/** The actual surface records are unique formal knowledge IDs. References are never counted again.
 * Missing/contradictory state is kept separate instead of upgrading a building by assumption. */
export function summarizeGrowth(plots:readonly KnowledgePlot[],planetIds?:ReadonlySet<string>){
  const groups=new Map<string,KnowledgePlot[]>(), plotIds=new Set<string>(), districts=new Set<string>()
  for(const plot of plots){
    if(planetIds&&!planetIds.has(plot.planetId))continue
    if(!plot.knowledgeId||!plot.id)continue
    plotIds.add(plot.id)
    if(plot.districtId)districts.add(plot.planetId+'\0'+plot.districtId)
    const group=groups.get(plot.knowledgeId)
    if(group)group.push(plot);else groups.set(plot.knowledgeId,[plot])
  }
  let pending=0,construction=0,uncertain=0
  for(const group of groups.values()){
    if(group.some(p=>p.sourceMissing)){uncertain++;continue}
    if(group.every(p=>p.status==='pending'&&p.stage===0))pending++
    else if(group.every(p=>p.status==='unlocked'&&p.stage===1))construction++
    else uncertain++
  }
  return {knowledge:groups.size,plots:plotIds.size,districts:districts.size,pending,construction,uncertain}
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
function validReview(value:unknown):value is ReviewData{
  return !!value&&typeof value==='object'&&'due' in value&&Array.isArray(value.due)
}

export function useWorkbenchStatus(path:string,workspaceId?:string,revision?:number,dashboardRevision?:number){
  const [navigation,setNavigation]=useState<ReadState<NavigationSnapshot>>(loading)
  const [planner,setPlanner]=useState<ReadState<PlannerData>>(loading)
  const [review,setReview]=useState<ReadState<ReviewData>>(loading)
  const [retry,setRetry]=useState(0)
  useEffect(()=>{
    const controller=new AbortController(), scoped='?'+new URLSearchParams({path})
    const active=()=>!controller.signal.aborted
    setNavigation(loading);setPlanner(loading);setReview(loading)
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
    void read('/api/v1/echoes',validReview,setReview)
    return ()=>controller.abort()
  },[path,workspaceId,revision,dashboardRevision,retry])
  useEffect(()=>{
    const refresh=()=>setRetry(r=>r+1)
    window.addEventListener('memory-change',refresh)
    return ()=>window.removeEventListener('memory-change',refresh)
  },[])
  return {navigation,planner,review,refresh:()=>setRetry(r=>r+1)}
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
export function GrowthSummary({navigation,scopeIds,scopeName,t,onDetails}:{navigation:ReadState<NavigationSnapshot>;scopeIds?:ReadonlySet<string>;scopeName?:string;t:Text;onDetails?:(origin:HTMLElement)=>void}){
  const data=navigation.state==='ready'?navigation.data:undefined
  const growth=useMemo(()=>data&&summarizeGrowth(data.plots,scopeIds),[data,scopeIds])
  return <section className="v2rw-growth v2rw-card" data-v2r-growth data-status={navigation.state} aria-labelledby="v2rw-growth-title">
    <div className="v2rw-kicker">CIVILIZATION</div><h2 id="v2rw-growth-title">{t('文明成长')}</h2>
    <p className="v2rw-caption">{scopeName??t('全宇宙')} · {t('仅统计实际知识地块')}</p>
    <div className="v2rw-growth-total"><span>{t('已收录知识（去重）')}</span><strong>{growth?.knowledge??'—'}</strong><small>{growth?`${growth.plots} ${t('地块')} · ${growth.districts} ${t('实际街区')}`:t(navigation.state==='loading'?'正在读取…':'读取失败')}</small></div>
    <ul className="v2rw-growth-list">
      <li data-growth-stage="pending"><BuildingIcon kind="pending"/><div><strong>{growth?.pending??'—'}</strong><span>{t('待建地块')}</span></div></li>
      <li data-growth-stage="construction"><BuildingIcon kind="construction"/><div><strong>{growth?.construction??'—'}</strong><span>{t('核验解锁 · 建设中')}</span></div></li>
      {!!growth?.uncertain&&<li data-growth-stage="uncertain"><BuildingIcon kind="uncertain"/><div><strong>{growth.uncertain}</strong><span>{t('来源或状态待复核')}</span></div></li>}
      <li data-growth-stage="complete"><BuildingIcon kind="unrecorded"/><div><strong className="v2rw-unrecorded">{t('尚未记录')}</strong><span>{t('建成、升级')}</span></div></li>
    </ul>
    <p className="v2rw-caption">{t('近期增长、成长事件与装饰统计尚未记录。建设中不代表已经建成。')}</p>
    {onDetails&&<button type="button" className="v2rw-text-button" onClick={e=>onDetails(e.currentTarget)}>{t('查看知识地块')} <span aria-hidden="true">↗</span></button>}
  </section>
}

export function TodaySummary({planner,review,t,onReview,onPlan}: {planner:ReadState<PlannerData>;review:ReadState<ReviewData>;t:Text;onReview:(origin:HTMLElement)=>void;onPlan?:()=>void}){
  const today=localDay()
  const summary=useMemo(()=>planner.state==='ready'?summarizeToday(planner.data.tasks,today):undefined,[planner,today])
  const reviewCount=review.state==='ready'?review.data.due.length:undefined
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
