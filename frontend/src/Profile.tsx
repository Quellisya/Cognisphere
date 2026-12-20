import { useText } from './Display'
import { useState } from 'react'

export type ProfileEntry = {id:string, kind:string, name:string, detail:string, dimensions:string[], raw:number, at:string}
const dimensions:[string,string,(e:ProfileEntry)=>boolean][] = [
  ['广度','已核验的发现',e=>e.kind==='E'],
  ['理解','核验通过的理解维度',e=>e.kind==='M' && e.dimensions.includes('理解')],
  ['实践','核验通过的应用维度',e=>e.kind==='M' && e.dimensions.includes('应用')],
  ['迁移','迁移维度核验或跨域连接',e=>e.kind==='C' || (e.kind==='M' && e.dimensions.includes('迁移'))],
  ['稳定','实际通过的复习周期',e=>e.kind==='R'],
  ['持续','有探索、掌握或复习贡献的本地日期',e=>['E','M','R'].includes(e.kind)],
]
const awards:Record<string,string> = {E:'首次探索',M:'首次掌握',R:'首次巩固',C:'首次跨域连接'}

function Source({event}:{event:ProfileEntry}) {
  return <li>{event.name} · {new Date(event.at).toLocaleString()}<br/>{event.detail}<br/><small>来源 · {event.id}</small></li>
}

export function Profile({entries,workspacePath}:{entries:ProfileEntry[],workspacePath:string}) {
  const t = useText()
  const key = 'profile-hide-title:'+workspacePath
  const [hidden,setHidden] = useState(()=>localStorage.getItem(key)==='true')
  const chronological = entries.filter(e=>e.raw>0).sort((a,b)=>Date.parse(a.at)-Date.parse(b.at)||a.id.localeCompare(b.id))
  const first = new Map<string,ProfileEntry>()
  for (const e of chronological) if (awards[e.kind] && !first.has(e.kind)) first.set(e.kind,e)
  const milestones = Array.from(first.values())
  return <>
    <section aria-label="六维认知画像">
      <h3>六维认知画像</h3>
      {dimensions.map(([name,rule,accept])=>{
        const evidence = chronological.filter(accept)
        const days = name==='持续'
        const count = days ? new Set(evidence.map(e=>new Date(e.at).toLocaleDateString())).size : evidence.length
        return <details key={name}><summary>{name} · {count} {days?'天':'项'}</summary>
          <p>{rule}</p>{count ? <ul>{evidence.map(e=><Source key={e.id} event={e}/>)}</ul> : <p>暂无已核验证据</p>}
        </details>
      })}
    </section>
    <section aria-label="成就历史">
      <h3>成就历史</h3>
      <label><input type="checkbox" checked={hidden} onChange={e=>{localStorage.setItem(key,String(e.target.checked)); setHidden(e.target.checked)}}/>{t('隐藏称号')}</label>
      {!hidden && milestones.length>0 && <p>{t('称号')} · {t(milestones.length>=3?'星图开拓者':'星图记录者')}</p>}
      <p>{t('称号仅作纪念，不影响功能。累计不扣除，不设消费或断签惩罚。')}</p>
      {milestones.length ? <ol>{milestones.map(e=><li key={e.kind}><strong>{awards[e.kind]}</strong> · {e.name} · {new Date(e.at).toLocaleDateString()}<br/>来源 · {e.id}</li>)}</ol> : <p>尚无成就，完成首次核验后可在这里追溯。</p>}
    </section>
  </>
}
