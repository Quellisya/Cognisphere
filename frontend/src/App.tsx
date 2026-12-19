import { Controls } from './Controls'
import { Space } from './Space'
import { useState } from 'react'

export function App() {
  const [mode, setMode] = useState<'welcome' | 'personal' | 'demo'>('welcome')
  const demo = mode === 'demo'
  const welcome = mode === 'welcome'

  return (
    <main className="universe">
      <Space />
      <header>知穹 <span>COGNISPHERE</span></header>
      <div className="sky">
        <div className="core" aria-hidden="true" />
        {!welcome && <span>认知核心</span>}
        {demo && (
          <ul aria-label="示例知识节点">
            {['光的折射', '三棱镜', '可见光谱'].map(label => <li key={label}>{label}</li>)}
          </ul>
        )}
      </div>
      <section aria-live="polite">
        <h1>{welcome ? '开启你的知识宇宙' : demo ? '演示宇宙' : '我的知识宇宙'}</h1>
        <p>{welcome ? '本机使用，无需登录' : demo ? '示例节点不会写入你的宇宙' : '尚无知识节点'}</p>
        {welcome && <button onClick={() => setMode('personal')}>进入空白宇宙</button>}
        <button onClick={() => setMode(demo ? 'personal' : 'demo')}>
          {demo ? '退出演示' : '体验演示宇宙'}
        </button>
      </section>
      {!welcome && <Controls key={mode} />}
    </main>
  )
}

