import {useEffect,useRef,useState} from 'react'
import * as THREE from 'three'
import {OrbitControls} from 'three/addons/controls/OrbitControls.js'
import type {KnowledgeMapGraph} from './G3KnowledgeMapClient'

const colors:Record<string,number>={'包含':0xcbad6e,'先修':0x8ecaf1,'应用':0x81e2c6,'类比':0xb49bea,'对比':0xe28fa8,'相关':0x9cdbb1}
const seed=(id:string)=>{let h=2166136261;for(let i=0;i<id.length;i++){h^=id.charCodeAt(i);h=Math.imul(h,16777619)}return h>>>0}
/** Candidate-only spatial view. All vertices and all edges come from the same authorized graph snapshot.
 * Do not manufacture any personal planets, routes, inferred edge, score or knowledge ID. */
export default function G3KnowledgeMap3D({graph,selectedIds,onToggleSelected,disabled=false}:{graph:KnowledgeMapGraph;selectedIds:readonly string[];onToggleSelected:(id:string)=>void;disabled?:boolean}){
 const host=useRef<HTMLDivElement>(null), callback=useRef(onToggleSelected), blocked=useRef(disabled), selection=useRef(new Set(selectedIds))
 callback.current=onToggleSelected;blocked.current=disabled;selection.current=new Set(selectedIds)
 const colorRefresh=useRef<()=>void>(()=>{}),[failed,setFailed]=useState(false),[picked,setPicked]=useState<string>(),[rendered,setRendered]=useState(0)
 useEffect(()=>{colorRefresh.current()},[selectedIds])
 const signature=JSON.stringify([graph.id,graph.version,graph.nodes.map(n=>n.id),graph.edges.map(e=>e.id)])
 useEffect(()=>{
  const el=host.current;if(!el)return
  setFailed(false);setPicked(undefined);setRendered(0)
  let renderer:THREE.WebGLRenderer|undefined,controls:OrbitControls|undefined,resize:ResizeObserver|undefined,resizeFrame=0,lastWidth=0,lastHeight=0
  const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(44,1,.1,400)
  const objects:THREE.Mesh[]=[];const drawnNodes=new Set<string>(),drawnEdges=new Set<string>();const materials:THREE.Material[]=[];const geometries:THREE.BufferGeometry[]=[]
  const disposers:(()=>void)[]=[]
  const clear=()=>{colorRefresh.current=()=>{};for(const fn of disposers)fn();resize?.disconnect();if(resizeFrame)cancelAnimationFrame(resizeFrame);controls?.dispose();for(const g of geometries)g.dispose();for(const m of materials)m.dispose();renderer?.dispose();renderer?.forceContextLoss();renderer?.domElement.remove()}
  try{
   renderer=new THREE.WebGLRenderer({antialias:true,alpha:false,powerPreference:'low-power'});renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.5));renderer.setClearColor(0x091322);renderer.domElement.setAttribute('aria-label','AI知识拓展候选三维图');renderer.domElement.setAttribute('data-g3-map-3d-canvas','true');Object.assign(renderer.domElement.style,{position:'absolute',inset:'0',display:'block',width:'100%',height:'100%',touchAction:'none'});el.append(renderer.domElement)
   const selected=selection.current,all=[...graph.nodes],selectedNodes=all.filter(n=>selected.has(n.id)),rest=all.filter(n=>!selected.has(n.id));const nodes=[...selectedNodes,...rest].slice(0,150)
   const positions=new Map<string,THREE.Vector3>();const pos=(id:string)=>{const s=seed(id),a=(s%100000)/100000*Math.PI*2,b=((s>>>8)&65535)/65535*2-1,r=9+((s>>>18)&255)/255*9;return new THREE.Vector3(r*Math.sqrt(1-b*b)*Math.cos(a),r*b,r*Math.sqrt(1-b*b)*Math.sin(a))}
   const shared=new THREE.SphereGeometry(.48,12,9);geometries.push(shared)
   for(const node of nodes){const p=pos(node.id);positions.set(node.id,p);const mat=new THREE.MeshBasicMaterial({color:selected.has(node.id)?0xffdc98:0x92c4ee});materials.push(mat);const mesh=new THREE.Mesh(shared,mat);mesh.position.copy(p);mesh.userData.candidateId=node.id;mesh.userData.title=node.title;mesh.onAfterRender=()=>{drawnNodes.add(node.id)};objects.push(mesh);scene.add(mesh)}
   for(const relation of graph.edges){const a=positions.get(relation.sourceId),b=positions.get(relation.targetId);if(!a||!b)continue;const geometry=new THREE.BufferGeometry().setFromPoints([a,b]);geometries.push(geometry);const material=new THREE.LineBasicMaterial({color:colors[relation.kind]??0x8aa2be,transparent:true,opacity:.55});materials.push(material);const edge=new THREE.Line(geometry,material);edge.userData.candidateEdgeId=relation.id;edge.onAfterRender=()=>{drawnEdges.add(relation.id)};scene.add(edge)}
   camera.position.set(27,18,31);camera.lookAt(0,0,0);controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=false;controls.minDistance=10;controls.maxDistance=110;controls.enablePan=true
   const render=()=>{if(!renderer)return;drawnNodes.clear();drawnEdges.clear();renderer.render(scene,camera);renderer.domElement.dataset.drawnCandidateNodeIds=JSON.stringify([...drawnNodes]);renderer.domElement.dataset.drawnCandidateEdgeIds=JSON.stringify([...drawnEdges]);renderer.domElement.dataset.nativeDrawCalls=String(renderer.info.render.calls);setRendered(drawnNodes.size)};controls.addEventListener('change',render);disposers.push(()=>controls?.removeEventListener('change',render))
   const size=()=>{if(!renderer)return;const w=el.clientWidth,h=el.clientHeight;if(w<=0||h<=0||(w===lastWidth&&h===lastHeight))return;lastWidth=w;lastHeight=h;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();render()}
   const queueSize=()=>{if(!resizeFrame)resizeFrame=requestAnimationFrame(()=>{resizeFrame=0;size()})};if(typeof ResizeObserver!=='undefined'){resize=new ResizeObserver(queueSize);resize.observe(el)}else{window.addEventListener('resize',queueSize);disposers.push(()=>window.removeEventListener('resize',queueSize))}size()
   colorRefresh.current=()=>{for(const mesh of objects){const active=selection.current.has(mesh.userData.candidateId as string);(mesh.material as THREE.MeshBasicMaterial).color.setHex(active?0xffdc98:0x92c4ee);mesh.scale.setScalar(active?1.3:1)}render()};colorRefresh.current()
   const ray=new THREE.Raycaster();let down:THREE.Vector2|null=null
   const pointerDown=(e:PointerEvent)=>{down=new THREE.Vector2(e.clientX,e.clientY)}
   const pointerUp=(e:PointerEvent)=>{if(!down||down.distanceTo(new THREE.Vector2(e.clientX,e.clientY))>5||blocked.current){down=null;return}down=null;const rect=renderer?.domElement.getBoundingClientRect();if(!rect||!rect.width||!rect.height)return;const pointer=new THREE.Vector2((e.clientX-rect.left)/rect.width*2-1,-(e.clientY-rect.top)/rect.height*2+1);ray.setFromCamera(pointer,camera);const hit=ray.intersectObjects(objects,false)[0]?.object;if(hit){setPicked(hit.userData.title as string);callback.current(hit.userData.candidateId as string)}}
   const canvas=renderer.domElement;canvas.addEventListener('pointerdown',pointerDown);canvas.addEventListener('pointerup',pointerUp);disposers.push(()=>{canvas.removeEventListener('pointerdown',pointerDown);canvas.removeEventListener('pointerup',pointerUp)})
   render()
  }catch{clear();setFailed(true);return}
  return clear
 },[signature])
 return <section className="g3-map-3d" data-g3-map-3d data-graph-id={graph.id} data-graph-version={graph.version} style={{minWidth:0,width:'100%',maxWidth:'100%',boxSizing:'border-box'}}>
   <p className="g3-caption" style={{overflowWrap:'anywhere'}}>候选三维图（非正式知识航路）· 拖动旋转 / 滚轮缩放 / 点击选择，实际显示 {rendered}/{graph.nodes.length} 个节点{picked?` · 已选择操作：${picked}`:''}</p>
   {failed?<p role="alert">当前设备无法启用三维候选图，请切回二维图；候选、选择与权限不变。</p>:<div ref={host} style={{position:'relative',height:'clamp(240px, 44vh, 430px)',minWidth:0,width:'100%',maxWidth:'100%',boxSizing:'border-box',contain:'size layout paint',overflow:'hidden',border:'1px solid #38506e',borderRadius:12}}/>}
 </section>
}
