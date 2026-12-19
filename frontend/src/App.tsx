import { Notes } from './Notes'
import { Camera } from './Camera'
import { DemoPlanets } from './DemoPlanets'
import { Controls } from './Controls'
import { Space } from './Space'
import { useState } from 'react'

type Workspace = { name: string, path: string }
type Session = { token: string, workspace: Workspace | null }

export function App({ session }: { session?: Session }) {
  const [workspace, setWorkspace] = useState(session?.workspace)
  const [editing, setEditing] = useState(false)
  const [mode, setMode] = useState<'welcome' | 'personal' | 'demo'>(workspace ? 'personal' : 'welcome')
  const demo = mode === 'demo'
  const welcome = mode === 'welcome'

  return (
    <main className="universe">
      <Space />
      <header>知穹 <span>COGNISPHERE</span></header>
      <Camera key={'camera-' + mode} enabled={!welcome}>
        <div className="core" aria-hidden="true" />
        {!welcome && <span>认知核心</span>}
        {demo && <DemoPlanets />}
      </Camera>
      <section aria-live="polite">
        <h1>{welcome ? '开启你的知识宇宙' : demo ? '演示宇宙' : workspace?.name ?? '我的知识宇宙'}</h1>
        {!demo && workspace && <div>{workspace.path}</div>}
        <>{workspace && session && !demo ? <Notes key={workspace.path} token={session.token}/> : <p>{welcome ? '本机使用，无需登录' : demo ? '示例节点不会写入你的宇宙' : '尚无知识节点'}</p>}</>
        {!demo && session && (editing
          ? <CreateWorkspace token={session.token} cancel={() => setEditing(false)} enter={next => {
              setWorkspace(next)
              setMode('personal')
              setEditing(false)
            }} />
          : <button onClick={() => setEditing(true)}>创建工作区</button>)}
        {welcome && !session && <button onClick={() => setMode('personal')}>进入空白宇宙</button>}
        <button onClick={() => setMode(demo ? session && !workspace ? 'welcome' : 'personal' : 'demo')}>
          {demo ? '退出演示' : '体验演示宇宙'}
        </button>
      </section>
      {!welcome && <Controls key={mode} />}
    </main>
  )
}

function CreateWorkspace({token, enter, cancel}: {
  token: string, enter: (workspace: Workspace) => void, cancel: () => void
}) {
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)
  return <form onSubmit={async event => {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setFailed(false)
    try {
      const result = await fetch('/api/workspace', {
        method: 'POST',
        headers: {'Content-Type':'application/json', 'X-Session': token},
        body: JSON.stringify(Object.fromEntries(data))
      })
      if (!result.ok) throw Error()
      enter(await result.json())
    } catch {
      setFailed(true)
    } finally {
      setBusy(false)
    }
  }}>
    <label>主宇宙名称<input required name="name" maxLength={80} /></label>
    <label>本地目录<input required name="path" placeholder="新目录或空目录的绝对路径" /></label>
    <button disabled={busy}>创建并进入</button>
    <button disabled={busy} type="button" onClick={cancel}>取消</button>
    {failed && <p role="alert">无法创建工作区，请检查名称、本机服务及目录是否为空且可写。</p>}
  </form>
}


