import {PlanetGraph} from './PlanetGraph'
import { StaticScene } from './Celestials'
import { ActiveBody, VisibleBodies, skyPageSize } from './Growth'
import { Sharing } from './Sharing'
import { Backup } from './Backup'
import { OpenWorkspace, useLocation } from './WorkspacePicker'
import { DisplayContext, useDisplay, useText } from './Display'
import { Planner } from './Planner'
import { useRef, useCallback } from 'react'
import { Notes } from './Notes'
import { Chat } from './Chat'
import { BodyEditor, type Body } from './BodyEditor'
import { Camera, type Lens } from './Camera'
import { DemoPlanets } from './DemoPlanets'
import { Controls } from './Controls'
import { Space } from './Space'
import { useEffect, useState } from 'react'

import './sky-shell.css'

type Workspace = { name: string, path: string }
type Session = { bodies?: Body[], token: string, workspace: Workspace | null }

export function App({ session }: { session?: Session }) {
  const {t,panel,reduced,parallaxOverride}=useDisplay()
  const [workspace, setWorkspace] = useState(session?.workspace)
  const [editing, setEditing] = useState(false)
  const [mode, setMode] = useState<'welcome' | 'personal' | 'demo'>(workspace ? 'personal' : 'welcome')
  const [core, setCore] = useState<HTMLDivElement | null>(null)
  const [growth,setGrowth] = useState<React.ReactNode>()
  const [selected, setSelected] = useState<Body>()
  const [bodies, setBodies] = useState(session?.bodies ?? [])
  const [skyPage, setSkyPage] = useState(0)
  const lens = useRef<Lens>(null)
  const [trail, setTrail] = useState<{id:string, page:number, view:ReturnType<Lens['read']>}[]>([])
  const [planet, setPlanet] = useState<string>()
  const [more, setMore] = useState(false)
  const current = bodies.find(b=>b.id===trail.at(-1)?.id)
  const active = bodies.find(b=>b.id===planet) ?? current
  const scope = bodies.filter(b=>b.parent===(current?.id ?? ''))
  const pages = Math.ceil(scope.length / skyPageSize)
  const page = Math.max(0, Math.min(skyPage, pages - 1))
  const start = page * skyPageSize
  const visible = scope.slice(start,start+skyPageSize)
  const [target, focus] = useState<Body>()
  const explore = useCallback((body:Body) => {
    setMore(false)
    if (body.kind==='星系' || bodies.some(b=>b.parent===body.id)) {
      setTrail([...trail,{id:body.id, page, view:lens.current!.read()}])
      setSkyPage(0)
      setPlanet(undefined)
      lens.current?.move()
      requestAnimationFrame(()=>document.getElementById('explore-back')?.focus({preventScroll:true}))
    } else setPlanet(body.id)
  },[bodies,page,trail])
  function back(index:number) {
    const frame = trail[index]
    setMore(false)
    setPlanet(undefined)
    setTrail(trail.slice(0,index))
    setSkyPage(frame.page)
    lens.current?.move(frame.view)
    focus(bodies.find(b=>b.id===frame.id))
  }
  function locate(body: Body) {
    const path:typeof trail = []
    let cursor = body
    while(cursor.parent) {
      const parent = bodies.find(b=>b.id===cursor.parent)
      if (!parent || path.some(frame=>frame.id===parent.id)) break
      path.unshift({id:parent.id,page:Math.floor(bodies.filter(b=>b.parent===parent.parent).indexOf(parent)/skyPageSize),
        view:{x:0,y:0,scale:1}})
      cursor = parent
    }
    setTrail(path)
    setPlanet(undefined)
    setMore(false)
    lens.current?.move()
    setDrawer(null)
    setSkyPage(Math.floor(bodies.filter(b=>b.parent===body.parent).indexOf(body) / skyPageSize))
    focus(body)
  }
  useEffect(() => {
    if (target) {
      document.getElementById('body-' + target.id)?.focus({preventScroll:true})
      focus(undefined)
    }
  }, [target])
  const importKey = 'galaxy-import:' + workspace?.path
  const lastImport = localStorage.getItem(importKey)
  const [error, fail] = useState('')
  async function changeGalaxy(added:Body[]) {
    if (!workspace || !session) return
    const next = added.length ? [...bodies,...added] : bodies.slice(0,-JSON.parse(lastImport!).length)
    const response = await fetch('/api/bodies?path=' + encodeURIComponent(workspace.path), {
      method:'PUT', headers:{'Content-Type':'application/json','X-Session':session.token},
      body:JSON.stringify(next)
    })
    if (!response.ok) throw Error()
    const saved: Body[] = await response.json()
    if (added.length) localStorage.setItem(importKey, JSON.stringify(saved.slice(-added.length)))
    else localStorage.removeItem(importKey)
    setBodies(saved)
    fail('')
  }
  const related = useRef<(id:string) => string[]>(() => [])
  const [sky, setSky] = useState<HTMLDivElement | null>(null)
  const [pure, setPure] = useState(false)
  useEffect(() => {
    if (!pure) return
    function exit(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.preventDefault()
        event.stopImmediatePropagation()
        setPure(false)
      }
    }
    window.addEventListener('keydown', exit, true)
    return () => window.removeEventListener('keydown', exit, true)
  }, [pure])
  const [low, setLow] = useState(false)
  const demo = mode === 'demo'
  const welcome = mode === 'welcome'

  const personal = !!workspace && !demo
  const [settingsRequest, openSettings] = useState(0)
  const [drawer,setDrawer] = useState<'manage'|'guide'|null>(null)
  const [shell,setShell] = useState<HTMLElement|null>(null)
  const [navigation,setNavigation] = useState<HTMLDivElement|null>(null)
  const opener = useRef<HTMLElement|null>(null)
  const dismiss = useRef<HTMLButtonElement>(null)
  function openDrawer(next:'manage'|'guide', trigger:HTMLElement) {
    if (!drawer) opener.current = trigger
    setDrawer(next)
  }
  function closeDrawer() {
    setDrawer(null)
    requestAnimationFrame(()=>opener.current?.focus({preventScroll:true}))
  }
  useEffect(() => {
    if (!drawer) return
    dismiss.current?.focus()
    function escape(event:KeyboardEvent) {
      if (event.key === 'Escape' && !event.defaultPrevented && !document.querySelector('dialog[open], .space-panel')) {
        event.preventDefault()
        closeDrawer()
      }
    }
    window.addEventListener('keydown',escape)
    return () => window.removeEventListener('keydown',escape)
  },[drawer])

  useEffect(()=>{
    if (!personal || drawer || selected || !active) return
    function escape(event:KeyboardEvent) {
      if (event.key!=='Escape' || event.defaultPrevented || document.querySelector('dialog[open], .space-panel')) return
      if (more) setMore(false)
      else if (planet) setPlanet(undefined)
      else if (trail.length) back(trail.length-1)
      else setPlanet(undefined)
      event.preventDefault()
    }
    window.addEventListener('keydown',escape)
    return ()=>window.removeEventListener('keydown',escape)
  })
  return (
    <DisplayContext.Provider value={t}><main ref={setShell} className="universe" data-personal={personal} data-pure={pure} data-reduced={reduced}>
      {!low && <Space reducedMotion={parallaxOverride}/>}
      {personal ? <header>
        <h1>知穹 <span> / </span>{workspace.name}</h1>
        {panel}
        <button aria-expanded={drawer==='manage'} onClick={e=>openDrawer('manage',e.currentTarget)}>{t('管理')}</button>
        <button aria-expanded={drawer==='guide'} onClick={e=>openDrawer('guide',e.currentTarget)}>{t('AI 向导')}</button>
      </header> : <header>知穹 <span>COGNISPHERE</span>{!pure && panel}</header>}
      {demo && <div className="display-options">
        <button onClick={() => setPure(!pure)}>{pure ? t('退出纯净模式') : t('纯净模式')}</button>
        {!pure && <button aria-pressed={low} onClick={() => setLow(!low)}>{t('低性能模式')}</button>}
      </div>}
      <Camera lens={personal ? lens : undefined} key={'camera-' + mode} enabled={!welcome}>
        {!demo && !welcome && <div ref={setSky} />}
        {!demo && workspace ? <div ref={setCore} className="core personal-core" /> : <div className="core" aria-hidden="true" />}
        {!welcome && <span>{t('认知核心')}</span>}
        {demo && <DemoPlanets low={low || reduced} pure={pure} />}
        {!demo && !welcome && <ActiveBody.Provider value={planet ?? null}><VisibleBodies.Provider value={visible}><StaticScene.Provider value={low || reduced}>{growth}</StaticScene.Provider></VisibleBodies.Provider></ActiveBody.Provider>}
      </Camera>
      {personal && active && <nav className="explore" aria-label="探索路径">
        {!!trail.length && <>
          <button id="explore-back" onClick={()=>back(trail.length-1)}>返回上一级</button>
          <button onClick={()=>back(0)}>返回全景</button>
          {trail.map(({id},i)=>i===trail.length-1
            ? <strong key={id}>{current?.name}</strong>
            : <button key={id} onClick={()=>back(i+1)}>{bodies.find(b=>b.id===id)?.name}</button>)}
          {!scope.length && <span>空星系</span>}
        </>}
        {planet && planet!==current?.id && <strong>{active.name}</strong>}
        {!planet && <button onClick={()=>setPlanet(active.id)}>知识关系图</button>}
        <button aria-expanded={more} onClick={()=>setMore(!more)}>更多</button>
        {more && <button onClick={()=>{setMore(false); setSelected(active)}}>编辑外观</button>}
      </nav>}
      {personal && planet && active && workspace && !drawer && !selected &&
        <PlanetGraph key={workspace.path+':'+planet} path={workspace.path} root={planet}
          onClose={()=>{setPlanet(undefined); focus(active)}}
          onTarget={id=>{
            const destination = bodies.find(body=>body.id===id)
            if (destination) {locate(destination); setPlanet(id)}
          }}/>}
      <section hidden={personal && !drawer} className={personal ? "workspace-tools glass" : undefined} aria-live="polite">
        {personal && drawer && <div className="drawer-heading">
            <strong>{t(drawer==='manage'?'管理':'AI 向导')}</strong>
            <button ref={dismiss} onClick={closeDrawer}>{t(drawer==='manage'?'返回星图':'收起向导')}</button>
          </div>}
        <div hidden={personal && drawer!=='manage'}>
        {personal ? <>
          <button onClick={()=>{openSettings(n=>n+1); setDrawer('guide')}}>{t('API 配置')}</button>
          <button aria-pressed={low} onClick={() => setLow(!low)}>{t('低性能模式')}</button>
          <div ref={setNavigation}/>
          <h2>{t('任务与计划')}</h2>
        </> : <h1>{welcome ? t('开启你的知识宇宙') : demo ? t('演示宇宙') : workspace?.name ?? t('我的知识宇宙')}</h1>}
        {workspace && session && !demo && <Planner shell={shell} key={"planner-"+workspace.path} token={session.token}/>}
        {personal && <h2>{t('列表与笔记')}</h2>}
        <>{workspace && session && !demo ? <Notes workspacePath={workspace.path} locate={locate} renderGrowth={setGrowth} choose={explore} related={related} sky={sky} bodies={bodies} key={workspace.path} token={session.token}/> : <p>{welcome ? t('本机使用，无需登录') : demo ? t('示例节点不会写入你的宇宙') : t('尚无知识节点')}</p>}</>
        {!demo && workspace && session && <>
          {(['星系', '天体'] as const).map(kind => <button key={kind} onClick={() =>
            setSelected({kind, name:'', id:'', parent:current?.id ?? '', x:kind === '星系' ? 25 : 75, y:50, color:'#88ccff'})
          }>{t('新建'+kind)}</button>)}
          {pages > 1 && <>
            <button disabled={!page} onClick={() => setSkyPage(page-1)}>{t('上一页星图')}</button>
            <span>{start+1}–{Math.min(start+skyPageSize,scope.length)} / {scope.length}</span>
            <button disabled={page+1 >= pages} onClick={() => setSkyPage(page+1)}>{t('下一页星图')}</button>
          </>}
          {!!bodies.length && <select aria-label={t('编辑星图')} value="" onChange={event =>
            setSelected(bodies.find(item => item.id === event.target.value))}>
            <option value="">{t('编辑星图')}</option>
            {visible.map(item => <option key={item.id} value={item.id}>{t(item.kind)} · {item.name}</option>)}
          </select>}
          <Sharing key={workspace.path} path={workspace.path} token={session.token} bodies={bodies}/>
          {lastImport && JSON.stringify(bodies.slice(-JSON.parse(lastImport).length)) === lastImport &&
            <button onClick={() => changeGalaxy([]).catch(() => fail('撤销失败'))}>{t('撤销星系导入')}</button>}
          {error}
        </>}
        {personal && <h2>{t('备份与工作区')}</h2>}
        {!demo && session && <Backup token={session.token} active={!!workspace}/>}
        {!demo && workspace && <div>{workspace.path}</div>}
        {!demo && session && (editing
          ? <CreateWorkspace token={session.token} cancel={() => setEditing(false)} enter={next => {
              setDrawer(null)
              setTrail([])
              setPlanet(undefined)
              setBodies([])
              setWorkspace(next)
              setMode('personal')
              setEditing(false)
            }} />
          : <><button onClick={() => setEditing(true)}>{t('创建工作区')}</button>
            <OpenWorkspace token={session.token}/></>)}
        {welcome && !session && <button onClick={() => setMode('personal')}>{t('进入空白宇宙')}</button>}
        <button onClick={() => {setDrawer(null); setMode(demo ? session && !workspace ? 'welcome' : 'personal' : 'demo')}}>
          {demo ? t('退出演示') : t('体验演示宇宙')}
        </button>
        </div>
        <div hidden={personal && drawer!=='guide'}>
        {!demo && session && <Chat settingsRequest={settingsRequest} locate={locate} bodies={bodies} key={workspace?.path} token={session.token} path={workspace?.path} commit={changeGalaxy} />}
        </div>
      </section>
      {personal && session && <>
          {selected && <BodyEditor body={selected} bodies={bodies} close={() => {
              setSelected(undefined)
              if (!drawer && active) requestAnimationFrame(()=>
                (document.getElementById('body-'+active.id) ?? document.getElementById('explore-back'))?.focus({preventScroll:true}))
            }}
            save={async next => {
              const result = await fetch('/api/bodies?path=' + encodeURIComponent(workspace.path), {
                method: 'PUT', headers: {'Content-Type':'application/json', 'X-Session':session.token},
                body: JSON.stringify(next)
              })
              if (!result.ok) throw Error(result.status === 422 ? '请检查归属环和输入内容' : '保存失败，请刷新')
              setBodies(await result.json())
            }}/>}
        {!bodies.length && <div hidden={!!drawer} className="first-galaxy">
          <p>{t('说说你想学什么，让向导帮你规划第一片星空。')}</p>
          <button onClick={e=>openDrawer('guide',e.currentTarget)}>{t('和向导创建第一个星系')}</button>
          <button onClick={()=>setSelected({kind:'星系',name:'',id:'',parent:'',x:25,y:50,color:'#88ccff'})}>{t('手动创建')}</button>
        </div>}
      </>}
      {!welcome && <Controls navigation={personal ? navigation : undefined} focusBody={locate} core={core} workspacePath={workspace?.path} token={!demo && workspace ? session?.token : undefined} bodies={demo ? [] : bodies} related={id => related.current(id)} key={workspace?.path + mode} />}
    </main></DisplayContext.Provider>
  )
}

function CreateWorkspace({token, enter, cancel}: {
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
