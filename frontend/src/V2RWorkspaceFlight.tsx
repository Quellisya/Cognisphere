import {lazy,Suspense,useEffect,useMemo,useRef,useState} from 'react'
import type {SceneBody} from './V2RSceneModel'
import {readSurface,type KnowledgePlot,type SurfaceView} from './V2RSurfaceClient'
import {MovePlotDialog} from './V2RSurfacePanels'
import {readNavigation,type NavigationSnapshot,type NavigationRequest} from './V2RNavigationClient'
import {boundCandidateEdges} from './C5CandidateOverlay'
import type {C5Task} from './C5Client'
import type {FlightNavigationFrame} from './V2RFlightScene'

const FlightScene=lazy(()=>import('./V2RFlightScene'))
type Props={
  planet:SceneBody,startDirection:[number,number,number],onReturn:()=>void,
  workspacePath?:string,token?:string,initialPlotId?:string,restoreNavigation?:FlightNavigationFrame,
  initialNavigationKind?:NavigationRequest['kind'],initialRelationsVisible?:boolean,candidateTasks?:readonly C5Task[],initialCandidateVisible?:boolean,onRefreshCandidates?:()=>void,hasNavigationBack?:boolean,onBackNavigation?:()=>void,
  onNavigate?:(request:NavigationRequest,frame:FlightNavigationFrame)=>void,onOpenReaderGuide?:()=>void,guideName?:string,guideOverlayActive?:boolean
}
/** A flight uses only the current real workspace/planet. Demo and comparison
 * views receive neither credential nor workspace path and cannot access plots. */
export function WorkspaceFlight({planet,startDirection,onReturn,workspacePath,token,initialPlotId,restoreNavigation,initialNavigationKind,initialRelationsVisible,candidateTasks,initialCandidateVisible,onRefreshCandidates,hasNavigationBack,onBackNavigation,onNavigate,onOpenReaderGuide,guideName,guideOverlayActive}:Props){
  const [surface,setSurface]=useState<SurfaceView>()
  const [error,fail]=useState('')
  const [navigation,setNavigation]=useState<NavigationSnapshot>()
  const [navError,failNav]=useState('')
  const candidateEdges=useMemo(()=>navigation&&candidateTasks?boundCandidateEdges(candidateTasks,navigation):[],[navigation,candidateTasks])
  const [moving,setMoving]=useState<KnowledgePlot>()
  const origin=useRef<HTMLElement|null>(null)
  const enabled=!!(workspacePath&&token)
  useEffect(()=>{
    setSurface(undefined);setMoving(undefined);fail('')
    if(!workspacePath||!token)return
    const controller=new AbortController()
    readSurface({path:workspacePath,planetId:planet.id},controller.signal)
      .then(view=>{if(!controller.signal.aborted)setSurface(view)})
      .catch(error=>{if(!controller.signal.aborted)fail(error instanceof Error?error.message:'无法读取星球地块。')})
    return()=>controller.abort()
  },[workspacePath,token,planet.id])
  useEffect(()=>{
    failNav('')
    if(!workspacePath||!token){setNavigation(undefined);return}
    const controller=new AbortController()
    readNavigation(workspacePath,controller.signal).then(value=>{if(!controller.signal.aborted)setNavigation(value)})
      .catch(error=>{if(!controller.signal.aborted)failNav(error instanceof Error?error.message:'跨域关系读取失败。')})
    return()=>controller.abort()
  },[workspacePath,token,planet.id,surface?.revision])
  function closeMove(){
    setMoving(undefined)
    requestAnimationFrame(()=>{if(origin.current?.isConnected)origin.current.focus({preventScroll:true})})
  }
  function adjust(id:string){
    const plot=surface?.plots.find(item=>item.id===id)
    if(!enabled||!plot||plot.planetId!==planet.id)return
    origin.current=document.activeElement instanceof HTMLElement?document.activeElement:null
    setMoving(plot)
  }
  if(enabled&&(restoreNavigation||initialNavigationKind)&&((!surface&&!error)||(!navigation&&!navError)))return <div aria-label="恢复真实导航位置">
    <p role="status">正在读取目标星球的实际地块与导航关系…</p>
    {hasNavigationBack&&<button onClick={onBackNavigation}>返回上一星球</button>}
    <button onClick={onReturn}>返回轨道视角</button>
  </div>
  return <>
    {enabled&&!surface&&!error&&<p role="status">正在读取当前星球的知识地块…</p>}
    {error&&<p role="alert">无法读取知识地块：{error}。仍可继续飞行或返回工作台。</p>}
    {navError&&<p role="alert">无法读取跨域导航：{navError}</p>}
    <Suspense fallback={<div><p role="status">正在打开 {planet.name} 的实时轨道…</p>
      <button onClick={onReturn}>返回轨道视角</button></div>}>
      <FlightScene planet={planet} startDirection={startDirection} onReturn={onReturn}
        workspacePath={enabled?workspacePath:undefined}
        plots={surface?.plots} links={surface?.links} plotRevision={surface?.revision}
        initialPlotId={surface?.plots.some(plot=>plot.id===initialPlotId)?initialPlotId:undefined}
        onAdjustPlot={enabled&&surface?adjust:undefined} navigation={navigation} candidateEdges={candidateEdges} initialCandidateVisible={initialCandidateVisible} onRefreshCandidates={onRefreshCandidates}
        restoreNavigation={restoreNavigation} initialNavigationKind={initialNavigationKind} initialRelationsVisible={initialRelationsVisible}
        hasNavigationBack={hasNavigationBack} onBackNavigation={onBackNavigation}
        onNavigate={enabled&&navigation?onNavigate:undefined} onOpenReaderGuide={enabled?onOpenReaderGuide:undefined} guideName={guideName} guideOverlayActive={guideOverlayActive}/>
    </Suspense>
    {enabled&&workspacePath&&token&&moving&&<MovePlotDialog workspacePath={workspacePath} token={token} plot={moving}
      onSaved={view=>{setSurface(view);closeMove()}} onClose={closeMove}/>}
  </>
}
