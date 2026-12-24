import {openScene,W,H,SITES} from './scene.mjs';
import {createSession} from './session.mjs';
import {mountPresentation} from '../presentation/presentation.mjs';
const by=id=>document.getElementById(id),canvas=by('stage'),query=new URLSearchParams(location.search);
const forced=query.get('backend'),scope=query.get('scope')??'main';
const labels={bay:'海湾全景',street:'代表街区',ai:'注意力机制东台',generic:'通用折页馆',harbor:'港湾交通',matrix:'矩阵乘法研究中心',genericMatrix:'矩阵乘法通用投影',west:'西侧知识投影',core:'管理地标（并非认知核心）'};
let session=null,scene=null,panel=null,lastView=null,fault=null,ready=false,interval=null;
const focus=(id,opt)=>scene?.focus(id,opt);
function uiCamera(id){
  by('telemetry').textContent=(labels[id]??id)+' · 2560 × 1600';
  for(const b of document.querySelectorAll('button[data-camera]'))b.setAttribute('aria-pressed',String(b.dataset.camera===id));
}
function refresh(){
  if(!session)return;
  const q=session.view();
  lastView=q;scene?.update(q);panel?.render(q);
  by('status').textContent=q.audition.warning??q.lastAction?.reason??'隔离的合成数据；不连接个人宇宙、核验库或真实账本。';
}
function fail(error){
  if(fault)return;
  fault=String(error?.stack??error);ready=false;clearInterval(interval);
  by('fault').hidden=false;by('fault').textContent='不能启动真实 A9 工作台：'+fault;
  by('status').textContent='没有用图片、视频或软件渲染代替。';
  console.error(error);
}
function describe(){
  return {ready,fault,scope,simulation:true,realWorkspaceOpens:0,realLearningWrites:0,externalOperationAuthorizations:0,appRewardWrites:0,
    viewport:{internal:[canvas.width,canvas.height],css:[canvas.clientWidth,canvas.clientHeight]},view:lastView,presentation:panel?.readUI?.(),scene:scene?.describe()};
}
Object.defineProperty(window,'a9',{value:Object.freeze({describe,
  frameSample:()=>scene?.frameSample()??[],hideHud:(yes=true)=>document.body.classList.toggle('capture',!!yes),
  saveFrame:async()=>{if(!ready)throw Error('尚无渲染回执');await scene.save();return describe();}})});
async function boot(){
  if(forced&&!['webgpu','webgl2'].includes(forced))throw Error('无此真实图形后端');
  let storage=null;try{storage=localStorage;}catch{}
  // Construct session after initial Chrome/GLB cold load; reopen processing uses actual current wall time.
  const kind=forced??'webgpu';
  try{scene=await openScene({canvas,kind,onView:uiCamera,onError:fail});}
  catch(err){
    if(forced||kind==='webgl2'||!String(err?.message??err).match(/GPUAdapter|GPUDevice|WebGPU|swap|software|graphics|adapter|hardware|context/i))throw err;
    const q=new URLSearchParams(location.search);q.set('backend','webgl2');q.set('compat','1');
    location.replace(location.pathname+'?'+q.toString());return;
  }
  by('backend-label').textContent=kind==='webgpu'?'原生 WebGPU · 离线':'硬件 WebGL2 · 兼容';
  session=createSession({storage,scope,onFocus:focus});
  panel=mountPresentation({root:by('presentation'),onIntent:id=>{const result=session.intent(id);refresh();return result;},focusPlot:focus});
  for(const b of document.querySelectorAll('button[data-camera]'))b.addEventListener('click',()=>focus(b.dataset.camera));
  by('weather-view').addEventListener('change',e=>{scene.setWeather(e.target.value);});
  by('panel-toggle').addEventListener('click',()=>{
    const p=by('presentation');p.hidden=!p.hidden;
    by('panel-toggle').textContent=p.hidden?'打开工作台':'收起工作台';by('panel-toggle').setAttribute('aria-expanded',String(!p.hidden));
  });
  by('generate-generic').addEventListener('click',async()=>{
    const b=by('generate-generic'),output=by('generated-state');
    const d=by('generic-domain').value.trim(),n=Number(by('generic-seed').value);
    if(!d||d.length>36||!Number.isSafeInteger(n)||n<0||n>2147483647){output.textContent='请输入 1～36 字的名称和有效整数种子';return;}
    b.disabled=true;output.textContent='正在从本地构件重新装配…';
    try{
      await scene.regenerate(n,d);
      focus('generic');
      output.textContent='已现场装配 '+d+' · '+n+'；不写入模拟学习账本';
    }catch(e){output.textContent='组合未完成：'+String(e.message??e);}
    finally{b.disabled=false;}
  });
  refresh();ready=true;uiCamera('bay');
  interval=setInterval(()=>{try{session.tryOnline();refresh();}catch(ex){fail(ex);}},480);
  window.addEventListener('pagehide',()=>clearInterval(interval),{once:true});
}
boot().catch(fail);
