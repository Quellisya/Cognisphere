import {useText} from './Display'
import { useEffect, useState } from 'react'
import {guideSettings,type GuideSettings} from './GuideClient'

type Unit = {
  prediction:{independent:boolean}|null, cycle:string, dates:string[], id:string, scope:string, dimension:string, question:string, standard:string, minutes:number
}
type Queue = {states:Record<string,Memory>, trust:{scope:string,dimension:string,hits:number,total:number,level:number,misses:number}[],future:number, upcoming:string|null, intervals:number[], due:Unit[]}
type Memory = {level:number, items:{id:string, body_id:string, scope:string, dimension:string, result?:string, risk:number, due:boolean, level:number}[]}
const levels = ['稳定','待复习','记忆衰退','需重新学习']

type Event = {result:string, stage:number, days:number, reason:string}

function scopedQuery(workspacePath?: string) {
  return workspacePath === undefined ? '' : '?' + new URLSearchParams({path:workspacePath}).toString()
}

function Answer({unit,token,workspacePath,scopedProfile,update,done}:{unit:Unit,token:string,workspacePath?:string,scopedProfile?:boolean,update:(q:Queue)=>void,done:(event:Event,queue:Queue)=>void}) {
  const tr=useText()
  const [answer, write] = useState('')
  const [hinted, hint] = useState(false)
  const [busy, wait] = useState(false)
  const [error, report] = useState('')
  const useScoped=!!workspacePath&&!!scopedProfile
  const [profile,setProfile]=useState<{path:string;value:GuideSettings|null}>()
  const usable=(value:GuideSettings|null|undefined)=>!!(value?.mode==='local'&&value.configured&&value.endpoint&&value.model)
  const current=profile?.path===workspacePath?profile?.value:undefined
  const allowReview=!useScoped||usable(current)
  useEffect(()=>{if(!useScoped||!workspacePath)return;const ctrl=new AbortController();void guideSettings(workspacePath,ctrl.signal).then(value=>{if(!ctrl.signal.aborted)setProfile({path:workspacePath,value})}).catch(()=>{if(!ctrl.signal.aborted)setProfile({path:workspacePath,value:null})});return()=>ctrl.abort()},[workspacePath,useScoped])
  async function predict(independent:boolean) {
    wait(true)
    try {
      const r = await fetch('/api/v1/echoes/'+encodeURIComponent(unit.id)+'/prediction'+scopedQuery(workspacePath),{
        method:'POST', headers:{'X-Session':token,'Content-Type':'application/json'},
        body:JSON.stringify({cycle:unit.cycle, independent})
      })
      if (!r.ok) throw Error()
      update(await r.json())
    } catch { report('无法保存自评，请重新打开记忆回响') }
    finally { wait(false) }
  }
  async function submit() {
    wait(true)
    try {
      let endpoint='',model=''
      if(useScoped&&workspacePath){
        const fresh=await guideSettings(workspacePath);setProfile({path:workspacePath,value:fresh})
        if(!usable(fresh)){report('请先在 AI 向导中配置当前工作区本地兼容模型；复习尚未提交。');return}
        endpoint=fresh.endpoint;model=fresh.model
      }else{endpoint=localStorage.getItem('ai-address')||'';model=localStorage.getItem('ai-model')||''}
      const response = await fetch('/api/v1/echoes/'+encodeURIComponent(unit.id)+scopedQuery(workspacePath),{
        method:'POST', headers:{'X-Session':token,'Content-Type':'application/json'},
        body:JSON.stringify({cycle:unit.cycle, answer, hinted,
          endpoint, model})
      })
      if (response.status===409) return report('此周期已结束')
      if (!response.ok) throw Error()
      const data = await response.json()
      done(data.event,data.queue)
      window.dispatchEvent(new Event('memory-change'))
    } catch { report('未能确认评分，请检查本地模型或补充回答') }
    finally { wait(false) }
  }
  return <>
    {unit.prediction ? <p>{tr("已保存自评 ·")} {tr(unit.prediction.independent?'能独立完成':'需要帮助')} {tr("· 待核")}</p> : <>
      <button disabled={busy || hinted || !!answer} onClick={()=>predict(true)}>{tr("自评能独立完成")}</button>
      <button disabled={busy || hinted || !!answer} onClick={()=>predict(false)}>{tr("自评需要帮助")}</button>
    </>}
    <label>{tr("复习回答")}<textarea value={answer} onChange={e=>write(e.target.value)}/></label>
    <label><input type="checkbox" checked={hinted} onChange={e=>hint(e.target.checked)}/>{tr("使用过提示")}</label>
    {useScoped&&!allowReview&&<p role="status">{current===undefined?'正在读取当前工作区服务…':'本阶段复习核验使用当前工作区已配置的本地兼容模型；在线 AI 向导仍可独立使用。'}</p>}
    <button disabled={busy || !answer.trim() || !allowReview} onClick={submit}>{tr("确认复习评分")}</button>
    {error && <p role="alert">{error}</p>}
  </>
}

import type { Body } from './BodyEditor'
type Goal = {id:string, scope:string, outcome:string, stages:{node:string}[]}
type Policy = {intent:string, frequency:string}
const intents = ['仅收录','了解','短期','长期','核心']
const normal = {intent:'长期',frequency:'活跃'}

export function Echoes({token,bodies,workspacePath,scopedProfile=false,targetReviewUnitId}:{token:string,bodies:Body[],workspacePath?:string,scopedProfile?:boolean,targetReviewUnitId?:string}) {
  const tr=useText()
  const [region, choose] = useState('')
  const [goalId, focus] = useState('')
  const [goals, setGoals] = useState<Goal[]>([])
  const [storage, setStorage] = useState('')
  const [policies, configure] = useState<Record<string,Policy>>({})
  const policy = policies[region] ?? normal
  function change(next:Policy) {
    const values = {...policies,[region]:next}
    localStorage.setItem(storage,JSON.stringify(values))
    configure(values)
    setBatch(undefined)
  }

  const [event, record] = useState<Event>()
  const [data, setData] = useState<Queue>()
  const [failed, setFailed] = useState(false)
  const [budget, setBudget] = useState(()=>Number(localStorage.getItem('echo-budget') ?? 12))
  const [batch, setBatch] = useState<string[]>()
  const [skipped, skip] = useState<string[]>([])
  useEffect(() => {
    const controller = new AbortController()
    setFailed(false)
    setData(undefined)
    const read = async (endpoint: string) => {
      const response = await fetch(endpoint, {signal:controller.signal, cache:'no-store'})
      if (!response.ok) throw Error()
      return response.json()
    }
    async function load() {
      const path = workspacePath ?? (await read('/api/session')).workspace?.path
      if (!path) throw Error()
      const scope = scopedQuery(path)
      const [queue, nextGoals] = await Promise.all([read('/api/v1/echoes'+scope),read('/api/v1/goals'+scope)])
      if (controller.signal.aborted) return
      const key = 'echo-policy:' + path
      setStorage(key)
      try {configure(JSON.parse(localStorage.getItem(key) ?? '{}'))}
      catch {configure({})}
      setGoals(nextGoals)
      setData(queue)
    }
    void load().catch(()=>{if (!controller.signal.aborted) setFailed(true)})
    return () => controller.abort()
  }, [workspacePath])
  if (!data) return <p>{tr(failed?'无法读取复习记录':'正在读取…')}</p>
  const byId = new Map(bodies.map(b=>[b.id,b]))
  const regions = new Map<string,string>()
  const goal = goals.find(g=>g.id===goalId)
  const nodes = new Set(goal?.stages?.map(s=>s.node))
  const groups = new Map<string,string>()
  const items = Object.values(data.states).flatMap(s=>s.items).filter(i=>{
    let body = byId.get(i.body_id)
    let matches = !goal || goal.scope===i.scope
    const seen = new Set<string>()
    while (body && !seen.has(body.id)) {
      seen.add(body.id)
      if (nodes.has(body.id) || goal?.scope===body.name) matches=true
      if (body.kind==='星系') break
      body = byId.get(body.parent)
    }
    const key = body ? 'body:'+body.id : 'scope:'+i.scope
    regions.set(key,body?.name ?? i.scope)
    groups.set(i.id,key)
    return (!region || region===key) && matches
  })
  const allowed = new Set(items.map(i=>i.id))
  const slow = new Set<string>()
  const plan = (u:Unit)=>policies[groups.get(u.id)!] ?? normal
  const candidates = data.due.filter(u=>{
    if(targetReviewUnitId&&u.id!==targetReviewUnitId)return false
    if (!allowed.has(u.id) || skipped.includes(u.id)) return false
    const {frequency,intent} = plan(u)
    if (frequency==='暂停' || intent==='仅收录') return false
    if (frequency==='低频' || intent==='了解') {
      const key = groups.get(u.id)!
      if (slow.has(key)) return false
      slow.add(key)
    }
    return true
  }).sort((a,b)=>intents.indexOf(plan(b).intent)-intents.indexOf(plan(a).intent))

  const tested = items.filter(i=>i.result)
  const selected:Unit[] = []
  let minutes = 0
  for (const unit of candidates) {
    if ((!batch || batch.includes(unit.id)) && !skipped.includes(unit.id) && minutes + unit.minutes <= budget) {
      selected.push(unit)
      minutes += unit.minutes
    }
  }
  return <>
    <label>{tr("恢复星系")}<select value={region} onChange={e=>{choose(e.target.value);setBatch(undefined)}}>
      <option value="">{tr("全部星系")}</option>
      {[...regions].map(([id,name])=><option key={id} value={id}>{name}</option>)}
    </select></label>
    <small>{tr("未关联天体时按知识范围分组。低频或了解每组安排一项，仅收录和暂停保留历史。常规优先级为核心、长期、短期、了解。")}</small>
    {region && <>
      <label>{tr("记忆意图")}<select value={policy.intent} onChange={e=>change({...policy,intent:e.target.value})}>
        {intents.map(i=><option key={i} value={i}>{tr(i)}</option>)}
      </select></label>
      <label>{tr("复习频率")}<select value={policy.frequency} onChange={e=>change({...policy,frequency:e.target.value})}>
        {['活跃','低频','暂停'].map(i=><option key={i} value={i}>{tr(i)}</option>)}
      </select></label>
    </>}
    <label>{tr("恢复目标")}<select value={goalId} onChange={e=>{focus(e.target.value);setBatch(undefined)}}>
      <option value="">{tr("全部目标")}</option>
      {goals.map(g=><option key={g.id} value={g.id}>{g.outcome}</option>)}
    </select></label>
    <label>{tr("每日预算")} <select value={budget} onChange={e=>{
      localStorage.setItem('echo-budget', e.target.value)
      setBudget(Number(e.target.value))
    }}>
      {[0,10,12,15].map(n=><option key={n} value={n}>{n?n+' '+tr('分钟'):tr('暂停')}</option>)}
    </select></label>
    <p>{tr("预计高风险")} {items.filter(i=>i.risk>=2).length} {tr("项（含优先重新核验）")}</p>
    <p>{tr("实测")} {tested.length} {tr("项 · 独立正确")} {tested.filter(i=>i.result==="独立正确").length} {tr("项 · 未测")} {items.length-tested.length} {tr("项")}</p>
    <small>{tr("按每项最近一次复习统计，风险估计不代表遗忘。")}</small>
    <p>{tr("到期共")} {data.due.length} {tr("项 · 备考可用模拟卷加练，提前练习保留原到期日。")}</p>
    <button disabled={!budget} onClick={()=>{
      const pool = [...candidates]
      const ids:string[] = []
      let remaining = budget
      while (pool.length && remaining > 0) {
        const [unit] = pool.splice(Math.floor(Math.random()*pool.length),1)
        if (unit.minutes > remaining) continue
        ids.push(unit.id)
        remaining -= unit.minutes
      }
      setBatch(ids)
    }}>{tr(batch ? "下一批抽测" : "开始抽测")}</button>
    {batch && <button onClick={()=>setBatch(undefined)}>{tr("结束抽测")}</button>}
    <p>{tr("今日安排 ·")} {selected.length} {tr("项 ·")} {minutes} {tr("分钟")}</p>
    {event && <><p>{event.result} {tr("· 阶段")} {event.stage} · {event.days} {tr("天")}</p><p>{event.reason}</p></>}
    {data.trust.map(t=><p key={JSON.stringify([t.scope,t.dimension])}>
      {t.scope} · {t.dimension} {tr("· 自评吻合")} {t.hits}/{t.total} · {['默认独立核验','部分可信','高度可信','减少抽查'][t.level]}
      {t.misses>=2 && ' · 连续偏差'}
    </p>)}
    {targetReviewUnitId&&!selected.some(unit=>unit.id===targetReviewUnitId)&&<p role="status">该实际复习单元当前不可用、未到期或受所选预算限制；不会替换为其它复习项。</p>}
    {selected.map(unit=><article key={unit.id}>
      <strong>{unit.scope} · {unit.dimension}</strong>
      <p>{unit.standard}</p>
      <p>{unit.question}</p>
      <Answer update={setData} unit={unit} token={token} workspacePath={workspacePath} scopedProfile={scopedProfile} done={(event,queue)=>{record(event);setData(queue)}}/>
      <details>
        <summary>{tr("预计到期日（按时独立通过）")}</summary>
        <p>{unit.dates.join(' → ')}</p>
      </details>
      <button onClick={()=>skip([...skipped,unit.id])}>{tr("暂时跳过")}</button>
    </article>)}
    {skipped.length>0 && <button onClick={()=>skip([])}>{tr("恢复已跳过项")}</button>}
    <p>{tr("未来复习 ·")} {data.future} {tr("项")}</p>
    {data.upcoming && <p>{tr("下次到期 ·")} {data.upcoming.slice(0,16).replace('T',' ')} UTC</p>}
    <p>{tr("独立通过后的间隔（天）")}{data.intervals.join('、')}</p>
    {Object.entries(data.states).map(([scope,{level,items}])=><div key={scope}>
      <strong>{scope} · {levels[level]}</strong>
      {items.map(item=><div key={item.id}>
        <svg width="42" height="32" aria-hidden="true" style={{verticalAlign:'middle'}}>
          <circle cx="21" cy="16" r="10" fill="#82edff" opacity={item.level>1 ? .32 : 1}/>
          <ellipse cx="21" cy="16" rx="19" ry="6" transform="rotate(-22 21 16)"
            stroke={item.due?'#ffc86e':'none'} fill="none"/>
          <circle cx="21" cy="16" r="14" fill="#b7c6df" opacity={item.risk*.2} style={{filter:'blur(3px)'}}/>
        </svg>
        {item.dimension} · {levels[item.level]} · {['低风险','候选','高风险','优先重新核验'][item.risk]}
        {item.due && item.level>1 && ' · 已到期'}
      </div>)}
    </div>)}
  </>
}
