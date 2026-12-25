import { createRoot } from 'react-dom/client'
import { App } from './App'
import './universe.css'

const root = createRoot(document.getElementById('root')!)
async function start() {
  root.render(<p role="status">正在打开本机工作区…</p>)
  try {
    const response=await fetch('/api/session?zone='+encodeURIComponent(Intl.DateTimeFormat().resolvedOptions().timeZone),{cache:'no-store'})
    if (!response.ok) throw Error()
    const local=response.headers.get('content-type')?.includes('application/json')
    root.render(<App session={local ? await response.json() : undefined}/>)
  } catch {
    root.render(<main className="v2r-entry"><article>
      <p role="alert">无法读取工作区，请检查本机服务和目录。</p>
      <button onClick={()=>void start()}>重试</button>
    </article></main>)
  }
}
void start()
