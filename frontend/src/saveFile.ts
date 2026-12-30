type Picker = (options:{suggestedName:string})=>Promise<FileSystemFileHandle>

export const saveError='保存失败。请检查工作区、目标目录写入权限和磁盘空间后重试。'

export async function saveFile(suggestedName:string, content:()=>Blob|Promise<Blob>) {
  const browser=window as Window & {showSaveFilePicker?:Picker}
  if(typeof browser.showSaveFilePicker==='function'){
    let handle
    try {
      handle=await browser.showSaveFilePicker({suggestedName})
    } catch(error){
      if(error instanceof DOMException && error.name==='AbortError') return false
      throw error
    }
    const blob=await content()
    const stream=await handle.createWritable()
    try {
      await stream.write(blob)
      await stream.close()
    } catch(error){
      await stream.abort().catch(()=>{})
      throw error
    }
  } else {
    const url=URL.createObjectURL(await content())
    const link=document.createElement('a')
    link.href=url
    link.download=suggestedName
    link.click()
    setTimeout(()=>URL.revokeObjectURL(url),30000)
  }
  return true
}
