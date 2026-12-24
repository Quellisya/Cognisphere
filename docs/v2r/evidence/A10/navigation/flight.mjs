/* A10 manual-only flight on the unchanged A8 P-ML-01 sphere.
 * Uses the A8 right handed metre projection, tangent frame and clearance policy.
 * Unlike A8's sample viewer, this interface has no authored flight or preset jump. */
import {
  CENTER,CLOUD_BAND,PLANET_ID,RADIUS,WORLD_ID,planetLocal,planetPoint,tangentAt,
} from '../../A8/runtime/world.mjs';

const RAD=Math.PI/180,TAU=2*Math.PI;
const MAX_DT=.1,SUBSTEP=1/120,MIN_H=4,MAX_H=72000;
const MIN_SPEED=.18,MAX_SPEED=2.2,MAX_PITCH=88.8*RAD,MAX_LOCAL=(Math.PI-.012)*RADIUS;
const PAD_XZ=2,EPS=1e-8,FORMAT='cog.v2.a10.manual-flight.v1';
const PHASES=Object.freeze(['orbit','entry','cloud','bay','low-city']);
const BIOME_ZH=Object.freeze({'deep-ocean':'外海','tidal-shallows':'潮间浅湾','salt-marsh':'盐沼','civic-lowland':'滨海谷地','inland-meadow':'内陆草甸','montane-forest':'山地林带','alpine-rock':'高山岩脊','ice-cap':'极地冰盖',unassigned:'未分类'});
const clamp=(x,l,h)=>Math.max(l,Math.min(h,x));
const n=(x,d=0)=>Number.isFinite(x)?x:d;
const add=(a,b)=>a.map((v,i)=>v+b[i]),sub=(a,b)=>a.map((v,i)=>v-b[i]);
const mul=(a,k)=>a.map(x=>x*k),lerp=(a,b,t)=>a.map((x,i)=>x+(b[i]-x)*t);
const length=v=>Math.hypot(...v),unit=v=>{const l=length(v);if(!(l>0))throw Error('zero flight basis');return mul(v,1/l);};
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
const cross=([a,b,c],[d,e,f])=>[b*f-c*e,c*d-a*f,a*e-b*d];
const wrap=x=>(x%TAU+TAU)%TAU;
const point=v=>planetPoint(...v);
const vector3=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite);
const flat=()=>({height:0,biome:'unassigned',water:false});
const emptyInput=()=>({forward:0,strafe:0,rise:0,yaw:0,pitch:0,fast:false,fine:false});
const hasDrive=x=>x.forward!==0||x.strafe!==0||x.rise!==0;

export function normalizeFlightInput(input={}){
  const f=clamp(n(input?.forward),-1,1),s=clamp(n(input?.strafe),-1,1),norm=Math.max(1,Math.hypot(f,s));
  return {
    forward:f/norm,strafe:s/norm,rise:clamp(n(input?.rise),-1,1),
    yaw:clamp(n(input?.yaw),-Math.PI,Math.PI),pitch:clamp(n(input?.pitch),-Math.PI,Math.PI),
    fast:input?.fast===true,fine:input?.fine===true,
  };
}

function phase(h){
  if(h>=22500)return [PHASES[0],'行星轨道'];
  if(h>CLOUD_BAND[1])return [PHASES[1],'大气层'];
  if(h>=CLOUD_BAND[0])return [PHASES[2],'云层穿行'];
  if(h>100)return [PHASES[3],'滨海山谷'];
  return [PHASES[4],'城市低空'];
}
function headingBasis(c,heading){
  const {east,up:radialUp,south}=tangentAt(c[0],c[2]),sn=Math.sin(heading),cs=Math.cos(heading);
  return {radialUp,headingForward:add(mul(east,sn),mul(south,-cs)),headingRight:add(mul(east,cs),mul(south,sn))};
}
function optical(c,heading,pitch){
  const {radialUp,headingForward,headingRight}=headingBasis(c,heading);
  const forward=unit(add(mul(headingForward,Math.cos(pitch)),mul(radialUp,Math.sin(pitch))));
  const up=unit(cross(headingRight,forward));
  const position=point(c),altitude=c[1], [phaseId,phaseLabel]=phase(altitude);
  // Angular frame is preserved by exact unrounded snapshots; label classification doesn't move camera.
  return {position,target:add(position,mul(forward,clamp(altitude,50,6000))),
    forward,up,right:headingRight,radialUp,coordinate:[...c],headingDeg:heading/RAD,pitchDeg:pitch/RAD,
    altitude,phase:phaseId,phaseLabel,planetId:PLANET_ID,worldId:WORLD_ID};
}

function fresh(c,heading,pitch,speedMultiplier){
  return {format:FORMAT,planetId:PLANET_ID,worldId:WORLD_ID,coordinate:[...c],heading,pitch,velocity:[0,0,0],
    speedMultiplier,elapsed:0,speed:0,blockedBy:null,paused:false};
}

/* Only creates an initial camera on the actual orbit of this planet, never changes an active flight.
 * .snapshot() is used thereafter, never reseed on cloud/ground or on returning from an overlay. */
export function makeOrbitEntry({east=-125,south=215,altitude=46000,headingDeg=0,pitchDeg=-88.7,speedMultiplier=1}={}){
  if(![east,south,altitude,headingDeg,pitchDeg,speedMultiplier].every(Number.isFinite)||
    altitude<22500||altitude>MAX_H||Math.hypot(east,south)>MAX_LOCAL)throw Error('invalid orbital entry');
  return fresh([east,altitude,south],wrap(headingDeg*RAD),
    clamp(pitchDeg*RAD,-MAX_PITCH,MAX_PITCH),clamp(speedMultiplier,MIN_SPEED,MAX_SPEED));
}
function readSnapshot(x){
  if(!x||x.format!==FORMAT||x.worldId!==WORLD_ID||x.planetId!==PLANET_ID||
     !vector3(x.coordinate)||!vector3(x.velocity)||
     ![x.heading,x.pitch,x.speedMultiplier,x.elapsed,x.speed].every(Number.isFinite)||
     x.heading<0||x.heading>=TAU||Math.abs(x.pitch)>MAX_PITCH+EPS||
     x.speedMultiplier<MIN_SPEED||x.speedMultiplier>MAX_SPEED||x.elapsed<0||x.speed<0||
     x.coordinate[1]<MIN_H-EPS||x.coordinate[1]>MAX_H||Math.hypot(x.coordinate[0],x.coordinate[2])>MAX_LOCAL||
     length(x.velocity)>62000||typeof x.paused!=='boolean'||
     !(x.blockedBy===null||typeof x.blockedBy==='string'))throw Error('invalid flight snapshot');
  return {...fresh(x.coordinate,x.heading,x.pitch,x.speedMultiplier),velocity:[...x.velocity],elapsed:x.elapsed,
    speed:x.speed,blockedBy:x.blockedBy,paused:x.paused};
}
function obstacle(b){
  const {min,max}=b??{};
  let lo,hi;
  if(min&&max){lo=[...min];hi=[...max];}
  else{
    lo=[b?.minX,n(b?.yBottom,-Infinity),b?.minZ];
    hi=[b?.maxX,b?.yTop,b?.maxZ];
  }
  if(![lo[0],lo[2],...hi].every(Number.isFinite)||!(Number.isFinite(lo[1])||lo[1]===-Infinity)||
     !hi.every((x,i)=>x>=lo[i]))throw Error('invalid flight collision bounds');
  return {id:String(b.id??'structure'),lo:[lo[0]-PAD_XZ,lo[1]-MIN_H,lo[2]-PAD_XZ],
    hi:[hi[0]+PAD_XZ,hi[1]+MIN_H,hi[2]+PAD_XZ]};
}
function terrainCondition(c,sample){
  const [e,h,s]=c;
  if(Math.hypot(e,s)>MAX_LOCAL)return {allowed:false,blockedBy:'map-boundary',floor:0,clearance:h,biome:'unassigned'};
  const q=sample(e,s),height=typeof q==='number'?q:q?.height;
  if(!Number.isFinite(height))throw Error('nonfinite flight terrain height');
  const floor=Math.max(0,height),clearance=h-floor,biome=q?.biome??'unassigned';
  const blockedBy=h>MAX_H?'ceiling':clearance<MIN_H-EPS?'surface':null;
  return {allowed:blockedBy===null,blockedBy,floor,clearance,biome};
}
function occupied(c,b){
  return c.every((x,i)=>x>b.lo[i]+EPS&&x<b.hi[i]-EPS);
}
function condition(c,sample,boxes){
  const q=terrainCondition(c,sample);
  if(!q.allowed)return q;
  const b=boxes.find(b=>occupied(c,b));
  return b?{...q,allowed:false,blockedBy:b.id}:q;
}
/* Segment-box intersection in the same local chart as the collision kit. This is
 * independent of terrain sample stride so a thin prop cannot be skipped.
 * Tangent motion along a box boundary is allowed; the 2m/4m pad is kept. */
function boxIntersection(from,to,b){
  let t0=0,t1=1;
  for(let i=0;i<3;i++){
    const x=from[i],d=to[i]-x,lo=b.lo[i]+EPS,hi=b.hi[i]-EPS;
    if(Math.abs(d)<EPS){if(x<=lo||x>=hi)return null;continue;}
    let a=(lo-x)/d,z=(hi-x)/d;
    if(a>z)[a,z]=[z,a];
    t0=Math.max(t0,a);t1=Math.min(t1,z);
    if(t0>=t1)return null;
  }
  return t0;
}
function safeSweep(from,to,sample,boxes){
  let limit=1,hit=null;
  const lower=Math.min(from[1],to[1]);
  for(const box of boxes){
    if(lower>=box.hi[1])continue;
    const t=boxIntersection(from,to,box);
    if(t!==null&&t<limit){limit=Math.max(0,t-EPS);hit=box.id;}
  }
  const lengthM=length(sub(to,from)),stride=lower<1200?1.8:48;
  const count=Math.max(1,Math.ceil(lengthM*limit/stride));let last=0;
  for(let j=1;j<=count;j++){
    const t=limit*j/count,p=lerp(from,to,t),q=terrainCondition(p,sample);
    if(q.allowed){last=t;continue;}
    let a=last,b=t;
    for(let k=0;k<18;k++){
      const u=(a+b)/2;
      if(terrainCondition(lerp(from,to,u),sample).allowed)a=u;else b=u;
    }
    return {coordinate:lerp(from,to,a),blockedBy:q.blockedBy};
  }
  return {coordinate:lerp(from,to,limit),blockedBy:hit};
}
function targetPace(h){return clamp(40+Math.max(h,0)*.125,40,6680);}

/* requestAnimationFrame owner supplies dt and current button/drag intent. A single
 * clamped frame contains bounded substeps, never lets wall-time stalls teleport.
 * Fine mode wins over fast if both modifiers are held. */
export function createManualFlight({sampleTerrain=flat,obstacles=[],initialSnapshot=makeOrbitEntry()}={}){
  if(typeof sampleTerrain!=='function')throw Error('flight needs a terrain sampler');
  let state=readSnapshot(initialSnapshot),source=null,boxes=[];
  let frame=0,transitionSerial=0,effectiveDt=0,lastInput=emptyInput(),substeps=0;
  function currentBoxes(){
    const list=typeof obstacles==='function'?obstacles():obstacles;
    if(!Array.isArray(list))throw Error('flight collision kit must be an array');
    if(source!==list){boxes=list.map(obstacle);source=list;}
    return boxes;
  }
  function check(c){
    const q=condition(c,sampleTerrain,currentBoxes());
    if(!q.allowed)throw Error('unsafe flight entry/restore: '+q.blockedBy);
  }
  check(state.coordinate);
  function getPose(){
    const p=optical(state.coordinate,state.heading,state.pitch),q=condition(state.coordinate,sampleTerrain,currentBoxes());
    return {...p,mode:'manual',paused:state.paused,routeId:null,routeSeconds:null,routeComplete:false,
      elapsed:state.elapsed,speedMps:state.speed,speedMultiplier:state.speedMultiplier,clearance:q.clearance,
      biome:q.biome,biomeLabel:BIOME_ZH[q.biome]??q.biome,groundHeight:q.floor,
      blockedBy:state.blockedBy??q.blockedBy,transitionSerial,manualFrame:frame,effectiveDt,substeps,
      input:{...lastInput}};
  }
  function step(dt,input={}){
    if(state.paused)return getPose();
    dt=clamp(n(dt),0,MAX_DT);
    const ins=normalizeFlightInput(input),ownBoxes=currentBoxes(),before=point(state.coordinate);
    const now=condition(state.coordinate,sampleTerrain,ownBoxes);
    // If a changed collision kit encloses the camera, never teleport out: report it
    // and leave this physics step unchanged. Runtime should not enable geometry over a moving camera.
    state.blockedBy=now.blockedBy;
    state.heading=ins.yaw?wrap(state.heading+ins.yaw):state.heading;
    state.pitch=ins.pitch?clamp(state.pitch+ins.pitch,-MAX_PITCH,MAX_PITCH):state.pitch;
    substeps=0;
    const iterations=Math.ceil(dt/SUBSTEP);
    if(now.allowed&&iterations){
      const drive=hasDrive(ins),d=dt/iterations;
      for(let i=0;i<iterations;i++){
        if(!drive&&length(state.velocity)<1e-6){state.velocity=[0,0,0];break;}
        const h=state.coordinate[1],{radialUp,headingForward,headingRight}=headingBasis(state.coordinate,state.heading);
        const pace=targetPace(h)*state.speedMultiplier*(ins.fine?.27:ins.fast?2.2:1);
        const target=[ins.forward*pace,ins.strafe*pace,ins.rise*.72*pace];
        const alpha=1-Math.exp(-d*(drive?6.2:9.8));
        state.velocity=lerp(state.velocity,target,alpha);
        const horizontal=add(mul(headingForward,state.velocity[0]*d),mul(headingRight,state.velocity[1]*d));
        const wanted=h+state.velocity[2]*d,H=clamp(wanted,MIN_H,MAX_H);
        let aim;
        if(state.velocity[0]===0&&state.velocity[1]===0)aim=[state.coordinate[0],H,state.coordinate[2]];
        else{
          const world=add(CENTER,mul(unit(add(mul(radialUp,RADIUS+h),horizontal)),RADIUS+H));
          aim=planetLocal(world);aim[1]=H;
        }
        const walked=safeSweep(state.coordinate,aim,sampleTerrain,ownBoxes);
        state.coordinate=walked.coordinate;substeps++;
        if(walked.blockedBy){
          state.blockedBy=walked.blockedBy;state.velocity=[0,0,0];break;
        }
        if(H!==wanted){
          state.velocity[2]=0;
          state.blockedBy=H===MIN_H?'surface':'ceiling';
        }
      }
    }
    frame++;effectiveDt=dt;lastInput=ins;
    state.speed=dt?length(sub(point(state.coordinate),before))/dt:0;
    state.elapsed+=dt;
    return getPose();
  }
  function snapshot(){return readSnapshot(state);}
  function restore(value,{hold=false}={}){
    const next=readSnapshot(value);check(next.coordinate);
    if(hold){next.velocity=[0,0,0];next.speed=0;next.blockedBy=null;}
    state=next;transitionSerial++;effectiveDt=0;lastInput=emptyInput();substeps=0;
    return getPose();
  }
  function stop(){state.velocity=[0,0,0];state.speed=0;return getPose();}
  return {
    step,getPose,describe:getPose,snapshot,restore,stop,
    pause:()=>{state.paused=true;return stop();},
    resume:()=>{state.paused=false;return getPose();},
    setSpeedMultiplier:v=>{state.speedMultiplier=clamp(n(v,state.speedMultiplier),MIN_SPEED,MAX_SPEED);return getPose();},
  };
}

/* A compact, lossless-enough receipt from an observed actual runtime step.
 * Keep full precision, include the page's monotonic timestamp and trusted DOM
 * counts separately. This check validates the math and ordering, not input provenance. */
export function flightReceipt(p,{insideCloud=null}={}){
  return {worldId:p.worldId,planetId:p.planetId,mode:p.mode,routeId:p.routeId,phase:p.phase,coordinate:[...p.coordinate],
    position:[...p.position],forward:[...p.forward],up:[...p.up],clearance:p.clearance,elapsed:p.elapsed,
    headingDeg:p.headingDeg,pitchDeg:p.pitchDeg,manualFrame:p.manualFrame,effectiveDt:p.effectiveDt,
    transitionSerial:p.transitionSerial,speedMps:p.speedMps,speedMultiplier:p.speedMultiplier,input:{...p.input},blockedBy:p.blockedBy,
    insideCloud:Number.isFinite(insideCloud)?clamp(insideCloud,0,1):null};
}
export function verifyFlightTrace(samples,{requireDescent=false,requireCloud=false}={}){
  if(!Array.isArray(samples)||samples.length<2)throw Error('need observed flight samples');
  const phases=[],serial=samples[0].transitionSerial;
  let minAltitude=Infinity,maxAltitude=-Infinity,minClearance=Infinity,maxInverseErrorM=0,maxStepM=0;
  let actualInputs=0,travelM=0,headingSpan=0,largestCourseChange=0,maxObservedCloud=0;
  for(let i=0;i<samples.length;i++){
    const v=samples[i],{coordinate:c}=v;
    if(v.planetId!==PLANET_ID||v.worldId!==WORLD_ID||v.mode!=='manual'||v.routeId!==null||v.transitionSerial!==serial||
       ![c,v.position,v.forward,v.up].every(vector3)||
       ![v.elapsed,v.clearance,v.headingDeg,v.pitchDeg,v.speedMps,v.effectiveDt].every(Number.isFinite)||
       !Number.isInteger(v.manualFrame)||v.effectiveDt<0||v.effectiveDt>MAX_DT||v.clearance<MIN_H-1e-5||
       Math.abs(dot(v.forward,v.up))>1e-8||Math.abs(length(v.forward)-1)>1e-8||Math.abs(length(v.up)-1)>1e-8||
       phase(c[1])[0]!==v.phase)throw Error('flight sample violates manual world, phase, or safety at '+i);
    const inverse=length(sub(planetLocal(v.position),c)),direct=length(sub(point(c),v.position));
    maxInverseErrorM=Math.max(maxInverseErrorM,inverse,direct);
    if(inverse>1e-5||direct>1e-5)throw Error('flight sample leaves actual sphere at '+i);
    const old=samples[i-1];
    if(old){
      const m=length(sub(v.position,old.position)),t=v.elapsed-old.elapsed;
      if(v.manualFrame<=old.manualFrame||t<0||t>MAX_DT*(v.manualFrame-old.manualFrame)+1e-8||
        (m>62000*t+1e-5))throw Error('flight samples reset, skip time, or exceed speed at '+i);
      maxStepM=Math.max(maxStepM,m);travelM+=m;
      const first=samples[0].headingDeg;
      const angular=(a,b)=>Math.abs(((b-a+540)%360)-180);
      headingSpan=Math.max(headingSpan,angular(first,v.headingDeg));
      largestCourseChange=Math.max(largestCourseChange,angular(old.headingDeg,v.headingDeg));
    }
    if(v.phase==='cloud'&&Number.isFinite(v.insideCloud))maxObservedCloud=Math.max(maxObservedCloud,v.insideCloud);
    const inputs=normalizeFlightInput(v.input);
    if(hasDrive(inputs)||inputs.yaw||inputs.pitch)actualInputs++;
    minAltitude=Math.min(minAltitude,c[1]);maxAltitude=Math.max(maxAltitude,c[1]);minClearance=Math.min(minClearance,v.clearance);
    if(phases.at(-1)!==v.phase)phases.push(v.phase);
  }
  if(requireDescent){
    let p=0;
    for(const v of phases)if(v===PHASES[p])p++;
    if(p!==PHASES.length||actualInputs===0||travelM<22500||samples[0].phase!=='orbit')throw Error('did not observe a complete manual descent through five layers');
  }
  if(requireCloud&&maxObservedCloud<.15)throw Error('passed the altitude band without observing an actual cloud');
  return {observedSamples:samples.length,phases,minAltitude,maxAltitude,minClearance,maxInverseErrorM,maxStepM,
    actualInputs,travelM,headingSpan,largestCourseChange,maxObservedCloud,transitionSerial:serial};
}
/** Require two paths from one real orbit, not starting snapshots placed on
 * different sides of the coast. Compare the descent at shared altitudes and
 * final exploration positions. Distinct inputs are still checked in browser receipts. */
export function verifyFlightPair(a,b,{requireCloud=false,minSeparationM=20}={}){
  if(!Number.isFinite(minSeparationM)||minSeparationM<1)throw Error('invalid comparison threshold');
  const one=verifyFlightTrace(a,{requireDescent:true,requireCloud}),two=verifyFlightTrace(b,{requireDescent:true,requireCloud});
  const startDifferenceM=length(sub(a[0].position,b[0].position));
  if(startDifferenceM>2)throw Error('route comparison must start at the same observed orbit');
  const lateral=(x,y)=>Math.hypot(x[0]-y[0],x[2]-y[2]);
  const atHeight=(trace,h)=>{
    for(let i=1;i<trace.length;i++){
      const from=trace[i-1].coordinate,to=trace[i].coordinate;
      if(to[1]<=h&&h<from[1])return lerp(from,to,(from[1]-h)/(from[1]-to[1]));
    }
    return null;
  };
  let maxEqualHeightSeparationM=0;
  for(const h of [90,100,125,150,175,200,250,300,400,600,800,1000,2000,5000,10000,22000]){
    const p=atHeight(a,h),q=atHeight(b,h);
    if(p&&q)maxEqualHeightSeparationM=Math.max(maxEqualHeightSeparationM,lateral(p,q));
  }
  const endDifferenceM=lateral(a.at(-1).coordinate,b.at(-1).coordinate);
  if(Math.max(endDifferenceM,maxEqualHeightSeparationM)<minSeparationM)
    throw Error('manual tracks have no meaningful physical separation');
  return {one,two,startDifferenceM,endDifferenceM,maxEqualHeightSeparationM};
}

export const MANUAL_LIMITS=Object.freeze({dt:MAX_DT,step:SUBSTEP,clearance:MIN_H,ceiling:MAX_H,boundary:MAX_LOCAL,phases:PHASES});

