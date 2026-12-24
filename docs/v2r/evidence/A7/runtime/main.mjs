import {ROOT,LANES,STAGES,WORLD,need,round,validateEntry,validateGenericInput,digest,equalIdentity} from './core.mjs';
import {startBackend} from './backend.mjs';
import {createWorld} from './scene.mjs';
const q=x=>document.getElementById(x), msgs=[], formNames={solid:'实体',hologram:'全息',icon:'图标'};
let canvas=q('stage'), backend, world, entries=new Map(), active=null, pending=false, ready=false, miss=[], generated=null;
let draft='', sceneEpoch=0, switchCount=0, motionUntil=0, phaseStart=0, animation=0, lastDraw=0, dirty=false, fault=null, loadingMs=null, selectedPart=null;
let pathChoice=new URL(location.href).searchParams.get('backend')||'auto';
if(!['auto','webgpu','webgl2'].includes(pathChoice))pathChoice='auto';
const interaction=(type,x={})=>{if(msgs.length>=300)msgs.shift();msgs.push({type,at:round(performance.now(),2),...x});};
const assetSelect=q('asset'), cameraSelect=q('camera'), info=q('info'), error=q('error'), phase=q('phase');
const option=(x,t)=>{const o=document.createElement('option');o.value=x;o.textContent=t;return o;};
const button=(label,handler,id)=>{const b=document.createElement('button');b.type='button';b.textContent=label;if(id)b.id=id;b.addEventListener('click',handler);return b;};
function onError(e){fault=String(e?.message??e);error.textContent=fault;interaction('error',{message:fault});}
function makeHidden(h,c=false){document.body.classList.toggle('clean',h&&c);q('panel').hidden=h;q('restore').hidden=!h||c;}
function renderTime(t){
  animation=0;
  if(!world||pending||!active)return;
  try{
    const moving=motionUntil>t;
    const constructing=phaseStart>0;
    if(constructing){
      const p=Math.min(5,(t-phaseStart)/1050);
      phase.value=String(Math.max(0,p));q('phaseName').value=STAGES[Math.min(5,Math.floor(p+.001))];
      world.setPhase(Math.max(0,p));
      if(p>=5){phaseStart=0;interaction('assembly-complete',{id:active.id});}
    }
    if(dirty||((moving||constructing)&&t-lastDraw>=31)){
      if(moving||constructing)world.updateMotion(moving?Math.min(.12,Math.max(0,(t-lastDraw)/1000)):0);
      world.render();lastDraw=t;dirty=false;
    }
    if(!moving&&q('motion').getAttribute('aria-pressed')==='true'){q('motion').setAttribute('aria-pressed','false');q('motion').textContent='运行设备';}
    if(moving||constructing)animation=requestAnimationFrame(renderTime);
  }catch(e){onError(e);motionUntil=phaseStart=0;}
}
function redraw(){dirty=true;if(!animation)animation=requestAnimationFrame(renderTime);}
async function freshBackend(){
  try{backend=await startBackend(canvas,pathChoice==='webgl2'?'webgl2':'webgpu');}
  catch(e){
    if(pathChoice!=='auto')throw e;
    const replacement=canvas.cloneNode();canvas.replaceWith(replacement);canvas=replacement; // fresh WebGL-capable canvas
    const reason=String(e.message??e);
    backend=await startBackend(canvas,'webgl2');interaction('explicit-compatibility',{reason});q('notice').textContent='WebGPU 不可用，已切换显式 WebGL2 · 本地隔离模拟';
  }
  q('backend').textContent=backend.describe().kind==='webgpu'?'原生 WebGPU · r187':'WebGL2 兼容 · r187';
  world=createWorld(backend);await world.enableEnvironment();
}
async function catalog(){
  const results=await Promise.all(LANES.map(async lane=>{
    const url=new URL(ROOT+lane+'/manifest.json',location.origin);
    const r=await fetch(url,{cache:'no-store'});need(r.ok,'未找到 '+lane+'/manifest.json');
    const m=await r.json();need(m.schema==='a7.asset.v1'&&Array.isArray(m.entries),'资产清单版本不符 '+lane);
    return m.entries.map(e=>validateEntry(e,url));
  }).map(p=>p.catch(e=>{miss.push(String(e?.message??e));return [];})));
  for(const list of results)for(const e of list){need(!entries.has(e.id),'清单条目 ID 重复');entries.set(e.id,e);}
  const forms=[...entries.values()].filter(x=>x.kind==='guide');
  if(forms.length)need(forms.length===3&&forms.every(x=>equalIdentity(x,forms[0]))&&new Set(forms.map(x=>x.form)).size===3,'三形态没有共享同一身份来源');
  assetSelect.replaceChildren(...Array.from(entries.values(),e=>option(e.id,e.label)));
}
const displayCamera={overview:'全貌',front:'正面',back:'背面',near:'近景量距',nearOblique:'斜侧量距',far:'较远全貌',frontcourt:'前庭',service:'后场服务',socket:'能源插槽',side:'侧面',window:'透窗近景'};
function updateExtra(){
  const extra=q('extra');extra.replaceChildren();
  if(active?.kind==='guide'){
    const bar=document.createElement('div');bar.className='quick';
    for(const e of entries.values())if(e.kind==='guide'){
      const b=button(formNames[e.form],()=>show(e.id).catch(onError),'form-'+e.form);b.disabled=e.id===active.id;bar.append(b);
    }
    const label=document.createElement('label');label.textContent='隔离文字草稿 ';const input=document.createElement('input');input.id='draft';input.maxLength=100;input.value=draft;input.addEventListener('input',()=>draft=input.value);label.append(input);extra.append(bar,label);
  }
  if(active?.kind==='planet'&&active.growth?.length){
    const label=document.createElement('label');label.textContent='同一行星 · 成熟表现 ';
    const select=document.createElement('select');select.id='growth';select.append(...active.growth.map(g=>option(g.id,g.label??g.id)));
    select.addEventListener('change',()=>{world.setGrowth(select.value);interaction('planet-maturity',{mode:select.value,identity:active.identity});redraw();});
    label.append(select);extra.append(label);
  }
  for(const g of active?.variants??[]){
    const label=document.createElement('label');label.textContent=g.label+' ';
    const s=document.createElement('select');s.id='variant-'+g.id;
    s.append(...g.options.map(o=>option(o.id,o.label)));s.value=g.defaultId;
    s.addEventListener('change',()=>{world.setVariant(g.id,s.value);interaction('variant',{group:g.id,id:s.value});redraw();});
    label.append(s);extra.append(label);
  }
  const part=active?.parts?.find(p=>p.model==='plaque'||/matrix.*(plaque|marker)|plaque|铭牌|标牌|矩阵.*牌/i.test(p.id+' '+p.label));
  if(part){
    let isOn=false;
    const b=button('拆下矩阵标牌',()=>{isOn=!isOn;world.setDetach(part.id,isOn);b.textContent=isOn?'装回同一挂点':'拆下矩阵标牌';interaction('plaque',{id:part.id,detached:isOn});redraw();},'detach');
    extra.append(b);
  }
}
function workbenchBusy(b){pending=b;assetSelect.disabled=b||!entries.size;q('form').querySelector('button').disabled=b;}
async function show(id){
  if(pending)return;
  const e=entries.get(id);need(e,'样件未加载 '+id);
  workbenchBusy(true);error.textContent='';fault=null;motionUntil=phaseStart=0;q('motion').setAttribute('aria-pressed','false');q('motion').textContent='运行设备';
  const t=performance.now(), previous=active;selectedPart=null;
  try{
    await world.open(e,id===generated?.entry.id?generated.bins:null);
    active=e;sceneEpoch++;loadingMs=round(performance.now()-t,2);
    if(active.kind==='guide'&&previous?.kind==='guide'){
      need(equalIdentity(active,previous),'切形态改变了逻辑身份');switchCount++;interaction('guide-form',{old:previous.form,form:active.form,id:active.identity.id,hasDraft:!!draft});
    }
    interaction('asset-loaded',{id:active.id,kind:active.kind});
    assetSelect.value=id;
    const keys=new Set(['overview',...Object.keys(active.cameras),'back','far']);
    cameraSelect.replaceChildren(...Array.from(keys,k=>option(k,displayCamera[k]??k)));cameraSelect.value='overview';
    phase.value='5';q('phaseName').value=STAGES[5];q('lod').value='near';q('explode').setAttribute('aria-pressed','false');q('explode').textContent='拆解看构件';
    q('info').textContent=active.label+' · '+world.describe().asset.visibleMeshes+' 个可见网格 · '+active.parts.length+' 个可定位分件';
    q('selection').textContent='点击模型识别构件；拖拽环绕，滚轮缩放，Shift+拖拽平移';
    updateExtra();dirty=false;world.render();lastDraw=performance.now();
  }finally{workbenchBusy(false);}
}
function setView(name){world.setCamera(name);cameraSelect.value=name;interaction('camera',{name});redraw();}
async function runGenerate(domain,seed){
  if(pending)return;
  const input=validateGenericInput(domain,seed);
  workbenchBusy(true);let n,f;
  try{
    const {buildGeneric}=await import('../generic/generate.mjs');
    n=buildGeneric(input.domain,input.seed,{lod:'near'});f=buildGeneric(input.domain,input.seed,{lod:'far'});
    const manifestId='generic.live';
    const hashes={near:await digest(n.glb),far:await digest(f.glb)};
    const m={...n.manifest,id:manifestId,label:'现场组合 · '+input.domain,
      models:[{id:'building',lod:'near',sha256:hashes.near},{id:'building.far',lod:'far',sha256:hashes.far}],
      parts:[...n.manifest.parts.map(p=>({...p,lod:'near'})),...f.manifest.parts.map(p=>({...p,id:p.id+'.far',model:'building.far',lod:'far'}))]};
    const entry=validateEntry(m,location.href,{memory:true});
    const positions=(bytes)=>{
      const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength),n=view.getUint32(12,true),j=JSON.parse(new TextDecoder().decode(bytes.subarray(20,20+n))),bin=28+n;
      const groups=(j.meshes??[]).flatMap(v=>v.primitives).map(p=>j.accessors[p.attributes.POSITION]).map(a=>{const v=j.bufferViews[a.bufferView];const start=bin+(v.byteOffset??0)+(a.byteOffset??0);return bytes.subarray(start,start+a.count*12);});
      const out=new Uint8Array(groups.reduce((s,g)=>s+g.length,0));let o=0;for(const g of groups){out.set(g,o);o+=g.length;}return out;
    };
    generated={entry,bins:new Map([['building',n.glb],['building.far',f.glb]]),last:{...input,hashes,geometryPositionsSHA256:await digest(positions(n.glb)),choices:n.manifest.choices,anchors:n.manifest.anchors,parts:n.manifest.parts.map(p=>p.id),triangleIds:n.manifest.triangles}};
    entries.set(entry.id,entry);
    assetSelect.replaceChildren(...Array.from(entries.values(),e=>option(e.id,e.label)));interaction('generated-geometry',generated.last);
  }finally{workbenchBusy(false);}
  await show(generated.entry.id);
}
function wire(){
  let drag=null;
  canvas.addEventListener('pointerdown',e=>{if(e.button!==0||!active)return;drag={id:e.pointerId,x:e.clientX,y:e.clientY,dist:0};canvas.setPointerCapture(e.pointerId);});
  canvas.addEventListener('pointermove',e=>{if(!drag||drag.id!==e.pointerId)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.x=e.clientX;drag.y=e.clientY;drag.dist+=Math.hypot(dx,dy);if(drag.dist>=2){world.orbit(dx,dy,e.shiftKey);redraw();}});
  function end(e,allowPick){
    if(!drag||drag.id!==e.pointerId)return;
    if(drag.dist<4&&allowPick){const r=canvas.getBoundingClientRect();const hit=world.pick(2*(e.clientX-r.x)/r.width-1,1-2*(e.clientY-r.y)/r.height);
      selectedPart=hit;interaction('pointer-pick',{hit});q('selection').textContent=hit?'已点选：'+hit.label+' · '+hit.meters.toFixed(3)+' 米':'未命中构件';
    }else if(drag.dist>=4)interaction('pointer-orbit',{px:round(drag.dist,2)});
    drag=null;
  }
  canvas.addEventListener('pointerup',e=>end(e,true));canvas.addEventListener('pointercancel',e=>end(e,false));
  canvas.addEventListener('wheel',e=>{if(!active)return;e.preventDefault();world.zoom(e.deltaY);interaction('pointer-zoom',{dy:e.deltaY});redraw();},{passive:false});
  canvas.addEventListener('keydown',e=>{
    const v={ArrowLeft:[-35,0],ArrowRight:[35,0],ArrowUp:[0,-35],ArrowDown:[0,35]}[e.key];
    if(v){e.preventDefault();world.orbit(...v,e.shiftKey);redraw();}
    if(['-','+','='].includes(e.key)){e.preventDefault();world.zoom(e.key==='-'?1:-1);redraw();}
    if(e.key==='0'){setView(cameraSelect.value);}
  });
  assetSelect.addEventListener('change',()=>show(assetSelect.value).catch(onError));
  cameraSelect.addEventListener('change',()=>setView(cameraSelect.value));
  q('reset').addEventListener('click',()=>{setView(cameraSelect.value);interaction('camera-reset');});
  q('lod').addEventListener('change',()=>{world.setLod(q('lod').value);interaction('lod',{level:q('lod').value});redraw();});
  q('light').addEventListener('change',()=>{world.setLighting(q('light').value);interaction('light',{mode:q('light').value});redraw();});
  q('explode').addEventListener('click',()=>{const b=q('explode'),on=b.getAttribute('aria-pressed')!=='true';b.setAttribute('aria-pressed',String(on));b.textContent=on?'复原构件':'拆解看构件';world.setExploded(on);interaction('explode',{on});redraw();});
  q('assemble').addEventListener('click',()=>{phaseStart=performance.now();world.setPhase(0);interaction('assembly-start',{id:active?.id});redraw();});
  q('motion').addEventListener('click',()=>{const b=q('motion'),on=b.getAttribute('aria-pressed')!=='true';motionUntil=on?performance.now()+7500:0;b.textContent=on?'暂停设备':'运行设备';b.setAttribute('aria-pressed',String(on));interaction('motion',{on});redraw();});
  phase.addEventListener('input',()=>{phaseStart=0;world.setPhase(Number(phase.value));q('phaseName').value=STAGES[Math.floor(Number(phase.value))];interaction('assembly-scrub',{value:phase.value});redraw();});
  q('form').addEventListener('submit',e=>{e.preventDefault();runGenerate(q('domain').value,q('seed').value).catch(onError);});
  q('hide').addEventListener('click',()=>makeHidden(true));q('restore').addEventListener('click',()=>makeHidden(false));
}
async function sample(count=120){
  need(!pending&&active,'样件还未准备完成');
  count=Math.max(16,Math.min(180,Math.floor(count)));let t, ts=[], cost=[], start=performance.now();
  // Extra 10 frame warm baseline. Observe real rAFs, not GPU timestamps.
  motionUntil=0;phaseStart=0;if(animation){cancelAnimationFrame(animation);animation=0;}
  for(let i=0;i<count+10&&performance.now()-start<6500;i++){
    t=await new Promise(r=>requestAnimationFrame(r));
    const s=performance.now();world.updateMotion(.0167);world.render();
    if(i>=10){ts.push(t);cost.push(round(performance.now()-s,4));}
  }
  await backend.finish();
  return {samples:ts.length,tsMs:ts,dtMs:ts.slice(1).map((v,i)=>round(v-ts[i],5)),cpuSubmitMs:cost};
}
window.a7={
  describe:()=>({ready,pending,fault,missing:miss.slice(),assets:[...entries.values()].map(e=>({id:e.id,label:e.label,kind:e.kind})),loadingMs,sceneEpoch,guide:{draft,switchCount},messages:msgs.slice(),selectedPart,
    generation:generated?.last??null,...(world?.describe()??{world:WORLD})}),
  hide:clean=>makeHidden(Boolean(clean),Boolean(clean)),
  show, camera:setView, sample,
  saveFrame:async()=>{await backend.finish();return world.describe();},
};
window.addEventListener('pagehide',()=>{if(animation)cancelAnimationFrame(animation);world?.dispose();},{once:true});
(async()=>{
  try{
    await freshBackend();await catalog();need(entries.size,'暂无可评审资产，请查看清单。');
    wire();
    const init=new URL(location.href).searchParams.get('asset')||entries.keys().next().value;
    await show(entries.has(init)?init:entries.keys().next().value);
    ready=true;if(miss.length)error.textContent='部分资产尚未就绪：'+miss.join('；');
  }catch(e){onError(e);}
})();

