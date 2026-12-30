/**
 * The D2 original guide only loads when C6GuideVisual renders this
 * lazy component after explicit 3D activation. No profile or domain data.
 */
import {useEffect,useRef,useState} from 'react'
import * as T from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
import {C6GuideBadge} from './C6GuideVisual'

const solidURL='/d2-guide/guide-solid.glb'
const hologramURL='/d2-guide/guide-hologram.glb'
type Status='loading'|'loaded'|'unavailable'|'error'
function dispose(root:T.Object3D){
 const geo=new Set<T.BufferGeometry>(),materials=new Set<T.Material>(),textures=new Set<T.Texture>()
 root.traverse(o=>{if(o instanceof T.Mesh){geo.add(o.geometry);for(const m of Array.isArray(o.material)?o.material:[o.material])materials.add(m)}})
 for(const m of materials)for(const v of Object.values(m))if(v instanceof T.Texture)textures.add(v)
 for(const x of geo)x.dispose();for(const m of materials)m.dispose();for(const t of textures)t.dispose()
}
export default function C6GuideModel({form,name}:{form:'solid'|'hologram';name:string}){
 const canvas=useRef<HTMLCanvasElement>(null),viewport=useRef<HTMLDivElement>(null)
 const movement=useRef<(key:'left'|'right'|'reset')=>void>(()=>{})
 const [status,setStatus]=useState<Status>('loading'),[drawn,setDrawn]=useState(false)
 useEffect(()=>{
  const el=canvas.current,host=viewport.current;if(!el||!host)return
  setStatus('loading');setDrawn(false)
  let renderer:T.WebGLRenderer
  try{renderer=new T.WebGLRenderer({canvas:el,antialias:true,alpha:true,powerPreference:'low-power'})}
  catch{setStatus('unavailable');return}
  let dead=false,frame=0,model:T.Group|undefined,mixer:T.AnimationMixer|undefined,viewable=true,lastFrame=0,painted=false
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.35))
  renderer.setClearColor(0x000000,0)
  const scene=new T.Scene()
  scene.add(new T.HemisphereLight('#d9eef2','#37556b',2.0))
  const key=new T.DirectionalLight('#fff3d9',2.4);key.position.set(.9,1.0,1.4)
  const rim=new T.DirectionalLight('#96d9e5',1.1);rim.position.set(-1,.4,-.8);scene.add(key,rim)
  const start=new T.Vector3(.49,.31,.95),target=new T.Vector3(0,.025,0)
  const cam=new T.OrthographicCamera(-.6,.6,.35,-.35,.01,12)
  cam.position.copy(start);cam.lookAt(target)
  const controls=new OrbitControls(cam,el);controls.enablePan=false;controls.enableZoom=false;controls.enableDamping=false;controls.target.copy(target);controls.update()
  const motion=typeof window.matchMedia==='function'?window.matchMedia('(prefers-reduced-motion: reduce)'):undefined
  const render=()=>{if(dead)return;renderer.render(scene,cam)}
  function schedule(){
   if(dead||frame||!model||!viewable||document.hidden||motion?.matches)return
   frame=requestAnimationFrame(t=>{
    frame=0;if(dead||!model||!viewable||document.hidden||motion?.matches)return
    if(!lastFrame||t-lastFrame>=32){mixer?.update(lastFrame?Math.min(.075,(t-lastFrame)/1000):0);lastFrame=t;render()}
    schedule()
   })
  }
  const onMotion=()=>{lastFrame=0;if(motion?.matches){cancelAnimationFrame(frame);frame=0;mixer?.setTime(0);render()}else schedule()}
  const onVisibility=()=>{lastFrame=0;if(document.hidden){cancelAnimationFrame(frame);frame=0}else{render();schedule()}}
  function resize(){
   const r=host!.getBoundingClientRect(),w=Math.max(1,Math.floor(r.width)),h=Math.max(1,Math.floor(r.height))
   const aspect=w/h,half=Math.max(.29,.54/aspect)
   cam.left=-half*aspect;cam.right=half*aspect;cam.top=half;cam.bottom=-half;cam.updateProjectionMatrix()
   renderer.setSize(w,h,false);render()
  }
  const io=typeof IntersectionObserver==='undefined'?undefined:new IntersectionObserver(entries=>{
   viewable=entries[0]?.isIntersecting!==false;lastFrame=0
   if(!viewable){cancelAnimationFrame(frame);frame=0}else{render();schedule()}
  },{threshold:.02});io?.observe(host)
  const ro=typeof ResizeObserver==='undefined'?undefined:new ResizeObserver(resize);ro?.observe(host)
  controls.addEventListener('change',render)
  motion?.addEventListener?.('change',onMotion);document.addEventListener('visibilitychange',onVisibility)
  window.addEventListener('resize',resize)
  const lost=(event:Event)=>{event.preventDefault();cancelAnimationFrame(frame);frame=0;setStatus('unavailable');setDrawn(false)}
  el.addEventListener('webglcontextlost',lost)
  movement.current=key=>{
   if(dead)return
   if(key==='reset'){cam.position.copy(start);controls.target.copy(target)}
   else cam.position.sub(controls.target).applyAxisAngle(new T.Vector3(0,1,0),key==='left'?.28:-.28).add(controls.target)
   controls.update();render()
  }
  resize()
  new GLTFLoader().loadAsync(form==='solid'?solidURL:hologramURL).then(gltf=>{
   if(dead){dispose(gltf.scene);return}
   let correctIdentity=false
   gltf.scene.traverse(node=>{if(node.userData.guideIdentity==='guide.workspace')correctIdentity=true})
   if(!correctIdentity){dispose(gltf.scene);throw Error('Guide asset identity mismatch')}
   model=gltf.scene;model.name='original-d2-guide-'+form
   const center=new T.Box3().setFromObject(model).getCenter(new T.Vector3())
   if([center.x,center.y,center.z].every(Number.isFinite)){
     const offset=start.clone().sub(target);target.copy(center);start.copy(center).add(offset)
     cam.position.copy(start);controls.target.copy(target);controls.update()
   }
   model.traverse(o=>{if(o instanceof T.Mesh)o.onAfterRender=()=>{
     if(!dead&&!painted){painted=true;setDrawn(true)}
   }})
   scene.add(model)
   mixer=new T.AnimationMixer(model)
   for(const clip of gltf.animations)mixer.clipAction(clip).play()
   mixer.setTime(0);setStatus('loaded');render();schedule()
  }).catch(()=>{if(!dead)setStatus('error')})
  return ()=>{
   dead=true;cancelAnimationFrame(frame);movement.current=()=>{};io?.disconnect();ro?.disconnect()
   controls.removeEventListener('change',render);controls.dispose();motion?.removeEventListener?.('change',onMotion)
   document.removeEventListener('visibilitychange',onVisibility);window.removeEventListener('resize',resize)
   el.removeEventListener('webglcontextlost',lost);mixer?.stopAllAction()
   if(model){mixer?.uncacheRoot(model);dispose(model)}
   renderer.dispose()
   queueMicrotask(()=>{if(!el.isConnected)renderer.forceContextLoss()})
  }
 },[form])
 const fallback=status==='unavailable'||status==='error'
 return <div className="c6-guide-model" data-c6-guide-model-form={form} data-c6-guide-model-state={status}
  data-c6-guide-model-drawn={String(drawn)} data-c6-guide-asset={form==='solid'?'d2-guide-solid':'d2-guide-hologram'} data-c6-guide-asset-url={form==='solid'?solidURL:hologramURL}>
  <div ref={viewport} className="c6-guide-model-viewport" style={fallback?{visibility:'hidden',height:0,minHeight:0,aspectRatio:'auto'}:undefined}>
   <canvas ref={canvas} aria-label={name+' · 青穹三维向导'} tabIndex={fallback?-1:0} onKeyDown={e=>{
     if(e.key==='ArrowLeft'||e.key==='ArrowRight'||e.key==='Home'){e.preventDefault();movement.current(e.key==='ArrowLeft'?'left':e.key==='ArrowRight'?'right':'reset')}
   }}/>
  </div>
  {fallback?<div className="c6-guide-model-fallback" role="status"><C6GuideBadge form={form} name={name}/><span>当前设备无法显示原模型，已使用同一向导的轻量外观。</span></div>:
   <div className="c6-guide-model-status" role="status">{status==='loading'?'正在载入青穹向导模型…':drawn?'原创青穹模型 · 可旋转观察':'原模型正在绘制…'}</div>}
  {!fallback&&status==='loaded'&&<div className="c6-guide-model-controls" aria-label="只旋转向导模型">
   <button type="button" onClick={()=>movement.current('left')}>向左旋转</button><button type="button" onClick={()=>movement.current('right')}>向右旋转</button><button type="button" onClick={()=>movement.current('reset')}>恢复外观视角</button>
  </div>}
 </div>
}
