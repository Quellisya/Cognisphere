import {lazy,Suspense,useEffect,useRef,useState} from 'react'
import type {SceneBody} from './V2RSceneModel'
import {readSurface,type KnowledgePlot,type SurfaceView} from './V2RSurfaceClient'
import {MovePlotDialog} from './V2RSurfacePanels'

const FlightScene=lazy(()=>import('./V2RFlightScene'))
type Props={
  planet:SceneBody,startDirection:[number,number,number],onReturn:()=>void,
  workspacePath?:string,token?:string,initialPlotId?:string
}
/** A flight uses only the current real workspace/planet. Demo and comparison
 * views receive neither credential nor workspace path and cannot access plots. */
export function WorkspaceFlight({planet,startDirection,onReturn,workspacePath,token,initialPlotId}:Props){
  const [surface,setSurface]=useState<SurfaceView>()
  const [error,fail]=useState('')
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
  return <>
    {enabled&&!surface&&!error&&<p role="status">正在读取当前星球的知识地块…</p>}
    {error&&<p role="alert">无法读取知识地块：{error}。仍可继续飞行或返回工作台。</p>}
    <Suspense fallback={<div><p role="status">正在打开 {planet.name} 的实时轨道…</p>
      <button onClick={onReturn}>返回轨道视角</button></div>}>
      <FlightScene planet={planet} startDirection={startDirection} onReturn={onReturn}
        workspacePath={enabled?workspacePath:undefined}
        plots={surface?.plots} links={surface?.links} plotRevision={surface?.revision}
        initialPlotId={surface?.plots.some(plot=>plot.id===initialPlotId)?initialPlotId:undefined}
        onAdjustPlot={enabled&&surface?adjust:undefined}/>
    </Suspense>
    {enabled&&workspacePath&&token&&moving&&<MovePlotDialog workspacePath={workspacePath} token={token} plot={moving}
      onSaved={view=>{setSurface(view);closeMove()}} onClose={closeMove}/>}
  </>
}
