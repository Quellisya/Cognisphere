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


import {GuideError,guideTest,guideSettings,saveGuideSettings,type GuideSettings,type GuideMode,type SettingsRequest} from './GuideClient'
const modeLabel:Record<GuideMode,string>={skip:'仅离线',local:'本地兼容服务',online:'在线 API'}
export function ScopedGuideSettings({path,token,saved,onSaved}:{path:string;token:string;saved?:GuideSettings;onSaved:(settings:GuideSettings)=>void}){
  const [mode,choose]=useState<GuideMode>(saved?.mode??'skip')
  const [model,select]=useState(saved?.model??'')
  const [endpoint,setEndpoint]=useState(saved?.endpoint||'http://127.0.0.1:11434/v1')
  const [address,setAddress]=useState(saved?.address||'')
  const [key,setKey]=useState(''),[paid,authorize]=useState(false)
  const [busy,wait]=useState(false),[status,report]=useState(''),[failure,fail]=useState(false)
  const [dirty,setDirty]=useState(false)
  useEffect(()=>{if(!saved||dirty)return;choose(saved.mode);select(saved.model||'');setEndpoint(saved.endpoint||'http://127.0.0.1:11434/v1');setAddress(saved.address||'')},[saved?.revision,saved?.mode,saved?.configured,dirty])
  function changed(fn:()=>void){fn();setDirty(true);authorize(false);report('');fail(false)}
  function switchMode(next:GuideMode){changed(()=>{choose(next);select(next==='local'?saved?.localModel??(saved?.mode==='local'?saved.model:''):next==='online'?saved?.onlineModel??(saved?.mode==='online'?saved.model:''):'');setKey('')})}
  const unchanged=saved?.mode===mode&&saved?.model===model&&(!saved?.configured||mode==='skip'||mode==='local'&&saved.endpoint===endpoint||mode==='online'&&saved.address===address&&!key)
  const localValid=(()=>{try{const url=new URL(endpoint);return url.protocol==='http:'&&['localhost','127.0.0.1','[::1]'].includes(url.hostname)&&!url.username&&!url.password&&!url.search&&!url.hash}catch{return false}})()
  const onlineValid=(()=>{try{const url=new URL(address);return url.protocol==='https:'&&!url.username&&!url.password&&!url.search&&!url.hash}catch{return false}})()
  const keepKey=!!(saved?.onlineConfigured||saved?.configured&&saved.mode==='online')&&saved?.address===address
  const valid=mode==='skip'||!!model.trim()&&(mode==='local'?localValid:onlineValid&&(!!key.trim()||keepKey))
  async function save(extra:Partial<SettingsRequest>={}){
    if(busy)return;wait(true);fail(false);report('正在保存…')
    try{const target=extra.mode??mode;const body:SettingsRequest={path,mode:target,...(typeof saved?.revision==='number'?{expectedRevision:saved.revision}:{}),...(target==='skip'?{}:{model:model.trim()}),...(target==='local'?{endpoint:endpoint.trim()}:target==='online'&&!extra.useLegacy?{address:address.trim(),...(key.trim()?{key}:{})}:{}),...extra}
      const result=await saveGuideSettings(token,body);setDirty(false);setKey('');authorize(false);onSaved(result);report(result.mode==='skip'?'已保存离线模式，不调用模型。':'已保存配置。请显式测试连接。')
    }catch(e){fail(true);report(e instanceof Error?e.message:'保存失败，请检查配置。');if(e instanceof GuideError&&e.status===409){try{onSaved(await guideSettings(path));report('配置已在另一处更改，已读取最新状态；当前输入保留，请核对后重试保存。')}catch{}}}finally{wait(false)}
  }
  async function test(kind:'connection'|'native-tools'){
    if(!saved?.configured||dirty||busy||saved.mode==='online'&&!paid)return
    wait(true);report('正在测试…');fail(false)
    try{const result=await guideTest(token,path,kind,paid);fail(result.status==='failed'||result.status==='unsupported');report(result.message||result.status);onSaved(await guideSettings(path))}
    catch(e){fail(true);report(e instanceof Error?e.message:'连接失败，请检查服务和模型后重试。')}finally{wait(false);authorize(false)}
  }
  return <section data-testid="v2r-guide-settings" className="cg-service-settings" aria-label="AI 服务配置">
    <header><div><h3>AI 服务配置</h3><p>本工作区 · 配置后不会自动调用模型</p></div><span className="cg-service-chip">{saved?modeLabel[saved.mode]:'未读取'}</span></header>
    <div role="group" aria-label="服务模式" className="cg-service-modes">{(['skip','local','online'] as const).map(value=><button type="button" key={value} aria-pressed={mode===value} disabled={busy} onClick={()=>switchMode(value)}>{value==='skip'?'跳过 / 仅离线':modeLabel[value]}</button>)}</div>
    {mode==='skip'?<p>可继续搜索、阅读、复习和手动整理；向导不发起模型请求。</p>:<>
      <label>模型名称<input maxLength={256} value={model} disabled={busy} placeholder={mode==='local'?'如 qwen3':'输入服务支持的模型名'} onChange={e=>changed(()=>select(e.target.value))}/></label>
      <label>服务地址<input type="url" value={mode==='local'?endpoint:address} disabled={busy} placeholder={mode==='local'?'http://127.0.0.1:11434/v1':'https://api.example.com/v1'} onChange={e=>changed(()=>{if(mode==='local')setEndpoint(e.target.value);else{setAddress(e.target.value);setKey('')}})}/></label>
      <small>{mode==='local'?'仅 HTTP 本机回环兼容服务，不含 /chat/completions。':'仅 HTTPS 基础地址，不含 /chat/completions。'}</small>
      {mode==='online'&&<><label>API 密钥<input type="password" autoComplete="new-password" disabled={busy} value={key} onChange={e=>changed(()=>setKey(e.target.value))} placeholder={keepKey?'已配置，留空保留原密钥':'输入密钥'}/></label>
        <small>{saved?.persistent?'Windows 安全加密保存，密钥不回显、不随工作区导出。':'密钥仅在本次服务运行期间有效，不随工作区导出。'}</small>
        {saved?.legacyAvailable&&<button disabled={busy||!model.trim()} onClick={()=>void save({mode:'online',useLegacy:true,key:undefined,address:undefined})}>采用旧版 API 配置（仅此工作区）</button>}</>}
    </>}
    <div className="cg-service-actions"><button className="cg-primary" disabled={busy||!valid||!dirty&&!!unchanged} onClick={()=>void save()}>保存配置</button>
      {(saved?.onlineConfigured||saved?.mode==='online'&&saved.configured)&&<button disabled={busy} onClick={()=>void save({mode:'skip',clearKey:true,key:undefined,address:undefined})}>清除本工作区密钥</button>}
    </div>
    {saved?.configured&&saved.mode!=='skip'&&<section className="cg-service-diagnostics" aria-label="连接诊断">
      <p>连接：{saved.connection==='ok'?'成功':saved.connection==='failed'?'失败':'尚未测试'} · 原生工具调用：{saved.nativeTools==='supported'?'支持':saved.nativeTools==='unsupported'?'不支持':saved.nativeTools==='failed'?'测试失败':'尚未测试'}</p>
      <small>测试仅发送固定协议测试内容，不发送草稿、笔记、记忆或偏好；工具调用测试只检查模型返回，不执行任何命令。</small>
      {saved.mode==='online'&&<label className="cg-inline-check"><input type="checkbox" checked={paid} disabled={busy||dirty} onChange={e=>authorize(e.target.checked)}/>授权本次付费测试（可能产生费用）</label>}
      <div className="cg-service-actions"><button disabled={busy||dirty||saved.mode==='online'&&!paid} onClick={()=>void test('connection')}>测试连接</button>
        <button disabled={busy||dirty||saved.mode==='online'&&!paid} onClick={()=>void test('native-tools')}>测试工具调用</button></div>
      {dirty&&<small>先保存更改，测试始终使用已保存的服务。</small>}
    </section>}
    {status&&<p role={failure?'alert':'status'}>{status}</p>}
    {failure&&<button disabled={busy} onClick={async()=>{wait(true);try{onSaved(await guideSettings(path));report('已刷新保存状态，当前输入保留。');fail(false)}catch{report('读取配置失败，请重试。')}finally{wait(false)}}}>刷新配置状态</button>}
  </section>
}
