/* A8 flight in the one P-ML-01 scene. All positions use the shared physical globe.
 * No renderer, DOM, wall clock, teleport, snapshot or persistence in the integrator. */
import { CENTER, CLOUD_BAND, PLANET_ID, RADIUS, planetLocal, planetPoint, tangentAt } from '../runtime/world.mjs';

const RAD=Math.PI/180, TAU=2*Math.PI;
const MAX_PITCH=88.8*RAD, MAX_H=72000, MIN_H=4, BUILD_MARGIN=2;
const MAX_DT=.10, MOTION_STEP=1/90, MAX_LOCAL_RADIUS=(Math.PI-.012)*RADIUS;
const C=(x,a,b)=>Math.max(a,Math.min(b,x));
const n=(x,f=0)=>Number.isFinite(x)?x:f;
const add=(a,b)=>a.map((v,i)=>v+b[i]), sub=(a,b)=>a.map((v,i)=>v-b[i]), mul=(a,s)=>a.map(v=>v*s);
const mix=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t);
const dot=(a,b)=>a.reduce((v,x,i)=>v+x*b[i],0);
const len=a=>Math.hypot(...a), unit=a=>mul(a,1/(len(a)||1));
const cross=([a,b,c],[d,e,f])=>[b*f-c*e,c*d-a*f,a*e-b*d];
const wrap=x=>(x%TAU+TAU)%TAU, delta=(a,b)=>wrap(b-a+Math.PI)-Math.PI;
const localToWorld=([e,h,s])=>planetPoint(e,h,s);
const freezePoint=a=>Object.freeze([...a]);

// In local coordinates: [elapsed seconds, east m, radial height m, south m, heading deg, pitch deg].
// Approach west of the central opening, not through either cape or into the civic strip.
const descentKnots=[
 [0,     -7450,52000,24500, 17,-87.8],
 [2.3,   -5500,37600,19200, 17,-78],
 [5.1,   -3270,17700,10300, 18,-63],
 [8.4,   -1200, 5400, 4350, 16,-50],
 [11.4,   -645, 1625, 2050, 17,-38],
 [12.8,   -470,  985, 1470, 18,-31],
 [14.15,  -410,  730, 1150, 20,-30],
 [15.5,   -390,  465,  960, 22,-25],
 [17.6,   -350,  240,  795, 23.7,-14],
 [19.5,   -256,  118,  625, 22,-8],
 [21.8,   -115,   66,  365, 16.8,-3.4],
];
const ecologyKnots=[
 [0,      -115,  66,  365, 16.8,-3.4],
 [1.8,    -114, 170,  270, 7,-16],
 [3.8,    -180, 235,  165, -14,-29],
 [5.9,    -335, 380,   -8, -25,-32],
 [8.2,    -488, 430, -245, -10,-27],
 [10.4,   -490, 495, -545, 19,-22],
 [12.3,   -300, 505, -680, 43,-28],
 [14.6,     90, 440, -640, 85,-30],
];
export const FLIGHT_CHECKPOINTS=Object.freeze([
 {id:'V03',time:0,description:'轨道：同一星球和海湾方向'},
 {id:'entry',time:11.4,description:'大气入口：地平线与滨海地形'},
 {id:'cloud-entry',time:12.8,description:'进入云层顶缘'},
 {id:'V04',time:14.15,description:'云层内：穿行而非转场'},
 {id:'cloud-exit',time:15.5,description:'低云边：真实海岸逐渐展开'},
 {id:'V05',time:17.6,description:'南湾：双岸、谷地及同锚巨环'},
 {id:'V06',time:21.8,description:'低空：在海面上朝向城市和巨环'},
].map(Object.freeze));
export const ECO_CHECKPOINTS=Object.freeze([
 {id:'coast',time:0,description:'滨海水域'},
 {id:'marsh',time:3.8,description:'盐沼岸线'},
 {id:'woodland',time:6.9,description:'山麓林带'},
 {id:'ridge',time:8.2,description:'山脊岩带'},
 {id:'inland',time:13.4,description:'内陆谷地'},
].map(Object.freeze));

/* Piecewise monotone cubic Hermite, zero end velocities: C1 knots, no coordinate
 * overshoot or stop at each knot. Angles are unwrapped in route construction. */
function track(raw) {
 const knots=raw.map(r=>[...r]);
 for(let i=1;i<knots.length;i++){
  const v=knots[i],prev=knots[i-1];
  v[4]=prev[4]+delta(prev[4],v[4]);
 }
 const slopes=knots.map(()=>[0,0,0,0,0]);
 for(let i=1;i<knots.length-1;i++){
  const p=knots[i-1],q=knots[i],r=knots[i+1],l=q[0]-p[0],h=r[0]-q[0];
  for(let j=1;j<q.length;j++){
   const a=(q[j]-p[j])/l,b=(r[j]-q[j])/h;
   if(a*b>0)slopes[i][j-1]=3*(l+h)/((2*h+l)/a+(h+2*l)/b);
  }
 }
 return {knots,slopes,duration:knots.at(-1)[0]};
}
const authored=rows=>track(rows.map(([t,e,h,s,y,p])=>[t,e,h,s,y*RAD,p*RAD]));
const tracks={descent:authored(descentKnots),ecology:authored(ecologyKnots)};
export const ROUTE_DURATIONS=Object.freeze(Object.fromEntries(Object.entries(tracks).map(([id,r])=>[id,r.duration])));
function evaluate(curve,t) {
 const a=curve.knots;
 const time=C(n(t),0,curve.duration);
 let i=0;while(i+1<a.length-1&&a[i+1][0]<time)i++;
 const p=a[i],q=a[i+1],dt=q[0]-p[0],u=(time-p[0])/dt,v=u*u,w=v*u;
 const t0=2*w-3*v+1,t1=w-2*v+u,t2=-2*w+3*v,t3=w-v;
 const out=p.slice(1).map((x,j)=>t0*x+t1*dt*curve.slopes[i][j]+t2*q[j+1]+t3*dt*curve.slopes[i+1][j]);
 return {coordinate:out.slice(0,3),heading:out[3],pitch:out[4]};
}
function sampledPhase(h) {
 if(h>=22500)return ['orbit','行星轨道'];
 if(h>CLOUD_BAND[1])return ['entry','大气层'];
 if(h>=CLOUD_BAND[0])return ['cloud','云层穿行'];
 if(h>100)return ['bay','滨海山谷'];
 return ['low-city','城市低空'];
}
function optical({coordinate,heading,pitch}) {
 const [e,h,s]=coordinate,{east,up:radialUp,south}=tangentAt(e,s),yaw=wrap(heading),theta=C(pitch,-MAX_PITCH,MAX_PITCH);
 const horizontal=add(mul(east,Math.sin(yaw)),mul(south,-Math.cos(yaw)));
 const forward=unit(add(mul(horizontal,Math.cos(theta)),mul(radialUp,Math.sin(theta))));
 const right=unit(cross(forward,radialUp)),up=unit(cross(right,forward)),position=localToWorld(coordinate);
 const [phase,phaseLabel]=sampledPhase(h);
 return {position,target:add(position,mul(forward,Math.max(50,Math.min(6000,h)))),forward,up,right,radialUp,
  coordinate:[...coordinate],headingDeg:yaw/RAD,pitchDeg:theta/RAD,altitude:h,phase,phaseLabel,planetId:PLANET_ID};
}
export function sampleDescent(t){return optical(evaluate(tracks.descent,t));}
export function sampleEcology(t){return optical(evaluate(tracks.ecology,t));}
export const FLIGHT_PRESETS=Object.freeze(Object.fromEntries([
 ['orbit',evaluate(tracks.descent,0)],
 ...FLIGHT_CHECKPOINTS.map(k=>[k.id,evaluate(tracks.descent,k.time)]),
 ['ecology-start',evaluate(tracks.ecology,0)],
 ...ECO_CHECKPOINTS.slice(1).map(k=>['ecology-'+k.id,evaluate(tracks.ecology,k.time)]),
].map(([id,p])=>[id,Object.freeze({...p,coordinate:freezePoint(p.coordinate)})])));

const bareTerrain=()=>({height:0,biome:'unassigned',water:false});
const BIOME_ZH=Object.freeze({'deep-ocean':'外海','tidal-shallows':'潮间浅湾','salt-marsh':'盐沼','civic-lowland':'滨海谷地','inland-meadow':'内陆草甸','montane-forest':'山地林带','alpine-rock':'高山岩脊','ice-cap':'极地冰盖',unassigned:'未分类'});
function normalizeObstacle(b) {
 const a=b.min, z=b.max;
 if(a&&z){
  if (![...a,...z].every(Number.isFinite)) throw Error('invalid local flight collision box');
  return {id:b.id??'structure', minX:a[0],maxX:z[0],minZ:a[2],maxZ:z[2],bottom:a[1],top:z[1]};
 }
 if(![b.minX,b.maxX,b.minZ,b.maxZ,b.yTop].every(Number.isFinite))throw Error('invalid flight collision footprint');
 return {id:b.id??'structure',minX:b.minX,maxX:b.maxX,minZ:b.minZ,maxZ:b.maxZ,bottom:n(b.yBottom,-Infinity),top:b.yTop};
}
const altitudeVelocity=h=>C(40+Math.max(0,h)*.125,40,6680);
// Two metres of horizontal buffer + four metres vertical clearance at roofs.
// Occupancy is conservative for boxes without proper bottom values.
function condition(coordinate,sample,boxes) {
 const [e,h,s]=coordinate;
 if(Math.hypot(e,s)>MAX_LOCAL_RADIUS)return {allowed:false,blockedBy:'map-boundary'};
 const surface=sample(e,s),base=n(typeof surface==='number'?surface:surface?.height,NaN);
 if(!Number.isFinite(base))throw Error('nonfinite flight terrain height');
 const floor=Math.max(0,base),clearance=h-floor,biome=surface?.biome??'unassigned';
 if(clearance<MIN_H-1e-8)return {allowed:false,blockedBy:'surface',floor,clearance,biome};
 if(h>MAX_H)return {allowed:false,blockedBy:'ceiling',floor,clearance,biome};
 for(const b of boxes)if(e>b.minX-BUILD_MARGIN&&e<b.maxX+BUILD_MARGIN&&s>b.minZ-BUILD_MARGIN&&s<b.maxZ+BUILD_MARGIN&&h>=b.bottom-MIN_H&&h<b.top+MIN_H)
  return {allowed:false,blockedBy:b.id,floor,clearance,biome};
 return {allowed:true,blockedBy:null,floor,clearance,biome};
}
/* Sample the swept segment, not only the endpoint; fine sampling covers the
 * buffered building footprint, while distant orbit needs only a coarser bound. */
function sweep(from,to,sample,boxes) {
 const length=len(sub(to,from)),stride=Math.min(from[1],to[1])<1200?1.8:48;
 const steps=Math.max(1,Math.ceil(length/stride));let last=0;
 let hit=null;
 for(let j=1;j<=steps;j++){
  const t=j/steps,p=mix(from,to,t),s=condition(p,sample,boxes);
  if(s.allowed){last=t;continue;}
  hit=s;let lo=last,hi=t;
  for(let k=0;k<16;k++){
   const mid=(lo+hi)/2;
   if(condition(mix(from,to,mid),sample,boxes).allowed)lo=mid;else hi=mid;
  }
  return {coordinate:mix(from,to,lo),blockedBy:hit.blockedBy};
 }
 return {coordinate:[...to],blockedBy:null};
}
function inputState(input) {
 const f=C(n(input.forward),-1,1),s=C(n(input.strafe),-1,1),r=C(n(input.rise),-1,1);
 const z=Math.max(1,Math.hypot(f,s));
 return {forward:f/z,strafe:s/z,rise:r,yaw:C(n(input.yaw),-Math.PI,Math.PI),
  pitch:C(n(input.pitch),-Math.PI,Math.PI),fast:!!input.fast,fine:!!input.fine};
}
function joinTrack(state,to) {
 const total=C(4.5+len(sub(localToWorld(state.coordinate),localToWorld(to.coordinate)))/9000,4.5,12);
 const [e,h,s]=state.coordinate,[E,H,S]=to.coordinate;
 const waypoint=C(Math.max(h,H,900),0,MAX_H-400);
 const a=state.heading,b=a+delta(a,to.heading);
 return track([
  [0,e,h,s,a,state.pitch],
  [total*.29,e,waypoint,s,a+.23*(b-a),state.pitch*.64+to.pitch*.36],
  [total*.71,E,waypoint,S,a+.76*(b-a),state.pitch*.26+to.pitch*.74],
  [total,E,H,S,b,to.pitch],
 ]);
}

export function createFlight({sampleTerrain=bareTerrain,obstacles=[],initialPreset='orbit'}={}) {
 let source;let boxes=[];
 const selectBoxes=()=>{
  const obj=typeof obstacles==='function'?obstacles():obstacles;
  if(obj!==source){source=obj;boxes=(obj??[]).map(normalizeObstacle);}
  return boxes;
 };
 const preset=name=>{
  const q=Object.hasOwn(FLIGHT_PRESETS,name)?FLIGHT_PRESETS[name]:null;if(!q)throw Error('unknown flight inspection preset: '+name);
  return {coordinate:[...q.coordinate],heading:q.heading,pitch:q.pitch};
 };
 let state=preset(initialPreset), mode='manual',paused=false,routeId=null,routeSeconds=null,routeComplete=false;
 let velocity=[0,0,0], speed=0, speedMultiplier=1, blockedBy=null, totalTime=0, transitionSerial=0;
 let join=null;
 function getPose(){
  const p=optical(state),c=condition(state.coordinate,sampleTerrain,selectBoxes());
  return {...p,mode,paused,routeId,routeSeconds,routeComplete,elapsed:totalTime,speedMps:speed,
   speedMultiplier,clearance:c.clearance,biome:c.biome,biomeLabel:BIOME_ZH[c.biome]??c.biome,groundHeight:c.floor,blockedBy,transitionSerial};
 }
 function canStart(c) {
  const q=condition(c,sampleTerrain,selectBoxes());
  if(!q.allowed)throw Error('unsafe flight inspection/preset: '+q.blockedBy);
 }
 canStart(state.coordinate);
 function cancelTour(){
  if(mode==='manual')return false;
  join=null;mode='manual';velocity=[0,0,0];speed=0;return true;
 }
 function setPreset(name){
  const q=preset(name);canStart(q.coordinate);state=q;transitionSerial++;
  cancelTour();velocity=[0,0,0];routeId=null;routeSeconds=null;routeComplete=false;speed=0;blockedBy=null;
  return getPose();
 }
 function startTour(id='descent') {
  if(!Object.hasOwn(tracks,id))throw Error('unknown flight route: '+id);
  const first=evaluate(tracks[id],0);canStart(first.coordinate);
  routeId=id;routeSeconds=0;routeComplete=false;paused=false;blockedBy=null;velocity=[0,0,0];
  if(len(sub(state.coordinate,first.coordinate))<1e-6&&Math.abs(delta(state.heading,first.heading))<1e-8&&Math.abs(state.pitch-first.pitch)<1e-8){
   join=null;mode='tour';
  }else{join={curve:joinTrack(state,first),t:0};mode='joining';}
  speed=0;
  return getPose();
 }
 function manual(dt,ins,ownBoxes){
  state.heading=wrap(state.heading+ins.yaw);state.pitch=C(state.pitch+ins.pitch,-MAX_PITCH,MAX_PITCH);
  const substeps=Math.ceil(dt/MOTION_STEP);
  if(!substeps)return;
  const d=dt/substeps;
  for(let k=0;k<substeps;k++){
   const [e,h,s]=state.coordinate,{east,up,south}=tangentAt(e,s),yaw=state.heading;
   const forward=add(mul(east,Math.sin(yaw)),mul(south,-Math.cos(yaw)));
   const right=add(mul(east,Math.cos(yaw)),mul(south,Math.sin(yaw)));
   const pace=altitudeVelocity(h)*speedMultiplier*(ins.fast?2.2:ins.fine ? .27 : 1);
   const target=[ins.forward*pace,ins.strafe*pace,ins.rise*pace*.68];
   const gain=1-Math.exp(-d*(target.some(Boolean)?6.2:9.8));
   velocity=mix(velocity,target,gain);
   if(!target.some(Boolean)&&len(velocity)<1e-6){velocity=[0,0,0];break;}
   const horizontal=add(mul(forward,velocity[0]*d),mul(right,velocity[1]*d));
   const H=C(h+velocity[2]*d,MIN_H,MAX_H);
   const world=add(CENTER,mul(unit(add(mul(up,RADIUS+h),horizontal)),RADIUS+H));
   const next=planetLocal(world);next[1]=H;
   const result=sweep(state.coordinate,next,sampleTerrain,ownBoxes);
   state.coordinate=result.coordinate;
   if(result.blockedBy){blockedBy=result.blockedBy;velocity=[0,0,0];}
  }
 }
 function guided(dt,ownBoxes){
  let remain=dt;
  // Rejoin uses the current position; an explicit preset is never part of a guided flight.
  while(remain>1e-10&&mode!=='manual'){
   const isJoin=mode==='joining',curve=isJoin?join.curve:tracks[routeId],old=isJoin?join.t:routeSeconds;
   const step=Math.min(remain,MOTION_STEP,curve.duration-old),time=old+step;
   const next=evaluate(curve,time),result=sweep(state.coordinate,next.coordinate,sampleTerrain,ownBoxes);
   if(result.blockedBy){
    state.coordinate=result.coordinate;blockedBy=result.blockedBy;cancelTour();break;
   }
   state=next;remain-=step;
   if(isJoin){
    join.t=time;
    if(time>=curve.duration-1e-10){join=null;mode='tour';}
   }else{
    routeSeconds=time;
    if(time>=curve.duration-1e-10){routeSeconds=curve.duration;routeComplete=true;mode='manual';velocity=[0,0,0];}
   }
  }
 }
 function step(dt,input={}) {
  dt=C(n(dt),0,MAX_DT);
  if(paused)return getPose();
  const start=localToWorld(state.coordinate),ins=inputState(input), ownBoxes=selectBoxes();
  blockedBy=null;
  if(ins.forward||ins.strafe||ins.rise||ins.yaw||ins.pitch)cancelTour();
  if(mode==='manual')manual(dt,ins,ownBoxes);else guided(dt,ownBoxes);
  speed=dt?len(sub(localToWorld(state.coordinate),start))/dt:0;totalTime+=dt;
  return getPose();
 }
 return {
  step,getPose,describe:getPose,startTour,startEcoTour:()=>startTour('ecology'),cancelTour,setPreset,
  pause:()=>{paused=true;speed=0;return getPose();},
  resume:()=>{paused=false;return getPose();},
  setSpeedMultiplier:x=>{speedMultiplier=C(n(x,1),.18,2.2);return getPose();},
 };
}
export function makeTrace({route='descent',hz=60,sampleTerrain=bareTerrain,obstacles=[]}={}) {
 if(!Object.hasOwn(tracks,route))throw Error('unknown trace route');
 if(!Number.isFinite(hz)||hz<15||hz>240)throw Error('trace hz must be between 15 and 240');
 const f=createFlight({sampleTerrain,obstacles,initialPreset:route==='ecology'?'ecology-start':'orbit'});
 const start=f.startTour(route),out=[start];
 for(let i=1;i<=Math.ceil(tracks[route].duration*hz);i++){
  const pose=f.step(1/hz);out.push(pose);
  if(pose.blockedBy||pose.routeComplete)break;
 }
 return out;
}
/** Ray/framing helper for CPU verification of a station. Not an overlay or an occlusion claim. */
export function projectPoint(pose,world,{fovDeg=55,aspect=1.6}={}) {
 const q=sub(world,pose.position),depth=dot(q,pose.forward),tan=Math.tan(fovDeg*RAD/2);
 if(depth<=0)return {x:null,y:null,depth,framed:false};
 const x=dot(q,pose.right)/(depth*tan*aspect),y=dot(q,pose.up)/(depth*tan);
 return {x,y,depth,framed:Math.abs(x)<=1&&Math.abs(y)<=1};
}
