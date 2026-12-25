import { useText } from './Display'
import { Papers } from './Papers'
import { Verification } from './Verification'
import { useRef, useState } from 'react'

const criterion = { dimension: '理解', standard: '' }
const blank = { core:false, body_id:"", source:'外部成果', evidence:'', scope:'', output:'', difficulty:'普通知识学习', criteria:[criterion] }
type Task = typeof blank & {id?:string}

export function Tasks({workspacePath, token, logs, bodies}:{workspacePath:string, bodies:{id:string,name:string}[], token:string, logs:{id?:string,body:string}[]}) {
  const t = useText()
  const tasksUrl='/api/v1/tasks?path='+encodeURIComponent(workspacePath)
  const dialog = useRef<HTMLDialogElement>(null)
  const [tasks, list] = useState<Task[]>([])
  const draftKey = `task-draft:v1:${workspacePath}`
  const [draft, setDraft] = useState<Task>(() => {
    try {
      const saved = JSON.parse(sessionStorage.getItem(draftKey) ?? "null")
      if (!saved?.id && Array.isArray(saved?.criteria) && saved.criteria.length &&
          saved.criteria.every((c:typeof criterion) => typeof c?.dimension === "string" && typeof c.standard === "string") &&
          Object.keys(blank).every(key => typeof saved[key] === typeof blank[key as keyof typeof blank])) return saved
    } catch { /* Browser storage may be unavailable. */ }
    return blank
  })
  const [history, view] = useState<Task | null>(null)
  const task = history ?? draft
  function edit(next:Task) {
    view(null)
    setDraft(next)
    try {
      if (next === blank) sessionStorage.removeItem(draftKey)
      else sessionStorage.setItem(draftKey, JSON.stringify(next))
    } catch { report("浏览器无法保存草稿，刷新后更改可能丢失") }
  }
  const [error, report] = useState('')
  const [busy, saving] = useState(false)
  function change(fields: Partial<Task>) {
    edit({...task,...fields})
  }
  async function open() {
    dialog.current?.showModal()
    report('')
    try {
      const response = await fetch(tasksUrl)
      if (!response.ok) throw Error()
      list(await response.json())
    } catch { report('无法读取任务') }
  }
  async function freeze() {
    saving(true)
    report('')
    try {
      const response = await fetch(tasksUrl, {
        method:'POST', headers:{'Content-Type':'application/json','X-Session':token},
        body:JSON.stringify(task)
      })
      if (!response.ok) throw Error()
      const frozen = await response.json()
      edit(blank)
      view(frozen)
      list([frozen,...tasks])
    } catch { report('无法冻结，请检查内容是否完整') }
    finally { saving(false) }
  }
  return <>
    <Papers token={token}/>
    <button onClick={open}>{t('提交成果')}</button>
    <dialog className="notes" ref={dialog}>
      <button disabled={busy} onClick={()=>dialog.current?.close()}>{t('返回工作区')}</button>
      <button disabled={busy} onClick={()=>edit(blank)}>{t('新建任务')}</button>
      {history && draft !== blank && <button onClick={()=>view(null)}>{t('继续编辑草稿')}</button>}
      {tasks.map(t=><button disabled={busy} key={t.id} onClick={()=>view(t)}>{t.scope}</button>)}
      {task.id ? <Verification key={task.id} id={task.id} criteria={task.criteria} token={token} workspacePath={workspacePath}/> : <h3>{t('待确认核验范围')}</h3>}
      <p>{t('仅阅读不点亮。确认后无法修改，每项标准均需独立通过。')}</p>
      {error && <p role="alert">{t(error)}</p>}
      <form onSubmit={e=>{e.preventDefault(); freeze()}}>
        <fieldset disabled={busy || !!task.id}>
          <legend>{t(task.source)}</legend>
          {!task.id && <label>{t('从日志导入')}<select value="" onChange={e=>{
            const log = logs.find(n=>n.id===e.target.value)
            if (log) edit({...blank, source:'学习日志', body_id:log.id ?? '', evidence:log.body, scope:log.body.trim().split('\n')[0].slice(0,500)})
          }}>
            <option value="" disabled>{t('选择一篇笔记替换草稿')}</option>
            {logs.map(n=><option key={n.id} value={n.id}>{n.body.trim().split('\n')[0]}</option>)}
          </select></label>}
          <label>{t('成果原文')}<textarea required maxLength={32000} value={task.evidence} onChange={e=>change({evidence:e.target.value})}/></label>
          {(!!bodies.length || !!task.body_id) && <label>{t('关联天体')}<select value={task.body_id ?? ''} onChange={e=>change({body_id:e.target.value})}>
            <option value="">{t('不关联')}</option>
            {task.body_id && !bodies.some(b=>b.id===task.body_id) &&
              <option value={task.body_id}>{t('学习日志')} · {task.scope}</option>}
            {bodies.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}
          </select></label>}
          <label>{t('核验范围')}<input required maxLength={500} value={task.scope} onChange={e=>change({scope:e.target.value})}/></label>
          <label><input type="checkbox" checked={task.core ?? false} onChange={e=>change({core:e.target.checked})}/>{t('核心知识')}</label>
          <label>{t('难度')}<select value={task.difficulty} onChange={e=>change({difficulty:e.target.value})}>
            {['简单概念核验','普通知识学习','核心原理理解','综合实践任务','高难度综合项目'].map(d=><option key={d} value={d}>{t(d)}</option>)}
          </select></label>
          <label>{t('独立产出')}<textarea required maxLength={2000} value={task.output} onChange={e=>change({output:e.target.value})}/></label>
          {task.criteria.map((item,i)=>{
            function update(fields:Partial<typeof criterion>) {
              change({criteria:task.criteria.map((c,j)=>j===i ? {...item,...fields} : c)})
            }
            return <div key={i}>
              <label>{t('必需维度')}<select value={item.dimension} onChange={e=>update({dimension:e.target.value})}>
                {['识别','回忆','理解','关联','应用','迁移'].map(d=><option key={d} value={d}>{t(d)}</option>)}
              </select></label>
              <label>{t('验收标准')}<textarea required maxLength={2000} value={item.standard} onChange={e=>update({standard:e.target.value})}/></label>
              {task.criteria.length>1 && <button type="button" onClick={()=>change({criteria:task.criteria.filter((_,j)=>i!==j)})}>{t('移除此项')}</button>}
            </div>
          })}
          {!task.id && <>
            <button type="button" disabled={task.criteria.length>=32} onClick={()=>change({criteria:[...task.criteria,criterion]})}>{t('增加标准')}</button>
            <button>{t('确认并冻结')}</button>
          </>}
        </fieldset>
      </form>
    </dialog>
  </>
}
