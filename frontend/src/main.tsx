import { createRoot } from 'react-dom/client'
import { App } from './App'
import './universe.css'

const root = createRoot(document.getElementById('root')!)
fetch('/api/session?zone='+encodeURIComponent(Intl.DateTimeFormat().resolvedOptions().timeZone), { cache: 'no-store' }).then(async response => {
  if (!response.ok) throw Error()
  const local = response.headers.get('content-type')?.includes('application/json')
  root.render(<App session={local ? await response.json() : undefined} />)
}).catch(() => root.render(<p role="alert">无法读取工作区，请检查本机服务和目录后刷新。</p>))
