import { useEffect, useState } from 'react'
import './chat.css'

export function Chat({token}: {token: string}) {
  const [mode, choose] = useState(() => localStorage.getItem('ai-mode') ? 'skip' : '')
  const [endpoint, address] = useState(() => localStorage.getItem('ai-address') || 'http://127.0.0.1:11434/v1')
  const [model, select] = useState(() => localStorage.getItem('ai-model') || '')
  const [prompt, draft] = useState('')
  const [result, show] = useState('')
  const [items, list] = useState<{id:string, source:string, region:string, version:string, strict:boolean, excerpt:string}[]>([])
  const [id, pick] = useState("")
  const [allowed, allow] = useState(false)
  const item = items.find(i => i.id === id)
  const service = mode === "local" ? endpoint : "online"
  useEffect(() => {
    allow(false)
    pick("")
    if (mode === "local" || mode === "online") fetch("/api/materials").then(r => r.ok ? r.json() : []).then(list).catch(() => list([]))
  }, [mode])
  const [busy, wait] = useState(false)

  const [usage, report] = useState("")
  useEffect(() => {
    if (!busy && mode) fetch("/api/usage").then(r => r.ok ? r.json() : "用量不可用").then(report).catch(() => report("用量不可用"))
  }, [busy, mode])

  async function send(test: boolean) {
    wait(true)
    show('正在连接…')
    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: {'Content-Type':'application/json', 'X-Session': token},
        body: JSON.stringify({mode, endpoint, model,
          grant: !test && allowed && item ? {id, version:item.version, region:item.region, service} : undefined,
          prompt: test ? 'Reply OK' : prompt})
      })
      if (response.status === 429) return show("预算不足或费用未知，已停止调用")
      if (!response.ok) throw Error()
      const {reply} = await response.json()
      localStorage.setItem('ai-mode', mode)
      localStorage.setItem('ai-model', model)
      if (mode === 'local') localStorage.setItem('ai-address', endpoint)
      show(test ? '连接成功' : reply)
      if (!test) draft('')
    } catch {
      show('连接失败，请检查服务和模型后重试')
    } finally {
      allow(false)
      wait(false)
    }
  }

  return <fieldset className="chat" disabled={busy}>
    {['local','online'].includes(mode) ? <>
      <button onClick={() => {choose(''); show('')}}>切换服务</button>
      {mode === 'local'
        ? <label>服务地址<input value={endpoint} onChange={e => {address(e.target.value); allow(false)}} /></label>
        : <p>在线 API · 仅发送本次消息和授权片段。测试与对话可能产生费用，未配置单价时费用未知。</p>}
      <label>模型名称<input value={model} onChange={e => {select(e.target.value); show('')}} /></label>
      <button disabled={!model.trim()} onClick={() => send(true)}>测试连接</button>
      <div style={{whiteSpace:"pre-wrap"}}>{usage}</div>
      <output>{result}</output>
      {!!items.length && <label>附加资料<select value={id} onChange={e => {pick(e.target.value); allow(false)}}>
        <option value="">不附加</option>
        {items.map(i => <option key={i.id} value={i.id}>{i.region} · {i.source || i.id}</option>)}
      </select></label>}
      {item && (item.strict ? <p>严格本地，禁止发送</p> : <>
        <p>{item.excerpt}</p>
        <label><input type="checkbox" checked={allowed} onChange={e => allow(e.target.checked)}/>
          本次授权将 {item.region} 中的上述片段发送到 {service}</label>
      </>)}
      <label>消息<textarea value={prompt} onChange={e => draft(e.target.value)} /></label>
      <button disabled={!model.trim() || !prompt.trim() || (!!item && !allowed)} onClick={() => send(false)}>发送</button>
    </> : mode === 'skip'
      ? <button onClick={() => choose('')}>配置 AI</button>
      : <>AI 助手
        <button onClick={() => choose('online')}>在线 API</button>
        <button onClick={() => choose('local')}>本地兼容服务</button>
        <button onClick={() => {localStorage.setItem('ai-mode', 'skip'); choose('skip')}}>跳过</button>
      </>}
  </fieldset>
}
