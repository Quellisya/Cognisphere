import { useEffect, useRef, useState } from 'react'

type Note = { id?: string, expected_version?: string, source: string, body: string }
const blank = { source: '', body: '' }

export function Notes({token}: {token: string}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [notes, list] = useState<Note[]>([])
  const [draft, edit] = useState<Note>(blank)
  const [status, report] = useState('')
  const [disk, compare] = useState<Note>()
  const [busy, saving] = useState(false)
  useEffect(() => {
    fetch('/api/v1/notes').then(async response => {
      if (!response.ok) throw Error()
      list(await response.json())
    }).catch(() => report('无法读取笔记，请检查文件'))
  }, [])

  function open(note: Note) {
    compare(undefined)
    edit(note)
    report('')
    dialog.current?.showModal()
  }

  async function save() {
    saving(true)
    try {
      const response = await fetch('/api/v1/capture', {
        method: 'POST', body: JSON.stringify(draft),
        headers: {'Content-Type':'application/json', 'X-Session':token, 'Idempotency-Key':crypto.randomUUID()}
      })
      if (response.status === 409) {
        const current = (await response.json()).detail.current
        if (current) {
          compare(current)
          return
        }
      }
      if (!response.ok) throw Error()
      compare(undefined)
      const saved: Note = await response.json()
      list([saved, ...notes.filter(n => n.id !== saved.id)])
      edit(saved)
      report('已保存')
    } catch {
      report('无法保存，请检查笔记文件')
    } finally {
      saving(false)
    }
  }

  return <>
    <p>{notes.length ? notes.length + ' 条笔记' : '尚无知识节点'}</p>
    {notes.map(note => <button key={note.id} onClick={() => open(note)}>
      {note.body.trim().split('\n')[0].slice(0,36)}
    </button>)}
    <button onClick={() => open(blank)}>捕获想法</button>
    {status.startsWith('无法读取') && <p role="alert">{status}</p>}
    <dialog ref={dialog} className="notes">
      <form onSubmit={e => { e.preventDefault(); save() }} onChange={() => report('')}>
        <label>Markdown 原文<textarea rows={8} required disabled={busy} value={draft.body}
          onChange={e => edit({...draft, body:e.target.value})}/></label>
        <label>来源<input disabled={busy} value={draft.source}
          onChange={e => edit({...draft, source:e.target.value})}/></label>
        {disk && <div role="alert">
          文件已被外部修改，草稿尚未保存。磁盘版本如下
          <pre style={{whiteSpace:"pre-wrap"}}>{disk.body}</pre>
          来源 · {disk.source}
          <div><button type="button" onClick={() => {
            edit({...draft, expected_version: disk.expected_version})
            compare(undefined)
            report("已确认差异，再次保存将替换磁盘版本")
          }}>保留草稿并确认差异</button>
          <button type="button" onClick={() => {edit(disk); compare(undefined)}}>采用磁盘版本</button></div>
        </div>}
        <p role="status">{status}</p>
        <button disabled={busy || !draft.body.trim()}>保存笔记</button>
        <button disabled={busy} type="button" onClick={() => dialog.current?.close()}>关闭</button>
      </form>
    </dialog>
  </>
}

