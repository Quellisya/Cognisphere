import { useText } from './Display'
import { useState } from 'react'

export function Backup({token,active}:{token:string,active:boolean}) {
  const t=useText()
  const [file,setFile]=useState<File>()
  const [path,setPath]=useState('')
  const [status,setStatus]=useState('')
  const [busy,setBusy]=useState(false)
  async function run(restore:boolean) {
    setBusy(true)
    setStatus('')
    try {
      const response=await fetch(restore ? '/api/v1/restore?destination='+encodeURIComponent(path) : '/api/v1/backup',
        {method:'POST',headers:{'X-Session':token},body:restore?file:undefined})
      if (restore && response.status===409) {
        const detail=(await response.json()).detail
        if (detail?.code==='restored_not_activated') {
          setStatus(t('备份已恢复到 ')+detail.restored_path+t('，但未切换工作区。请从“打开工作区”选择该目录，无需再次导入。'))
          return
        }
      }
      if (!response.ok) throw Error()
      if (restore) { window.location.reload();return }
      const url=URL.createObjectURL(await response.blob())
      const link=document.createElement('a')
      link.href=url;link.download='cognisphere.zip';link.click()
      setTimeout(()=>URL.revokeObjectURL(url),30000)
      setStatus(t('备份已生成'))
    } catch { setStatus(t('操作失败。请检查备份文件和新目录；原工作区未被替换。')) }
    finally { setBusy(false) }
  }
  return <details><summary>{t('备份与迁移')}</summary>
    {active && <button disabled={busy} onClick={()=>run(false)}>{t('导出工作区备份')}</button>}
    <p>{t('只恢复到尚不存在的新目录。不会替换已有工作区，不含服务密钥。')}</p>
    <label>{t('备份文件')}<input type="file" accept=".zip" onChange={e=>setFile(e.target.files?.[0])}/></label>
    <label>{t('新工作区绝对路径')}<input value={path} onChange={e=>setPath(e.target.value)}/></label>
    <button disabled={busy||!file||!path} onClick={()=>run(true)}>{t('恢复并打开新工作区')}</button><p role="status">{status}</p>
  </details>
}
