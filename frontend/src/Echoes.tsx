import { useEffect, useState } from 'react'

type Unit = {
  prediction:{independent:boolean}|null, cycle:string, dates:string[], id:string, scope:string, dimension:string, question:string, standard:string, minutes:number
}
type Queue = {states:Record<string,Memory>, trust:{scope:string,dimension:string,hits:number,total:number,level:number,misses:number}[],future:number, upcoming:string|null, intervals:number[], due:Unit[]}
type Memory = {level:number, items:{id:string, dimension:string, risk:number, due:boolean, level:number}[]}
const levels = ['稳定','待复习','记忆衰退','需重新学习']

type Event = {result:string, stage:number, days:number, reason:string}

function Answer({unit,token,update,done}:{unit:Unit,token:string,update:(q:Queue)=>void,done:(event:Event,queue:Queue)=>void}) {
  const [answer, write] = useState('')
  const [hinted, hint] = useState(false)
  const [busy, wait] = useState(false)
  const [error, report] = useState('')
  async function predict(independent:boolean) {
    wait(true)
    try {
      const r = await fetch('/api/v1/echoes/'+unit.id+'/prediction',{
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
      const response = await fetch('/api/v1/echoes/'+unit.id,{
        method:'POST', headers:{'X-Session':token,'Content-Type':'application/json'},
        body:JSON.stringify({cycle:unit.cycle, answer, hinted,
          endpoint:localStorage.getItem('ai-address') || '', model:localStorage.getItem('ai-model') || ''})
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
    {unit.prediction ? <p>已保存自评 · {unit.prediction.independent?'能独立完成':'需要帮助'} · 待核</p> : <>
      <button disabled={busy || hinted || !!answer} onClick={()=>predict(true)}>自评能独立完成</button>
      <button disabled={busy || hinted || !!answer} onClick={()=>predict(false)}>自评需要帮助</button>
    </>}
    <label>复习回答<textarea value={answer} onChange={e=>write(e.target.value)}/></label>
    <label><input type="checkbox" checked={hinted} onChange={e=>hint(e.target.checked)}/>使用过提示</label>
    <button disabled={busy || !answer.trim()} onClick={submit}>确认复习评分</button>
    {error && <p role="alert">{error}</p>}
  </>
}

export function Echoes({token}:{token:string}) {
  const [event, record] = useState<Event>()
  const [data, setData] = useState<Queue>()
  const [failed, setFailed] = useState(false)
  const [budget, setBudget] = useState(()=>Number(localStorage.getItem('echo-budget') ?? 12))
  const [skipped, skip] = useState<string[]>([])
  useEffect(() => {
    fetch('/api/v1/echoes').then(r=>{
      if (!r.ok) throw Error()
      return r.json()
    }).then(setData).catch(()=>setFailed(true))
  }, [])
  if (!data) return <p>{failed?'无法读取复习记录':'正在读取…'}</p>
  const selected:Unit[] = []
  let minutes = 0
  for (const unit of data.due) {
    if (!skipped.includes(unit.id) && minutes + unit.minutes <= budget) {
      selected.push(unit)
      minutes += unit.minutes
    }
  }
  return <>
    <label>每日预算 <select value={budget} onChange={e=>{
      localStorage.setItem('echo-budget', e.target.value)
      setBudget(Number(e.target.value))
    }}>
      {[0,10,12,15].map(n=><option key={n} value={n}>{n?n+' 分钟':'暂停'}</option>)}
    </select></label>
    <p>到期共 {data.due.length} 项 · 备考可用模拟卷加练，提前练习保留原到期日。</p>
    <p>今日安排 · {selected.length} 项 · {minutes} 分钟</p>
    {event && <><p>{event.result} · 阶段 {event.stage} · {event.days} 天</p><p>{event.reason}</p></>}
    {data.trust.map(t=><p key={JSON.stringify([t.scope,t.dimension])}>
      {t.scope} · {t.dimension} · 自评吻合 {t.hits}/{t.total} · {['默认独立核验','部分可信','高度可信','减少抽查'][t.level]}
      {t.misses>=2 && ' · 连续偏差'}
    </p>)}
    {selected.map(unit=><article key={unit.id}>
      <strong>{unit.scope} · {unit.dimension}</strong>
      <p>{unit.standard}</p>
      <p>{unit.question}</p>
      <Answer update={setData} unit={unit} token={token} done={(event,queue)=>{record(event);setData(queue)}}/>
      <details>
        <summary>预计到期日（按时独立通过）</summary>
        <p>{unit.dates.join(' → ')}</p>
      </details>
      <button onClick={()=>skip([...skipped,unit.id])}>暂时跳过</button>
    </article>)}
    {skipped.length>0 && <button onClick={()=>skip([])}>恢复已跳过项</button>}
    <p>未来复习 · {data.future} 项</p>
    {data.upcoming && <p>下次到期 · {data.upcoming.slice(0,16).replace('T',' ')} UTC</p>}
    <p>独立通过后的间隔（天）{data.intervals.join('、')}</p>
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
