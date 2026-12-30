import { useState } from 'react'
import { useText } from './Display'
import { useLocation } from './WorkspacePicker'

export type Workspace = { name: string, path: string }

export function CreateWorkspace({token, enter, cancel}: {
  token: string, enter: (workspace: Workspace) => void, cancel: () => void
}) {
  const t=useText()
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState('')
  const {path,setPath,button,managed} = useLocation(token)
  return <form onSubmit={async event => {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setFailed('')
    try {
      const result = await fetch('/api/workspace', {
        method: 'POST',
        headers: {'Content-Type':'application/json', 'X-Session': token},
        body: JSON.stringify(Object.fromEntries(data))
      })
      if (!result.ok) {
        const detail=(await result.json()).detail
        if (detail==='not_empty') return setFailed('无法创建，目录非空。请选择空目录或打开已有工作区。')
        if (detail==='not_writable') return setFailed('无法创建，没有写入权限。请选择可写目录。')
        if (result.status===422) return setFailed('无法创建，请检查名称和目录路径。')
        throw Error()
      }
      enter(await result.json())
    } catch {
      setFailed('无法创建工作区，请检查名称、本机服务及目录是否为空且可写。')
    } finally {
      setBusy(false)
    }
  }}>
    <label>{t('主宇宙名称')}<input required name="name" maxLength={80} /></label>
    {managed ? <><p>{t('自动保存到 Docker 持久卷，无需填写本机路径。')}</p>
      <input type="hidden" name="path" value={path}/></> :
      <><label>{t('本地目录')}<input required name="path" value={path} onChange={e=>setPath(e.target.value)} placeholder={t('新目录或空目录的绝对路径')} /></label>{button}</>}
    <button disabled={busy}>{t('创建并进入')}</button>
    <button disabled={busy} type="button" onClick={cancel}>{t('取消')}</button>
    {failed && <p role="alert">{t(failed)}</p>}
  </form>
}
