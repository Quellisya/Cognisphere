import {lazy,Suspense,useEffect,useMemo,useRef,useState} from 'react'
import type {SceneBody} from './V2RSceneModel'
import {readSurface,type KnowledgePlot,type SurfaceView} from './V2RSurfaceClient'
import {MovePlotDialog} from './V2RSurfacePanels'
import {readNavigation,type NavigationSnapshot,type NavigationRequest} from './V2RNavigationClient'
import {boundCandidateEdges} from './C5CandidateOverlay'
import type {C5Task} from './C5Client'
import type {FlightNavigationFrame} from './V2RFlightScene'
import {persistedFlightEnvironment} from './V2RFlightEntry'
import {readHydrologyProtection,sameProtection,type ProtectionView} from './V2RHydrologyClient'

const FlightScene=lazy(()=>import('./V2RFlightScene'))
type Props={
  planet:SceneBody,startDirection:[number,number,number],onReturn:()=>void,
  workspacePath?:string,token?:string,workspaceId?:string,workspaceInstanceScope?:string,initialPlotId?:string,restoreNavigation?:FlightNavigationFrame,
  initialNavigationKind?:NavigationRequest['kind'],initialRelationsVisible?:boolean,candidateTasks?:readonly C5Task[],initialCandidateVisible?:boolean,onRefreshCandidates?:()=>void,hasNavigationBack?:boolean,onBackNavigation?:()=>void,
  onNavigate?:(request:NavigationRequest,frame:FlightNavigationFrame)=>void,onOpenReaderGuide?:()=>void,guideName?:string,guideOverlayActive?:boolean
}
type FlightOwner={path:string;token:string;planetId:string;workspaceId?:string;workspaceInstanceScope?:string;recipeScope:string}
type OwnedResult<T>={owner:FlightOwner;value:T}
/** A flight uses only the current real workspace/planet. Demo and comparison
 * views receive neither credential nor workspace path and cannot access plots. */
export function WorkspaceFlight({planet,startDirection,onReturn,workspacePath,token,workspaceId,workspaceInstanceScope,initialPlotId,restoreNavigation,initialNavigationKind,initialRelationsVisible,candidateTasks,initialCandidateVisible,onRefreshCandidates,hasNavigationBack,onBackNavigation,onNavigate,onOpenReaderGuide,guideName,guideOverlayActive}:Props){
  const recipe=useMemo(()=>persistedFlightEnvironment(planet),[planet.environmentRecipe?.version,planet.environmentRecipe?.visualType,planet.environmentRecipe?.seed])
  const recipeScope=recipe?JSON.stringify([recipe.version,recipe.visualType,recipe.seed]):'legacy'
  const owner=useMemo(()=>workspacePath&&token?{path:workspacePath,token,planetId:planet.id,workspaceId,workspaceInstanceScope,recipeScope}:undefined,
    [workspacePath,token,planet.id,workspaceId,workspaceInstanceScope,recipeScope])
  // A half-authenticated personal flight is never mistaken for a public demo.
  const protectionRequired=!!recipe&&(workspacePath!==undefined||token!==undefined)
  const [protectionRead,setProtection]=useState<OwnedResult<ProtectionView>>()
  const [protectionFailure,failProtection]=useState<OwnedResult<string>>()
  const [protectionBusy,setProtectionBusy]=useState<OwnedResult<boolean>>()
  const acceptedProtection=useRef<OwnedResult<ProtectionView>|undefined>(undefined)
  const [protectionRefresh,refreshProtection]=useState(0)
  const [surfaceRead,setSurface]=useState<OwnedResult<SurfaceView>>()
  const [surfaceFailure,fail]=useState<OwnedResult<string>>()
  const [navigationRead,setNavigation]=useState<OwnedResult<NavigationSnapshot>>()
  const [navigationFailure,failNav]=useState<OwnedResult<string>>()
  // A different live workspace or body may reuse this component. Reject stale
  // projections in render, before effect cleanup or a new read resolves.
  const surface=surfaceRead?.owner===owner?surfaceRead?.value:undefined
  const navigation=navigationRead?.owner===owner?navigationRead?.value:undefined
  const error=surfaceFailure?.owner===owner?surfaceFailure?.value:undefined
  const navError=navigationFailure?.owner===owner?navigationFailure?.value:undefined
  const protection=protectionRead?.owner===owner?protectionRead?.value:undefined
  const protectionError=protectionFailure?.owner===owner?protectionFailure?.value:undefined
  const checking=protectionBusy?.owner===owner&&protectionBusy?.value
  const protectionMismatch=!!protection&&((owner?.workspaceId!==undefined&&owner.workspaceId!==protection.workspaceId)||
    (!!navigation&&navigation.workspaceId!==protection.workspaceId))
  const candidateEdges=useMemo(()=>navigation&&candidateTasks?boundCandidateEdges(candidateTasks,navigation):[],[navigation,candidateTasks])
  const [moving,setMoving]=useState<KnowledgePlot>()
  const origin=useRef<HTMLElement|null>(null)
  const enabled=!!owner
  useEffect(()=>{
    setMoving(undefined)
    if(!owner)return
    const controller=new AbortController()
    readSurface({path:owner.path,planetId:owner.planetId},controller.signal)
      .then(value=>{if(!controller.signal.aborted)setSurface({owner,value})})
      .catch(error=>{if(!controller.signal.aborted)fail({owner,value:error instanceof Error?error.message:'无法读取星球地块。'})})
    return()=>controller.abort()
  },[owner])
  useEffect(()=>{
    if(!owner)return
    const controller=new AbortController()
    readNavigation(owner.path,controller.signal).then(value=>{if(!controller.signal.aborted){setNavigation({owner,value});failNav(undefined)}})
      .catch(error=>{if(!controller.signal.aborted)failNav({owner,value:error instanceof Error?error.message:'跨域关系读取失败。'})})
    return()=>controller.abort()
  },[owner,surface?.revision])
  useEffect(()=>{
    if(!protectionRequired||!owner)return
    const controller=new AbortController()
    setProtectionBusy({owner,value:true})
    readHydrologyProtection({path:owner.path,planetId:owner.planetId,workspaceId:owner.workspaceId},owner.token,controller.signal)
      .then(value=>{
        if(controller.signal.aborted)return
        const prior=acceptedProtection.current
        if(prior?.owner===owner&&prior.value.revision===value.revision&&!sameProtection(prior.value,value))throw Error('水文保护版本与坐标不一致。')
        const next=prior?.owner===owner&&sameProtection(prior.value,value)?prior:{owner,value}
        acceptedProtection.current=next;setProtection(next);failProtection(undefined);setProtectionBusy({owner,value:false})
      })
      .catch(error=>{
        if(controller.signal.aborted)return
        // A revoked/failed scoped read must not expose the cached earlier
        // snapshot or silently substitute a zero-protection world.
        if(acceptedProtection.current?.owner===owner)acceptedProtection.current=undefined
        setProtection(prior=>prior?.owner===owner?undefined:prior)
        failProtection({owner,value:error instanceof Error?error.message:'无法读取水文保护。'});setProtectionBusy({owner,value:false})
      })
    return()=>controller.abort()
  },[owner,protectionRequired,surface?.revision,protectionRefresh])
  useEffect(()=>{
    if(!protectionRequired||!owner)return
    const revalidate=()=>{if(!document.hidden)refreshProtection(n=>n+1)}
    window.addEventListener('focus',revalidate);document.addEventListener('visibilitychange',revalidate)
    const timer=window.setInterval(revalidate,30000)
    return()=>{window.removeEventListener('focus',revalidate);document.removeEventListener('visibilitychange',revalidate);window.clearInterval(timer)}
  },[owner,protectionRequired])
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
  if(protectionRequired&&(!owner||!protection||protectionError||protectionMismatch))return <section data-flight-protection-gate aria-label="水文保护检查">
    {protectionError||protectionMismatch||!owner?<p role="alert">{protectionMismatch?'当前保护数据与工作区不一致。':protectionError??'当前工作区授权尚未就绪。'}</p>:<p role="status">正在读取实际地块与历史水文保护范围…</p>}
    {(protectionError||protectionMismatch)&&owner&&<button type="button" disabled={checking} onClick={()=>refreshProtection(n=>n+1)}>重新读取保护范围</button>}
    {hasNavigationBack&&<button onClick={onBackNavigation}>返回上一星球</button>}
    <button onClick={onReturn}>返回轨道视角</button>
  </section>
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
        workspacePath={owner?.path} token={owner?.token}
        hydrologyProtection={protection?.footprints} hydrologyProtectionRevision={protection?.revision}
        plots={surface?.plots} links={surface?.links} plotRevision={surface?.revision}
        initialPlotId={surface?.plots.some(plot=>plot.id===initialPlotId)?initialPlotId:undefined}
        onAdjustPlot={enabled&&surface?adjust:undefined} navigation={navigation} candidateEdges={candidateEdges} initialCandidateVisible={initialCandidateVisible} onRefreshCandidates={onRefreshCandidates}
        restoreNavigation={restoreNavigation} initialNavigationKind={initialNavigationKind} initialRelationsVisible={initialRelationsVisible}
        hasNavigationBack={hasNavigationBack} onBackNavigation={onBackNavigation}
        onNavigate={enabled&&navigation?onNavigate:undefined} onOpenReaderGuide={enabled?onOpenReaderGuide:undefined} guideName={guideName} guideOverlayActive={guideOverlayActive}/>
    </Suspense>
    {owner&&moving&&surface?.plots.includes(moving)&&<MovePlotDialog workspacePath={owner.path} token={owner.token} plot={moving}
      onSaved={value=>{setSurface({owner,value});closeMove()}} onClose={closeMove}/>}
  </>
}
