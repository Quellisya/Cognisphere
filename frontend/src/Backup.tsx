import {saveError,saveFile} from './saveFile'
import { useText } from './Display'
import { useState } from 'react'
import {useLocation} from './WorkspacePicker'

export function Backup({token,active,workspacePath}:{token:string,active:boolean,workspacePath?:string}) {
  const t=useText()
  const [file,setFile]=useState<File>()
  const {path,setPath,managed}=useLocation(token)
  const [status,setStatus]=useState('')
  const [busy,setBusy]=useState(false)
  async function run(restore:boolean) {
    setBusy(true)
    setStatus('')
    try {
      if (!restore) {
        const saved=await saveFile('cognisphere.zip',async()=>{
          const response=await fetch('/api/v1/backup?preview=true'+(workspacePath?'&path='+encodeURIComponent(workspacePath):''),{method:'POST',headers:{'X-Session':token}})
          if (!response.ok) throw Error()
          const {data}=await response.json()
          const chunks:BlobPart[]=[]
          for(let offset=0;offset<data.length;offset+=65536){
            const binary=atob(data.slice(offset,offset+65536))
            chunks.push(Uint8Array.from(binary,c=>c.charCodeAt(0)))
          }
          return new Blob(chunks,{type:'application/zip'})
        })
        if(saved) setStatus(t('备份已生成'))
        return
      }
      const response=await fetch('/api/v1/restore?destination='+encodeURIComponent(path),
        {method:'POST',headers:{'X-Session':token},body:file})
      if (response.status===409) {
        const detail=(await response.json()).detail
        if (detail?.code==='restored_not_activated') {
          setStatus(t('备份已恢复到 ')+detail.restored_path+t('，但未切换工作区。请从“打开工作区”选择该目录，无需再次导入。'))
          return
        }
      }
      if (!response.ok) throw Error()
      window.location.reload()
    } catch { setStatus(t(restore?'操作失败。请检查备份文件和新目录；原工作区未被替换。':saveError)) }
    finally { setBusy(false) }
  }
  return <details><summary>{t('备份与迁移')}</summary>
    {active&&<p>个人备份用于本地迁移，可能包含私人笔记和附件。不适合公开分享；请使用公开模板进行匿名化预览。</p>}
    {active && <button disabled={busy} onClick={()=>run(false)}>{t('导出工作区备份')}</button>}
    <p>{t('只恢复到尚不存在的新目录。不会替换已有工作区，不含服务密钥。')}</p>
    <label>{t('备份文件')}<input type="file" accept=".zip" onChange={e=>setFile(e.target.files?.[0])}/></label>
    {managed ? <p>{t('自动保存到 Docker 持久卷，无需填写本机路径。')}</p> :
      <label>{t('新工作区绝对路径')}<input value={path} onChange={e=>setPath(e.target.value)}/></label>}
    <button disabled={busy||!file||!path} onClick={()=>run(true)}>{t('恢复并打开新工作区')}</button><p role="status">{status}</p>
  </details>
}
