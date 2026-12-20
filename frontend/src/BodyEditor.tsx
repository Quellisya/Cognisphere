import { useEffect, useRef, useState } from 'react'

export type Body = {
  form?: string, id: string, name: string, kind: '星系' | '天体', parent: string,
  x: number, y: number, color: string
}

export function BodyEditor({ body, bodies, save, close }: {
  body: Body, bodies: Body[], save: (next: Body[]) => Promise<void>, close: () => void
}) {
  const [deleting, setDeleting] = useState(false)
  const dialog = useRef<HTMLDialogElement>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => { dialog.current?.showModal() }, [])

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
    const destination = bodies.find(item => item.id === body.parent)?.name ?? '认知核心'
    return <dialog ref={dialog} onCancel={close}>
      <strong>删除「{body.name}」？</strong>
      <p>{children.length ? children.map(item => item.name).join('、') + '将移至' + destination : '没有下级天体或星系'}</p>
      {error && <p role="alert">{error}</p>}
      <button disabled={busy} onClick={() => submit(bodies.filter(item => item.id !== body.id)
        .map(item => item.parent === body.id ? {...item, parent:body.parent} : item))}>确认删除</button>
      <button disabled={busy} onClick={close}>取消</button>
    </dialog>
  }

  return <dialog ref={dialog} onCancel={close}>
    <form onSubmit={event => {
      event.preventDefault()
      const data = new FormData(event.currentTarget)
      const changed = {...body, form:String(data.get("form") ?? "自动"), name: String(data.get('name')), parent: String(data.get('parent')),
        color: String(data.get('color')), x: Number(data.get('x')), y: Number(data.get('y'))}
      void submit(body.id ? bodies.map(item => item.id === body.id ? changed : item) :
        [...bodies, {...changed, id: crypto.randomUUID()}])
    }}>
      <strong>{body.id ? '编辑' : '新建'}{body.kind}</strong>
      <label>名称<input name="name" required pattern=".*\S.*" maxLength={80} defaultValue={body.name}/></label>
      <label>上级<select name="parent" defaultValue={body.parent}>
        <option value="">认知核心</option>
        {bodies.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select></label>
      <label>横坐标 (%)<input name="x" type="number" min="0" max="100" required defaultValue={body.x}/></label>
      <label>纵坐标 (%)<input name="y" type="number" min="0" max="100" required defaultValue={body.y}/></label>
      {body.kind === '星系' && <label>形态<select name="form" defaultValue={body.form ?? '自动'}>
        {['自动','星云','星团','双星'].map(f=><option key={f}>{f}</option>)}
      </select></label>}
      <label>主题颜色<select name="color" defaultValue={body.color}>
        <option value="#88ccff">冰蓝</option><option value="#ffbb55">琥珀</option><option value="#de99ff">紫晶</option>
      </select></label>
      {error && <p role="alert">{error}</p>}
      <button disabled={busy}>保存</button>
      <button type="button" onClick={close}>取消</button>
      {body.id && <button type="button" disabled={busy} onClick={() => { setError(''); setDeleting(true) }}>删除</button>}
    </form>
  </dialog>
}
