// Shared by all candidates. Pure arithmetic: no camera, quality or timings are engine-specific.
export const WIDTH=2560,HEIGHT=1600;
export const SAFETY=Object.freeze({maxRouteSeconds:18, renderStallMillis:2500, consecutiveSevere:4, severeMillis:650, maxFrames:3500});
export function quantile(values,q){
 if(!values.length)return null;
 const a=[...values].sort((x,y)=>x-y);return a[Math.max(0,Math.min(a.length-1,Math.ceil(q*a.length)-1))];
}
export function stats(dt){
 if(!dt.length)return {count:0};
 const sum=dt.reduce((x,y)=>x+y,0),issued=dt.length,dtMax=Math.max(...dt),fullSeconds=Math.floor(sum/1000);
 const counts=new Array(fullSeconds).fill(0);let elapsed=0;
 // Count actual callbacks in half-open wall-clock bins. Long stalls can leave
 // complete empty one-second bins; the final partial second is deliberately separate.
 for(const d of dt){elapsed+=d;const k=Math.floor(elapsed/1000);if(k<fullSeconds)counts[k]++;}
 const bins=counts.map((frames,i)=>({startMs:i*1000,elapsedMs:1000,frames,fps:frames}));
 return {count:issued,elapsedMs:sum,effectiveFPS:1000*issued/sum,meanMs:sum/issued,medianMs:quantile(dt,.5),p95Ms:quantile(dt,.95),p99Ms:quantile(dt,.99),worstMs:dtMax,over33_4ms:dt.filter(d=>d>33.4).length,over50ms:dt.filter(d=>d>50).length,over100ms:dt.filter(d=>d>100).length,oneSecondWindowMinFPS:bins.length?Math.min(...bins.map(b=>b.fps)):null,windows:bins};
}
const mix=(a,b,t)=>a+(b-a)*t;const vec=(a,b,t)=>a.map((v,i)=>mix(v,b[i],t));
const norm=a=>{const s=Math.hypot(...a);return s?a.map(n=>n/s):[0,1,0];};
export function validateRoute(route) {
 if(!Array.isArray(route)||route.length<2||route[0].t!==0)throw Error('航线须从0秒开始且有至少2个机位');
 for(let i=0;i<route.length;i++){const p=route[i];if(!p.id||(i&&route[i-1].t>=p.t)||!Number.isFinite(p.t)||![p.eye,p.target,p.up].every(v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite))||!(p.fovY>0&&p.fovY<175&&p.near>0&&p.far>p.near))throw Error('不合法的共享机位 '+i);}
 if(route.at(-1).t>SAFETY.maxRouteSeconds)throw Error('当前路线超过短任务18秒上限');return route;
}
export function poseAt(route,t) {
 if(t<=0)return {...route[0],t:0};
 let i=route.findIndex(p=>p.t>=t);if(i<0)return {...route.at(-1),t:route.at(-1).t}; if(t===route[i].t)return {...route[i]};
 const a=route[i-1],b=route[i];let u=(t-a.t)/(b.t-a.t);
 if(a.hold===true||b.transition==='cut')u=0;
 else u=u*u*(3-2*u);
 return {id:a.id+' / '+b.id,t,eye:vec(a.eye,b.eye,u),target:vec(a.target,b.target,u),up:norm(vec(a.up,b.up,u)),fovY:mix(a.fovY,b.fovY,u),near:mix(a.near,b.near,u),far:mix(a.far,b.far,u)};
}
export function descriptors(fixture) {
 const result=new Map();
 function visit(o){if(!o||typeof o!=='object')return;if(typeof o.url==='string'&&typeof o.sha256==='string'){
  if(!o.url.startsWith('/docs/')||!/^[0-9a-f]{64}$/i.test(o.sha256))throw Error('非法资源路径或指纹 '+o.url);
  if(result.has(o.url)&&result.get(o.url)!==o.sha256)throw Error('同一文件重复指纹不一致');result.set(o.url,o.sha256.toLowerCase());
 }
 Object.values(o).forEach(visit);}
 visit(fixture);return result;
}
export const DEFAULT_QUALITY_POLICY=Object.freeze({minWindowMs:1000,minFrames:8,windowFrames:32,p95TriggerMs:36,slowShare:0.25,slowFrameMs:33.4,ceilingLevel:3});
// Downshift only on the measured presentation cadence, never a forced FPS narrative.
// Stable one-second dwell prevents rapid cascades; no automatic upshift in the short comparison.
export function qualityDecision(level,window,elapsedSinceChange,policy=DEFAULT_QUALITY_POLICY) {
 return level<policy.ceilingLevel&&elapsedSinceChange>=policy.minWindowMs&&window.length>=policy.minFrames&&quantile(window,.95)>policy.p95TriggerMs&&window.filter(v=>v>policy.slowFrameMs).length/window.length>=policy.slowShare?level+1:level;
}
export function orbitPose(base,yaw,pitch,zoom){const delta=base.eye.map((v,i)=>v-base.target[i]),dist=Math.max(.03,Math.hypot(...delta)),r=dist*Math.exp(zoom),az=Math.atan2(delta[0],delta[2])+yaw,el=Math.max(-1.54,Math.min(1.54,Math.asin(Math.max(-1,Math.min(1,delta[1]/dist)))+pitch));
 return {...base,eye:[base.target[0]+r*Math.cos(el)*Math.sin(az),base.target[1]+r*Math.sin(el),base.target[2]+r*Math.cos(el)*Math.cos(az)],up:[0,1,0]};}
