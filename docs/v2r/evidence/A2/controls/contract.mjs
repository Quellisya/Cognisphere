/* A2 is a disposable synthetic renderer control surface; no persistence or ambient APIs. */
const rows = Object.freeze;
export const VALUES = rows({
  goto:rows(['universe','galaxy','orbital','surface','building','interior']),
  camera:rows(['orbit','cloud','terrain','street','door','landmark','research','walk']),
  layers:rows(['navigation','knowledge','route']),
  sample:rows(['ai','generic']),
  growth:rows([1,2,3,4,5]),
  civilization:rows(['base','expanded']),
  weather:rows(['auto','clear','cloudy','rain','after-rain','snow']),
  preset:rows(['dawn','noon','dusk','night','after-rain']),
  quality:rows(['locked','adaptive']),
  scale:rows([100,1000,10000])
});
export const LEGACY_VIEWPORTS = rows([[1366,768],[1920,1080],[960,620],[390,844]].map(rows));
export const NATIVE_VIEWPORT = rows([2560,1600]);
export const SHOT_IDS = rows(Array.from({length:12},(_,i)=>'V'+String(i+1).padStart(2,'0')));
export const LABELS = rows({
  goto:rows({universe:'宇宙总览',galaxy:'星系',orbital:'行星轨道',surface:'连续飞行',building:'知识建筑',interior:'独立知识空间'}),
  camera:rows({orbit:'轨道参考',cloud:'云层参考（非实飞）',terrain:'滨海全景',street:'城市低空',door:'普通建筑入口 3–5 米',landmark:'地标背环 1 米',research:'研究中心全貌',walk:'潮尺栈桥'}),
  layers:rows({navigation:'虚线箭头 · 临时自由导航',knowledge:'双线菱形 · 正式知识航道',route:'长划编号 · 学习路线'}),
  sample:rows({ai:'AI 专属样板',generic:'通用构件样板'}),
  growth:rows({1:'1 自然原貌',2:'2 已收录，待建',3:'3 首次核验后初建',4:'4 持续复习后扩建',5:'5 深度掌握后繁荣'}),
  civilization:rows({base:'基准街区',expanded:'繁荣街区'}),
  weather:rows({auto:'跟随当地天气',clear:'晴',cloudy:'阴天',rain:'雨', 'after-rain':'雨后',snow:'雪'}),
  preset:rows({dawn:'晨曦',noon:'正午',dusk:'黄昏',night:'夜晚','after-rain':'雨后'}),
  quality:rows({locked:'锁定最高画质',adaptive:'自动适配'}),
  scale:rows({100:'100',1000:'1,000',10000:'10,000'})
});
const boolean = new Set(['focus','parts','lock']);
const good = x=>({ok:true,intent:x});
const reject = reason=>({ok:false,reason});
const keysOnly = (x,allowed)=>Object.keys(x).every(k=>allowed.includes(k));
export function normalizeIntent(raw){
  if (!raw || typeof raw!=='object' || Array.isArray(raw)) return reject('无效的样板操作。');
  const {type,value}=raw;
  if(type==='generate'){
    if(!keysOnly(raw,['type','domain','seed'])||typeof raw.domain!=='string'||!Number.isSafeInteger(raw.seed)||Math.abs(raw.seed)>2147483647)return reject('输入有效领域与 32 位整数种子。');
    const domain=raw.domain.normalize('NFC').trim();
    if(!domain||domain.length>36||/[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/u.test(domain))return reject('领域名称应为 1–36 字，不含控制字符。');
    return good({type,domain,seed:raw.seed});
  }
  if(type==='layers'){
    if(!keysOnly(raw,['type','value','enabled'])||!VALUES.layers.includes(value)||typeof raw.enabled!=='boolean')return reject('图层操作无效。');
    return good({type,value,enabled:raw.enabled});
  }
  if(!keysOnly(raw,['type','value']))return reject('无效的样板操作。');
  if(boolean.has(type))return typeof value==='boolean'?good({type,value}):reject('请提交明确的开关状态。');
  if(type==='time')return Number.isFinite(value)&&value>=0&&value<24?good({type,value}):reject('时间必须在 00:00 至 23:59 之间。');
  return Object.hasOwn(VALUES,type)&&VALUES[type].includes(value)?good({type,value}):reject('动作或取值不在隔离验收范围。');
}
export function allowed(snapshot,intent){
  const q=snapshot.controls??snapshot;
  if(!q?.capabilities||typeof q.capabilities!=='object'||snapshot.quiet)return false;
  if(q.locked && ['preset','time','weather'].includes(intent.type))return false;
  const cap=Object.hasOwn(q.capabilities,intent.type)?q.capabilities[intent.type]:null;
  return cap===true||(Array.isArray(cap)&&cap.includes(intent.value));
}
export function timeValue(hhmm){
  if(typeof hhmm!=='string'||!/^\d{2}:\d{2}$/.test(hhmm))return NaN;
  const [h,m]=hhmm.split(':').map(Number);
  return h<24&&m<60?h+m/60:NaN;
}
export function timeField(hours){
  if(typeof hours==='string'&&Number.isFinite(timeValue(hours)))return hours;
  if(!Number.isFinite(hours)||hours<0||hours>=24)return '';
  const m=Math.floor(hours*60+1e-8);
  return [Math.floor(m/60),m%60].map(n=>String(n).padStart(2,'0')).join(':');
}
export function parseSeed(text){
  if(typeof text!=='string'||!/^[-+]?\d{1,10}$/.test(text.trim()))return NaN;
  const n=Number(text);
  return Number.isSafeInteger(n)&&Math.abs(n)<=2147483647?n:NaN;
}
export function createDispatcher({read,onIntent,onStatus=()=>{},onError=()=>{}}){
  if(typeof read!=='function'||typeof onIntent!=='function')throw TypeError('验收控件需要实际运行器。');
  let busy=false,live=true,serial=0,last=null;
  async function send(raw){
    if(!live||busy)return reject('已有操作正在处理。');
    const n=normalizeIntent(raw);
    if(!n.ok || !allowed(read(),n.intent)){
      const r=n.ok?reject('当前场景不可操作或环境已锁定。'):n;
      last={id:++serial,...r};onStatus(last);return r;
    }
    const id=++serial,intent=n.intent;
    busy=true;onStatus({id,pending:true,intent});
    try{
      const r=await onIntent(Object.freeze(intent));
      if(!live)return reject('验收面板已关闭。');
      if(r?.ok!==true){
        last={id,ok:false,intent,reason:typeof r?.reason==='string'?r.reason:typeof r?.message==='string'?r.message:'运行器未确认实际生效。'};
        return last;
      }
      last={id,ok:true,intent,message:typeof r.message==='string'?r.message:'运行器已确认。'};
      return r;
    }catch(e){
      if(!live)return reject('验收面板已关闭。');
      last={id,ok:false,intent,reason:'操作失败，未获得运行器确认。'};onError(e);
      return last;
    }finally{
      busy=false;
      if(live)onStatus(last??{id,ok:false,reason:'未获得运行器确认。'});
    }
  }
  return {send,busy:()=>busy,describe:()=>last?structuredClone(last):null,dispose:()=>{live=false;}};
}
