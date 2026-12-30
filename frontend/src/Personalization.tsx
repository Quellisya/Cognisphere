import { useText } from './Display'
import { useState } from 'react'

const tasks = ['对话','星系规划','知识结构','目标提取','类比发现','航线核验','维护'] as const
type Task = typeof tasks[number]
type Preferences = {
  language:string
  style:string
  models:Partial<Record<Task,string>>
  memories:string[]
}

function restore(key:string):Preferences {
  const defaults:Preferences = {language:'',style:'',models:{},memories:[]}
  try {
    const stored:Partial<Preferences>|null = JSON.parse(localStorage.getItem(key) || 'null')
    if (!stored) return defaults
    const models:Preferences['models'] = {}
    for (const task of tasks) {
      const model = stored.models?.[task]
      if (typeof model === 'string') models[task] = model.slice(0,256)
    }
    return {
      language: ['中文','英文'].includes(stored.language ?? '') ? stored.language! : '',
      style: ['简洁','详细','启发式'].includes(stored.style ?? '') ? stored.style! : '',
      models,
      memories: Array.isArray(stored.memories)
        ? stored.memories.filter(value=>typeof value === 'string').slice(0,50).map(value=>value.slice(0,2000))
        : [],
    }
  } catch {
    return defaults
  }
}

export function usePersonalization(path:string|undefined, service:string, model:string, prompt:string, pinnedModel=false) {
  const t=useText()
  const key = 'assistant-preferences:' + JSON.stringify(path ?? null)
  const [prefs,set] = useState<Preferences>(()=>pinnedModel?{language:'',style:'',models:{},memories:[]}:restore(key))
  const [saveError,setSaveError] = useState(false)
  const [excluded,exclude] = useState(false)
  const [selected,choose] = useState<number[]>([])
  const reset = () => choose([])
  const {language,style,models,memories} = prefs
  function save(change:Partial<Preferences>) {
    const next = {...prefs,...change}
    try {
      localStorage.setItem(key, JSON.stringify(next))
      set(next)
      setSaveError(false)
    } catch {
      setSaveError(true)
    }
  }
  const panel = <details>
    <summary>{t('个性化')}</summary>
    {saveError && <p role="alert">浏览器存储不可用，未保存本次更改。</p>}
    <label>{t('回复语言')}<select value={language} onChange={e=>save({language:e.target.value})}>
      <option value="">{t('自动')}</option><option value="中文">{t('中文')}</option><option value="英文">{t('英文')}</option>
    </select></label>
    <label>{t('回复风格')}<select value={style} onChange={e=>save({style:e.target.value})}>
      <option value="">{t('默认')}</option><option value="简洁">{t('简洁')}</option><option value="详细">{t('详细')}</option><option value="启发式">{t('启发式')}</option>
    </select></label>
    {pinnedModel?<p>当前工作区调用使用已保存的默认模型；测试不发送偏好或记忆。</p>:<p>{t('任务模型留空时沿用默认模型。连通性检查始终使用默认模型。')}</p>}
    {!pinnedModel&&tasks.map(task=><label key={task}>{task}模型<input maxLength={256} value={models[task] ?? ''}
      onChange={e=>save({models:{...models,[task]:e.target.value}})}/></label>)}
    <p>长期记忆仅在当前浏览器手动保存。勾选的内容将随下一条消息发送至 {service}。</p>
    <label><input type="checkbox" checked={excluded} onChange={e=>{reset(); exclude(e.target.checked)}}/>
      排除本次会话（不读写对话记忆）</label>
    <button disabled={excluded || !prompt.trim() || prompt.length>2000 || memories.length>=50}
      onClick={()=>save({memories:[...memories,prompt.trim()]})}>{t('记住这条消息')}</button>
    <small>每条最多 2000 字，共 {memories.length}/50 条</small>
    {memories.map((value,index)=><div key={index}>
      <label>{t('记忆内容')}<textarea maxLength={2000} value={value} onChange={e=>{
        reset()
        save({memories:memories.map((v,i)=>i===index ? e.target.value : v)})
      }}/></label>
      <label><input type="checkbox" disabled={excluded || !value.trim()} checked={selected.includes(index)}
        onChange={e=>choose(e.target.checked ? [...selected,index] : selected.filter(i=>i!==index))}/>本次使用</label>
      <button onClick={()=>{reset(); save({memories:memories.filter((_,i)=>i!==index)})}}>{t('删除记忆')}</button>
    </div>)}
  </details>
  return {panel,reset,resolve:(task:Task)=>models[task]?.trim() || model,
    context:{language,style,memories:excluded ? [] : selected.map(i=>memories[i])}}
}
