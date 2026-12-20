import {useState} from 'react'

const catalog = [
  {title:'Python 教程',chapter:'3.1.3 列表',url:'https://docs.python.org/zh-cn/3/tutorial/introduction.html',lang:'中文',fee:'免费',level:'入门',before:'会使用 Python 解释器',terms:['python','列表','list']},
  {title:'Python Tutorial',chapter:'5. Data Structures',url:'https://docs.python.org/3/tutorial/datastructures.html',lang:'English',fee:'免费',level:'进阶',before:'了解列表和循环',terms:['python','列表','list','数据结构']},
  {title:'JavaScript 指南',chapter:'循环与迭代',url:'https://developer.mozilla.org/zh-CN/docs/Web/JavaScript/Guide/Loops_and_iteration',lang:'中文',fee:'免费',level:'入门',before:'了解变量和条件表达式',terms:['javascript','循环','迭代']},
]
export function ExternalResources({context,save}:{context:string,save:(file:File)=>Promise<void>}) {
  const [filters,change]=useState(['全部','全部','全部'])
  const [checks,setChecks]=useState<Record<string,{status:string,time:string}>>({})
  const matches=catalog.map(item=>({item,terms:item.terms.filter(t=>context.toLowerCase().includes(t))})).filter(({item,terms})=>terms.length && [item.lang,item.fee,item.level].every((v,i)=>filters[i]==='全部'||v===filters[i]))
  async function verify(url:string) {
    const update=(status:string)=>setChecks(old=>({...old,[url]:{status,time:new Date().toLocaleString()}}))
    update('正在验证')
    try {
      const response=await fetch(url,{method:'HEAD',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(8000)})
      update(response.ok?'链接可访问':'无法验证')
    } catch {update('无法验证')}
  }
  return <section><h3>相关外部学习资源</h3>
    <p>依据当前笔记在本地匹配；验证只访问所列链接，不发送笔记。</p>
    {['语言','费用','难度'].map((label,i)=><label key={label}>资源{label}<select value={filters[i]} onChange={e=>change(filters.map((v,j)=>i===j?e.target.value:v))}>{['全部',...new Set(catalog.map(x=>[x.lang,x.fee,x.level][i]))].map(v=><option key={v}>{v}</option>)}</select></label>)}
    {!matches.length && <p>没有匹配当前笔记和筛选条件的资源。</p>}
    {matches.map(({item,terms})=>{const check=checks[item.url];return <article key={item.url}>
      <a href={item.url} target="_blank" rel="noreferrer">{item.title}</a>
      <p>章节：{item.chapter} · 难度：{item.level} · 语言：{item.lang} · 费用：{item.fee}</p>
      <p>学习前提：{item.before}。推荐理由：与当前笔记中的「{terms.join('、')}」相关。</p>
      <p aria-live="polite">{check?.status??'未验证'} · 验证时间：{check?.time??'暂无'}</p>
      <button type="button" disabled={check?.status==='正在验证'} onClick={()=>verify(item.url)}>验证链接</button>
      <button type="button" onClick={()=>save(new File([[item.title,item.chapter,item.url,item.lang,item.level,item.fee,item.before].join('\n')],item.title+'.txt'))}>收藏资源</button>
    </article>})}</section>
}

