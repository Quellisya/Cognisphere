import { Component, lazy, Suspense, useEffect, useRef, useState, type ReactNode } from 'react'
import { BodyEditor, type Body } from './BodyEditor'
import { CreateWorkspace, type Workspace } from './CreateWorkspace'
import { DisplayContext, useDisplay } from './Display'
import { OpenWorkspace } from './WorkspacePicker'
import { V2RWorkbench } from './V2RWorkbench'
import {readStableNoteLink,clearNoteLocation} from './StableNoteLink'
import './v2r-app.css'
import './cognisphere-tokens.css'

const UniverseScene = lazy(() => import('./V2RUniverseScene'))
const LegacyApp = lazy(() => import('./LegacyApp'))
const Backup = lazy(() => import('./Backup').then(module => ({default:module.Backup})))
const Chat = lazy(() => import('./Chat').then(module => ({default:module.Chat})))
const Controls = lazy(() => import('./Controls').then(module => ({default:module.Controls})))
const Notes = lazy(() => import('./Notes').then(module => ({default:module.Notes})))
const Planner = lazy(() => import('./Planner').then(module => ({default:module.Planner})))
const PlanetGraph = lazy(() => import('./PlanetGraph').then(module => ({default:module.PlanetGraph})))
const GuideSuggestions = lazy(() => import('./V2RGuideSuggestions').then(module=>({default:module.GuideSuggestions})))
const Sharing = lazy(() => import('./Sharing').then(module => ({default:module.Sharing})))

export type Session = { bodies?: Body[], token: string, workspace: Workspace | null, workspaceId?:string, profileInstanceId?:string }
type NoteTarget = { noteId?: string, bodyId?: string, query?: string, create?: boolean }
type Panel = {kind:'notes',target?:NoteTarget,id:number} | {kind:'graph',id:string} | {kind:'manage'|'guide'|'today'|'suggestions'}
type Viewer =
  | {kind:'personal',focusId?:string,plotId?:string}
  | {kind:'demo'|'compare',bodies:Body[],focusId?:string}
  | {kind:'classic'}
  | {kind:'compat'}
type Creation = '星系'|'行星'|'卫星'

const DEMO: Body[] = [
  {id:'demo-optics',name:'光学星系',kind:'星系',parent:'',x:50,y:50,color:'#88ccff'},
  {id:'demo-refraction',name:'光的折射',kind:'天体',celestial:'行星',parent:'demo-optics',x:25,y:37,color:'#62c7ff'},
  {id:'demo-prism',name:'三棱镜',kind:'天体',celestial:'行星',parent:'demo-optics',x:69,y:27,color:'#e9ae78'},
  {id:'demo-spectrum',name:'可见光谱',kind:'天体',celestial:'行星',parent:'demo-optics',x:72,y:73,color:'#ec7962'},
]

class LoadBoundary extends Component<{children:ReactNode,fallback:ReactNode},{failed:boolean}>{
  state={failed:false}
  static getDerivedStateFromError(){return {failed:true}}
  render(){return this.state.failed?this.props.fallback:this.props.children}
}

function returnFocus(element: HTMLElement|null) {
  requestAnimationFrame(() => {
    if (element?.isConnected && !element.closest('[hidden]')) element.focus({preventScroll:true})
  })
}

export function App({session}:{session?:Session}) {
  const [workspace,setWorkspace]=useState(session?.workspace ?? null)
  const [workspaceId,setWorkspaceId]=useState(session?.workspaceId)
  const [profileInstanceId,setProfileInstanceId]=useState(session?.profileInstanceId)
  const instanceScope=workspace?JSON.stringify([workspace.path,workspaceId??'',profileInstanceId??workspaceId??'']):'entry'
  const {t,panel:display,lang}=useDisplay(instanceScope)
  const [coldLink,setColdLink]=useState(()=>readStableNoteLink(window.location.search))
  const coldNote=coldLink.present?(coldLink.link?.workspaceId===workspaceId&&coldLink.link?coldLink.link.noteId:null):undefined
  const [bodies,setBodies]=useState(session?.bodies ?? [])
  const [choosing,choose]=useState(false)
  const [creating,create]=useState(false)
  const [staticOpened,openStatic]=useState(false)
  const [viewer,view]=useState<Viewer>()
  const [panel,show]=useState<Panel>()
  const [body,edit]=useState<Body>()
  const [settingsRequest,settings]=useState(0)
  const [guideLoaded,loadGuide]=useState(false)
  const [notesRevision,reloadNotes]=useState(0)
  const [dashboardRevision,reloadDashboard]=useState(0)
  const [locateId,locate]=useState<string>()
  const [locateRevision,requestLocate]=useState(0)
  const [feedback,setFeedback]=useState('')
  const [imported,setImported]=useState<Body[]>([])
  const [panelHost,mountPanel]=useState<HTMLElement|null>(null)
  const origin=useRef<HTMLElement|null>(null)
  const editOrigin=useRef<HTMLElement|null>(null)
  const drawerOrigin=useRef<HTMLElement|null>(null)
  const sceneHeading=useRef<HTMLHeadingElement>(null)
  const drawerHeading=useRef<HTMLHeadingElement>(null)
  const requestId=useRef(0)
  const token=session?.token
  const isPersonal=!!(workspace && token)
  function remember(ref:{current:HTMLElement|null}) {
    ref.current=document.activeElement instanceof HTMLElement?document.activeElement:null
  }
  function openViewer(next:Viewer) {
    remember(origin)
    view(next)
  }
  function closeViewer() {view(undefined);reloadDashboard(n=>n+1);returnFocus(origin.current)}
  function closeColdNote(){
    setColdLink({present:false})
    window.history.replaceState(null,'',clearNoteLocation(window.location.href))
  }
  function openPanel(next:Panel) {
    if(!panel) remember(drawerOrigin)
    if(next.kind==='guide') loadGuide(true)
    show(next)
  }
  function closePanel(){
    show(undefined)
    reloadDashboard(n=>n+1)
    returnFocus(drawerOrigin.current)
  }
  function openNotes(target?:NoteTarget) {
    openPanel({kind:'notes',target,id:++requestId.current})
  }
  function locateBody(item:Body){
    locate(item.id)
    requestLocate(value=>value+1)
    closePanel()
  }
  function openEditor(item:Body){
    remember(editOrigin)
    edit(item)
  }
  function closeEditor(){
    edit(undefined)
    returnFocus(editOrigin.current)
  }
  function createBody(kind:Creation,parent:string){
    const siblings=bodies.filter(item=>item.parent===parent).length
    openEditor({id:'',name:'',kind:kind==='星系'?'星系':'天体',
      ...(kind==='星系'?{}:{celestial:kind}),parent,
      x:25+(siblings*31)%51,y:30+(siblings*27)%41,color:'#88ccff'})
  }
  function enter(next:Workspace) {
    setWorkspace(next);setWorkspaceId(undefined);setProfileInstanceId(undefined);setBodies([]);create(false);choose(false)
    fetch('/api/session',{cache:'no-store'}).then(async response=>{
      if(!response.ok)return
      const scoped:Session=await response.json()
      if(scoped.workspace?.path===next.path){setWorkspaceId(scoped.workspaceId);setProfileInstanceId(scoped.profileInstanceId)}
    }).catch(()=>{})
    show(undefined);edit(undefined);view(undefined);loadGuide(false);settings(0);setImported([])
    reloadNotes(0);locate(undefined);setFeedback('')
  }
  async function saveBodies(next:Body[]) {
    if(!workspace || !token) throw Error('无法保存，请先打开工作区。')
    let result:Response
    try {
      result=await fetch('/api/bodies?path='+encodeURIComponent(workspace.path),{
        method:'PUT',headers:{'Content-Type':'application/json','X-Session':token},
        body:JSON.stringify(next)
      })
    } catch { throw Error('保存失败，请检查本机服务后重试。') }
    if(!result.ok){
      if(result.status===409) {
        const data=await result.json().catch(()=>null)
        throw Error(typeof data?.detail==='string'?data.detail:'工作区已变更，请刷新后重试。')
      }
      if(result.status===422) throw Error('无法保存：请检查天体类型、上级归属和名称。')
      throw Error('保存失败，请检查工作区后重试。')
    }
    const saved:Body[]=await result.json()
    setBodies(saved)
    return saved
  }
  async function importGalaxy(added:Body[]){
    const next=added.length?[...bodies,...added]:bodies.slice(0,bodies.length-imported.length)
    const saved=await saveBodies(next)
    setImported(added.length?saved.slice(-added.length):[])
    setFeedback('')
  }
  const canUndoImport=imported.length>0 && JSON.stringify(bodies.slice(-imported.length))===JSON.stringify(imported)
  async function returnFromCompatibility(){
    try {
      const response=await fetch('/api/session',{cache:'no-store'})
      if(!response.ok) throw Error()
      const next:Session=await response.json()
      setWorkspace(next.workspace)
      setWorkspaceId(next.workspaceId);setProfileInstanceId(next.profileInstanceId)
      setBodies(next.bodies ?? [])
      reloadNotes(value=>value+1)
      if(workspace?.path!==next.workspace?.path){show(undefined);loadGuide(false);setImported([])}
      closeViewer()
    } catch {window.location.reload()}
  }

  useEffect(()=>{
    if(!workspace || !token || coldLink.present) return
    // Respect the user's existing opt-in without creating a dependency on a 3D view.
    const controller=new AbortController()
    fetch('/api/v1/planner?path='+encodeURIComponent(workspace.path),{signal:controller.signal})
      .then(response=>response.ok?response.json():undefined)
      .then(preference=>{
        if(!controller.signal.aborted && preference?.startup===true) show(value=>value ?? {kind:'today'})
      }).catch(()=>{})
    return()=>controller.abort()
  },[workspace?.path,token])

  useEffect(()=>{
    if(viewer && viewer.kind!=='classic' && viewer.kind!=='compat') sceneHeading.current?.focus({preventScroll:true})
  },[viewer])
  useEffect(()=>{
    if(panel) drawerHeading.current?.focus({preventScroll:true})
  },[panel?.kind])
  useEffect(()=>{
    if(!viewer && !panel) return
    const action=(e:KeyboardEvent)=>{
      if(e.key!=='Escape' || e.defaultPrevented || document.querySelector('dialog[open]') || viewer?.kind==='classic' || viewer?.kind==='compat')return
      // An active flight owns its keyboard/pointer navigation and must return to its real orbit, not jump to the workbench.
      if(viewer && document.querySelector('[data-flight-active="true"]'))return
      e.preventDefault()
      if(viewer) closeViewer()
      else closePanel()
    }
    window.addEventListener('keydown',action)
    return()=>window.removeEventListener('keydown',action)
  },[!!viewer,viewer?.kind,!!panel])

  return <DisplayContext.Provider value={t}>
    <div hidden={!!viewer}>
      {isPersonal && workspace && token && <div hidden={choosing}>
        <div inert={!!panel||!!body}><V2RWorkbench key={instanceScope} workspace={workspace} token={token} bodies={bodies}
          onCreate={createBody} onEditBody={openEditor} onOpenUniverse={(focusId)=>openViewer({kind:'personal',focusId})}
          onExploreDemo={()=>openViewer({kind:'demo',bodies:DEMO.map(item=>({...item}))})}
          onCloseWorkspace={()=>{choose(true);show(undefined)}} onOpenNotes={openNotes}
          onOpenToday={()=>openPanel({kind:'today'})} onOpenGraph={item=>openPanel({kind:'graph',id:item.id})}
          onOpenGuide={()=>openPanel({kind:'guide'})} onOpenManagement={()=>openPanel({kind:'manage'})}
          onOpenSuggestions={()=>openPanel({kind:'suggestions'})} dashboardRevision={dashboardRevision}
          language={lang as 'zh-CN'|'en'} notesRevision={notesRevision}
          initialBodyId={locateId} locateRevision={locateRevision}
          workspaceId={workspaceId} coldNote={coldNote} onCloseColdNote={closeColdNote}
          onOpenPlot={(planetId,plotId)=>openViewer({kind:'personal',focusId:planetId,plotId})}
          onSurfaceChanged={()=>reloadNotes(value=>value+1)}/></div>
        {body && !choosing && <div className="v2r-dialog">
          <BodyEditor key={body.id || body.celestial || body.kind} body={body} bodies={bodies}
            close={closeEditor} save={async next=>{await saveBodies(next)}}/>
        </div>}
        {(panel || guideLoaded) && !choosing && <aside hidden={!panel} className="v2r-panel" aria-label={t('工作台工具')} ref={mountPanel}>
          <header>
            <h2 ref={drawerHeading} tabIndex={-1}>{t(panel?.kind==='guide'?'AI 向导':panel?.kind==='notes'?'列表与笔记':
              panel?.kind==='today'?'学习计划':panel?.kind==='graph'?'知识关系图':panel?.kind==='suggestions'?'统一建议区':'管理')}</h2>
            <button onClick={closePanel}>{t(panel?.kind==='guide'?'收起向导':'返回工作台')}</button>
          </header>
          <LoadBoundary key={workspace.path} fallback={<p role="alert">{t('无法加载工作台工具，请刷新后重试。')}</p>}>
            <Suspense fallback={<p role="status">{t('正在加载…')}</p>}>
              {panel?.kind==='manage' && <>
                <h3>界面与服务</h3>{display}
                <div className="v2r-panel-actions">
                  <button onClick={()=>openPanel({kind:'today'})}>{t('今日工作台')}</button>
                  <button onClick={()=>openNotes()}>{t('列表与笔记')}</button>
                  <button onClick={()=>{settings(value=>value+1);openPanel({kind:'guide'})}}>{t('API 配置')}</button>
                  <button onClick={()=>openPanel({kind:'suggestions'})}>查看建议</button>
                  <button disabled={!bodies.length} onClick={()=>openViewer({kind:'compare',bodies:bodies.map(item=>({...item}))})}>{t('以当前结构预览')}</button>
                  <button onClick={()=>openViewer({kind:'compat'})}>{t('查看兼容星图')}</button>
                </div>
                <p>{t('对照预览仅复制当前天体结构，不写入个人工作区。')}</p>
                <Sharing path={workspace.path} token={token} bodies={bodies}/>
                {canUndoImport && <button onClick={()=>void importGalaxy([]).catch(()=>setFeedback('撤销失败，请刷新。'))}>{t('撤销星系导入')}</button>}
                {feedback && <p role="alert">{feedback}</p>}
                <Controls workspacePath={workspace.path} token={token} bodies={bodies} focusBody={locateBody}/>
                <h3>{t('备份与工作区')}</h3>
                <Backup token={token} active workspacePath={workspace.path}/>
                <button onClick={()=>{closePanel();choose(true);create(true)}}>{t('创建工作区')}</button>
                <OpenWorkspace token={token}/>
              </>}
              {guideLoaded && <div hidden={panel?.kind!=='guide'}>
                <Chat key={instanceScope} token={token} path={workspace.path} bodies={bodies} scopedGuide={true} workspaceIdentity={instanceScope}
                  onOpenSuggestions={()=>openPanel({kind:'suggestions'})} onNotesChanged={()=>reloadNotes(v=>v+1)}
                  settingsRequest={settingsRequest} locate={locateBody} commit={importGalaxy}
                  onLocateKnowledge={plot=>openNotes({noteId:plot.noteId,bodyId:plot.planetId})}/>
              </div>}
              {panel?.kind==='notes' && <Notes key={instanceScope+":"+panel.id} workspacePath={workspace.path} workspaceId={workspaceId} workspaceInstanceScope={instanceScope} token={token} bodies={bodies}
                locate={locateBody} requested={panel.target} onSaved={()=>reloadNotes(value=>value+1)}
                onOpenMap={()=>openViewer({kind:'personal',focusId:panel.target?.bodyId})}/>}
              {panel?.kind==='suggestions'&&<GuideSuggestions key={workspace.path} path={workspace.path} token={token}/>}
              {panel?.kind==='today' && <Planner token={token} path={workspace.path} shell={panelHost}
                autoOpen onDismiss={closePanel}/>}
              {panel?.kind==='graph' && <PlanetGraph key={panel.id} path={workspace.path} root={panel.id}
                onClose={closePanel} closeLabel={t('关闭知识关系图')} onTarget={id=>show({kind:'graph',id})}/>}
            </Suspense>
          </LoadBoundary>
        </aside>}
      </div>}
      {(!isPersonal || choosing) && <main className="v2r-entry" data-testid="v2r-entry">
        <header><strong>知穹 <span>COGNISPHERE</span></strong>{display}</header>
        <article>
          <p className="v2r-entry-mark" aria-hidden="true">◇</p>
          <h1>{t(staticOpened?'我的知识宇宙':'开启你的知识宇宙')}</h1>
          {coldLink.present&&!isPersonal&&<p role="alert">笔记链接需要打开拥有权限的原工作区；当前未读取笔记。</p>}
          <p>{t(staticOpened?'本机服务未连接，当前不会保存数据。':'本机使用，无需登录')}</p>
          {workspace && choosing && <button onClick={()=>{choose(false);create(false)}}>{t('返回工作台')}</button>}
          {token ? <>
            {creating ? <CreateWorkspace token={token} enter={enter} cancel={()=>create(false)}/>
              : <><button onClick={()=>create(true)}>{t('创建工作区')}</button><OpenWorkspace token={token}/></>}
            <Suspense fallback={null}><Backup token={token} active={!!workspace} workspacePath={workspace?.path}/></Suspense>
          </> : !staticOpened && <button onClick={()=>openStatic(true)}>{t('进入空白宇宙')}</button>}
          <button onClick={()=>openViewer({kind:'demo',bodies:DEMO.map(item=>({...item}))})}>{t('体验演示宇宙')}</button>
        </article>
      </main>}
    </div>
    {viewer && viewer.kind!=='classic' && viewer.kind!=='compat' && <main className="v2r-viewer" data-mode={viewer.kind}>
      <header>
        <h1 ref={sceneHeading} tabIndex={-1}>{t(viewer.kind==='compare'?'结构对照预览':viewer.kind==='demo'?'演示宇宙':'三维探索')}</h1>
        {viewer.kind!=='personal' && <>
          <p>{t(viewer.kind==='demo'?'示例节点不会写入你的宇宙':'对照预览仅复制当前天体结构，不写入个人工作区。')}</p>
          <button onClick={closeViewer}>{t('退出演示')}</button>
          {viewer.kind==='demo' && <button onClick={()=>view({kind:'classic'})}>{t('体验经典演示')}</button>}
        </>}
      </header>
      <LoadBoundary fallback={<div role="alert">
        <p>{t('无法开启三维视图，仍可在知识工作台中学习。')}</p>
        <button onClick={closeViewer}>{t('返回工作台')}</button>
      </div>}>
        <Suspense fallback={<div><p role="status">{t('正在加载三维场景…')}</p>
          <button onClick={closeViewer}>{t('返回工作台')}</button></div>}>
          <UniverseScene bodies={viewer.kind==='personal'?bodies:viewer.bodies} focusId={viewer.focusId} onClose={closeViewer}
            workspacePath={viewer.kind==='personal'?workspace?.path:undefined} token={viewer.kind==='personal'?token:undefined}
            initialPlotId={viewer.kind==='personal'?viewer.plotId:undefined}/>
        </Suspense>
      </LoadBoundary>
    </main>}
    {viewer?.kind==='compat' && <LoadBoundary fallback={<button onClick={closeViewer}>{t('返回工作台')}</button>}>
      <Suspense fallback={<button onClick={closeViewer}>{t('返回工作台')}</button>}>
        <LegacyApp session={{workspace,bodies,token:token!}} onExit={()=>void returnFromCompatibility()}/>
      </Suspense>
    </LoadBoundary>}
    {viewer?.kind==='classic' && <LoadBoundary fallback={<button onClick={closeViewer}>{t('退出演示')}</button>}>
      <Suspense fallback={<button onClick={closeViewer}>{t('退出演示')}</button>}>
        <LegacyApp initialMode="demo" onExit={closeViewer}/>
      </Suspense>
    </LoadBoundary>}
  </DisplayContext.Provider>
}
