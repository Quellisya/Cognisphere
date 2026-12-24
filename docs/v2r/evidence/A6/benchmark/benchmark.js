import {WIDTH,HEIGHT,SAFETY,validateRoute,poseAt,stats,descriptors,qualityDecision,orbitPose,DEFAULT_QUALITY_POLICY} from './shared.mjs';
const $=id=>document.getElementById(id),canvas=$('stage'),q=new URLSearchParams(location.search);
const lanes={'three-webgl':'../three-webgl/adapter.js','three-webgpu':'../three-webgpu/adapter.js','babylon':'../babylon/adapter.js'};
const lane=q.get('engine')||'three-webgl';if(!Object.hasOwn(lanes,lane))throw Error('不可用渲染路径');
$('engine').value=lane;if(q.get('mode')==='adaptive')$('mode').value='adaptive';if(['100','1000','10000'].includes(q.get('nodes')))$('nodes').value=q.get('nodes');
const next=()=>new Promise(r=>requestAnimationFrame(r));const now=()=>performance.now();
const round=v=>Math.round(v*10000)/10000;const hex=b=>[...new Uint8Array(b)].map(n=>n.toString(16).padStart(2,'0')).join('');
const state={ready:false,error:null,busy:false,setup:{navigationTimeOrigin:performance.timeOrigin},fixture:null,adapter:null,view:0,quality:0,nodeCount:10000,mode:'locked',lastRun:null,interactions:[],yaw:0,pitch:0,zoom:0,abort:false};
let drawPromise=Promise.resolve(); const canonical=()=>state.fixture.route[state.view],size=()=>({width:WIDTH,height:HEIGHT});
function status(s,err=false){$('status').textContent=s;$('status').className=err?'failed':'';}
function opts(timeSec){return {timeSec,qualityLevel:state.quality,nodeCount:state.nodeCount,...size()};}
async function cachedAssets(fix){
 const expected=descriptors(fix),out=new Map(),entries=[];const start=now();
 // Deterministic serial requests: no implicit resource races or network decoding differences.
 for(const [url,sha] of expected){const t=now(),r=await fetch(url,{cache:'no-store',credentials:'omit'});if(!r.ok)throw Error('本地资源读取失败 '+url+' '+r.status);
  const b=await r.arrayBuffer(),f=now();if(!b.byteLength)throw Error('空资源 '+url);const actual=hex(await crypto.subtle.digest('SHA-256',b));if(actual!==sha)throw Error('资产与冻结清单不一致: '+url);
  entries.push({url,sha256:actual,bytes:b.byteLength,fetchMs:round(f-t),digestMs:round(now()-f)});out.set(url,b);}
 if(!out.size)throw Error('共同测试场景没有可核的资源');return {map:out,entries,totalMs:round(now()-start)};
}
function checkSize(){
 const a=state.adapter.info(),w=a.width??a.physicalWidth??canvas.width,h=a.height??a.physicalHeight??canvas.height;
 if(canvas.width!==WIDTH||canvas.height!==HEIGHT||w!==WIDTH||h!==HEIGHT)throw Error('实际画布不是 2560×1600: '+JSON.stringify({w,h,canvas:[canvas.width,canvas.height]}));return a;
}
async function applyLevel(q){await state.adapter.setQuality(q);state.quality=q;}
async function renderAt(p,t){const promise=state.adapter.renderFrame(p,opts(t));if(promise?.then)await promise;}
function readout(){const a=state.adapter?.info?.();if(a)$('readout').textContent=(a.version||'')+' · '+(a.backend||'')+' · '+WIDTH+' × '+HEIGHT+' · L'+state.quality+' · '+state.nodeCount+' 节点';}
async function drawManual(){
 if(!state.ready||state.busy)return;const base=canonical(),cur=orbitPose(base,state.yaw,state.pitch,state.zoom);
 await renderAt(cur,base.t);readout();
}
function queueManual(){drawPromise=drawPromise.then(drawManual).catch(e=>{state.error=String(e);status(String(e),true);});}
function resetCamera(){state.yaw=state.pitch=state.zoom=0;}
async function showView(index,quality=0,nodes=state.nodeCount,atSec=null){
 if(!state.ready||state.busy)throw Error('机位当前不可用');
 if(!Number.isInteger(index)||!state.fixture.route[index])throw Error('未知机位');
 if(![0,1,2,3].includes(quality)||![100,1000,10000].includes(nodes))throw Error('档位或节点范围有误');
 await drawPromise;state.view=index;state.nodeCount=nodes;$('pose').value=String(index);$('nodes').value=String(nodes);resetCamera();await applyLevel(quality);
 const p=canonical();await renderAt(p,atSec??p.t);if(state.adapter.finish)await state.adapter.finish();await next();await next();readout();return {pose:p,quality:state.quality,nodeCount:state.nodeCount,info:checkSize()};
}
async function runRoute(mode=$('mode').value,nodes=Number($('nodes').value)){
 if(!state.ready||state.busy)throw Error('无法开始或重复开始');if(mode!==state.setup.configuredMode)throw Error('本页专用档位不同；请用档位下拉重新载入后运行');if(!['locked','adaptive'].includes(mode)||![100,1000,10000].includes(nodes))throw Error('无效模式');
 state.busy=true;await drawPromise;state.abort=false;state.error=null;state.lastRun=null;state.mode=mode;state.nodeCount=nodes;resetCamera();
 for(const id of ['engine','mode','nodes','pose','reset','run'])$(id).disabled=true;$('stop').disabled=false;$('mode').value=mode;$('nodes').value=String(nodes);status('运行中：'+(mode==='adaptive'?'自动适配':'锁定极致')+' / '+nodes+' 节点');
 const route=state.fixture.route,duration=route.at(-1).t,records=[],events=[],baseline=state.fixtureSHA256,initial=now();
 let fail=null,start=0,last=0,levelSince=0,slow=0,lastUsed=0,firstInfo=null,lastInfo=null,terminalSubmitAndDrainMs=null;const window=[];
 try{
  await applyLevel(0);
  // A non-measured, once-only first view: separate resource/compile cost from traversal;
  // cold first draw is recorded in setup, build of this node tier is recorded separately here.
  await renderAt(poseAt(route,0),0);if(state.adapter.finish)await state.adapter.finish();await next();firstInfo=checkSize();
  start=await next();last=start;levelSince=start;
  let p=poseAt(route,0),subStart=now();await renderAt(p,0);let submitMs=now()-subStart;
  for(;;){const stamp=await next(),dt=stamp-last;last=stamp;
   const t=Math.min(duration,Math.max(0,(stamp-start)/1000));records.push({rafMs:round(stamp),dtMs:round(dt),poseTimeSec:round(lastUsed),poseId:p.id,q:state.quality,nodes,submitMs:round(submitMs)});
   // Stamp i measures the interval in which frame i-1 was issued. No winsorization,
   // clipped dt, screenshot or voluntary pause is included in the measured loop.
   window.push(dt);if(window.length>DEFAULT_QUALITY_POLICY.windowFrames)window.shift();
   slow=dt>SAFETY.severeMillis?slow+1:0;
   if(state.abort){fail='用户主动停止';break;}
   if(dt>SAFETY.renderStallMillis||slow>=SAFETY.consecutiveSevere||records.length>SAFETY.maxFrames){fail='安全停止：异常持续长帧或采集过长';break;}
   if(t>=duration)break;
   if(mode==='adaptive'){const q1=qualityDecision(state.quality,window,stamp-levelSince);
    if(q1!==state.quality){events.push({atSec:round(t),from:state.quality,to:q1,reason:'shared rAF p95>36ms and at least 25% over 33.4ms after 1s dwell',precedingMs:window.map(round)});await applyLevel(q1);levelSince=stamp;window.length=0;}}
   p=poseAt(route,t);lastUsed=t;subStart=now();await renderAt(p,t);submitMs=now()-subStart;
  }
  if(!fail){const post=now();await renderAt(poseAt(route,duration),duration);await state.adapter.finish?.();terminalSubmitAndDrainMs=round(now()-post);}
 }catch(e){fail=String(e);state.error=fail;}
 finally{state.busy=false;$('stop').disabled=true;for(const id of ['engine','mode','nodes','pose','reset','run'])$(id).disabled=false;}
 try{lastInfo=checkSize();}catch(e){const infoError=String(e);state.error=fail?fail+'; '+infoError:infoError;fail=state.error;}
 const item={schema:'cognisphere.a6.route-frames/1',engine:lane,mode,nodes,complete:!fail,stopReason:fail,fixtureSHA256:baseline,expectedDurationSeconds:duration,preRouteMs:start?round(start-initial):null,firstRafMs:round(start),lastRafMs:round(last),samples:records,qualityTransitions:events,initialInfo:firstInfo,finalInfo:lastInfo,terminalSubmitAndDrainMs,totalWallMs:round(now()-initial),stats:stats(records.map(s=>s.dtMs)),notes:'Raw successive browser rAF intervals including all long intervals, no CPU submission-as-FPS claim. Presentation cadence is not GPU timestamps or physical scan-out.'};
 state.lastRun=item;status(fail||('航线完成 · '+item.stats.effectiveFPS?.toFixed(1)+' FPS'));try{readout();}catch{}return item;
}
function setClean(value){$('console').hidden=!!value;}
window.a6={get ready(){return state.ready;},get error(){return state.error;},get busy(){return state.busy;},get lastRun(){return state.lastRun;},get setup(){return state.setup;},get fixture(){return state.fixture;},get interactions(){return state.interactions;},get info(){return state.adapter?.info?.()??null;},run:runRoute,view:showView,hide:setClean,stop(){state.abort=true;},describe(){return {ready:state.ready,busy:state.busy,error:state.error,setup:state.setup,view:state.view,camera:state.fixture?orbitPose(canonical(),state.yaw,state.pitch,state.zoom):null,info:state.adapter?.info?.()??null};}};
function reloadMode(){if(state.busy){$('engine').value=lane;$('mode').value=state.mode;return;}const u=new URL(location.href);u.searchParams.set('engine',$('engine').value);u.searchParams.set('mode',$('mode').value);u.searchParams.set('nodes',$('nodes').value);location.href=u;}
$('engine').onchange=reloadMode;$('mode').onchange=reloadMode;
$('run').onclick=()=>runRoute().catch(e=>{state.error=String(e);status(String(e),true);});
$('stop').onclick=()=>{state.abort=true;};$('clean').onclick=()=>setClean(true);
$('pose').onchange=()=>{state.view=Number($('pose').value);resetCamera();state.interactions.push({kind:'机位',id:canonical().id});queueManual();};
$('reset').onclick=()=>{resetCamera();state.interactions.push({kind:'复位',id:canonical().id});queueManual();};
$('nodes').onchange=()=>{if(state.busy){$('nodes').value=String(state.nodeCount);return;}state.nodeCount=Number($('nodes').value);queueManual();};
window.addEventListener('keydown',e=>{if(e.key.toLowerCase()==='h')setClean(!$('console').hidden);if(e.key==='Escape'){if(state.busy)state.abort=true;setClean(false);}});
let drag=null;canvas.addEventListener('pointerdown',e=>{if(!state.ready||state.busy)return;drag={x:e.clientX,y:e.clientY,d:0};canvas.setPointerCapture(e.pointerId);});
canvas.addEventListener('pointermove',e=>{if(!drag||state.busy)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;state.yaw-=dx*.006;state.pitch+=dy*.006;drag.x=e.clientX;drag.y=e.clientY;drag.d+=Math.abs(dx)+Math.abs(dy);queueManual();});
canvas.addEventListener('pointerup',async e=>{if(!drag)return;const d=drag.d;drag=null;if(d>2){state.interactions.push({kind:'环绕',yaw:state.yaw,pitch:state.pitch});return;}if(state.adapter?.pick){const r=canvas.getBoundingClientRect();try{const object=await state.adapter.pick((e.clientX-r.left)/r.width*2-1,1-(e.clientY-r.top)/r.height*2);state.interactions.push({kind:'选取',object});status(object?'已选取：'+(typeof object==='string'?object:JSON.stringify(object).slice(0,120)):'此处无可选物体');}catch(e){status('选取未完成：'+e,true);}}});
canvas.addEventListener('wheel',e=>{if(state.ready&&!state.busy){e.preventDefault();state.zoom=Math.max(-2,Math.min(2,state.zoom+Math.sign(e.deltaY)*.1));queueManual();}},{passive:false});
(async()=>{
 try{
 const start=now(),f=await fetch('../common/fixture.json',{cache:'no-store'});if(!f.ok)throw Error('共享场景未安装');const bytes=await f.arrayBuffer();const fixture=JSON.parse(new TextDecoder().decode(bytes));state.fixture=fixture;state.fixtureSHA256=hex(await crypto.subtle.digest('SHA-256',bytes));validateRoute(fixture.route);
 for(let i=0;i<fixture.route.length;i++)$('pose').add(new Option(fixture.route[i].label||fixture.route[i].id,i));state.setup.fixtureFetchMs=round(now()-start);state.setup.fixtureSHA256=state.fixtureSHA256;
 const c=await cachedAssets(fixture);const m0=now();const mod=await import(lanes[lane]);state.setup.importMs=round(now()-m0);state.setup.assetsMs=c.totalMs;state.setup.resources=c.entries;state.nodeCount=Number($('nodes').value);state.mode=$('mode').value;state.setup.configuredMode=state.mode;
 const a0=now();state.adapter=await mod.createAdapter({canvas,fixture,resources:c.map,mode:state.mode});state.setup.adapterMs=round(now()-a0);await applyLevel(0);
 const p0=now();await renderAt(fixture.route[0],0);await state.adapter.finish?.();await next();await next();state.setup.firstReadyFrameMs=round(now()-p0);state.setup.navigationToFirstReadyMs=round(now());state.setup.actual=checkSize();
 const api=String(state.setup.actual.backend||'').toLowerCase();if(api!==(lane==='three-webgpu'?'webgpu':'webgl2'))throw Error('后端不匹配，禁止回退冒认：'+api);
 if(/swiftshader|llvmpipe|software rasterizer|warp\b/i.test(state.setup.actual.rendererString||''))throw Error('仅软件绘制，不能计入硬件候选');
 state.ready=true;status('已载入：'+(fixture.title||'滨海雨夜试验场'));$('run').disabled=false;readout();
 }catch(e){state.error=String(e);status('不能运行：'+state.error,true);console.error(e);}
})();