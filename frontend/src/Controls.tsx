import { useText } from './Display'
import { useEffect, useRef, useState } from 'react'

import { createPortal } from 'react-dom'
import './controls.css'

const spaces = ['知识星图', '探索计划', '认知核验', '记忆回响', '认知核心']

import { Contributions } from './Contributions'
import { Echoes } from './Echoes'
import type { Body } from './BodyEditor'

export function Controls({navigation, focusBody, token, bodies = [], related, core, workspacePath,onOpenReview}: {navigation?:HTMLElement|null, focusBody?:(body:Body)=>void, core?:HTMLElement|null, workspacePath?:string, onOpenReview?:()=>void, token?:string, bodies?: Body[], related?: (id:string) => string[]} = {}) {
  const t=useText()
  const [current, select] = useState('')
  const [choices, suggest] = useState<Body[]>([])
  const [result, describe] = useState('')

  function locate(body: Body) {
    select(body.id)
    setPanel('')
    if (focusBody) focusBody(body)
    else document.getElementById('body-' + body.id)?.focus({preventScroll:true})
  }

  function navigate(text: string) {
    const expand = /^(?:展开|查看|显示)(?:它|该星系)?的?(?:关联|联系|航线)$/.test(text)
    const target = text.match(/^(?:请)?(?:不对[，, ]*)?(?:带我去|定位到?|前往|打开|切换到|我指的是|我是说|改成)(.+?)(星系)?$/)
    if (!expand && !target) return false
    const body = bodies.find(b => b.id === current)
    if (expand) {
      const names = body && [...bodies.filter(b => b.parent === body.id).map(b => b.name), ...related?.(body.id) ?? []]
      describe(body ? body.name + '的关联 · ' + (names?.join('、') || '暂无关联') : '请先定位星系')
      suggest([])
    } else if (target) {
      const name = target[1].trim()
      const pool = bodies.filter(b => !target[2] || b.kind === '星系')
      const exact = pool.filter(b => b.name === name)
      const found = exact.length ? exact : pool.filter(b => b.name.includes(name))
      if (found.length === 1) {
        locate(found[0])
        return true
      }
      describe(found.length ? '请选择目标' : '未找到天体')
      suggest(found)
    }
    open('星图导航', input.current!)
    return true
  }

  const [panel, setPanel] = useState('')
  const input = useRef<HTMLInputElement>(null)
  const [query, setQuery] = useState('')
  const matches = spaces.filter(space => space.includes(query) || t(space).toLowerCase().includes(query.toLowerCase()))
  const descriptions: Record<string, string> = {
    知识星图: '回到星图，查看知识节点之间的联系。',
    探索计划: '暂无计划。可从一个想探索的主题开始。',
    认知核验: '暂无待核验的知识节点。',
    记忆回响: '今天没有到期的复习任务。',
    认知核心: '完成首次核验后，在这里回顾认知变化。',
  }
  const origin = useRef<HTMLElement | null>(null)
  const closeButton = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    closeButton.current?.focus()
  }, [panel])

  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if (event.isComposing || event.defaultPrevented) return
      if (event.ctrlKey && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setPanel('')
        input.current?.focus()
      } else if (event.key === 'Escape' && panel) {
        close()
      }
    }
    window.addEventListener('keydown', shortcut)
    return () => window.removeEventListener('keydown', shortcut)
  }, [panel])

  function open(title: string, trigger: HTMLElement) {
    origin.current = trigger
    setPanel(title)
  }

  function close() {
    setPanel('')
    origin.current?.focus()
  }

  const nav = (
    <nav aria-label={t('五空间')} className="spaces glass">
      {spaces.map((space, index) => (
        <button key={space} aria-expanded={panel === space}
          onClick={event => open(space, event.currentTarget)}
          onKeyDown={event => {
            const delta = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
            if (!delta) return
            event.preventDefault()
            const buttons = event.currentTarget.parentElement!.querySelectorAll('button')
            buttons[(index + delta + spaces.length) % spaces.length].focus()
          }}>
          {t(space)}{navigation && (space==='记忆回响' ? ' · '+t('复习') : space==='认知核心' ? ' · '+t('周报') : '')}
        </button>
      ))}
    </nav>
  )
  return <>
    {core && token && createPortal(<button className="core-trigger" aria-label={t('打开中心天体画像')} aria-expanded={panel === '认知核心'} onClick={e=>open('认知核心', e.currentTarget)}/>,core)}
    {navigation ? createPortal(nav,navigation) : navigation===undefined ? nav : null}
    <form className="command glass" role="search" onSubmit={event => {
      event.preventDefault()
      if (navigate(input.current!.value.trim())) return
      setQuery(input.current!.value.trim())
      open('搜索空间', input.current!)
    }}>
      <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75">
        <circle cx="10" cy="10" r="7" /><path d="M15 15l6 6" />
      </svg>
      <input ref={input} aria-label={t('统一输入')} placeholder={navigation ? t('搜索星系或天体') : t('搜索空间，或输入“带我去数学星系”')} />
      <kbd>Ctrl K</kbd>
      <button>{t('搜索')}</button>
    </form>
    {panel && <aside className="space-panel glass" role="dialog" aria-labelledby="space-title">
      <h2 id="space-title">{t(panel)}</h2>
      {panel === '星图导航' ? <>
        <p>{result}</p>
        {choices.map(b => <button key={b.id} onClick={() => locate(b)}>选择 · {b.name}</button>)}
      </> : panel === '搜索空间' ? (
        bodies.some(body=>body.name.includes(query) && query) ? bodies.filter(body=>body.name.includes(query)).slice(0,50).map(body=>
          <button key={body.id} onClick={()=>locate(body)}>{body.name}</button>) :
        matches.length ? matches.map(space => (
          <button key={space} onClick={() => setPanel(space)}>{t(space)}</button>
        )) : <p>{t('没有匹配的空间，请尝试其他关键词。')}</p>
      ) : panel === '记忆回响' && token ? onOpenReview?<button type="button" onClick={onOpenReview}>打开统一复习</button>:<Echoes token={token} bodies={bodies} workspacePath={workspacePath}/> : panel === '认知核心' && token ? <Contributions locate={locate} workspacePath={workspacePath ?? ''} bodies={bodies} token={token}/> : <p>{t(descriptions[panel])}</p>}
      <button ref={closeButton} onClick={close}>{t('关闭')}</button>
    </aside>}
  </>
}
