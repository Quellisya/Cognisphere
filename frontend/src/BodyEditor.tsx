import { useEffect, useRef, useState } from 'react'
import {useText} from './Display'
import type {C4VisualType} from './C4DomainClient'
import {C4PlanetPicker} from './C4PlanetPicker'
import {archivedBodyIds} from './V2RActiveCelestials'
import {CelestialTags,type TagScope} from './CelestialTags'

export type Body = {
  form?: string, celestial?: '行星' | '卫星', id: string, name: string, kind: '星系' | '天体', parent: string, archived?:true,
  x: number, y: number, color: string, visualType?:C4VisualType, environmentRecipe?:{version:1;visualType:C4VisualType;seed:number}
}

export function BodyEditor({ body, bodies, save, close,compatibilityAppearance=false,tagScope }: {
  body: Body, bodies: Body[], save: (next: Body[]) => Promise<void>, close: () => void, compatibilityAppearance?:boolean;tagScope?:TagScope
}) {
  const t=useText()
  const parent = bodies.find(item=>item.id===body.parent)
  const bodyType = body.celestial ?? body.kind
  const family = new Set([body.id])
  if (body.id) {
    // Exclude a body and all its descendants from eligible parent choices.
    const children = new Map<string, string[]>()
    for (const item of bodies) {
      const siblings=children.get(item.parent)
      if (siblings) siblings.push(item.id)
      else children.set(item.parent,[item.id])
    }
    for (const id of family) children.get(id)?.forEach(child=>family.add(child))
  }
  const archived=archivedBodyIds(bodies)
  const usesLifecycle=!compatibilityAppearance&&!!body.id&&body.kind==='天体'&&body.celestial!=='卫星'&&
    (body.celestial==='行星'||parent?.kind==='星系'||!body.parent)
  const choices=bodies.filter(item=>!family.has(item.id)&&!archived.has(item.id) && (body.celestial==='行星'
    ? item.kind==='星系'
    : body.celestial==='卫星'
      ? item.kind==='天体' && (item.celestial==='行星' || (!item.celestial &&
        bodies.some(candidate=>candidate.kind==='星系' && candidate.id===item.parent)))
      : true))
  const isNewPlanet=!compatibilityAppearance&&!body.id&&body.celestial==='行星'
  const [visualType,setVisualType]=useState<C4VisualType>(body.environmentRecipe?.visualType??body.visualType??'temperate-coast')
  const [deleting, setDeleting] = useState(false)
  const dialog = useRef<HTMLDialogElement>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    const node=dialog.current
    if(!node || node.open)return
    if(typeof node.showModal==='function') node.showModal()
    else node.setAttribute('open','')
  }, [])

  async function submit(next: Body[]) {
    setBusy(true)
    try {
      await save(next)
      close()
    } catch (e) {
      setError(e instanceof Error ? e.message : '保存失败')
      setBusy(false)
    }
  }

  if (deleting) {
    const children = bodies.filter(item => item.parent === body.id)
    const destination = parent?.name ?? t('认知核心')
    const blocked=children.some(item=>item.celestial)
    return <dialog aria-label={t('天体编辑器')} ref={dialog} onCancel={e=>{e.preventDefault();if(!busy)close()}}>
      <strong>删除「{body.name}」？</strong>
      <p>{blocked?t('请先移动下级行星或卫星，避免归属失效。'):children.length ? children.map(item => item.name).join('、') + '将移至' + destination : '没有下级天体或星系'}</p>
      {error && <p role="alert">{error}</p>}
      <button disabled={busy || blocked} onClick={() => submit(bodies.filter(item => item.id !== body.id)
        .map(item => item.parent === body.id ? {...item, parent:body.parent} : item))}>确认删除</button>
      <button disabled={busy} onClick={close}>取消</button>
    </dialog>
  }

  return <dialog aria-label={t('天体编辑器')} ref={dialog} onCancel={e=>{e.preventDefault();if(!busy)close()}}>
    <form onSubmit={event => {
      event.preventDefault()
      const data = new FormData(event.currentTarget)
      const changed = {...body, ...(data.has("form")?{form:String(data.get("form"))}:{}), name: String(data.get('name')), parent: String(data.get('parent')),
        color: String(data.get('color')), x: Number(data.get('x')), y: Number(data.get('y')), ...(isNewPlanet?{visualType}:{})}
      void submit(body.id ? bodies.map(item => item.id === body.id ? changed : item) :
        [...bodies, {...changed, id: crypto.randomUUID()}])
    }}>
      <h2>{t((body.id ? '编辑' : '新建')+bodyType)}</h2>
      <label>{t('名称')}<input name="name" required pattern=".*\S.*" maxLength={80} defaultValue={body.name}/></label>
      <label>{t('上级')}<select name="parent" defaultValue={body.parent} required={!!body.celestial}>
        {!body.celestial && <option value="">{t('认知核心')}</option>}
        {body.celestial && !choices.length && <option value="">{t('暂无可选上级')}</option>}
        {choices.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select></label>
      <label>横坐标 (%)<input name="x" type="number" min="0" max="100" required defaultValue={body.x}/></label>
      <label>纵坐标 (%)<input name="y" type="number" min="0" max="100" required defaultValue={body.y}/></label>
      {compatibilityAppearance && body.kind === '星系' && <label>形态<select name="form" defaultValue={body.form ?? '自动'}>
        {['自动','星云','星团','双星'].map(f=><option key={f}>{f}</option>)}
      </select></label>}
      {isNewPlanet&&<section aria-label="预览行星环境"><h3>选择星球类型</h3><C4PlanetPicker value={visualType} onChange={setVisualType} disabled={busy}/><p>确认保存仅创建当前行星；不创建其他知识、建筑或核验成果。类型和稳定种子会随该行星保存。</p></section>}
      {!compatibilityAppearance&&!!body.id&&body.celestial==='行星'&&<section aria-label="已有行星环境"><h3>当前行星环境</h3>{body.environmentRecipe?<><C4PlanetPicker value={visualType} onChange={()=>{}} disabled compact/><p>稳定配方版本 {body.environmentRecipe.version} · 种子 {body.environmentRecipe.seed}。本次编辑不改变环境。</p></>:<p>沿用原行星环境；本次编辑不迁移旧配方或改变地点。</p>}</section>}
      <label>主题颜色<select name="color" defaultValue={body.color}>
        <option value="#88ccff">冰蓝</option><option value="#ffbb55">琥珀</option><option value="#de99ff">紫晶</option>
      </select></label>
      {tagScope&&body.id&&!archived.has(body.id)&&(body.kind==='星系'||usesLifecycle||body.celestial==='卫星')&&<CelestialTags key={tagScope.workspaceId+':'+tagScope.profileInstanceId+':'+body.id} scope={tagScope} bodyId={body.id}/>}
      {error && <p role="alert">{error}</p>}
      <button disabled={busy || (!!body.celestial && !choices.length)}>{t('保存')}</button>
      <button type="button" onClick={close}>取消</button>
      {usesLifecycle?<p>归档、恢复或永久删除行星，请前往「认知核心 → 行星归档与恢复」。</p>:
        body.id&&<button type="button" disabled={busy} onClick={() => { setError(''); setDeleting(true) }}>删除</button>}
    </form>
  </dialog>
}
