import { useRef, useState } from 'react'

type Options = {attempts:Attempt[],scopes:string[], materials:Record<string,string>, goals:{id:string,scope:string,outcome:string}[]}
import { Exam, Content, type Attempt, type Paper } from './Exam'

export function Papers({token}:{token:string}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [options, setOptions] = useState<Options>()
  const [mode, setMode] = useState('模拟卷')
  const [paper, show] = useState<Paper>()
  const [busy, wait] = useState(false)
  const [error, report] = useState('')
  const [exam, enter] = useState<Attempt>()
  async function start(id:string) {
    wait(true)
    try {
      const response = await fetch("/api/v1/exams/"+id,{method:"POST",headers:{"X-Session":token}})
      if(!response.ok) throw Error()
      enter(await response.json())
    } catch { report("无法启动考试") }
    finally { wait(false) }
  }
  async function open() {
    enter(undefined)
    show(undefined)
    setOptions(undefined)
    dialog.current?.showModal()
    report('')
    try {
      const response = await fetch('/api/v1/papers')
      if (!response.ok) throw Error()
      setOptions(await response.json())
    } catch { report('无法读取组卷资料') }
  }
  async function generate(form:HTMLFormElement) {
    wait(true)
    report('')
    const data = new FormData(form)
    try {
      const response = await fetch('/api/v1/papers', {
        method:'POST', headers:{'Content-Type':'application/json','X-Session':token},
        body:JSON.stringify({...Object.fromEntries(data), mode, materials:data.getAll('materials'),
          endpoint:localStorage.getItem('ai-address') || '', model:localStorage.getItem('ai-model') || ''})
      })
      if (!response.ok) throw Error()
      show(await response.json())
    } catch { report('组卷失败，请检查本地模型、范围和资料后重试') }
    finally { wait(false) }
  }
  return <>
    <button onClick={open}>配置试卷</button>
    <dialog className="notes examination" ref={dialog}>
      <button onClick={()=>dialog.current?.close()}>关闭试卷</button>
      {error && <p role="alert">{error}</p>}
      {(exam || paper) && <button onClick={()=>window.print()}>打印 / 保存 PDF</button>}
      {exam ? <Exam initial={exam} token={token}/> : paper ? <>
        <h3>{paper.mode} · {paper.minutes} 分钟 · {paper.total} 分</h3>
        {paper.questions.map((q,i)=><div key={i}>{i+1}. {paper.kind}（{paper.points} 分）<Content value={q}/></div>)}
        <button disabled={busy} onClick={()=>start(paper.id)}>开始独立考试</button>
        <button onClick={()=>show(undefined)}>重新组卷</button>
      </> : options && <form onSubmit={e=>{e.preventDefault(); generate(e.currentTarget)}}>
        {options.attempts.map(a=><p key={a.id}>{a.paper.scope} · {new Date(a.deadline*1000).toLocaleString()}
          <button type="button" onClick={()=>enter(a)}>{a.submitted?"查看答卷":"继续考试"}</button></p>)}
        <label>试卷模式<select value={mode} onChange={e=>setMode(e.target.value)}>
          <option>模拟卷</option><option>摸底卷</option></select></label>
        <label>关联目标<select name="goal"><option value="">自定范围</option>
          {options.goals.map(g=><option value={g.id} key={g.id}>{g.scope} · {g.outcome}</option>)}</select></label>
        {mode==='摸底卷' ? <>
          <label>已核验范围<select required name="scope">
            {options.scopes.map(s=><option key={s}>{s}</option>)}</select></label>
          <p>{options.scopes.length?'避开已独立通过的标准':'请先完成独立核验'}</p>
        </> : <label>考试范围<input required name="scope"/></label>}
        <fieldset><legend>教材、大纲与往届试题（最多 10 份，每份前 6000 字）</legend>
          {Object.entries(options.materials).map(([id,name])=><label key={id}>
            <input type="checkbox" name="materials" value={id}/>{name}</label>)}
          {!Object.keys(options.materials).length && '可从知识节点导入资料'}
        </fieldset>
        <label>题型<select name="kind"><option>简答</option><option>单选</option><option>论述</option><option>计算</option><option>案例分析</option></select></label>
        <label>试题难度<select name="difficulty"><option>基础</option><option>中等</option><option>困难</option></select></label>
        <label>题数<input required type="number" name="count" min="1" max="50" defaultValue="2"/></label>
        <label>每题分值<input required type="number" name="points" min="1" max="100" defaultValue="10"/></label>
        <label>时长（分钟）<input required type="number" name="minutes" min="1" max="600" defaultValue="120"/></label>
        <button disabled={busy}>{busy?'本地组卷中…':'生成试卷'}</button>
      </form>}
    </dialog>
  </>
}
