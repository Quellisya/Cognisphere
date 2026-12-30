import {useEffect,useState} from 'react'
import {useText} from './Display'

type Entry = {name:string,path:string}

async function pick(token:string, route:string) {
  const response=await fetch('/api/workspace/'+route,{method:'POST',headers:{'X-Session':token}})
  if (!response.ok) throw Error()
  return response.json()
}

export function useLocation(token:string) {
  const t=useText()
  const [path,setPath]=useState('')
  const [managed,manage]=useState(false)
  const [busy,wait]=useState(false)
  const [error,fail]=useState(false)
  useEffect(()=>{
    let active=true
    pick(token,'location').then(value=>{
      if(active && value.path) {manage(true);setPath(value.path)}
    }).catch(()=>{})
    return ()=>{active=false}
  },[token])
  async function browse(){
    wait(true);fail(false)
    try {
      const value=await pick(token,'browse?existing=false')
      if(value.path) setPath(value.path)
    } catch {fail(true)}
    finally {wait(false)}
  }
  const button=<><button type="button" disabled={busy} onClick={browse}>{t('浏览文件夹')}</button>
    {error && <p role="alert">{t('无法打开系统选择框，请手动填写目录。')}</p>}</>
  return {path,setPath,button,managed}
}

export function OpenWorkspace({token}:{token:string}) {
  const t=useText()
  const [items,list]=useState<Entry[]>()
  const [busy,wait]=useState(false)
  const [error,fail]=useState(false)
  async function open(path?:string){
    wait(true);fail(false)
    try {
      if (!path) {
        const value=await pick(token,'browse?existing=true')
        if(value.items) return list(value.items)
        if(!value.path) return
        path=value.path
      }
      await pick(token,'open?path='+encodeURIComponent(path!))
      window.location.reload()
    } catch {fail(true)}
    finally {wait(false)}
  }
  return <>
    <button disabled={busy} onClick={()=>items?list(undefined):open()}>{t('打开工作区')}</button>
    {items && <section>
      <p>{t('选择已有工作区，或在“备份与迁移”中选择本机 ZIP 文件。')}</p>
      {items.map(item=><button disabled={busy} key={item.path} title={item.path}
        onClick={()=>open(item.path)}>{item.name}</button>)}
    </section>}
    {error && <p role="alert">{t('无法打开，请选择完整工作区中的 universe.json。')}</p>}
  </>
}
