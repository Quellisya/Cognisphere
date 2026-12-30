import {useEffect, useRef, useState} from 'react'
import katex from 'katex'
import 'katex/dist/katex.min.css'
import './exam.css'

export type Paper = {modules?:string[],id:string,scope:string,mode:string,minutes:number,total:number,kind:string,points:number,questions:string[]}
type Grade = {score:number,basis:string,cause:string,advice:string}
export type Attempt = {credited?:number,grades?:Grade[],causes?:string[],planned?:boolean,id:string,paper:Paper,answers:string[],marked:boolean[],deadline:number,submitted:boolean,revision:number}

export function Content({value}:{value:string}) {
  return <div className="exam-text">{value.split(/(```[\s\S]*?```|\$\$[\s\S]*?\$\$|\$[^$]+\$)/).map((s,i)=>{
    if(i%2===0) return s
    if(s.startsWith('`')) return <pre key={i}>{s.slice(3,-3)}</pre>
    const n = s.startsWith('$$')?2:1
    return <span key={i} dangerouslySetInnerHTML={{__html:katex.renderToString(s.slice(n,-n),{
      throwOnError:false,displayMode:n===2,maxSize:10
    })}}/>
  })}</div>
}

export function Exam({initial,token}:{initial:Attempt,token:string}) {
  const [exam,set] = useState(initial)
  const [status,report] = useState('已保存')
  const [now,tick] = useState(Date.now)
  const queue = useRef(Promise.resolve())
  const revision = useRef(initial.revision)
  const pending = useRef(0)
  const {paper,answers,marked,submitted} = exam
  const [changes,edit] = useState<Record<number,string>>({})
  const [busy,wait] = useState(false)
  const causes = answers.map((_,i)=>changes[i] ?? exam.causes?.[i] ?? exam.grades?.[i].cause ?? '')
  const modules = paper.modules ?? answers.map(()=>paper.scope)
  async function mark() {
    wait(true)
    try {
      const response = await fetch("/api/v1/exams/"+exam.id+"/mark",{
        method:"POST",headers:{"Content-Type":"application/json","X-Session":token},
        body:JSON.stringify({endpoint:localStorage.getItem("ai-address")||"",model:localStorage.getItem("ai-model")||""})
      })
      if(!response.ok) throw Error()
      set(await response.json())
      report("本地模型评分，仅供参考")
    } catch { report("模型不可用，保留待核验状态") }
    finally { wait(false) }
  }
  async function diagnose(confirm:boolean) {
    wait(true)
    try {
      const response = await fetch('/api/v1/exams/'+exam.id+'/diagnosis',{
        method:'POST',headers:{'Content-Type':'application/json','X-Session':token},
        body:JSON.stringify({causes,confirm})
      })
      if(!response.ok) throw Error()
      set(await response.json())
      report('错因已保存')
    } catch { report('请检查错因与连接后重试') }
    finally { wait(false) }
  }
  const left = Math.max(0, Math.ceil(exam.deadline-now/1000))
  function save(next:Attempt,submit=false) {
    set(next)
    report(submit?'交卷中':'保存中')
    pending.current++
    queue.current = queue.current.then(async()=>{
      try {
        const response = await fetch('/api/v1/exams/'+exam.id,{
          method:'PUT', headers:{'Content-Type':'application/json','X-Session':token},
          body:JSON.stringify({answers:next.answers,marked:next.marked,revision:revision.current,submit})
        })
        if(!response.ok) throw Error()
        const result:Attempt = await response.json()
        revision.current=result.revision
        if(result.submitted) set(result)
        if(pending.current===1) report('已保存')
      } catch { report('保存失败，请检查连接或重新打开试卷') }
      finally { pending.current-- }
    })
  }
  useEffect(()=>{
    if(submitted) return
    const timer = setInterval(()=>tick(Date.now()),500)
    return ()=>clearInterval(timer)
  },[submitted])
  useEffect(()=>{
    if(!left && !submitted) save(exam,true)
  },[left,submitted])
  const locked = submitted || !left || status==='交卷中'
  return <>
    <h2>{paper.scope} · {paper.total} 分</h2>
    <section className="exam-controls">
      <strong>{submitted?'已交卷':`剩余 ${Math.floor(left/60)}:${String(left%60).padStart(2,'0')}`}</strong> · <span>{status}</span>
      <div>答题卡 {answers.map((a,i)=><button key={i} onClick={()=>document.getElementById('answer'+i)?.focus()}>
        {i+1}{a.trim()?' ✓':' ○'}{marked[i]?' ★':''}</button>)}</div>
      {exam.credited !== undefined && <p>独立满分抵扣 {exam.credited} 项到期复习 · 其余按原周期安排</p>}<small>用 $ 包裹公式，三反引号包裹代码。关闭后继续计时，到时自动交卷。</small>
    </section>
    {submitted && !exam.grades && <button disabled={busy} onClick={mark}>本地模型批改</button>}
    {submitted && [...new Set(modules)].map(name=>{
      const count = modules.filter(m=>m===name).length
      const grades = exam.grades?.filter((_,i)=>modules[i]===name) ?? []
      return <p key={name}>{name} · 已评 {grades.length}/{count} · {grades.length?grades.reduce((n,g)=>n+g.score,0):'—'}/{count*paper.points} 分</p>
    })}
    {paper.kind==='单选' && <p>每题填写一个选项字母 A–D。</p>}
    {paper.questions.map((q,i)=><article key={i}>
      <h3>{i+1}. {paper.kind} · {paper.points} 分</h3>
      <Content value={q}/>
      <label><input type="checkbox" checked={marked[i]} disabled={locked}
        onChange={e=>save({...exam,marked:marked.map((m,j)=>i===j?e.target.checked:m)})}/>标记第 {i+1} 题</label>
      <textarea id={'answer'+i} aria-label={`第 ${i+1} 题回答`} rows={4} readOnly={locked} value={answers[i]}
        onChange={e=>save({...exam,answers:answers.map((a,j)=>i===j?e.target.value:a)})}/>
      <Content value={answers[i]}/>
      {submitted && (exam.grades ? <>
        <strong>{modules[i]} · {exam.grades[i].score}/{paper.points} 分</strong>
        <p>判分依据 · {exam.grades[i].basis}</p>
        <p>建议 · {exam.grades[i].advice}</p>
        {exam.grades[i].score < paper.points && <label>第 {i+1} 题错因
          <input maxLength={100} value={causes[i]} disabled={busy} onChange={e=>edit({...changes,[i]:e.target.value})}/>
        </label>}
      </> : <strong>待核验</strong>)}
    </article>)}
    {exam.grades?.some(g=>g.score<paper.points) && <div>
      <button disabled={busy} onClick={()=>diagnose(false)}>保存错因</button>
      {exam.planned ? <p>专项计划已加入目标</p> : <>
        <p>未来七天，每天 15 分钟，独立重做错题并解释错因。</p>
        <button disabled={busy} onClick={()=>diagnose(true)}>确认专项计划</button>
      </>}
    </div>}
    {!submitted && <button disabled={locked} onClick={()=>save(exam,true)}>确认交卷</button>}
    {status.includes('失败') && <button onClick={()=>save(exam)}>重试保存</button>}
  </>
}
