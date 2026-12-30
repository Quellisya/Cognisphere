import {useEffect,useRef,useState} from 'react'
import * as T from 'three'
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js'
const asset=new URL('../../docs/v2r/evidence/A7/research/research-center.glb',import.meta.url).href
export default function GrowthCeremony3D({fraction,onReady}:{fraction:number;onReady:()=>void}){
 const host=useRef<HTMLDivElement>(null),time=useRef(fraction),render=useRef<()=>void>(()=>{}),[status,setStatus]=useState('载入原版模型…')
 useEffect(()=>{time.current=fraction;render.current()},[fraction])
 useEffect(()=>{const el=host.current;if(!el)return
 let closed=false,failed=false,painted=false,renderer:T.WebGLRenderer
 const fail=(message='原版装配未能绘制，请切回二维展演。')=>{if(closed)return;failed=true;setStatus(message);el.dataset.cerDrawn='false'}
 try{renderer=new T.WebGLRenderer({antialias:true,alpha:true})}catch{fail('当前设备未启用 WebGL，可切回二维展演。');return}
 renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.5))
 // React must never reconcile the imperative canvas as a sibling of status.
 el.appendChild(renderer.domElement);renderer.domElement.style.width='100%';renderer.domElement.style.height='100%';renderer.domElement.style.display='block'
 const scene=new T.Scene(),cam=new T.OrthographicCamera(-1,1,1,-1,.01,2000),light=new T.DirectionalLight(0xffddad,3),fill=new T.DirectionalLight(0x8bdcff,2)
 light.position.set(8,12,6);fill.position.set(-6,4,-3);scene.add(light,fill,new T.HemisphereLight(0xe1f7ff,0x596685,2))
 let mixer:T.AnimationMixer|undefined,duration=0,model:T.Object3D|undefined,box:T.Box3|undefined,lastW=0,lastH=0,observedMesh=false
 const dispose=(o:T.Object3D)=>o.traverse(x=>{if(x instanceof T.Mesh){x.geometry.dispose();for(const m of(Array.isArray(x.material)?x.material:[x.material])){for(const v of Object.values(m))if(v instanceof T.Texture)v.dispose();m.dispose()}}})
 function fit(w:number,h:number){
  if(!box)return
  const center=box.getCenter(new T.Vector3()),size=box.getSize(new T.Vector3()).length(),aspect=w/h
  cam.position.copy(center).addScaledVector(new T.Vector3(1,.85,1.35).normalize(),size*2)
  cam.lookAt(center);cam.updateMatrixWorld(true)
  let xExtent=0,yExtent=0
  for(const x of [box.min.x,box.max.x])for(const y of [box.min.y,box.max.y])for(const z of [box.min.z,box.max.z]){
   const v=new T.Vector3(x,y,z).applyMatrix4(cam.matrixWorldInverse);xExtent=Math.max(xExtent,Math.abs(v.x));yExtent=Math.max(yExtent,Math.abs(v.y))
  }
  const half=Math.max(yExtent,xExtent/aspect)*1.18
  cam.left=-half*aspect;cam.right=half*aspect;cam.top=half;cam.bottom=-half;cam.updateProjectionMatrix()
 }
 const draw=()=>{if(closed||failed||!model||!box)return
  try{
   const {width:w0,height:h0}=el.getBoundingClientRect(),w=Math.floor(w0),h=Math.floor(h0)
   if(w<2||h<2)return
   if(w!==lastW||h!==lastH){lastW=w;lastH=h;renderer.setSize(w,h,false);fit(w,h)}
   if(!renderer.domElement.isConnected){fail();return}
   mixer?.setTime(Math.min(duration*Math.max(0,Math.min(1,time.current)),Math.max(0,duration-.0001)))
   scene.updateMatrixWorld(true);observedMesh=false;renderer.render(scene,cam)
   el.dataset.cerDraws=String(renderer.info.render.calls);el.dataset.cerTime=String(mixer?.time??0)
   if(observedMesh&&renderer.info.render.calls>0){el.dataset.cerDrawn='true';if(!painted){painted=true;setStatus('');onReady()}}
  }catch{fail()}
 };render.current=draw
 const lost=(e:Event)=>{e.preventDefault();fail('三维绘制上下文已丢失，请切回二维展演。')}
 renderer.domElement.addEventListener('webglcontextlost',lost)
 const observer=new ResizeObserver(draw);observer.observe(el)
 const timeout=window.setTimeout(()=>{if(!painted)fail('三维模型未产生可见画面，请切回二维展演。')},15000)
 new GLTFLoader().loadAsync(asset).then(g=>{if(closed||failed){dispose(g.scene);return}
  model=g.scene;scene.add(model)
  const clip=g.animations.find(c=>c.name==='Research_Assembly');if(!clip)throw Error('clip')
  mixer=new T.AnimationMixer(model);duration=clip.duration
  const action=mixer.clipAction(clip);action.setLoop(T.LoopOnce,1);action.clampWhenFinished=true;action.play()
  mixer.setTime(Math.max(0,duration-.0001));scene.updateMatrixWorld(true)
  box=new T.Box3().setFromObject(model);if(box.isEmpty()||!Number.isFinite(box.getSize(new T.Vector3()).length()))throw Error('bounds')
  model.traverse(o=>{if(o instanceof T.Mesh)o.onAfterRender=()=>{observedMesh=true}})
  draw()
 }).catch(()=>{fail('原版装配动画未能载入，请切回二维展演。')})
 return()=>{closed=true;window.clearTimeout(timeout);observer.disconnect();render.current=()=>{};renderer.domElement.removeEventListener('webglcontextlost',lost);mixer?.stopAllAction();if(model){mixer?.uncacheRoot(model);dispose(model)}renderer.dispose();renderer.domElement.remove()}
 },[onReady])
 return <div className="cer-model" aria-label="研究中心原版三维装配"><div ref={host} style={{width:'100%',height:'100%'}} data-testid="ceremony-3d-render-host"/>{status?<span role="status">{status}</span>:null}</div>
}
