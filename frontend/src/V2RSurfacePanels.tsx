import {useEffect,useRef,useState} from 'react'
import type {Body} from './BodyEditor'
import {isFlightPlanet} from './V2RFlightEntry'
import {readSurface,previewPlace,confirmPlace,previewMove,confirmMove,previewAppearance,confirmAppearance,notePlots,
  type KnowledgePlot,type MoveRequest,type AppearanceRequest,type PlotRecipe,type PlaceRequest,type SurfacePreview,type SurfaceView} from './V2RSurfaceClient'
import './v2r-surface-panels.css'

const errorText=(error:unknown)=>error instanceof Error?error.message:'操作失败，请重试。'
export const plotState=(plot:KnowledgePlot)=>plot.status==='unlocked'?plot.stage>1?'建设阶段 '+plot.stage+' / 4':'已解锁建设':'待建 · 尚未核验'
const styles:Record<PlotRecipe['style'],string>={jade:'青玉',copper:'铜金',slate:'灰岩'}
const appearanceName=(plot:KnowledgePlot)=>`${styles[plot.recipe.style]} · ${plot.scale??1} 倍`
function PreviewReadout({preview,appearance=false}:{preview:SurfacePreview,appearance?:boolean}){
  return <div data-testid="v2r-plot-preview" className="v2r-plot-preview">
    <strong>{preview.after.name}</strong>
    {preview.before&&<p>原址：X {preview.before.x} / Z {preview.before.z} m</p>}
    <p>目标：X {preview.after.x} / Z {preview.after.z} m · {plotState(preview.after)}</p>
    {appearance&&preview.before&&<><p>原外观：{appearanceName(preview.before)}</p><p>新外观：{appearanceName(preview.after)}</p></>}
    <p>{preview.willLink?'将明确创建所选笔记与该星球的投影关系。':'保留知识与笔记身份。'} 不改变核验、掌握度或资源。</p>
  </div>
}
type Props={workspacePath:string;token:string;bodies:Body[];note:{id:string,title:string};initialPlanetId?:string;
  relatedNotes:readonly {id:string,title:string}[];onLocate:(planetId:string,plotId:string)=>void;onChanged?:()=>void}
export function SurfaceNoteActions({workspacePath,token,bodies,note,initialPlanetId,relatedNotes,onLocate,onChanged}:Props){
  const planets=bodies.filter(body=>isFlightPlanet(bodies,body.id))
  const [planetId,select]=useState(initialPlanetId&&planets.some(body=>body.id===initialPlanetId)?initialPlanetId:planets[0]?.id??'')
  const [name,setName]=useState(note.title)
  const [related,setRelated]=useState<string[]>([])
  const [view,setView]=useState<SurfaceView>()
  const [preview,setPreview]=useState<{receipt:SurfacePreview,body:PlaceRequest}>()
  const [busy,working]=useState(false),[error,fail]=useState('')
  const [message,report]=useState('')
  const mounted=useRef(true)
  const invalid=()=>{setPreview(undefined);fail('');report('')}
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false}},[])
  async function lookup(){
    working(true);invalid()
    try{const result=await readSurface({path:workspacePath,planetId});if(mounted.current)setView(result)}
    catch(e){if(mounted.current)fail(errorText(e));setView(undefined)}
    finally{if(mounted.current)working(false)}
  }
  async function place(){
    const body:PlaceRequest={path:workspacePath,planetId,noteId:note.id,...(name.trim()?{name:name.trim()}:{}),
      relatedNoteIds:related}
    working(true);invalid()
    try{const receipt=await previewPlace(body,token);if(mounted.current)setPreview({receipt,body})}
    catch(e){if(mounted.current)fail(errorText(e))}
    finally{if(mounted.current)working(false)}
  }
  async function commit(){
    if(!preview)return
    working(true);fail('')
    try{
      const result=await confirmPlace(preview.body,token,preview.receipt.previewToken)
      if(mounted.current){setView(result);setPreview(undefined);report('知识地块已收录，身份与学习证据保持独立。');onChanged?.()}
    }catch(e){if(mounted.current){fail(errorText(e));setPreview(undefined)}}
    finally{if(mounted.current)working(false)}
  }
  const results=view?.planetId===planetId?notePlots(view,note.id):[]
  return <section data-testid="v2r-note-plot-actions" className="v2r-surface-actions" aria-label="所属知识地块">
    <h3>所属知识地块</h3>
    <p>查看地块不会创建知识。收录需要预览和确认；未核验知识只对应待建地块。</p>
    {planets.length?<>
      <label>所属星球<select value={planetId} disabled={busy} onChange={e=>{select(e.target.value);setView(undefined);invalid()}}>
        {planets.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}
      </select></label>
      <button type="button" disabled={busy||!planetId} onClick={()=>void lookup()}>查看所属地块</button>
      {view&&view.planetId===planetId&&(results.length? <ul>{results.map(plot=>
        <li key={plot.id} data-plot-id={plot.id}>{plotState(plot)} · {plot.name}<button type="button" onClick={()=>onLocate(planetId,plot.id)}>定位地块 · {plot.name}</button></li>)}</ul>
        :<p>该星球未收录此笔记对应的知识地块。</p>)}
      <details><summary>收录时可设置知识名称与引用</summary>
        <label>知识名称<input maxLength={80} value={name} disabled={busy} onChange={e=>{setName(e.target.value);invalid()}}/></label>
        {!!relatedNotes.some(item=>item.id!==note.id)&&<label>引用其他笔记<select multiple size={Math.min(5,relatedNotes.length-1)}
          disabled={busy} value={related} onChange={e=>{setRelated(Array.from(e.target.selectedOptions,item=>item.value));invalid()}}>
          {relatedNotes.filter(item=>item.id!==note.id).map(item=><option key={item.id} value={item.id}>{item.title}</option>)}
        </select></label>}
      </details>
      <button type="button" disabled={busy||!planetId} onClick={()=>void place()}>预览收录知识</button>
      {preview&&<><PreviewReadout preview={preview.receipt}/>
        <button disabled={busy} type="button" onClick={()=>void commit()}>确认收录知识</button>
        <button disabled={busy} type="button" onClick={()=>setPreview(undefined)}>取消预览</button>
      </>}
    </>:<p>先创建真实星球，再明确收录知识。</p>}
    {error&&<p role="alert">{error}</p>}{message&&<p role="status">{message}</p>}
  </section>
}

type PlotAdjustmentPreview={kind:'move',receipt:SurfacePreview,body:MoveRequest}|{kind:'appearance',receipt:SurfacePreview,body:AppearanceRequest}
export function MovePlotDialog({workspacePath,token,plot,onSaved,onClose}:{
  workspacePath:string;token:string;plot:KnowledgePlot;onSaved:(view:SurfaceView)=>void;onClose:()=>void
}){
  const dialog=useRef<HTMLDialogElement>(null)
  const [x,setX]=useState(String(plot.x)),[z,setZ]=useState(String(plot.z))
  const [style,setStyle]=useState<PlotRecipe['style']>(plot.recipe.style)
  const [scale,setScale]=useState(String(plot.scale??1))
  const [preview,setPreview]=useState<PlotAdjustmentPreview>()
  const [busy,working]=useState(false),[error,fail]=useState('')
  const positionValid=!!x.trim()&&!!z.trim()&&Number.isInteger(Number(x))&&Number.isInteger(Number(z))
  const scaleValid=!!scale.trim()&&Number.isFinite(Number(scale))&&Number(scale)>=.8&&Number(scale)<=1.2
  const appearanceValid=scaleValid&&Object.prototype.hasOwnProperty.call(styles,style)&&(style!==plot.recipe.style||Number(scale)!==(plot.scale??1))
  useEffect(()=>{const node=dialog.current;if(node&&!node.open){if(typeof node.showModal==='function')node.showModal();else node.setAttribute('open','')}},[])
  function changed<T,>(set:(value:T)=>void,value:T){set(value);setPreview(undefined);fail('')}
  async function checkMove(){
    if(busy||!positionValid)return
    const body={path:workspacePath,planetId:plot.planetId,plotId:plot.id,x:Number(x),z:Number(z)}
    working(true);setPreview(undefined);fail('')
    try{setPreview({kind:'move',receipt:await previewMove(body,token),body})}catch(e){fail(errorText(e))}
    finally{working(false)}
  }
  async function checkAppearance(){
    if(busy||!appearanceValid)return
    const body:AppearanceRequest={path:workspacePath,planetId:plot.planetId,plotId:plot.id,style,scale:Number(scale)}
    working(true);setPreview(undefined);fail('')
    try{setPreview({kind:'appearance',receipt:await previewAppearance(body,token),body})}catch(e){fail(errorText(e))}
    finally{working(false)}
  }
  async function commit(){
    if(busy||!preview)return
    working(true);fail('')
    try{
      const result=preview.kind==='move'?await confirmMove(preview.body,token,preview.receipt.previewToken):
        await confirmAppearance(preview.body,token,preview.receipt.previewToken)
      onSaved(result)
    }catch(e){fail(errorText(e));setPreview(undefined)}
    finally{working(false)}
  }
  return <dialog ref={dialog} className="v2r-plot-dialog" data-testid="v2r-plot-move" aria-label="调整知识地块"
    onCancel={e=>{e.preventDefault();if(!busy)onClose()}}>
    <h2>调整地块 · {plot.name}</h2><p>原址 X {plot.x} / Z {plot.z} m。先预览，不覆盖其他知识地块。</p>
    <form onSubmit={e=>{e.preventDefault();void checkMove()}}>
      <label>横向位置 X (m)<input required type="number" step="1" value={x} disabled={busy} onChange={e=>changed(setX,e.target.value)}/></label>
      <label>纵向位置 Z (m)<input required type="number" step="1" value={z} disabled={busy} onChange={e=>changed(setZ,e.target.value)}/></label>
      <button disabled={busy||!positionValid}>预览移动</button>
    </form>
    <details className="v2r-plot-appearance"><summary>外观调整（可选）</summary>
      <p>当前位置和知识身份不变。待建知识的外观设置不代表已核验或已建设。</p>
      <p>当前外观：{appearanceName(plot)}</p>
      <form onSubmit={e=>{e.preventDefault();void checkAppearance()}}>
        <label>外观风格<select value={style} disabled={busy} onChange={e=>changed(setStyle,e.target.value as PlotRecipe['style'])}>
          {Object.entries(styles).map(([value,label])=><option value={value} key={value}>{label}</option>)}
        </select></label>
        <label>建筑比例<input required type="number" min="0.8" max="1.2" step="any" value={scale} disabled={busy} onChange={e=>changed(setScale,e.target.value)}/></label>
        <small>0.8 至 1.2 倍，不改变地块预留范围。</small>
        <button disabled={busy||!appearanceValid}>预览外观</button>
      </form>
    </details>
    {preview&&<><PreviewReadout appearance={preview.kind==='appearance'} preview={preview.receipt}/>
      <button type="button" disabled={busy} onClick={()=>void commit()}>{preview.kind==='move'?'确认移动':'确认外观'}</button>
      <button type="button" disabled={busy} onClick={()=>{setPreview(undefined);fail('')}}>取消预览</button></>}
    <button type="button" disabled={busy} onClick={onClose}>取消</button>
    {error&&<p role="alert">{error}</p>}
  </dialog>
}
