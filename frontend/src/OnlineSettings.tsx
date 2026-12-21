import { useEffect, useState } from 'react'
import { useText } from './Display'

type Settings = {address:string, configured:boolean, custom:boolean, persistent:boolean}

async function request(token:string, action:string, address='', key=''):Promise<Settings> {
  const response = await fetch('/api/v1/provider', {
    method:'POST', headers:{'Content-Type':'application/json','X-Session':token},
    body:JSON.stringify({action,address,key})
  })
  if (!response.ok) throw Error()
  return response.json()
}

export function OnlineSettings({token,model,ready,reset}:{
  token:string, model:string, ready:(value:boolean)=>void, reset:()=>void
}) {
  const t = useText()
  const [settings, setSettings] = useState<Settings>()
  const [address, setAddress] = useState('')
  const [key, setKey] = useState('')
  const [status, report] = useState('')
  const [busy, wait] = useState(false)
  useEffect(()=>{
    let active = true
    request(token,'status').then(value=>{
      if (!active) return
      setSettings(value)
      setAddress(value.address)
      ready(value.configured)
    }).catch(()=>{if(active) report('无法读取配置，请重新保存或清除')})
    return ()=>{active=false}
  },[token,ready])

  async function change(action:'save'|'clear') {
    wait(true)
    reset()
    ready(false)
    try {
      const value = await request(token,action,address,action==='save'?key:'')
      setSettings(value)
      setAddress(value.address)
      setKey('')
      ready(value.configured)
      if (action==='save') {
        localStorage.setItem('ai-mode','online')
        localStorage.setItem('ai-model',model)
      }
      report(action==='save'?'已保存，可测试连接':'已清除界面配置')
    } catch {report('操作失败，请检查 HTTPS 地址、密钥及本机权限')}
    finally {wait(false)}
  }
  return <fieldset className="provider" disabled={busy}>
    <legend>{t('在线 API')} · OpenAI Compatible</legend>
    <small>{t('全局设置，适用于所有工作区。测试和对话可能产生费用。')}</small>
    <label>{t('服务地址')}<input type="url" value={address} disabled={!settings && !status}
      placeholder="https://api.openai.com/v1" onChange={e=>{
        setAddress(e.target.value); setKey(''); ready(false); report(''); reset()
      }}/></label>
    <small>{t('填写基础地址，不含 /chat/completions')}</small>
    <label>{t('API 密钥')}<input type="password" autoComplete="new-password" value={key}
      disabled={!settings && !status} placeholder={settings?.configured && address===settings.address?t('已配置，输入新密钥可替换'):'sk-…'}
      onChange={e=>{setKey(e.target.value);ready(false);report('');reset()}}/></label>
    <small>{settings?.persistent?t('Windows 加密保存，不随工作区导出'):t('密钥仅在本次服务运行期间有效。Docker 重启后请重新配置。')}</small>
    <div>
      <button disabled={!address.trim() || !key.trim() || !model.trim()} onClick={()=>change('save')}>{t('保存配置')}</button>
      {(settings?.custom || (!settings && status)) && <button onClick={()=>change('clear')}>{t('清除配置')}</button>}
    </div>
    <output role="status">{t(status)}</output>
    <small>{t('对话会发送消息、回复偏好、所选记忆和授权片段。')}</small>
  </fieldset>
}
