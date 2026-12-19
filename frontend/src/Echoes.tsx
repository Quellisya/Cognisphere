import { useEffect, useState } from 'react'

type Unit = {
  dates:string[], id:string, scope:string, dimension:string, question:string, standard:string, minutes:number
}
type Queue = {future:number, upcoming:string|null, intervals:number[], due:Unit[]}

export function Echoes() {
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
    <p>今日安排 · {selected.length} 项 · {minutes} 分钟</p>
    {selected.map(unit=><article key={unit.id}>
      <strong>{unit.scope} · {unit.dimension}</strong>
      <p>{unit.standard}</p>
      <p>{unit.question}</p>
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
  </>
}
