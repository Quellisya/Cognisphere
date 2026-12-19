import { useState } from 'react'
import './chat.css'

export function Chat({token}: {token: string}) {
  const [mode, choose] = useState(() => localStorage.getItem('ai-mode') ? 'skip' : '')
  const [endpoint, address] = useState(() => localStorage.getItem('ai-address') || 'http://127.0.0.1:11434/v1')
  const [model, select] = useState(() => localStorage.getItem('ai-model') || '')
  const [prompt, draft] = useState('')
  const [result, show] = useState('')
  const [busy, wait] = useState(false)

  async function send(test: boolean) {
    wait(true)
    show('正在连接…')
    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: {'Content-Type':'application/json', 'X-Session': token},
        body: JSON.stringify({mode, endpoint, model, prompt: test ? 'Reply OK' : prompt})
      })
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
      wait(false)
    }
  }

  return <fieldset className="chat" disabled={busy}>
    {['local','online'].includes(mode) ? <>
      <button onClick={() => {choose(''); show('')}}>切换服务</button>
      {mode === 'local'
        ? <label>服务地址<input value={endpoint} onChange={e => address(e.target.value)} /></label>
        : <p>在线 API · 仅发送本次消息。测试与对话可能产生费用。</p>}
      <label>模型名称<input value={model} onChange={e => {select(e.target.value); show('')}} /></label>
      <button disabled={!model.trim()} onClick={() => send(true)}>测试连接</button>
      <output>{result}</output>
      <label>消息<textarea value={prompt} onChange={e => draft(e.target.value)} /></label>
      <button disabled={!model.trim() || !prompt.trim()} onClick={() => send(false)}>发送</button>
    </> : mode === 'skip'
      ? <button onClick={() => choose('')}>配置 AI</button>
      : <>AI 助手
        <button onClick={() => choose('online')}>在线 API</button>
        <button onClick={() => choose('local')}>本地兼容服务</button>
        <button onClick={() => {localStorage.setItem('ai-mode', 'skip'); choose('skip')}}>跳过</button>
      </>}
  </fieldset>
}

