import {createPortal} from 'react-dom'
import {useText} from './Display'
import { useEffect, useRef, useState } from 'react'

type Task = { title:string, goal:string, shared?:string[], day:string, minutes:number, done:boolean }
type Plan = { budget:number, rest:number[], startup:boolean, version:number, tasks:Task[] }
const endpoint = '/api/v1/planner'
function localDay(d = new Date()) {
  return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,10)
}

export function Planner({token,shell,path,autoOpen,onDismiss}:{token:string,shell?:HTMLElement|null,path?:string,autoOpen?:boolean,onDismiss?:()=>void}) {
  const query=path?'?path='+encodeURIComponent(path):''
  const tr=useText()
  const dialog = useRef<HTMLDialogElement>(null)
  const [plan,set] = useState<Plan>()
  const [goals,list] = useState<{id:string,scope:string,deadline:string}[]>([])
  const [preview,propose] = useState<{next:Plan,effect:string}>()
  const [primary,selectGoal] = useState('')
  const [busy,lock] = useState(false)
  const [error,report] = useState('')
  const [view,show] = useState('今日')
  const [start,move] = useState(localDay())
  function offset(n:number) {
    const d=new Date(start+'T12:00')
    d.setDate(d.getDate()+n)
    return localDay(d)
  }
  useEffect(()=>{
    let active=true
    if(autoOpen){void open();return}
    fetch(endpoint+query).then(r=>r.ok && r.json()).then(p=>{
      if(active && p.startup && !dialog.current?.open) open()
    }).catch(()=>report('读取启动偏好失败'))
    return ()=>{active=false}
  },[])
  async function open() {
    propose(undefined)
    selectGoal('')
    show('今日')
    move(localDay())
    dialog.current?.showModal()
    report('')
    set(undefined)
    try {
      const [p,g] = await Promise.all([fetch(endpoint+query),fetch('/api/v1/goals'+query)])
      if (!p.ok || !g.ok) throw Error()
      list(await g.json())
      set(await p.json())
    } catch { report('读取失败，请重新打开工作台') }
  }
  async function save(next:Plan) {
    propose(undefined)
    lock(true)
    report('')
    try {
      const r = await fetch(endpoint+query,{method:'PUT',headers:{'Content-Type':'application/json','X-Session':token},body:JSON.stringify(next)})
      if (!r.ok) throw Error()
      set(await r.json())
      return true
    } catch { report('保存失败，请重新打开工作台检查最新安排') }
    finally { lock(false) }
  }
  function available(p:Plan, day:string) {
    if (p.rest.includes(new Date(day+'T12:00').getDay())) return 0
    return p.budget-p.tasks.reduce((sum,t)=>sum+(t.day===day?t.minutes:0),0)
  }
  function group(name:string, match:(t:Task)=>boolean) {
    if (!plan) return
    const items=plan.tasks.filter(match)
    return <div className="planGroup" key={name}>
      <strong>{tr(name)} · {items.reduce((sum,t)=>sum+t.minutes,0)} {tr("分钟")}</strong>
      {name.includes('-') && <div>
        {plan.rest.includes(new Date(name+'T12:00').getDay()) ? (items.length?'休息日 · 已有安排，请改期':'休息日') :
          available(plan,name)<0 ? '超出预算，请改期' : '剩余 '+available(plan,name)+' 分钟'}
      </div>}
      {items.map(t=>{
        const update=(patch:Partial<Task>)=>save({...plan,tasks:plan.tasks.map(item=>item===t ? {...t,...patch} : item)})
        return <article key={plan.tasks.indexOf(t)}>
          <small>{goals.filter(g=>g.id===t.goal || t.shared?.includes(g.id)).map(g=>g.scope).join('、')} · {t.minutes} {tr("分钟")}</small>
          <div>{t.title}</div>
          <label>{tr("改期")}<input type="date" value={t.day} onChange={e=>{
            if (e.target.value) update({day:e.target.value})
          }}/></label>
          <button onClick={()=>update({done:!t.done})}>{tr(t.done?'恢复待办':'标为完成')}</button>
        </article>
      })}
      {!items.length && <p>{tr("暂无任务")}</p>}
    </div>
  }
  return <>
    {!autoOpen && <button onClick={open}>{tr("今日工作台")}</button>}
    {createPortal(<dialog className="notes planner" ref={dialog} onClose={onDismiss}>
      <button onClick={()=>dialog.current?.close()}>{tr("返回宇宙")}</button>
      {error && <p role="alert">{error}</p>}
      {plan && <fieldset disabled={busy}>
        <form key={plan.version} onSubmit={async e=>{
          e.preventDefault()
          const data=new FormData(e.currentTarget)
          const rest=data.getAll('rest').map(Number)
          if (rest.length===7) return report('请至少留一天安排任务')
          if(await save({...plan,rest,budget:Number(data.get('budget')),startup:data.has('startup')})) report('偏好已保存')
        }}>
          <label>{tr("每日预算（分钟）")}<input name="budget" type="number" min="1" max="1440" required defaultValue={plan.budget}/></label>
          <label><input name="startup" type="checkbox" defaultChecked={plan.startup}/>{tr("启动时打开今日工作台")}</label>
          <p>{tr("休息日 · 保留已有安排")}</p>
          {Array.from('日一二三四五六',(day,n)=><label key={day}><input type="checkbox" name="rest" value={n} defaultChecked={plan.rest.includes(n)}/>{tr("周"+day)}</label>)}
          <button>{tr("保存偏好")}</button>
        </form>
        <p>{tr("从今天开始，自动安排到首个时间充足的学习日。")}</p>
        {goals.length ? <form onSubmit={async e=>{
          e.preventDefault()
          const form=e.currentTarget
          const data=new FormData(form)
          const task={title:String(data.get('title')).trim(),goal:String(data.get('goal')),shared:data.getAll('shared').map(String).filter(id=>id!==data.get('goal')),day:localDay(),minutes:Number(data.get('minutes')),done:false}
          if(task.minutes>plan.budget) return report('任务超过每日预算，请拆分或调整预算')
          const d=new Date()
          while(available(plan,task.day)<task.minutes) {
            d.setDate(d.getDate()+1)
            task.day=localDay(d)
          }
          if (await save({...plan,tasks:[...plan.tasks,task]})) {
            form.reset()
            report('已安排至 '+task.day)
          }
        }}>
          <label>{tr("目标")}<select name="goal" value={primary || goals[0]?.id} onChange={e=>selectGoal(e.target.value)}>{goals.map(g=><option key={g.id} value={g.id}>{g.scope}</option>)}</select></label>
          {goals.filter(g=>g.id!==(primary || goals[0]?.id)).map(g=><label key={g.id}><input type="checkbox" name="shared" value={g.id}/>{tr("同时推进")}{g.scope}</label>)}
          <label>{tr("任务名称")}<input name="title" required maxLength={200} pattern=".*\S.*"/></label>
          <label>{tr("分钟")}<input name="minutes" type="number" min="1" max="1440" required defaultValue="25"/></label>
          <button>{tr("安排任务")}</button>
        </form> : <p>{tr("在对话中先讨论并保存长期目标。")}</p>}
        {goals.map(g=>{
          const linked=plan.tasks.filter(t=>t.goal===g.id || t.shared?.includes(g.id))
          const today=localDay()
          const risk=linked.filter(t=>!t.done && (t.day<today || t.day>g.deadline || today>g.deadline))
          const first=risk[0]
          return <article key={g.id}>
            <strong>{g.scope} {tr("· 已完成")} {linked.filter(t=>t.done).length}/{linked.length}</strong>
            {first && <div>
              <p>{tr("进度提醒：")}{risk.length} {tr("项未完成任务已过安排日或无法按期完成。")}</p>
              <button onClick={()=>{
                const next={...plan,budget:Math.min(1440,plan.budget+first.minutes)}
                const d=new Date()
                while(available({...next,tasks:next.tasks.filter(t=>t!==first)},localDay(d))<first.minutes) d.setDate(d.getDate()+1)
                const day=localDay(d)
                propose({next:{...next,tasks:next.tasks.map(t=>t===first?{...t,day}:t)},effect:
                  '每日预算 '+plan.budget+' → '+next.budget+' 分钟；'+first.title+' 安排至 '+day+(day>g.deadline?'，仍晚于截止日':'，不晚于截止日')})
              }}>{tr("预览增时")}</button>
              <button onClick={()=>{
                const rest=[first.goal,...(first.shared??[])].filter(id=>id!==g.id)
                const tasks=plan.tasks.flatMap(t=>t!==first?[t]:rest.length?[{...t,goal:rest[0],shared:rest.slice(1)}]:[])
                propose({next:{...plan,tasks},effect:'从本目标移除「'+first.title+'」；'+(rest.length?'其他目标保留该任务，耗时不变':'释放 '+first.minutes+' 分钟')})
              }}>{tr("预览缩减范围")}</button>
              <button onClick={()=>propose({next:plan,effect:'保留原预算、范围和日期；仍有 '+risk.length+' 项存在延期风险'})}>{tr("预览保持节奏")}</button>
            </div>}
          </article>
        })}
        {preview && <div><p>{preview.effect}</p>
          <button onClick={async()=>{if(preview.next===plan || await save(preview.next)) propose(undefined)}}>{tr("确认方案")}</button>
          <button onClick={()=>propose(undefined)}>{tr("取消方案")}</button></div>}
        <p>{['今日','日历','看板'].map(v=><button key={v} aria-pressed={view===v} onClick={()=>show(v)}>{tr(v)}</button>)}</p>
        {view==='今日' && group(localDay(),t=>t.day===localDay())}
        {view==='日历' && <>
          <button onClick={()=>move(offset(-7))}>{tr("前七天")}</button>
          <input aria-label={tr("起始日")} type="date" value={start} onChange={e=>e.target.value && move(e.target.value)}/>
          <button onClick={()=>move(offset(7))}>{tr("后七天")}</button>
          <div className="planGrid">{Array.from({length:7},(_,n)=>group(offset(n),t=>t.day===offset(n)))}</div>
        </>}
        {view==='看板' && <div className="planGrid">{group('待办',t=>!t.done)}{group('已完成',t=>t.done)}</div>}
      </fieldset>}
    </dialog>,shell ?? document.body)}
  </>
}
