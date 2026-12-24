import {W,H,WORLD,partState,digest,need,round} from './core.mjs';
import {inspectGLB} from './backend.mjs';

const precision=4,vec=v=>v.toArray().map(n=>round(n,precision));
const getBuffer=bytes=>bytes instanceof ArrayBuffer?bytes:bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
export function createWorld(backend){
  const {T,renderer}=backend, scene=new T.Scene(), camera=new T.PerspectiveCamera(42,W/H,.02,1200), target=new T.Vector3(), ray=new T.Raycaster(), cursor=new T.Vector2();
  const sun=new T.DirectionalLight(0xffecda,2.9), fill=new T.DirectionalLight(0xd8eaff,1.1), rim=new T.DirectionalLight(0x8dbed8,1.25), sky=new T.HemisphereLight(0xc7e4f1,0x9197a8,2.4);
  sun.position.set(9,16,12);fill.position.set(-12,8,7);rim.position.set(-6,10,-15);scene.add(sun,sun.target,fill,rim,sky);
  sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);sun.shadow.bias=-.00016;sun.shadow.radius=1.25;
  const holder=new T.Group();holder.name='A7 isolated runtime';scene.add(holder);
  let variants=new Map(),active=null,lights='day',view='overview',lob='near',phase=5,exploded=false,growth=null,detached=new Set(),orbitEvents=0;
  let env=null;
  const lightModes={
    day:{bg:0x263a51,sun:2.7,sky:1.23,fill:.68,rim:1.13,env:.67,exp:1.09},
    night:{bg:0x08132a,sun:.42,sky:1.08,fill:.38,rim:.78,env:.39,exp:1.12},
    overcast:{bg:0x3d5262,sun:1.17,sky:1.65,fill:.82,rim:1.0,env:.88,exp:1.10},
  };
  function setLighting(id){
    const l=lightModes[id];need(l,'未知灯光方案');lights=id;
    scene.background=new T.Color(l.bg);sun.intensity=l.sun;sky.intensity=l.sky;fill.intensity=l.fill;rim.intensity=l.rim;
    scene.environmentIntensity=l.env;renderer.toneMappingExposure=l.exp;
  }
  async function enableEnvironment(){
    const path='../../A6/common/reflection/';
    env=await new T.CubeTextureLoader().setPath(path).loadAsync(['px.png','nx.png','py.png','ny.png','pz.png','nz.png']);
    env.colorSpace=T.SRGBColorSpace;scene.environment=env;
  }
  function disposeModules(data){
    if(!data)return;
    const geo=new Set(),mat=new Set(),tex=new Set(),imgs=new Set();
    for(const m of data.models.values())m.root.traverse(o=>{
      if(o.geometry)geo.add(o.geometry);
      for(const x of Array.isArray(o.material)?o.material:[o.material])if(x){mat.add(x);for(const y of Object.values(x))if(y?.isTexture)tex.add(y);}
    });
    data.motions?.forEach(x=>x.mixer.stopAllAction());
    for(const g of geo)g.dispose();for(const m of mat)m.dispose();for(const t of tex){const i=t.source?.data;if(i&&typeof i.close==='function')imgs.add(i);t.dispose();}for(const i of imgs)i.close();
    for(const m of data.models.values())m.root.removeFromParent();
  }
  const resolved=(data,model,node)=>{
    const m=data.models.get(model);
    need(m,'缺少模型 '+model);
    if(node==='$root')return m.root;
    const hit=m.nodes.get(node);need(hit,'缺少 GLB 节点 '+model+':'+node);
    return hit;
  };
  async function open(entry,generated){
    const loader=new T.GLTFLoader(), data={entry,models:new Map(),parts:new Map(),nodePart:new Map(),motions:[],refs:[],clips:[],motionTime:0};
    try{
      for(const m of entry.models){
        let b;
        if(!m.src){
          b=getBuffer(need(generated instanceof Map?generated.get(m.id):generated,'动态模型缺少二进制'));
        }else{
          const r=await fetch(m.src,{cache:'no-store'});need(r.ok,'无法加载 '+m.src);
          b=await r.arrayBuffer();
        }
        need(b.byteLength<=64*1024*1024,'单 GLB 超出评审器容量');
        const sha256=await digest(b);
        const pins={'landmark-junction.glb':'9ef4b25d42c9d16a037ae932186da6c0ccb2c5b0d172551aeb464862056b8ea3','foldleaf-entry.glb':'eeb43663b474580341a59b642ce5759cd02bc3e2e87b754c566379de453982a6','matrix-marker.glb':'f28d6058346454f9ce572e6e4b6678e5d814edbab5d96381f5f6a7ae6ee1834a'};
        const pin=m.src&&new URL(m.src).pathname.includes('/A5/')?pins[m.src.split('/').at(-1)]:m.sha256;
        need(!pin||pin.toLowerCase()===sha256,'资产 SHA256 不符 '+m.id);
        const inventory=inspectGLB(b),g=await loader.parseAsync(b,'');
        const root=new T.Group();root.name='asset:'+m.id;root.add(g.scene);root.position.fromArray(m.position??[0,0,0]);
        if(m.rotation)root.quaternion.fromArray(m.rotation).normalize();
        if(m.scale)root.scale.fromArray(m.scale);
        const nodes=new Map();g.scene.traverse(o=>{const index=g.parser.associations.get(o)?.nodes;const original=g.parser.json.nodes?.[index]?.name;if(original&&!nodes.has(original))nodes.set(original,o);if(o.name&&!nodes.has(o.name))nodes.set(o.name,o);if(o.isMesh){const mats=Array.isArray(o.material)?o.material:[o.material];o.castShadow=mats.every(x=>!x?.transparent)&&!['guide','star','planet'].includes(entry.kind);o.receiveShadow=!['guide','star','planet'].includes(entry.kind);}});
        data.models.set(m.id,{root,nodes,g,lod:m.lod});
        data.refs.push({id:m.id,path:m.src?new URL(m.src).pathname:'内存生成',sha256,...inventory,clips:g.animations.map(x=>x.name)});
      }
      for(const m of entry.models){
        const root=data.models.get(m.id).root;
        if(m.parent){const i=m.parent.indexOf(':');resolved(data,m.parent.slice(0,i),m.parent.slice(i+1)).add(root);}
      }
      for(const p of entry.parts){
        const o=resolved(data,p.model,p.node), initial=o.position.clone();
        data.parts.set(p.id,{p,o,initial,restRotation:o.quaternion.clone()});data.nodePart.set(o,p.id);
      }
      for(const l of entry.loops??[]){
        if(data.models.get(l.model).g.animations.some(a=>a.name==='operate'))continue;
        const o=resolved(data,l.model,l.node),axis=new T.Vector3().fromArray(l.axis).normalize();
        data.clips.push({spin:true,o,axis,rate:l.radiansPerSecond,base:o.quaternion.clone()});
      }
      const clips=(entry.clips??entry.models.flatMap(m=>data.models.get(m.id).g.animations.filter(a=>/\boperate\b|loop|idle/i.test(a.name)).map(a=>({model:m.id,name:a.name,mode:'loop'})))).filter(c=>c.mode==='loop');
      for(const [model,m] of data.models){
        const use=clips.filter(c=>c.model===model);
        if(use.length){
          const mixer=new T.AnimationMixer(m.g.scene);
          for(const c of use){
            const clip=m.g.animations.find(a=>a.name===c.name);need(clip,'GLB 动画缺失 '+c.name);
            const action=mixer.clipAction(clip);action.setLoop(c.mode==='loop'?T.LoopRepeat:T.LoopOnce,c.mode==='loop'?Infinity:1);action.clampWhenFinished=c.mode!=='loop';action.play();
            if(c.mode==='assemble'){action.paused=true;}
            data.clips.push({...c,clip,action});
          }
          data.motions.push({mixer,model});
        }
      }
      // Transactional swap only after the complete new asset is verified and placed.
      disposeModules(active);active=data;
      for(const m of entry.models)if(!m.parent)holder.add(data.models.get(m.id).root);
      lob='near';phase=5;exploded=false;growth=entry.growth?.[0]?.id??null;detached=new Set();variants=new Map((entry.variants??[]).map(g=>[g.id,g.defaultId]));view='overview';
      apply();
      const bounds=new T.Box3().setFromObject(holder);
      need(!bounds.isEmpty(),'没有真实场景网格');
      data.box=bounds;data.center=bounds.getCenter(new T.Vector3());data.extent=bounds.getSize(new T.Vector3());
      const d=Math.max(.7,...data.extent.toArray())*.72;
      sun.castShadow=!['guide','star','planet'].includes(entry.kind);sun.target.position.copy(data.center);
      sun.position.copy(data.center).add(new T.Vector3(.52,.91,.63).normalize().multiplyScalar(d*2.8));
      const shadowCamera=sun.shadow.camera;Object.assign(shadowCamera,{left:-d,right:d,top:d,bottom:-d,near:.01,far:d*6});shadowCamera.updateProjectionMatrix();sun.shadow.normalBias=Math.min(.035,d*.00045);
      setCamera('overview');
      return describe();
    }catch(e){disposeModules(data);if(active===data)active=null;throw e;}
  }
  function validParent(o){
    for(let q=o;q;q=q.parent)if(!q.visible)return false;
    return true;
  }
  function apply(){
    if(!active)return;
    for(const m of active.models.values())m.root.visible=m.lod==='both'||m.lod===lob;
    const g=active.entry.growth?.find(x=>x.id===growth), allowed=g?new Set(g.visibleParts):null;
    const variantHidden=new Set();
    for(const g of active.entry.variants??[]){
      const chosen=new Set(g.options.find(v=>v.id===variants.get(g.id)).visibleParts);
      for(const v of g.options)for(const id of v.visibleParts)if(!chosen.has(id))variantHidden.add(id);
    }
    for(const p of active.parts.values()){
      const s=partState(p.p,{stage:phase,lod:lob,growth:allowed,explode:exploded?1:0});
      const isDetached=detached.has(p.p.id);
      p.o.visible=s.visible&&!variantHidden.has(p.p.id);
      // Explode/arrivals operate on each part's own transform, not on the entire building.
      p.o.position.copy(p.initial);
      const ep=new T.Vector3().fromArray(p.p.explode);
      p.o.position.addScaledVector(ep,s.offset+(isDetached?1.4:0));
      if(isDetached&&ep.lengthSq()<1e-10)p.o.position.z+=.32;
    }
    holder.updateMatrixWorld(true);
  }
  function setPhase(value){need(Number.isFinite(value),'无效装配阶段');phase=T.MathUtils.clamp(value,0,5);apply();}
  function setLod(id){need(['near','far'].includes(id),'未知细节级别');lob=id;apply();}
  function setExploded(active){exploded=Boolean(active);apply();}
  function setGrowth(id){
    need(active?.entry.kind==='planet'&&active.entry.growth?.some(x=>x.id===id),'仅既有行星视觉成熟态可调');
    growth=id;apply();
  }
  function setVariant(group,id){
    need(active?.entry.variants?.find(g=>g.id===group)?.options.some(o=>o.id===id),'无效接头变体');
    variants.set(group,id);apply();
  }
  function setDetach(id,flag){need(active?.parts.has(id),'不是本样件的装配件');if(flag)detached.add(id);else detached.delete(id);apply();}
  function sources(){return active.refs;}
  function setCamera(name){
    if(!active)return;
    view=name;
    const e=active.entry.cameras[name], d=Math.max(.4,Math.max(...active.extent.toArray())*1.23), c=active.center;
    if(e){camera.position.fromArray(e.position);target.fromArray(e.target);camera.fov=e.fov??42;}
    else {
      camera.fov=42;target.copy(c);let v;
      switch(name){case 'back':v=[-.60,.44,-.92];break;case 'near':v=[.34,.18,1];break;case 'far':v=[.65,.6,1.38];break;default:v=[.58,.41,.90];}
      camera.position.copy(c).addScaledVector(new T.Vector3(...v),d*(name==='near'?.64:1));
    }
    camera.near=e?.near??Math.max(.015,Math.min(.10,camera.position.distanceTo(target)/300));
    camera.far=Math.max(500,d*16);
    camera.lookAt(target);camera.updateMatrixWorld(true);camera.updateProjectionMatrix();
  }
  function orbit(dx,dy,pan=false){
    if(!active)return;
    if(pan){
      const scale=camera.position.distanceTo(target)*.0016;
      const right=new T.Vector3().setFromMatrixColumn(camera.matrixWorld,0),up=new T.Vector3().setFromMatrixColumn(camera.matrixWorld,1);
      const v=right.multiplyScalar(-dx*scale).addScaledVector(up,dy*scale);
      camera.position.add(v);target.add(v);
    } else {
      const s=new T.Spherical().setFromVector3(camera.position.clone().sub(target));
      s.theta-=dx*.006;s.phi=Math.max(.055,Math.min(Math.PI-.055,s.phi-dy*.006));
      camera.position.copy(target).add(new T.Vector3().setFromSpherical(s));
    }
    camera.lookAt(target);camera.updateMatrixWorld(true);orbitEvents++;
  }
  function zoom(delta){
    if(!active)return;
    const from=camera.position.clone().sub(target), r=Math.max(.075,Math.min(1400,from.length()*Math.exp(Math.sign(delta)*.095)));
    camera.position.copy(target).add(from.setLength(r));camera.lookAt(target);camera.updateMatrixWorld(true);orbitEvents++;
  }
  function updateMotion(dt){
    if(!active)return;
    const until=active.motionTime+=Math.max(0,dt);
    for(const x of active.clips)if(x.spin)x.o.quaternion.copy(x.base).multiply(new T.Quaternion().setFromAxisAngle(x.axis,until*x.rate));
    for(const m of active.motions)m.mixer.update(dt);
    holder.updateMatrixWorld(true);
  }
  function lookupPart(o){for(let q=o;q;q=q.parent){const id=active.nodePart.get(q);if(id)return active.parts.get(id).p;}return null;}
  function pick(x=0,y=0){
    if(!active)return null;
    cursor.set(x,y);ray.setFromCamera(cursor,camera);
    const hit=ray.intersectObject(holder,true).find(h=>validParent(h.object));
    if(!hit)return null;
    const part=lookupPart(hit.object);
    return {id:part?.id??null,label:part?.label??hit.object.name,object:hit.object.name,meters:round(hit.distance,6),
      point:vec(hit.point),face:hit.faceIndex??null,asset:active.entry.id};
  }
  function describe(){
    const before=active?active.entry.identity??{id:active.entry.id,kind:active.entry.kind}:null;
    const info=active?{id:active.entry.id,label:active.entry.label,kind:active.entry.kind,identity:before,form:active.entry.form??null,anchors:active.entry.anchors,source:sources(),
      parts:[...active.parts.values()].map(({p,o})=>({id:p.id,label:p.label,role:p.role??null,stage:p.stage,visible:validParent(o),position:vec(o.getWorldPosition(new T.Vector3())),detached:detached.has(p.id)})),bounds:{min:vec(active.box.min),max:vec(active.box.max)},
      camera:{view,eye:vec(camera.position),target:vec(target),referenceMeters:active.entry.cameras[view]?.meters??null,fov:camera.fov},centerPick:pick(0,0),lod:lob,phase:round(phase,2),light:lights,exploded,growth,variants:Object.fromEntries(variants),orbitEvents,
      motionTime:round(active.motionTime,3),clips:active.clips.map(x=>x.name??x.o.name),visibleMeshes:countVisible()}:null;
    return {world:WORLD,asset:info,backend:backend.describe()};
  }
  function countVisible(){let n=0;holder.traverseVisible(o=>{if(o.isMesh)n++;});return n;}
  function dispose(){disposeModules(active);env?.dispose();backend.dispose();}
  setLighting('day');
  return {enableEnvironment,open,pick,orbit,zoom,setPhase,setLod,setExploded,setGrowth,setDetach,setVariant,setCamera,setLighting,updateMotion,describe,dispose,render:()=>backend.draw(scene,camera)};
}

