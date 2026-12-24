import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createFlight,makeTrace,projectPoint,sampleDescent,sampleEcology,FLIGHT_CHECKPOINTS,ECO_CHECKPOINTS,ROUTE_DURATIONS}
 from './flight.mjs';
import {CENTER,RADIUS,planetLocal,planetPoint} from '../runtime/world.mjs';
import {sampleTerrain, anchorXZ} from '../terrain/terrain.mjs';
import {createCity} from '../city/city.mjs';
import * as THREE from '../runtime/vendor/three.r187.js';

const sub=(a,b)=>a.map((x,i)=>x-b[i]);
const norm=x=>Math.hypot(...x);
const dot=(a,b)=>a.reduce((v,x,i)=>v+x*b[i],0);
const scale=(a,s)=>a.map(x=>x*s);
const close=(a,b,t=1e-7)=>Math.abs(a-b)<t;
const equalVector=(a,b,t=1e-7)=>norm(sub(a,b))<t;
const RAD=Math.PI/180;
const wall={id:'low-flight-negative-control',minX:-180,maxX:-70,minZ:310,maxZ:325,yTop:100};
const frozenOrbit=sampleDescent(0);
const delay=(f,frames,command={},dt=1/60)=>{let p;for(let i=0;i<frames;i++)p=f.step(dt,command);return p;};

function routeMetrics(trace){
 let maxInverse=0,maxStep=0,largestOrientationDeg=0,minY=Infinity;
 for(let j=0;j<trace.length;j++){
  const p=trace[j];
  maxInverse=Math.max(maxInverse,norm(sub(planetLocal(p.position),p.coordinate)));
  minY=Math.min(minY,p.clearance);
  if(j){
   const last=trace[j-1];
   maxStep=Math.max(maxStep,norm(sub(p.position,last.position)));
   largestOrientationDeg=Math.max(largestOrientationDeg,Math.acos(Math.max(-1,Math.min(1,dot(last.forward,p.forward))))/RAD);
  }
 }
 return {samples:trace.length,maxInverseErrorM:maxInverse,maxStepM:maxStep,maxHeadingDirectionDeltaDeg:largestOrientationDeg,
  minClearanceM:minY,biomes:[...new Set(trace.map(p=>p.biome))],transitionSerials:[...new Set(trace.map(p=>p.transitionSerial))]};
}

function aboveTerrainBetween(eye, destination) {
 for(let i=1;i<128;i++){
  const v=i/128,[e,h,s]=planetLocal(eye.map((x,j)=>x+v*(destination[j]-x)));
  assert.ok(h>Math.max(0,sampleTerrain(e,s).height),'line hit terrain at '+[e,h,s]);
 }
}

test('fixed world station framing, geodetic round-trip and right-handed optical frame',()=>{
 const point=planetPoint(0,55,0);
 assert.deepEqual(planetPoint(0,-RADIUS,0),CENTER);
 for(const {id,time} of FLIGHT_CHECKPOINTS){
  const p=sampleDescent(time);
  assert.ok(equalVector(planetLocal(p.position),p.coordinate),id);
  assert.equal(p.planetId,'P-ML-01');
  for(const v of [p.forward,p.right,p.up,p.radialUp])assert.ok(close(norm(v),1),id);
  assert.ok(close(dot(p.forward,p.up),0)&&close(dot(p.right,p.up),0),id);
  const view=projectPoint(p,point,{fovDeg:id==='V03'?55:46,aspect:1.6});
  assert.ok(view.framed,id+' same anchor behind/outside: '+JSON.stringify(view));
  aboveTerrainBetween(p.position,point);
 }
 const orbitCenterOffset=Math.acos(dot(frozenOrbit.forward,scale(frozenOrbit.radialUp,-1)));
 const planetRadiusAngle=Math.asin(RADIUS/norm(sub(frozenOrbit.position,CENTER)));
 assert.ok(orbitCenterOffset+planetRadiusAngle<27.5*RAD);
 assert.equal(sampleDescent(FLIGHT_CHECKPOINTS.find(e=>e.id==='V04').time).phase,'cloud');
});

test('authored camera track is C1 through geographic and atmosphere checkpoints',()=>{
 const ts=[0,2.3,5.1,8.4,11.4,12.8,14.15,15.5,17.6,19.5,21.8], eps=.0001;
 for(const time of ts.slice(1,-1)){
  const a=sampleDescent(time-eps),b=sampleDescent(time),c=sampleDescent(time+eps);
  assert.ok(norm(sub(sub(c.position,b.position),sub(b.position,a.position)))/eps<5,time+' position derivative');
  assert.ok(norm(sub(sub(c.forward,b.forward),sub(b.forward,a.forward)))/eps<.0003,time+' rotation derivative');
 }
 assert.ok(norm(sub(sampleDescent(eps).position,sampleDescent(0).position))/eps<2);
 assert.ok(norm(sub(sampleDescent(21.8).position,sampleDescent(21.8-eps).position))/eps<2);
 for(let t=0;t<21.8;t+=.017)assert.ok(sampleDescent(t+.017).altitude<=sampleDescent(t).altitude+1e-8);
});

test('manual yaw/strafe/rise works at orbit; takeover and pause do not jump',()=>{
 const f=createFlight({sampleTerrain});
 const before=f.getPose();
 const input={strafe:1,rise:-1,yaw:.006};
 const after=delay(f,25,input);
 assert.ok(norm(sub(after.position,before.position))>600);
 assert.ok(after.altitude<before.altitude);
 assert.ok(Math.abs(after.headingDeg-before.headingDeg)>6);
 assert.equal(after.transitionSerial,0);
 f.setPreset('orbit');f.startTour();const inCloud=delay(f,846);
 assert.equal(inCloud.phase,'cloud'); assert.equal(inCloud.mode,'tour');
 f.pause();const still=delay(f,90,{forward:1,rise:1,yaw:1});
 assert.deepEqual(inCloud.position,still.position);assert.equal(inCloud.routeSeconds,still.routeSeconds);
 f.resume();const takeover=f.step(1/60,{yaw:.035,forward:1});
 assert.equal(takeover.mode,'manual');assert.equal(takeover.routeSeconds,inCloud.routeSeconds);
 assert.equal(takeover.transitionSerial,inCloud.transitionSerial);
 assert.ok(norm(sub(takeover.position,inCloud.position))<2);
 assert.ok(norm(sub(takeover.forward,inCloud.forward))>.01);
});

test('swept local footprint collision prevents tunnelling and descent into sea',()=>{
 const f=createFlight({initialPreset:'V06',obstacles:[wall]});f.step(0,{yaw:-f.getPose().headingDeg*RAD});
 const hit=delay(f,180,{forward:1,fast:true});
 assert.equal(hit.blockedBy,wall.id);
 assert.ok(hit.coordinate[2]>=327-1e-4&&hit.coordinate[2]<=327.015,JSON.stringify(hit.coordinate));
 assert.ok(close(hit.altitude,66));
 const climb=delay(f,150,{rise:1});
 assert.ok(climb.altitude>105);
 const above=delay(f,130,{forward:1});
 assert.ok(above.coordinate[2]<304);assert.ok(above.altitude>104);
 const g=createFlight({initialPreset:'V06'});
 const floor=delay(g,280,{rise:-1,fast:true});
 assert.ok(floor.altitude>=4-1e-6&&floor.altitude<4.1);
 assert.ok(floor.clearance>=4-1e-6);
});

test('guided flights stop at obstruction, never auto-reposition; rejoin is a continuous movement',()=>{
 const f=createFlight({sampleTerrain,initialPreset:'V06'});
 const old=f.getPose(),main=f.startTour();
 assert.equal(main.mode,'joining');assert.deepEqual(old.position,main.position);assert.equal(main.transitionSerial,old.transitionSerial);
 assert.ok(norm(sub(f.step(1/120).position,old.position))<2);
 const arrived=delay(f,2200);assert.equal(arrived.routeComplete,true);assert.equal(arrived.routeId,'descent');
 assert.equal(arrived.transitionSerial,0);assert.deepEqual(arrived.coordinate,[-115,66,365]);
 const g=createFlight({sampleTerrain});
 const a=g.startEcoTour();assert.deepEqual(a.position,g.getPose().position);assert.equal(a.mode,'joining');
 const b=delay(g,1800);assert.equal(b.routeComplete,true);assert.equal(b.routeId,'ecology');assert.equal(b.transitionSerial,0);
 const trace=makeTrace({sampleTerrain,obstacles:[{id:'blocked-route',minX:-370,maxX:-338,minZ:785,maxZ:808,yTop:300}]});
 assert.equal(trace.at(-1).blockedBy,'blocked-route');assert.equal(trace.at(-1).routeComplete,false);
});

test('same live city collision set verifies both complete flights, multi-biome and shared landmark',async()=>{
 const bitmap=globalThis.createImageBitmap, savedSelf=globalThis.self;
 globalThis.self=globalThis;
 globalThis.createImageBitmap=async blob=>{
  const b=new DataView(await blob.arrayBuffer());
  return {width:b.byteLength>=24&&b.getUint32(0)===0x89504e47?b.getUint32(16):256,
   height:b.byteLength>=24&&b.getUint32(0)===0x89504e47?b.getUint32(20):256,close(){}};
 };
 let city;
 try{
  city=await createCity({THREE,loadGLB:async url=>{
   const buf=readFileSync(new URL(url)),bytes=buf.buffer.slice(buf.byteOffset,buf.byteOffset+buf.byteLength);
   return await new THREE.GLTFLoader().parseAsync(bytes,'');
  }});
  assert.ok(city.collisionBoxes.length>=50);
  const observations={kind:'CPU replay only; no framebuffer or timing claims',cityCollisionBoxes:city.collisionBoxes.length};
  for(const [route,end] of [['descent',[-115,66,365]],['ecology',[90,440,-640]]]){
   const params={route,hz:60,sampleTerrain,obstacles:city.collisionBoxes};
   const a=makeTrace(params),b=makeTrace(params);assert.deepEqual(a,b);
   assert.equal(a.at(-1).routeComplete,true,JSON.stringify(a.at(-1)));
   assert.equal(a.at(-1).routeSeconds,ROUTE_DURATIONS[route]);assert.deepEqual(a.at(-1).coordinate,end);
   assert.ok(a.every(x=>!x.blockedBy&&x.clearance>4&&x.planetId==='P-ML-01'));
   observations[route]=routeMetrics(a);
   assert.ok(observations[route].maxInverseErrorM<1e-7&&observations[route].maxHeadingDirectionDeltaDeg<1);
   assert.deepEqual(observations[route].transitionSerials,[0]);
  }
  assert.ok(observations.descent.maxStepM<200);
  assert.ok(observations.ecology.maxStepM<5);
  assert.ok(observations.ecology.biomes.length>=6);
  const landmark=city.anchors.landmark, local=anchorXZ.podium;
  assert.ok(close(landmark[0],local[0])&&close(landmark[2],local[1]));
  for(const key of ECO_CHECKPOINTS){
   const [e,h,s]=sampleEcology(key.time).coordinate;
   const types={coast:'deep-ocean',marsh:'salt-marsh',woodland:'montane-forest',ridge:'alpine-rock',inland:'inland-meadow'};
   assert.equal(sampleTerrain(e,s).biome,types[key.id],key.id);
  }
  console.log(JSON.stringify(observations));
 }finally{city?.dispose();globalThis.createImageBitmap=bitmap;globalThis.self=savedSelf;}
});
