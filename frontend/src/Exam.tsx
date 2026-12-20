import {useEffect, useRef, useState} from 'react'
import katex from 'katex'
import 'katex/dist/katex.min.css'
import './exam.css'

export type Paper = {id:string,scope:string,mode:string,minutes:number,total:number,kind:string,points:number,questions:string[]}
export type Attempt = {id:string,paper:Paper,answers:string[],marked:boolean[],deadline:number,submitted:boolean,revision:number}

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
      <small>用 $ 包裹公式，三反引号包裹代码。关闭后继续计时，到时自动交卷。</small>
    </section>
    {paper.questions.map((q,i)=><article key={i}>
      <h3>{i+1}. {paper.kind} · {paper.points} 分</h3>
      <Content value={q}/>
      <label><input type="checkbox" checked={marked[i]} disabled={locked}
        onChange={e=>save({...exam,marked:marked.map((m,j)=>i===j?e.target.checked:m)})}/>标记第 {i+1} 题</label>
      <textarea id={'answer'+i} aria-label={`第 ${i+1} 题回答`} rows={4} readOnly={locked} value={answers[i]}
        onChange={e=>save({...exam,answers:answers.map((a,j)=>i===j?e.target.value:a)})}/>
      <Content value={answers[i]}/>
    </article>)}
    {!submitted && <button disabled={locked} onClick={()=>save(exam,true)}>确认交卷</button>}
    {status.includes('失败') && <button onClick={()=>save(exam)}>重试保存</button>}
  </>
}

