import { lazy, Suspense, useDeferredValue, useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react'
import type { Body } from './BodyEditor'
import { useText } from './Display'
import {noteReferences,stableNoteHref} from './StableNoteLink'
import {SurfaceNoteActions} from './V2RSurfacePanels'
import {NavigationDesk} from './V2RNavigationDesk'
import './v2r-workbench.css'

const Echoes = lazy(() => import('./Echoes').then(module => ({default: module.Echoes})))
const pageSize = 24

export type V2RNoteTarget = { noteId?: string, bodyId?: string, query?: string, create?: boolean }
export type V2RCelestialKind = '星系' | '行星' | '卫星'
export type V2RWorkbenchProps = {
  workspace: { name: string, path: string }; token: string; bodies: Body[]
  onCreate: (kind: V2RCelestialKind, parent: string) => void
  onEditBody: (body: Body) => void
  onOpenUniverse: (focusId?: string) => void
  onExploreDemo: () => void
  onCloseWorkspace: () => void
  onOpenNotes: (target?: V2RNoteTarget) => void
  onOpenToday?: () => void
  onOpenGraph?: (body: Body) => void
  onOpenGuide?: () => void
  onOpenManagement?: () => void
  notesRevision?: number
  headerActions?: ReactNode
  language?: 'zh-CN' | 'en'
  initialBodyId?: string
  locateRevision?: number
  workspaceId?:string
  coldNote?:string|null
  onCloseColdNote?:()=>void
  onOpenPlot?:(planetId:string,plotId:string)=>void
  onSurfaceChanged?:()=>void
}

type LocalNote = {id: string, body: string, source: string}
type Structure = {aliases: Record<string, string>, links: {node: string, target: string, kind: string}[]}
type IndexedNote = LocalNote & {title: string, projections: Set<string>, searchable: string}
type Snapshot = {path: string, notes: IndexedNote[], structure:Structure}
type Destination = {scopeId: string, query: string, bodyPage: number, notePage: number}
const home: Destination = {scopeId: '', query: '', bodyPage: 0, notePage: 0}

const normalize = (value: string) => value.normalize('NFKC').toLowerCase()
const titleOf = (body: string) => (body.match(/\S[^\r\n]*/)?.[0] ?? '').replace(/^#{1,6}\s+/, '').trim()

/** Count original local notes, never their references or merged copies. */
function indexNotes(raw: LocalNote[], {aliases, links}: Structure): IndexedNote[] {
  const rawIds = new Set(raw.map(n => n.id))
  const targets = new Map<string, IndexedNote>()
  for (const note of raw) {
    if (Object.hasOwn(aliases, note.id)) continue
    targets.set(note.id, {...note, title: titleOf(note.body), projections: new Set(),
      searchable: normalize(note.id + '\n' + note.source + '\n' + note.body)})
  }
  for (const note of raw) {
    if (!Object.hasOwn(aliases, note.id)) continue
    const target = targets.get(aliases[note.id])
    if (target) target.searchable += '\n' + normalize(note.id + '\n' + note.source + '\n' + note.body)
  }
  for (const link of links) {
    if (link.kind !== '投影' || !rawIds.has(link.node)) continue
    targets.get(Object.hasOwn(aliases, link.node) ? aliases[link.node] : link.node)?.projections.add(link.target)
  }
  return [...targets.values()]
}

function classify(body: Body, byId: Map<string, Body>): V2RCelestialKind | '天体' {
  if (body.kind === '星系') return '星系'
  const typed = (body as Body & {celestial?: string}).celestial
  if (typed === '卫星' || typed === '行星') return typed
  const parent = byId.get(body.parent)
  if (parent?.kind === '星系') return '行星'
  if (parent?.kind === '天体' && byId.get(parent.parent)?.kind === '星系' &&
      (parent as Body & {celestial?: string}).celestial !== '卫星') return '卫星'
  return '天体'
}

const english: Record<string, string> = {
  '知识工作台': 'Knowledge workbench', '个人宇宙': 'Personal universe', '管理': 'Manage',
  'AI 向导': 'AI guide', '关闭工作区': 'Close workspace', '认知核心': 'Cognition core',
  '工作区概览': 'Workspace overview', '星系': 'Galaxy', '行星': 'Planet', '卫星': 'Moon',
  '天体': 'Celestial body', '星系数量': 'Galaxies', '行星数量': 'Planets', '本地笔记数量': 'Local notes',
  '读取失败': 'Unavailable', '正在读取…': 'Loading…', '正在查找…': 'Searching…',
  '搜索知识、星系或天体': 'Search notes, galaxies or celestial bodies', '名称、笔记原文或来源':
    'Name, note content or source', '清除搜索': 'Clear search', '今日复习': 'Review today',
  '今日安排': "Today's plan", '捕获想法': 'Capture an idea', '高级笔记工具': 'Advanced note tools',
  '查看三维宇宙': 'View 3D universe', '查看三维场景': 'View 3D scene', '体验演示宇宙': 'Explore demo universe',
  '新建星系': 'Create galaxy', '新建行星': 'Create planet', '添加卫星': 'Add moon',
  '编辑天体': 'Edit celestial body', '知识关系图': 'Knowledge graph', '返回上一级': 'Go back',
  '天体导航': 'Celestial navigation', '全宇宙': 'Universe', '尚未创建天体': 'No celestial bodies yet',
  '你可以手动创建，也可以先与向导讨论。这里不会自动导入示例学科。':
    'Create a galaxy yourself, or start by talking to the guide. Example subjects are never imported automatically.',
  '没有下级天体': 'No child celestial bodies', '搜索结果': 'Search results',
  '搜索范围：当前工作区': 'Searching this workspace', '未找到匹配的天体': 'No matching celestial bodies',
  '管理恒星': 'Management star', '每个星系由一颗恒星管理。': 'Each galaxy has one management star.',
  '当前星系': 'Current galaxy', '直属行星': 'Direct planets', '直属行星的卫星': 'Moons of direct planets', 
  '下级天体': 'Child celestial bodies', '工作区笔记': 'Workspace notes',
  '该范围内的笔记': 'Notes in this area', '包含下级天体的关联笔记': 'Includes notes linked to descendants',
  '笔记搜索结果': 'Note search results', '尚无笔记': 'No notes yet',
  '该范围暂未关联笔记': 'No linked notes yet', '未找到匹配的笔记': 'No matching notes',
  '暂时无法读取当前工作区的笔记。': 'The notes in this workspace could not be loaded.',
  '重试读取笔记': 'Retry loading notes', '上一页': 'Previous page', '下一页': 'Next page',
  '笔记分页': 'Note pages', '天体分页': 'Celestial pages', '无标题笔记': 'Untitled note',
  '阅读笔记': 'Read note', '返回笔记列表': 'Back to note list', '编辑笔记': 'Edit note',
  'Markdown 原文': 'Original Markdown', '来源': 'Source', '未注明来源': 'No source provided',
  '此笔记已更改或不在当前工作区。': 'This note changed or is not in this workspace.',
  '返回知识工作台': 'Back to knowledge workbench',
}

function Icon({type}: {type: 'galaxy' | 'planet' | 'note'}) {
  return <svg aria-hidden="true" focusable="false" width="23" height="23" viewBox="0 0 24 24"
    fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
    {type === 'galaxy'
      ? <><path d="M12 2v20M2 12h20M5 5l14 14M19 5 5 19"/><circle cx="12" cy="12" r="4"/></>
      : type === 'planet'
        ? <><circle cx="12" cy="12" r="6"/><path d="M4.2 16.7c-2 0-2.5-1.1-1.2-2.5l3.3-2.6m11.4-1.5 2.5-1c2-.6 2.8.5 1.3 1.9-2.8 2.7-10.2 5.8-14.2 5.9"/></>
        : <path d="M6 3.5h9l4 4V21H6zM15 3.5V8h4M9 12h7M9 16h7"/>}
  </svg>
}

function ManagementStar({galaxy, children, byId, t}: {
  galaxy: Body, children: Map<string, Body[]>, byId: Map<string, Body>, t: (s: string)=>string
}) {
  const [expanded, setExpanded] = useState(false)
  const detailId = useId()
  const directPlanets = expanded
    ? (children.get(galaxy.id) ?? []).filter(body => classify(body, byId) === '行星')
    : []
  const moons = expanded
    ? directPlanets.reduce((count, planet) => count +
        (children.get(planet.id) ?? []).filter(body => classify(body, byId) === '卫星').length, 0)
    : 0
  return <div className="v2rw-management-star" data-management-star-id={'management-star:' + galaxy.id}>
    <button type="button" className="v2rw-star-trigger" aria-label={t('管理恒星')}
      aria-expanded={expanded} aria-controls={detailId} onClick={() => setExpanded(open => !open)}>
      <span className="v2rw-icon v2rw-icon-galaxy"><Icon type="galaxy"/></span>
      <span><strong>{t('管理恒星')}</strong><small>{t('每个星系由一颗恒星管理。')}</small></span>
      <span className="v2rw-star-chevron" aria-hidden="true">{expanded ? '▴' : '▾'}</span>
    </button>
    <div id={detailId} hidden={!expanded}>
      {expanded && <dl className="v2rw-star-detail" data-management-star-detail>
        <div><dt>{t('当前星系')}</dt><dd>{galaxy.name}</dd></div>
        <div><dt>{t('直属行星')}</dt><dd>{directPlanets.length}</dd></div>
        <div><dt>{t('直属行星的卫星')}</dt><dd>{moons}</dd></div>
      </dl>}
    </div>
  </div>
}

export function V2RWorkbench(props: V2RWorkbenchProps) {
  return <Workbench key={props.workspace.path} {...props}/>
}

function Workbench(props: V2RWorkbenchProps) {
  const {workspace, bodies, token, onCreate, onEditBody, onOpenUniverse, onExploreDemo,
    onCloseWorkspace, onOpenNotes, onOpenToday, onOpenGraph, onOpenGuide, onOpenManagement,
    notesRevision, initialBodyId, locateRevision, language, headerActions,workspaceId,coldNote,onCloseColdNote,onOpenPlot,onSurfaceChanged} = props
  const fallback = useText()
  const t = (text: string) => language === 'en' ? english[text] ?? fallback(text) : fallback(text)
  const [destination, setDestination] = useState<Destination>(() => initialBodyId ? {...home, scopeId: initialBodyId} : home)
  const [history, setHistory] = useState<Destination[]>([])
  const [panel, setPanel] = useState<{kind: 'note', id: string,plotId?:string} | {kind: 'review'|'navigation'} | undefined>(()=>
    coldNote!==undefined?{kind:'note',id:coldNote??''}:undefined)
  const [navMounted,mountNav]=useState(false)
  const [navReturn,setNavReturn]=useState(false)
  const navNoteOrigin=useRef<{scroll:number,element:HTMLElement|null}|undefined>(undefined)
  const [cold,setCold]=useState(coldNote!==undefined)
  const [referenceHistory,setReferenceHistory]=useState<{id:string,scroll:number,link:string,plotId?:string}[]>([])
  const [snapshot, setSnapshot] = useState<Snapshot>()
  const [failedPath, setFailedPath] = useState('')
  const [retry, setRetry] = useState(0)
  const lastLocate = useRef(locateRevision)
  const panelHeading = useRef<HTMLHeadingElement>(null)
  const scopeHeading = useRef<HTMLHeadingElement>(null)
  const focusScope = useRef(false)
  const opener = useRef<HTMLElement>(null)
  const restoreFocus = useRef(false)
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const controller = new AbortController()
    const path = workspace.path
    setFailedPath('')
    const query = '?' + new URLSearchParams({path}).toString()
    const fetchLocal = async (url: string) => {
      const response = await fetch(url + query, {signal: controller.signal, cache: 'no-store'})
      if (!response.ok) throw Error()
      return response.json()
    }
    void Promise.all([fetchLocal('/api/v1/notes'), fetchLocal('/api/v1/structure')]).then(([notes, structure]) => {
      if (controller.signal.aborted) return
      if (!Array.isArray(notes) || !structure || !Array.isArray(structure.links) ||
          !structure.aliases || typeof structure.aliases !== 'object') throw Error()
      setSnapshot({path, notes: indexNotes(notes, structure),structure})
    }).catch(() => {
      if (!controller.signal.aborted) {
        setFailedPath(path)
        setSnapshot(current => current?.path === path ? undefined : current)
      }
    })
    return () => controller.abort()
  }, [workspace.path, retry, notesRevision])

  const {byId, children, galaxies, planets} = useMemo(() => {
    const byId = new Map(bodies.map(b => [b.id, b]))
    const children = new Map<string, Body[]>()
    let galaxies = 0
    let planets = 0
    for (const body of byId.values()) {
      const siblings = children.get(body.parent)
      if (siblings) siblings.push(body)
      else children.set(body.parent, [body])
      const kind = classify(body, byId)
      if (kind === '星系') galaxies++
      if (kind === '行星') planets++
    }
    return {byId, children, galaxies, planets}
  }, [bodies])
  useEffect(() => {
    if (lastLocate.current === locateRevision || !initialBodyId || !byId.has(initialBodyId)) return
    lastLocate.current = locateRevision
    focusScope.current = true
    setPanel(undefined)
    setReferenceHistory([])
    if(cold){setCold(false);onCloseColdNote?.()}
    if (destination.scopeId !== initialBodyId || destination.query) {
      setHistory(previous => [...previous, destination])
    }
    setDestination({...home, scopeId:initialBodyId})
  }, [byId, initialBodyId, locateRevision, destination])

  const scope = byId.get(destination.scopeId)
  const scopeKind = scope ? classify(scope, byId) : undefined
  const ancestorNames = useMemo(() => {
    const names: string[] = []
    const seen = new Set<string>()
    let parent = scope ? byId.get(scope.parent) : undefined
    while (parent && !seen.has(parent.id)) {
      seen.add(parent.id)
      names.unshift(parent.name)
      parent = byId.get(parent.parent)
    }
    return names
  }, [scope, byId])
  const descendants = useMemo(() => {
    const ids = new Set<string>()
    if (!scope) return ids
    const walk = [scope.id]
    while (walk.length) {
      const top = walk.pop()!
      if (ids.has(top)) continue
      ids.add(top)
      for (const child of children.get(top) ?? []) walk.push(child.id)
    }
    return ids
  }, [scope, children])

  const delayedQuery = useDeferredValue(destination.query)
  const query = normalize(delayedQuery.trim())
  const deferred = delayedQuery !== destination.query
  const notes = snapshot?.path === workspace.path ? snapshot.notes : undefined
  const failed = failedPath === workspace.path
  const note = panel?.kind === 'note' ? notes?.find(record => record.id ===
    (snapshot&&Object.hasOwn(snapshot.structure.aliases,panel.id)?snapshot.structure.aliases[panel.id]:panel.id)) : undefined
  const noteLinks=useMemo(()=>{
    if(!note)return []
    const refs=new Map(noteReferences(note.body,workspaceId).map(item=>[item.noteId,item]))
    for(const link of snapshot?.structure.links??[]){
      if(link.kind==='投影')continue
      const other=link.node===note.id?link.target:link.target===note.id?link.node:undefined
      if(other&&other!==note.id&&!refs.has(other)){
        refs.set(other,{noteId:other,title:notes?.find(item=>item.id===other)?.title||'失效的关联笔记'})
      }
    }
    refs.delete(note.id)
    return [...refs.values()]
  },[note,workspaceId,snapshot,notes])
  const visibleBodies = useMemo(() => query
    ? [...byId.values()].filter(body => normalize(body.name).includes(query) || normalize(body.id).includes(query))
    : children.get(scope?.id ?? '') ?? [], [byId, children, query, scope?.id])
  const visibleNotes = useMemo(() => {
    if (!notes) return []
    if (query) return notes.filter(note => note.searchable.includes(query))
    if (!scope) return notes
    return notes.filter(note => [...note.projections].some(id => descendants.has(id)))
  }, [notes, query, scope, descendants])

  useEffect(() => {
    if (panel) {
      panelHeading.current?.focus()
      return
    }
    if (restoreFocus.current) {
      restoreFocus.current = false
      if (opener.current?.isConnected) opener.current.focus()
      else input.current?.focus()
      opener.current = null
    }
    if (focusScope.current) {
      focusScope.current = false
      scopeHeading.current?.focus()
    }
  }, [panel, destination])

  function navigate(next: Destination) {
    focusScope.current = true
    setHistory(previous => [...previous, destination])
    setDestination(next)
  }
  function back() {
    const frame = history.at(-1)
    if (!frame) return
    focusScope.current = true
    setHistory(previous => previous.slice(0, -1))
    setDestination(frame)
  }
  function search(value: string) {
    setDestination(previous => ({...previous, query: value, bodyPage: 0, notePage: 0}))
  }
  function showPanel(next: NonNullable<typeof panel>, origin: HTMLElement) {
    if(next.kind==='navigation')mountNav(true)
    setNavReturn(false)
    opener.current = origin
    setReferenceHistory([])
    setCold(false)
    setPanel(next)
  }
  function followReference(noteId:string){
    if(panel?.kind!=='note'||panel.id===noteId)return
    setReferenceHistory(frames=>[...frames,{id:panel.id,scroll:window.scrollY,link:noteId,plotId:panel.plotId}])
    // Resolve again in the active scope rather than trusting stale text after a move/deletion.
    setSnapshot(undefined);setRetry(value=>value+1)
    setPanel({kind:'note',id:noteId})
  }
  function closePanel() {
    const frame=referenceHistory.at(-1)
    if(frame&&panel?.kind==='note'){
      setReferenceHistory(frames=>frames.slice(0,-1))
      setPanel({kind:'note',id:frame.id,plotId:frame.plotId})
      requestAnimationFrame(()=>{
        const link=Array.from(document.querySelectorAll<HTMLElement>('[data-note-ref-id]')).find(el=>el.dataset.noteRefId===frame.link)
        ;(link??panelHeading.current)?.focus({preventScroll:true})
        if(window.scrollY!==frame.scroll)window.scrollTo(0,frame.scroll)
      })
      return
    }
    if(navReturn&&panel?.kind==='note'){setNavReturn(false);setPanel({kind:'navigation'});const frame=navNoteOrigin.current;requestAnimationFrame(()=>{if(frame?.element?.isConnected)frame.element.focus({preventScroll:true});if(frame&&window.scrollY!==frame.scroll)window.scrollTo(0,frame.scroll)});return}
    if(cold){onCloseColdNote?.();setCold(false)}
    restoreFocus.current = true
    setPanel(undefined)
  }
  function onEscape(event: React.KeyboardEvent) {
    if (event.key === 'Escape' && !event.defaultPrevented) {
      event.stopPropagation()
      closePanel()
    }
  }

  function listPage(total: number, kind: 'bodyPage' | 'notePage') {
    const count = Math.ceil(total / pageSize)
    const page = Math.min(Math.max(0, count - 1), destination[kind])
    const update = (next: number) => setDestination(previous => ({...previous, [kind]: next}))
    const start = page * pageSize
    const end = Math.min(total, start + pageSize)
    return {start, end, paginator: count > 1 && <nav className="v2rw-pagination"
      aria-label={t(kind === 'notePage' ? '笔记分页' : '天体分页')}>
      <button type="button" disabled={!page} onClick={() => update(page - 1)}>{t('上一页')}</button>
      <span>{start + 1}–{end} / {total}</span>
      <button type="button" disabled={page >= count - 1} onClick={() => update(page + 1)}>{t('下一页')}</button>
    </nav>}
  }

  const bodyPage = listPage(visibleBodies.length, 'bodyPage')
  const notePage = listPage(visibleNotes.length, 'notePage')
  const metrics = [
    {label: '星系数量', value: galaxies, type: 'galaxy'},
    {label: '行星数量', value: planets, type: 'planet'},
    {label: '本地笔记数量', value: notes?.length ?? t(failed ? '读取失败' : '正在读取…'), type: 'note'},
  ] as const
  const heading = query ? t('搜索结果') : scope?.name ?? t('认知核心')

  return <main className="v2rw" data-v2r-workbench data-workspace-view="learning" data-scope-id={scope?.id ?? ""}>
    <div className="v2rw-shell">
      <header className="v2rw-top">
        <div>
          <span className="v2rw-wordmark"><Icon type="galaxy"/> 知穹 <small>COGNISPHERE</small></span>
          <h1>{t('知识工作台')}</h1>
          <p>{t('个人宇宙')} <span aria-hidden="true">·</span> {workspace.name}</p>
        </div>
        <div className="v2rw-row v2rw-global">
          {headerActions}
          {onOpenGuide && <button type="button" onClick={onOpenGuide}>{t('AI 向导')}</button>}
          {onOpenManagement && <button type="button" onClick={onOpenManagement}>{t('管理')}</button>}
        </div>
      </header>
      <div hidden={!!panel}>
        <div className="v2rw-quick">
          <form role="search" onSubmit={event => {event.preventDefault(); search(destination.query.trim())}}>
            <label htmlFor="v2rw-search">{t('搜索知识、星系或天体')}</label>
            <div className="v2rw-row v2rw-search">
              <input autoComplete="off" ref={input} id="v2rw-search" type="search"
                value={destination.query} maxLength={240} placeholder={t('名称、笔记原文或来源')}
                onChange={event => search(event.currentTarget.value)}/>
              {destination.query && <button type="button" onClick={() => {search(''); input.current?.focus()}}>
                {t('清除搜索')}
              </button>}
            </div>
          </form>
          <div className="v2rw-row v2rw-actions">
            <button type="button" className="v2rw-primary" onClick={e => showPanel({kind: 'review'}, e.currentTarget)}>{t('今日复习')}</button>
            <button type="button" onClick={() => onOpenNotes({create:true, bodyId:scope?.id})}>{t('捕获想法')}</button>
            {onOpenToday && <button type="button" onClick={onOpenToday}>{t('今日安排')}</button>}
            {onOpenPlot&&<button type="button" onClick={e=>showPanel({kind:'navigation'},e.currentTarget)}>导航与路径</button>}
          </div>
        </div>
        <dl className="v2rw-metrics" aria-label={t('工作区概览')}>
          {metrics.map(({label,value,type}) => <div key={label}>
            <span className={'v2rw-icon v2rw-icon-' + type}><Icon type={type}/></span>
            <dt>{t(label)}</dt><dd>{value}</dd>
          </div>)}
        </dl>
        <div className="v2rw-grid" aria-busy={deferred || undefined}>
          <section className="v2rw-card" aria-labelledby="v2rw-scope-title">
            <nav className="v2rw-row v2rw-trail" aria-label={t('天体导航')}>
              {!!history.length && <button type="button" onClick={back}>{t('返回上一级')}</button>}
              {(scope || query) && <button type="button" onClick={() => navigate(home)}>{t('全宇宙')}</button>}
              {!!ancestorNames.length && !query && <span>{ancestorNames.join(' / ')}</span>}
            </nav>
            <div className="v2rw-section-heading">
              <div>
                <h2 tabIndex={-1} ref={scopeHeading} id="v2rw-scope-title">{heading}</h2>
                {query ? <p>{t('搜索范围：当前工作区')}</p> : scopeKind && <p>{t(scopeKind)}</p>}
              </div>
              {!query && !scope && <button type="button" onClick={() => onCreate('星系', '')}>{t('新建星系')}</button>}
              {!query && scope && scopeKind === '星系' &&
                <button type="button" onClick={() => onCreate('行星', scope.id)}>{t('新建行星')}</button>}
              {!query && scope && scopeKind === '行星' &&
                <button type="button" onClick={() => onCreate('卫星', scope.id)}>{t('添加卫星')}</button>}
            </div>
            {!query && scope && scopeKind === '星系' &&
              <ManagementStar key={scope.id} galaxy={scope} children={children} byId={byId} t={t}/>}
            {deferred ? <p role="status">{t('正在查找…')}</p> : visibleBodies.length
              ? <ul className="v2rw-list" aria-label={t('下级天体')}>
                {visibleBodies.slice(bodyPage.start, bodyPage.end).map(body => <li key={body.id}>
                  <button type="button" className="v2rw-result" aria-label={body.name} data-celestial-id={body.id}
                    onClick={() => navigate({...home, scopeId: body.id})}>
                    <span className="v2rw-item-title">{body.name}</span>
                    <small>{t(classify(body, byId))}{query && byId.has(body.parent) ? ' · ' + byId.get(body.parent)?.name : ''}</small>
                  </button>
                </li>)}
              </ul> : <div className="v2rw-empty">
                <strong>{t(query ? '未找到匹配的天体' : scope ? '没有下级天体' : '尚未创建天体')}</strong>
                {!query && !scope && <p>{t('你可以手动创建，也可以先与向导讨论。这里不会自动导入示例学科。')}</p>}
              </div>}
            {!deferred && bodyPage.paginator}
            {!query && scope && <div className="v2rw-row v2rw-secondary">
              {onOpenGraph && <button type="button" onClick={() => onOpenGraph(scope)}>{t('知识关系图')}</button>}
              <button type="button" onClick={() => onEditBody(scope)}>{t('编辑天体')}</button>
              <button type="button" onClick={() => onOpenUniverse(scope.id)}>{t('查看三维场景')}</button>
            </div>}
          </section>
          <section className="v2rw-card" aria-labelledby="v2rw-notes-title">
            <div className="v2rw-section-heading">
              <div>
                <h2 id="v2rw-notes-title">{t(query ? '笔记搜索结果' : scope ? '该范围内的笔记' : '工作区笔记')}</h2>
                {scope && !query && <p>{t('包含下级天体的关联笔记')}</p>}
              </div>
              <button type="button" onClick={() => onOpenNotes({bodyId:scope?.id, query:destination.query})}>
                {t('高级笔记工具')}
              </button>
            </div>
            {failed ? <div className="v2rw-empty">
              <p role="alert">{t('暂时无法读取当前工作区的笔记。')}</p>
              <button type="button" onClick={() => setRetry(n => n + 1)}>{t('重试读取笔记')}</button>
            </div> : deferred || !notes ? <p role="status">{t(deferred ? '正在查找…' : '正在读取…')}</p> : visibleNotes.length
              ? <ul className="v2rw-list">
                {visibleNotes.slice(notePage.start, notePage.end).map(note => {
                  const title = note.title || t('无标题笔记')
                  return <li key={note.id}>
                    <button type="button" className="v2rw-result" aria-label={title} data-note-id={note.id}
                      onClick={e => showPanel({kind:'note',id:note.id},e.currentTarget)}>
                      <span className="v2rw-item-title">{title}</span>
                      <small>{note.source || t('未注明来源')}</small>
                    </button>
                  </li>
                })}
              </ul> : <p className="v2rw-empty">{t(query ? '未找到匹配的笔记' : scope ? '该范围暂未关联笔记' : '尚无笔记')}</p>}
            {!deferred && notePage.paginator}
          </section>
        </div>
        <footer className="v2rw-row v2rw-footer">
          <button type="button" onClick={() => onOpenUniverse()}>{t('查看三维宇宙')}</button>
          <button type="button" onClick={onExploreDemo}>{t('体验演示宇宙')}</button>
          <button type="button" onClick={onCloseWorkspace}>{t('关闭工作区')}</button>
        </footer>
      </div>

      {navMounted&&onOpenPlot&&<div hidden={panel?.kind!=='navigation'} onKeyDown={onEscape}>
        <button type="button" onClick={closePanel}>返回知识工作台</button>
        <NavigationDesk path={workspace.path} token={token} workspaceId={workspaceId} revision={notesRevision}
          active={panel?.kind==='navigation'} notes={(notes??[]).map(n=>({id:n.id,title:n.title}))}
          onRead={(noteId,plotId)=>{navNoteOrigin.current={scroll:window.scrollY,element:document.activeElement instanceof HTMLElement?document.activeElement:null};setNavReturn(true);setReferenceHistory([]);setCold(false);setPanel({kind:'note',id:noteId,plotId})}}
          onLocate={onOpenPlot} onChanged={onSurfaceChanged}/>
      </div>}
      {panel?.kind === 'note' && <article className="v2rw-card v2rw-reader" aria-labelledby="v2rw-reader-title"
        data-v2r-reader data-entity-id={panel.id} data-knowledge-plot-context={panel.plotId} onKeyDown={onEscape}>
        <div className="v2rw-row">
          <button type="button" onClick={closePanel}>{referenceHistory.length?t('返回上一笔记'):navReturn?'返回导航与路径':cold?t('返回知识工作台'):t('返回笔记列表')}</button>
          {cold&&onOpenToday&&<button type="button" onClick={onOpenToday}>{t('今日安排')}</button>}
          {note && <button type="button" onClick={() => onOpenNotes({noteId:note.id,bodyId:scope?.id})}>{t('编辑笔记')}</button>}
        </div>
        <p>{t('阅读笔记')}</p>
        <h2 tabIndex={-1} ref={panelHeading} id="v2rw-reader-title">{note?.title || t('无标题笔记')}</h2>
        {note ? <>
          <p className="v2rw-source">{t('来源')} · {note.source || t('未注明来源')}</p>
          <h3>{t('Markdown 原文')}</h3><pre>{note.body}</pre>
          {stableNoteHref(workspaceId,note.id)&&<p><a data-stable-note-link href={stableNoteHref(workspaceId,note.id)} target="_blank" rel="noopener">稳定笔记链接</a>（可复制链接，在拥有权限的工作区打开）</p>}
          {!!noteLinks.length&&<section aria-label="关联笔记"><h3>关联笔记</h3><ul>{noteLinks.map(ref=><li key={ref.noteId}>
            <button type="button" data-note-ref-id={ref.noteId} onClick={()=>followReference(ref.noteId)}>{ref.title}</button>
          </li>)}</ul></section>}
          {onOpenPlot&&<SurfaceNoteActions key={note.id} workspacePath={workspace.path} token={token} bodies={bodies}
            note={{id:note.id,title:note.title}} initialPlanetId={scope?.id??Array.from(note.projections)[0]}
            relatedNotes={(notes??[]).map(item=>({id:item.id,title:item.title}))} onLocate={onOpenPlot} onChanged={onSurfaceChanged}/>}
        </> : <p role={failed||!panel.id||!!notes?'alert':'status'}>{!panel.id?'笔记链接不属于当前工作区，或无法验证访问权限。':
          failed?'无法读取当前工作区的笔记。':!notes?'正在读取笔记…':'笔记链接已失效，或目标已删除/不可访问。'}</p>}
      </article>}
      {panel?.kind === 'review' && <section className="v2rw-card v2rw-review" aria-labelledby="v2rw-review-title"
        data-v2r-reviews onKeyDown={onEscape}>
        <button type="button" onClick={closePanel}>{t('返回知识工作台')}</button>
        <h2 tabIndex={-1} ref={panelHeading} id="v2rw-review-title">{t('今日复习')}</h2>
        <Suspense fallback={<p role="status">{t('正在读取…')}</p>}>
          <Echoes key={workspace.path} token={token} bodies={bodies} workspacePath={workspace.path}/>
        </Suspense>
      </section>}
    </div>
  </main>
}
