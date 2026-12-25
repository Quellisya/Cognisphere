import { guideIntent } from './guideIntent'
import { useText } from './Display'
import { usePersonalization } from './Personalization'
import { Maintenance } from "./Maintenance"
import { Comparison, parseAnalogy, type Analogy } from './Analogy'
import { Goals, extractGoal, type Goal } from './Goals'
import { StructurePreview, parseStructure, type Structure } from './Structure'
import { Proposal, parsePlan, type Plan } from './Proposal'
import type { Body } from './BodyEditor'
import { useEffect, useRef, useState } from 'react'
import './chat.css'
import { OnlineSettings } from './OnlineSettings'

export function Chat(props:Parameters<typeof Conversation>[0]) {
  return <Conversation key={props.path} {...props}/>
}

function Conversation({settingsRequest=0,token,path,commit,bodies=[],locate,onLocateKnowledge}: {settingsRequest?:number,locate:(body:Body)=>void,bodies?:Body[],token:string,path?:string,commit?:(added:Body[])=>Promise<void>,onLocateKnowledge?:(plot:import('./V2RSurfaceClient').KnowledgePlot)=>void}) {
  const t=useText()
  const scope=path?'?path='+encodeURIComponent(path):''
  const recordKey = 'galaxy-discussions:' + path
  const [records, save] = useState<Pick<Plan,'name'|'discussion'>[]>(() =>
    JSON.parse(localStorage.getItem(recordKey) || '[]'))
  const [goal, interview] = useState<Goal>()
  const [tree, setTree] = useState<Structure>()
  const [generation, advance] = useState(0)
  const [plan, preview] = useState<Plan>()
  const [mode, choose] = useState(() => {
    const saved = localStorage.getItem('ai-mode')
    return saved && ['local','online','skip'].includes(saved) ? saved : ''
  })
  const [endpoint, address] = useState(() => localStorage.getItem('ai-address') || 'http://127.0.0.1:11434/v1')
  const [model, select] = useState(() => localStorage.getItem('ai-model') || '')
  const [prompt, draft] = useState('')
  const [history, setHistory] = useState<{question:string,answer:string}[]>([])
  const [settings, configure] = useState(false)
  useEffect(()=>{
    if (settingsRequest) {
      configure(true)
      choose(current=>current==='skip'?'':current)
    }
  },[settingsRequest])
  const log = useRef<HTMLDivElement>(null)
  const request = useRef<AbortController | null>(null)
  useEffect(()=>()=>request.current?.abort(),[])
  useEffect(()=>{
    if (log.current) log.current.scrollTop = log.current.scrollHeight
  },[history])
  const [result, show] = useState('')
  const [items, list] = useState<{id:string, source:string, region:string, version:string, strict:boolean, excerpt:string}[]>([])
  const [id, pick] = useState("")
  const [allowed, allow] = useState(false)
  const item = items.find(i => i.id === id)
  const [ready, setReady] = useState(false)
  const service = mode === "local" ? endpoint : "online"
  const personal = usePersonalization(path,service,model,prompt)
  useEffect(() => {
    allow(false)
    pick("")
    if (mode === "local" || mode === "online") fetch("/api/materials"+scope).then(r => r.ok ? r.json() : []).then(list).catch(() => list([]))
  }, [mode,ready,path])
  useEffect(()=>allow(false),[model,prompt,service])
  const [busy, wait] = useState(false)

  const [usage, report] = useState("")
  useEffect(() => {
    if (!busy && mode) fetch("/api/usage").then(r => r.ok ? r.json() : "用量不可用").then(report).catch(() => report("用量不可用"))
  }, [busy, mode])

  const routeUrl = '/api/v1/analogies'
  const [routes, listRoutes] = useState<(Analogy & {id:string, review?:{passed:boolean, reason:string, mechanism:string, boundary:string}})[]>()
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    fetch(routeUrl, {signal:controller.signal, headers:{'X-Workspace':encodeURIComponent(path)}}).then(async response => {
      if (response.ok) listRoutes(await response.json())
    }).catch(()=>{if (!controller.signal.aborted) show('航线加载失败')})
    return ()=>controller.abort()
  }, [path,routeUrl])
  const [drafts, edit] = useState<Record<string,string>>({})
  const [failure, failed] = useState("")
  const [candidate, suggest] = useState<Analogy>()
  const [requirements, remember] = useState<string[]>([])
  const [topic, setTopic] = useState('')
  const [pending, clarify] = useState<{kind:'galaxy'|'structure',message:string}>()
  useEffect(()=>{
    setTopic('')
    clarify(undefined)
    preview(undefined)
    setTree(undefined)
    remember([])
  },[service,model])
  async function send(test: boolean, galaxy=false, structure=false, longTerm=false, analogy=false) {

    const ordinary = !test && !galaxy && !structure && !longTerm && !analogy
    const intent = ordinary && path ? guideIntent(prompt) : 'chat'
    function answer(text:string) {
      setHistory(previous=>[...previous,{question:prompt,answer:text}])
      show('')
      draft('')
      allow(false)
    }
    if (ordinary && intent!=='chat') clarify(undefined)
    if (intent==='inspect') return answer('自动巡检尚未接入，请在更多工具中查看维护功能。')
    if (intent==='review') return answer('对话复习尚未接入，请打开复习面板。')
    if (intent==='clarify') return answer('你想对哪个知识点做什么？')
    if (intent==='revise' && !plan && !tree) return answer('要修改哪份方案？请先生成预览。')
    if (intent==='structure' && /注意/.test(prompt) && !/心理学|机器学习|人工智能|Transformer|深度学习/i.test(prompt)) {
      clarify({kind:'structure',message:prompt})
      return answer('你说的注意是心理学还是机器学习中的概念？')
    }
    if (intent==='galaxy' && /^(我?想学(习)?|创建|新建)(一个)?(星系|人工智能)?[。！!]*$/.test(prompt.trim())) {
      clarify({kind:'galaxy',message:prompt})
      return answer('你希望从哪个具体概念或项目开始？')
    }
    if (intent!=='lookup' && mode==='online' && !ready) return show(t('请先保存 API 配置'))
    const continuation = ordinary && intent==='chat' ? pending : undefined
    const ordinal = intent==='revise' && prompt.match(/第([一二三四五六七八九十\d]+)项/)
    const index = ordinal ? (/^\d+$/.test(ordinal[1]) ? Number(ordinal[1])-1 : '一二三四五六七八'.split('').indexOf(ordinal[1])) : -1
    if (ordinal && !plan?.branches[index]) return answer('请指定星系预览中已有的分支序号。')
    galaxy ||= intent==='galaxy' || continuation?.kind==='galaxy' || (intent==='revise' && !!plan)
    structure ||= intent==='structure' || continuation?.kind==='structure' || (intent==='revise' && !!tree)
    const input = intent==='revise' ? JSON.stringify({requirements,plan,tree,message:prompt})
      : continuation ? continuation.message+'\n补充：'+prompt : prompt
    wait(true)
    show('正在连接…')
    const controller = new AbortController()
    request.current = controller
    const timer = window.setTimeout(()=>controller.abort(),35000)
    try {
      if (intent==='lookup' && path) {
        const result = await fetch('/api/v2/retrieve',{
          method:'POST', signal:controller.signal,
          headers:{'Content-Type':'application/json','X-Workspace':encodeURIComponent(path),'X-Session':token},
          body:JSON.stringify({path,query:prompt})
        })
        if (!result.ok) return show('本地检索不可用，请重试')
        const data = await result.json()
        if (typeof data.answer!=='string') throw Error()
        if (!controller.signal.aborted) answer(data.answer)
        return
      }
      const resolved = test ? model : personal.resolve(analogy?'类比发现':longTerm?'目标提取':structure?'知识结构':galaxy?'星系规划':'对话')
      const outgoing = test ? 'Reply OK' : analogy ?
            '发现输入概念的一条跨领域类比，不可视为等价。只输出 JSON {"target":"另一领域的概念，最多80字","shared":"共同机制","difference":"具体差异","limit":"类比失效条件"}。输入：'+prompt : longTerm ?
            '从用户消息提取长期目标，仅返回 JSON。types 为考试、实践、知识、能力、探索的多选数组，scope 范围，deadline 期限 YYYY-MM-DD，budget 时间预算，outcome 可验证成果。未知字段省略，禁止推测。消息：' + prompt : structure ?
            '为知识补齐从最上层到输入概念的归属路径及直属下游，名称唯一，合计最多16项。仅输出 JSON，示例 {"path":["人工智能","机器学习","深度学习","注意力机制"],"children":["Query","Key","Value"]}。输入：'+input : galaxy ?
            '与用户规划一个星系。discussion 讨论定义、相关性、范围、发展路径和连接。分支按重要性排序，1至8个，每个名称不超过80字。只输出 JSON {"name":"名称","discussion":"讨论","branches":["重点分支"]}。用户需求：' + input :
            mode==='local' && topic && /它|这个|那个|刚才|上面|继续说/.test(prompt)
              ? JSON.stringify({previousQuestion:topic,message:prompt}) : prompt
      const response = await fetch('/api/chat'+scope, {
        method: 'POST', signal:controller.signal,
        headers: {'Content-Type':'application/json', 'X-Session': token},
        body: JSON.stringify({mode, endpoint,
          model:resolved, prompt:outgoing,
          ...(!test && personal.context),
          ...(!test && allowed && item ? {purpose:outgoing, grant:{id,version:item.version,region:item.region,service,model:resolved,purpose:outgoing}} : {})})
      })
      if (controller.signal.aborted) return
      if (response.status === 429) return show("预算不足或费用未知，已停止调用")
      if ([408,504].includes(response.status)) return show(t('连接超时，请重试'))
      if (!response.ok) throw Error()
      const {reply} = await response.json()
      if (controller.signal.aborted) return
      if (typeof reply!=='string' || !reply.trim()) return show('回复格式无效，请重试')
      localStorage.setItem('ai-mode', mode)
      localStorage.setItem('ai-model', model)
      if (mode === 'local') localStorage.setItem('ai-address', endpoint)
      if (analogy) {
        try { suggest(parseAnalogy(prompt.trim(),reply)) }
        catch { return show('类比格式无效，请重试') }
        return show('')
      }
      if (longTerm) {
        try { interview(extractGoal(reply)) }
        catch { return show('目标格式无效，请重试') }
        show('')
        draft('')
        return
      }
      if (structure) {
        try { setTree(parseStructure(reply)); advance(n=>n+1); preview(undefined) }
        catch { return show('结构格式无效，请重试') }
        remember(intent==='revise'?[...requirements,prompt]:[input])
        clarify(undefined)
        answer('已生成结构预览，尚未导入。')
        return
      }
      if (galaxy) {
        try {
          const next = parsePlan(reply)
          if (ordinal && plan) {
            const replacement = next.branches[index]
            if (!replacement || plan.branches.includes(replacement)) throw Error()
            preview({...plan, branches:plan.branches.map((name,i)=>i===index?replacement:name)})
          } else { preview(next); advance(n=>n+1) }
          remember(intent==='revise'?[...requirements,prompt]:[input])
          setTree(undefined)
          clarify(undefined)
        }
        catch { return show('方案格式无效，请重试') }
        answer('已生成星系预览，尚未导入。')
        return
      }
      configure(false)
      if (test) return show(t('连接成功'))
      if (mode==='local' && outgoing===prompt) setTopic(prompt)
      setHistory(previous=>[...previous,{question:prompt,answer:reply}])
      show('')
      draft('')
    } catch (error) {
      show(controller.signal.aborted || (error instanceof DOMException && error.name==='TimeoutError')
        ? t('连接超时，请重试') : t('连接失败，请检查服务和模型后重试'))
    } finally {
      window.clearTimeout(timer)
      if (controller.signal.aborted) show(controller.signal.reason==='cancel'?'已取消发送':t('连接超时，请重试'))
      request.current = null
      personal.reset()
      allow(false)
      wait(false)
    }
  }

  const enabled = mode==='local' || mode==='online'
  const configured = enabled && !!model.trim() && (mode==='local' || ready)
  const localAction = path && ['lookup','inspect','review','clarify'].includes(guideIntent(prompt))
  return <fieldset className="chat" disabled={busy}>
    {busy && request.current && <legend><button onClick={()=>request.current?.abort('cancel')}>取消发送</button></legend>}
    {!enabled ? mode==='skip'
      ? <button onClick={() => choose('')}>{t('配置 AI')}</button>
      : <div className="guide-options">
        <p>{t('先写下问题，选择服务后即可发送。')}</p>
        <button onClick={() => {configure(true); choose('online')}}>{t('在线 API')}</button>
        <button onClick={() => {configure(true); choose('local')}}>{t('本地兼容服务')}</button>
        <button onClick={() => {localStorage.setItem('ai-mode', 'skip'); choose('skip')}}>{t('跳过')}</button>
      </div>
      : <>
      <div className="guide-row">
        <span>{t(mode==='local'?'本地兼容服务':'在线 API')} · {model || '—'}</span>
        <button aria-expanded={settings} onClick={()=>configure(!settings)}>{t('配置 AI')}</button>
      </div>
      <div hidden={!settings}>
      <button onClick={() => {personal.reset(); setReady(false); choose(''); show('')}}>{t('切换服务')}</button>
      <label>{t('模型名称')}<input value={model} placeholder="gpt-4o-mini" onChange={e => {select(e.target.value); show('')}} /></label>
      {mode === 'local'
        ? <label>{t('服务地址')}<input value={endpoint} onChange={e => {personal.reset(); address(e.target.value); allow(false)}} /></label>
        : <OnlineSettings token={token} model={model} ready={setReady} reset={()=>{
          personal.reset(); allow(false); show('')
        }}/> }
      <button disabled={!model.trim() || (mode==='online' && !ready)} onClick={() => send(true)}>{t('测试连接')}</button>
      <small>{t('测试仅发送 Reply OK')}</small>
      <div style={{whiteSpace:"pre-wrap"}}>{usage}</div>
      </div>
      {!settings && !configured && <p>{t(mode==='online'?'请先配置服务。Docker 重启后请重新配置在线密钥。':'请填写模型名称')}</p>}
    </>}
    <div role="log" aria-label={t('消息历史')} ref={log}>
      {!history.length && <p>{t('想从哪个概念开始？可以告诉我你的学习目标，或直接提问。')}</p>}
      {history.map(({question,answer},index)=><article key={index}>
        <p className="guide-question">{question}</p>
        <small>{t('AI 向导')}</small>
        <p>{answer}</p>
      </article>)}
    </div>
    <output>{result}</output>
    {enabled && <>
      {plan && <Proposal key={generation} plan={plan} revise={() => {
        draft('修改方案：')
      }} commit={async added => {
        wait(true)
        try {
          await commit!(added)
          preview(undefined)
          show('已导入星系')
        } catch { show('导入失败，请重试') }
        finally { wait(false) }
      }}/>}
      {plan && <button onClick={()=>preview(undefined)}>取消预览</button>}
      {plan && <button onClick={() => {
        const next = [{name:plan.name, discussion:plan.discussion}, ...records]
        localStorage.setItem(recordKey, JSON.stringify(next))
        save(next)
        preview(undefined)
        show('已记录在本浏览器')
      }}>仅记录</button>}
      {tree && <StructurePreview key={generation} tree={tree} bodies={bodies} cancel={()=>setTree(undefined)} commit={async added=>{
        wait(true)
        try {
          await commit!(added)
          setTree(undefined)
          show('已补齐结构 · 待核验')
        } catch { show('导入失败，请重试') }
        finally { wait(false) }
      }}/>}
      {candidate && <>
        <Comparison route={candidate}/>
        <button onClick={async ()=>{
          wait(true)
          try {
            const response = await fetch(routeUrl, {
              method:'POST', headers:{'X-Workspace':encodeURIComponent(path || ''),'Content-Type':'application/json','X-Session':token},
              body:JSON.stringify(candidate)
            })
            if (!response.ok) throw Error()
            listRoutes(await response.json())
            suggest(undefined)
          } catch { show('航线保存失败，请重试') }
          finally { wait(false) }
        }}>确认航线</button>
        <button onClick={()=>suggest(undefined)}>拒绝类比</button>
      </>}
      <details>
        <summary>{t('上下文')} · {item ? item.source || item.id : t('当前消息与偏好')}</summary>
        <small>{t('本地指代追问会附上前一问题，修订会附上当前方案与要求。勾选的记忆与授权资料随本次消息发送。')}</small>
        {personal.panel}
      {!!items.length && <label>{t('附加资料')}<select value={id} onChange={e => {pick(e.target.value); allow(false)}}>
        <option value="">{t('不附加')}</option>
        {items.map(i => <option key={i.id} value={i.id}>{i.region} · {i.source || i.id}</option>)}
      </select></label>}
      {item && (item.strict ? <p>{t('严格本地，禁止发送')}</p> : <>
        <p>{item.excerpt}</p>
        <label><input type="checkbox" checked={allowed} onChange={e => allow(e.target.checked)}/>
          本次授权将 {item.region} 中的上述片段发送到 {service}</label>
      </>)}
      </details>
      <details>
        <summary>{t('更多工具')}</summary>
      {path && !plan && !tree && !candidate && <button disabled={!model.trim() || !prompt.trim() || prompt.trim().length > 80 || (!!item && !allowed)}
        onClick={() => send(false,false,false,false,true)}>{t('发现类比')}</button>}
      {path && <Maintenance {...{path,token,mode,endpoint,model:personal.resolve("维护")}}/>}
      {path && !plan && !tree && !goal && <button disabled={!model.trim() || !prompt.trim() || (!!item && !allowed)}
        onClick={() => send(false,false,false,true)}>{t('讨论长期目标')}</button>}
      {path && !plan && !tree && !goal && <button disabled={!model.trim() || !prompt.trim() || (!!item && !allowed)}
        onClick={() => send(false,false,true)}>{t('补齐结构')}</button>}
      {path && !plan && !tree && !goal && <button disabled={!model.trim() || !prompt.trim() || (!!item && !allowed)}
        onClick={() => send(false,true)}>{t('讨论星系')}</button>}
    {routes?.length === 0 && <p>{t('暂无类比航线')}</p>}
    {routes?.map(route => <section key={route.id}>
      <h3>类比航线 · {route.review?.passed?"已点亮":"待核验"}</h3>
      <Comparison route={route}/>
      {route.review && <p>{route.review.reason}</p>}
      {!route.review?.passed && <fieldset disabled={busy}>
        <legend>独立解释后提交至本地模型核验</legend>
        {(["mechanism","boundary"] as const).map(key=><label key={key}>
          {key==="mechanism"?"解释共同机制":"解释类比边界"}
          <textarea value={drafts[route.id+key]??""}
            onChange={e=>edit({...drafts,[route.id+key]:e.target.value})}/>
        </label>)}
        <button disabled={!drafts[route.id+"mechanism"]?.trim() || !drafts[route.id+"boundary"]?.trim()} onClick={async ()=>{
          wait(true)
          failed("")
          try {
            const response = await fetch(routeUrl+"/"+route.id+"/verify",{
              method:"POST",headers:{"X-Workspace":encodeURIComponent(path||""),"Content-Type":"application/json","X-Session":token},
              body:JSON.stringify({endpoint,model:personal.resolve("航线核验"),mechanism:drafts[route.id+"mechanism"],boundary:drafts[route.id+"boundary"]})
            })
            if (!response.ok) throw Error()
            listRoutes(await response.json())
          } catch {failed(route.id)}
          finally {wait(false)}
        }}>核验航线</button>
        {failure===route.id && <p role="alert">请检查本地模型配置后重试</p>}
      </fieldset>}
    </section>)}
    {!!records.length && <details><summary>星系讨论记录</summary>
      {records.map(({name,discussion},i) => <article key={i}><strong>{name}</strong><p>{discussion}</p></article>)}
    </details>}
      </details>
    {path && <Goals bodies={bodies} locate={locate} token={token} path={path} onLocateKnowledge={onLocateKnowledge} draft={goal} interview={interview}/>}
    </>}
    <div className="guide-compose">
      <textarea aria-label={t('消息')} placeholder={t('我想学人工智能，从注意力机制开始')} rows={3}
        value={prompt} onChange={e => draft(e.target.value)} />
      <button disabled={!prompt.trim() || (!localAction && (!configured || (!!item && !allowed)))} onClick={() => send(false)}>{t('发送')}</button>
    </div>
  </fieldset>
}
