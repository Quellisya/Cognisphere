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
export function ScopedGuideSettings({path,token,saved,onSaved,onEnable,directFee,setDirectFee}:{path:string;token:string;saved?:GuideSettings;onSaved:(settings:GuideSettings)=>void;onEnable?:(settings:GuideSettings)=>Promise<void>;directFee?:string;setDirectFee?:(v:string)=>void}){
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
  async function save(extra:Partial<SettingsRequest>={},enable=false){
    if(busy)return;wait(true);fail(false);report('正在保存…')
    try{const target=extra.mode??mode;const body:SettingsRequest={path,mode:target,...(typeof saved?.revision==='number'?{expectedRevision:saved.revision}:{}),...(target==='skip'?{}:{model:model.trim()}),...(target==='local'?{endpoint:endpoint.trim()}:target==='online'&&!extra.useLegacy?{address:address.trim(),...(key.trim()?{key}:{})}:{}),...extra}
      const result=enable&&!dirty&&saved?.configured?saved:await saveGuideSettings(token,body);setDirty(false);setKey('');authorize(false);onSaved(result);if(enable&&onEnable){await onEnable(result);report('直接向导已启用。返回对话，直接发送你的请求。')}else report(result.mode==='skip'?'已保存离线模式，不调用模型。':'配置已保存，尚未启用直接向导。')
    }catch(e){fail(true);report(e instanceof Error?e.message:'保存失败，请检查配置。');if(e instanceof GuideError&&e.status===409){try{onSaved(await guideSettings(path));report('配置已在另一处更改，已读取最新状态；当前输入保留，请核对后重试保存。')}catch{}}}finally{wait(false)}
  }
  async function test(kind:'connection'|'native-tools'){
    if(!saved?.configured||dirty||busy||saved.mode==='online'&&!paid)return
    wait(true);report('正在测试…');fail(false)
    try{const result=await guideTest(token,path,kind,paid);fail(result.status==='failed'||result.status==='unsupported');report(result.message||result.status);onSaved(await guideSettings(path))}
    catch(e){fail(true);report(e instanceof Error?e.message:'连接失败，请检查服务和模型后重试。')}finally{wait(false);authorize(false)}
  }
  return <section data-testid="v2r-guide-settings" className="cg-service-settings" aria-label="AI 服务配置">
    <header><div><h3>AI 服务配置</h3><p>本工作区 · 一次启用，之后直接输入；在线服务可能收费</p></div><span className="cg-service-chip">{saved?modeLabel[saved.mode]:'未读取'}</span></header>
    <div role="group" aria-label="服务模式" className="cg-service-modes">{(['skip','local','online'] as const).map(value=><button type="button" key={value} aria-pressed={mode===value} disabled={busy} onClick={()=>switchMode(value)}>{value==='skip'?'跳过 / 仅离线':modeLabel[value]}</button>)}</div>
    {mode==='skip'?<p>可继续搜索、阅读、复习和手动整理；向导不发起模型请求。</p>:<>
      <label>模型名称<input maxLength={256} value={model} disabled={busy} placeholder={mode==='local'?'如 qwen3':'输入服务支持的模型名'} onChange={e=>changed(()=>select(e.target.value))}/></label>
      <label>服务地址<input type="url" value={mode==='local'?endpoint:address} disabled={busy} placeholder={mode==='local'?'http://127.0.0.1:11434/v1':'https://api.example.com/v1'} onChange={e=>changed(()=>{if(mode==='local')setEndpoint(e.target.value);else{setAddress(e.target.value);setKey('')}})}/></label>
      <small>{mode==='local'?'仅 HTTP 本机回环兼容服务，不含 /chat/completions。':'仅 HTTPS 基础地址，不含 /chat/completions。'}</small>
      {mode==='online'&&<><label>API 密钥<input type="password" autoComplete="new-password" disabled={busy} value={key} onChange={e=>changed(()=>setKey(e.target.value))} placeholder={keepKey?'已配置，留空保留原密钥':'输入密钥'}/></label>
        <small>{saved?.persistent?'Windows 安全加密保存，密钥不回显、不随工作区导出。':'密钥仅在本次服务运行期间有效，不随工作区导出。'}</small>
        {saved?.legacyAvailable&&<button disabled={busy||!model.trim()} onClick={()=>void save({mode:'online',useLegacy:true,key:undefined,address:undefined})}>采用旧版 API 配置（仅此工作区）</button>}</>}
    </>}
    {onEnable&&mode!=='skip'&&<div className="cg-direct-activate"><p>直接向导只发送你输入的内容。可聊天、生成建星和拓展候选；不读取私人资料，不自动正式写入。{mode==='online'?'启用后使用此在线服务，可能产生费用。':''}</p>
    <details><summary>默认授权与隐私说明</summary><p>1. 在当前工作区选择本地或在线服务，填好地址、模型与必要的密钥，点一次「保存并启用直接向导」。首次会用固定的测试消息检测原生工具能力，该调用计入用量。普通对话、建星、建域、知识拓展和所选节点续拓、独立核验和日常复习不再要求每次授权。从知识地块点击「开始核验」会打开已有真实任务或冻结本地理解/应用判据并实际出题，不需要手填项目表。核验与复习只在明确业务操作时发送冻结题目、判据、作答及明确提交的证据，不附原始笔记。</p><p>2. 设置仅在本机、当前工作区及该服务配置版本生效。重启和新建对话沿用；关闭向导或更换服务后，旧配置不会继续发送。离线模式不请求模型。</p><p>3. 默认只把当前输入和必要的产品工具定义发给服务；不附原始笔记、历史记忆、已有星图目录或未选资料。建星只产生可审阅方案，拓展只生成候选。加入个人星图、写入正式知识或评估掌握度不是启用动作，不会自动批准。</p><p>4. 默认每小时最多 12 次、100000 个输入字符和 24000 个输出 Token，每次至多 2000 个输出 Token。费用按服务计价；可选累计金额上限以分计。设置金额上限但价格未知或余额不足时，调用前停止，绝不自动取消上限。切换对话及重启不会清空费用计数。</p><p>5. 在「工具与设置」点「关闭直接向导」停止后续调用。已发出的请求可能产生费用。需要特定资料或外接 CLI 时，在高级工具显式选择；默认不会共享资料。</p><p>当前范围：内置聊天、建星、建域、拓展及选点续拓、独立核验及日常复习。候选选点后明确选择目标星球，确认收录进入待建；不会自动掌握。独立考试、外接 CLI 和指定私人资料仍为高级流程。</p></details><details><summary>高级：费用与安全预算</summary><p>每小时最多 12 次（含首次工具能力检测）、100000 输入字符及 24000 输出 Token。每小时的用量随时间恢复；累计金额上限不会因重开或换会话重置。</p><label>累计费用上限（分，可选）<input type="number" min="0" max="100000000" value={directFee??''} onChange={e=>setDirectFee?.(e.target.value)}/></label><small>留空不设独立金额上限；仍受次数、Token 与服务全局预算约束。无法核算价格时不创建有限金额授权。</small></details>
    <button type="button" className="cg-primary" disabled={busy||!valid} onClick={()=>void save({},true)}>{dirty||!saved?.configured?'保存并启用直接向导':'启用直接向导'}{mode==='online'?'（可能收费）':''}</button></div>}
    <div className="cg-service-actions">{(!onEnable||mode==='skip')&&<button className="cg-primary" disabled={busy||!valid||!dirty&&!!unchanged} onClick={()=>void save()}>保存配置</button>}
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
