import { useState } from 'react'
import type { Body } from './BodyEditor'

export type Structure = {path:string[], children:string[]}

export function parseStructure(reply:string):Structure {
  const {path, children} = JSON.parse(reply.trim().replace(/^```(?:json)?|```$/g, ''))
  if (!Array.isArray(path) || path.length < 2 || !Array.isArray(children) || !children.length) throw Error()
  const names = [...path,...children]
  if (names.length > 16 || names.some(n => typeof n !== 'string' || !n.trim() || n !== n.trim() || n.length > 80)
    || new Set(names).size !== names.length) throw Error()
  return {path,children}
}

export function StructurePreview({tree,bodies,commit,cancel}: {
  tree:Structure, bodies:Body[], commit:(added:Body[])=>void, cancel:()=>void
}) {
  const [excluded, exclude] = useState<string[]>([])
  const [parents, setParents] = useState<Record<string,string>>({})
  const names = [...tree.path,...tree.children]
  const [ids] = useState(() => names.map(()=>crypto.randomUUID()))
  const existing = new Map(bodies.map(b => [b.name,b]))
  const added:Body[] = []
  const rows = names.map((name,i) => {
    const match = existing.get(name)
    if (match) return <p key={name}>{name} · 复用</p>
    const options = [...bodies,...added]
    const fallback = tree.path.slice(0,i).reverse().find(n => !excluded.includes(n))
    const parent = parents[name] === "" ? undefined : options.find(b => b.name === parents[name]) ?? options.find(b => b.name === fallback)
    const checked = !excluded.includes(name)
    if (checked) added.push({name, parent:parent?.id ?? '', id:ids[i],
      kind:i < tree.path.length-1 ? '星系' : '天体', color:'#88ccff', x:12+i%4*21, y:20+Math.floor(i/4)*19})
    return <div key={name}>
      <label><input style={{width:'auto',display:'inline'}} type="checkbox" checked={checked}
        onChange={() => exclude(checked ? [...excluded,name] : excluded.filter(n=>n!==name))}/>接受 {name}</label>
      <select aria-label={name+'归属'} disabled={!checked} value={parent?.id ?? ''}
        onChange={e=>setParents({...parents,[name]:options.find(b=>b.id===e.target.value)?.name ?? ''})}>
        <option value="">认知核心</option>
        {options.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}
      </select>
    </div>
  })
  return <article><h3>结构预览 · 新增项待核验</h3>
    <p>{tree.path.join(' → ')} → {tree.children.join('、')}</p>
    {rows}
    <button onClick={cancel}>取消预览</button>
    <button disabled={!added.length} onClick={()=>commit(added)}>确认补齐</button>
  </article>
}

