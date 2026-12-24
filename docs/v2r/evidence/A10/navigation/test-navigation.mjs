import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createNavigation,resolveDeepLink,createManualFlight,makeOrbitEntry,flightReceipt,verifyFlightTrace,verifyFlightPair}
 from './navigation.mjs';
import {RADIUS,CENTER,PLANET_ID,WORLD_ID,planetLocal,planetPoint} from '../../A8/runtime/world.mjs';
import {sampleTerrain} from '../../A8/terrain/terrain.mjs';
import {cloudBanks,localCloudDensity} from '../../A8/atmosphere/climate.mjs';
import {createCity} from '../../A8/city/city.mjs';
import * as T from '../../A8/runtime/vendor/three.r187.js';

const len=x=>Math.hypot(...x),sub=(a,b)=>a.map((x,i)=>x-b[i]);
const dot=(a,b)=>a.reduce((sum,x,i)=>sum+x*b[i],0);
const run=(f,frames,i={},dt=1/60)=>{let p=f.getPose();for(let k=0;k<frames;k++)p=f.step(dt,i);return p;};
const DEG=Math.PI/180;
const cloud=cloudBanks();
const CPU_ONLY='CPU intent playback; not browser capture, timing, or visual evidence';

async function realCityBoxes(){
 const oldSelf=globalThis.self,oldImage=globalThis.createImageBitmap;
 globalThis.self=globalThis;
 globalThis.createImageBitmap=async blob=>{
   const d=new DataView(await blob.arrayBuffer()),png=d.byteLength>=24&&d.getUint32(0)===0x89504e47;
   return {width:png?d.getUint32(16):256,height:png?d.getUint32(20):256,close(){}};
 };
 try{
   const city=await createCity({THREE:T,loadGLB:async url=>{
     const b=readFileSync(new URL(url));
     return new T.GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),'');
   }});
   return city.collisionBoxes;
 }finally{globalThis.self=oldSelf;globalThis.createImageBitmap=oldImage;}
}

function playSignedBranch(obstacles,side){
 const initialSnapshot=makeOrbitEntry({speedMultiplier:2.2});
 const f=createManualFlight({sampleTerrain,obstacles,initialSnapshot}),samples=[];
 const inspect=p=>{
   const [e,h,s]=p.coordinate,
     // Real deterministic cloud volumes; these are CPU samples, *not* pixels.
     insideCloud=localCloudDensity(e,h,s,p.elapsed,cloud);
   samples.push(flightReceipt(p,{insideCloud}));return p;
 };
 let p=inspect(f.getPose()),i=0;
 while(p.altitude>165&&i++<1000)p=inspect(f.step(1/60,{rise:-1,fast:true}));
 assert.ok(p.altitude<165&&p.altitude>145);
 f.setSpeedMultiplier(.72);
 for(let k=0;k<75;k++){
   p=inspect(f.step(1/60,k<8?{yaw:side*.055,pitch:.193,strafe:side,rise:-1}:{strafe:side,rise:-1}));
 }
 for(let k=0;k<110;k++)p=inspect(f.step(1/60,{forward:1}));
 assert.equal(p.phase,'low-city');assert.ok(p.clearance>=4);
 assert.equal(p.blockedBy,null);
 return {f,samples};
}

test('true P-ML-01 orbital optics, stable tangent metered world and manual-only API',()=>{
 const f=createManualFlight({sampleTerrain}),p=f.getPose();
 assert.equal(p.mode,'manual');assert.equal(p.worldId,WORLD_ID);assert.equal(p.planetId,PLANET_ID);
 assert.equal(p.phase,'orbit');assert.deepEqual(p.coordinate,[-125,46000,215]);
 assert.deepEqual(p.position,planetPoint(...p.coordinate));
 assert.ok(len(sub(planetLocal(p.position),p.coordinate))<1e-8);
 const offset=Math.acos(dot(p.forward,p.radialUp.map(x=>-x)));
 const apparentRadius=Math.asin(RADIUS/len(sub(p.position,CENTER)));
 assert.ok(offset+apparentRadius<27.5*DEG,'entire real globe falls in a 55° vertical view');
 assert.equal(f.setPreset,undefined);assert.equal(f.startTour,undefined);
 assert.deepEqual(run(f,40).position,p.position);
 assert.deepEqual(run(f,40).forward,p.forward);
 assert.throws(()=>makeOrbitEntry({altitude:100}),/invalid orbital/);
});

test('two physical courses cross actual A8 cloud and use the same loaded city collision kit',async()=>{
 const obstacles=await realCityBoxes();assert.ok(obstacles.length>=60);
 const left=playSignedBranch(obstacles,-1),right=playSignedBranch(obstacles,1),repeat=playSignedBranch(obstacles,-1);
 assert.deepEqual(left.samples,repeat.samples);
 const result=verifyFlightPair(left.samples,right.samples,{requireCloud:true,minSeparationM:35});
 assert.equal(result.startDifferenceM,0);
 assert.ok(result.endDifferenceM>80);
 assert.ok(result.one.maxObservedCloud>.55&&result.two.maxObservedCloud>.55);
 assert.deepEqual(result.two.phases,['orbit','entry','cloud','bay','low-city']);
 assert.ok(result.one.maxInverseErrorM<1e-7&&result.two.maxInverseErrorM<1e-7);
 assert.equal(result.one.transitionSerial,0);
 assert.throws(()=>verifyFlightPair(left.samples,left.samples),/no meaningful physical separation/);
 console.log(JSON.stringify({scope:CPU_ONLY,colliders:obstacles.length,routeCheck:result}));
});

test('actual physical ascent traverses same globe, not a Back snapshot restoration',()=>{
 const {f}=playSignedBranch([],1),p=f.getPose(),origin=f.snapshot();
 f.stop();f.setSpeedMultiplier(2.2);
 const obs=[flightReceipt(f.getPose())];
 let v=f.getPose(),j=0;
 while(v.altitude<22800&&j++<1600){v=f.step(1/60,{rise:1,fast:true});obs.push(flightReceipt(v));}
 assert.ok(v.altitude>=22500&&p.altitude<100);
 assert.equal(v.transitionSerial,p.transitionSerial);
 assert.deepEqual(verifyFlightTrace(obs).phases,['low-city','bay','cloud','entry','orbit']);
 // This verified local return is deliberately a *history restore*, not a flight sample.
 const restored=f.restore(origin,{hold:true});
 assert.deepEqual(restored.position,p.position);assert.deepEqual(restored.forward,p.forward);
 assert.equal(restored.transitionSerial,p.transitionSerial+1);
 assert.deepEqual(run(f,20).position,p.position,'no hidden inertia after restored view');
});

test('bounded integration, no tunnelling through thin collider, terrain and sea clearance',()=>{
 const seeded=createManualFlight().snapshot();
 Object.assign(seeded,{coordinate:[0,65,300],pitch:0});
 const blocker={id:'thin-square-wall',min:[-7,0,243.4],max:[7,85,243.41]};
 const f=createManualFlight({initialSnapshot:seeded,obstacles:[blocker]});
 f.setSpeedMultiplier(2.2);
 const start=f.getPose();
 const stalled=f.step(5000,{forward:1,fast:true});
 assert.ok(stalled.effectiveDt<=.1&&len(sub(stalled.position,start.position))<8,'long frame does not apply whole stall');
 const hit=run(f,180,{forward:1,fast:true});
 assert.equal(hit.blockedBy,blocker.id);assert.ok(hit.coordinate[2]>=245.41-1e-5&&hit.coordinate[2]<245.42);
 const above=run(f,230,{rise:1,fast:true});
 assert.ok(above.altitude>89);
 const pass=run(f,100,{forward:1,fast:true});
 assert.ok(pass.coordinate[2]<239&&!pass.blockedBy);
 const sea=createManualFlight({initialSnapshot:seeded});
 const floor=run(sea,400,{rise:-1,fast:true});
 assert.equal(floor.altitude,4);assert.equal(floor.clearance,4);
 const ridge=createManualFlight({initialSnapshot:seeded,sampleTerrain:()=>({height:37,biome:'inland-meadow'})});
 const grounded=run(ridge,400,{rise:-1,fast:true});
 assert.equal(grounded.biome,'inland-meadow');assert.ok(grounded.clearance>=4-1e-8&&grounded.altitude<41.001);
 assert.equal(grounded.blockedBy,'surface');
});

test('exact pose freeze, snapshot ownership, and unsafe restore is atomic',()=>{
 const f=createManualFlight({sampleTerrain});
 const a=run(f,30,{forward:.11,strafe:-.12,pitch:.017,yaw:.013,rise:-1});
 const raw=f.snapshot(),copy=structuredClone(raw),last=f.pause();
 for(let i=0;i<100;i++)assert.deepEqual(f.step(.1,{rise:1,yaw:1}),last);
 f.resume();run(f,60,{strafe:1,rise:1,pitch:.02});
 const p=f.restore(raw);
 for(const k of ['position','target','forward','up','right','radialUp','coordinate','headingDeg','pitchDeg'])assert.deepEqual(a[k],p[k]);
 assert.deepEqual(f.snapshot(),copy);
 raw.coordinate[0]=77777;assert.deepEqual(f.snapshot(),copy);
 const held=f.restore(copy,{hold:true});
 assert.equal(held.speedMps,0);assert.deepEqual(run(f,60).position,held.position);
 const badBefore=f.snapshot();assert.throws(()=>f.restore({...badBefore,planetId:'similar-but-wrong'}),/invalid flight snapshot/);
 assert.throws(()=>f.restore({...badBefore,coordinate:[0,4,-630]}, {hold:true}),/unsafe flight/);
 assert.deepEqual(f.snapshot(),badBefore);
});

test('trajectory verifier rejects resets, unreal velocity, and fake cloud labels',()=>{
 const {samples}=playSignedBranch([],1);
 const forged=structuredClone(samples);forged[200].transitionSerial=1;
 assert.throws(()=>verifyFlightTrace(forged),/violates manual/);
 const broken=structuredClone(samples);broken[200].position[0]+=20;
 assert.throws(()=>verifyFlightTrace(broken),/actual sphere/);
 const jump=structuredClone(samples);jump[2].coordinate[2]+=30000;jump[2].position=planetPoint(...jump[2].coordinate);
 assert.throws(()=>verifyFlightTrace(jump),/exceed speed/);
 const fake=samples.map(x=>({...x,insideCloud:0}));
 assert.throws(()=>verifyFlightTrace(fake,{requireDescent:true,requireCloud:true}),/without observing an actual cloud/);
});

const WORK='a10-isolated-fixture';
const view=(layer,entityId,camera,extra={})=>({layer,entityId,camera,projection:'map',...extra});
test('visited portal/history restores exact pan, projection, open editor and selected building',()=>{
 const start=view('universe','U-SIM',{offset:[.017,-.15],zoom:1.35,frame:'2.5D'},{focus:'G-AI',filters:{candidates:false}});
 const n=createNavigation({workspaceId:WORK,initial:start});
 assert.equal(n.back(),null);const root=n.current();
 start.camera.zoom=99;assert.equal(n.current().camera.zoom,1.35);
 n.enter(view('galaxy','G-AI',{position:[4,3,-7],orbit:.4}),{causeId:'pointer-open-galaxy'});
 n.replace({camera:{position:[-30,5,-17],orbit:1.9},projection:'network',focus:'P-ML-01'});
 const galaxy=n.current();
 const flight=createManualFlight({sampleTerrain,initialSnapshot:makeOrbitEntry()});
 n.enter(view('orbit',PLANET_ID,flight.snapshot()),{causeId:'pointer-open-planet'});
 const orbit=n.current();
 n.enter(view('surface',PLANET_ID,flight.snapshot()),{causeId:'take-flight-control'});
 n.replace({camera:flight.snapshot(),filters:{routeNumbers:true}});const exterior=n.current();
 const built=view('building','attention.building',flight.snapshot(),{projection:'tree',focus:{control:'open-knowledge',part:'west-door'},filters:{links:'formal'}});
 n.enter(built,{causeId:'surface-triangle-pick'});const beforeKnowledge=n.current();
 n.enter(view('knowledge','attention.building',{position:[2,3,4],fov:44}),{causeId:'clicked-explore-in-3d'});
 const holo=n.current();
 n.enter(view('reading','note.attention.01',{position:[.17,1,4]},{draft:{text:'合成未提交草稿',selection:[2,4],scrollTop:311}}),{causeId:'clicked-reading'});
 const editing=n.current();
 n.enter(view('note','note.matrix.01',null),{causeId:'stable-note-reference'});
 assert.deepEqual(n.back(),editing);assert.deepEqual(n.back(),holo);assert.deepEqual(n.back(),beforeKnowledge);
 assert.deepEqual(n.back(),exterior);assert.deepEqual(n.back(),orbit);assert.deepEqual(n.back(),galaxy);assert.deepEqual(n.back(),root);
 assert.equal(n.back(),null);assert.equal(n.describe().canBack,false);
 assert.ok(!JSON.stringify(n.historyReceipt()).includes('未提交草稿'));
});

test('same entity repeated visits are distinct; focus changes only presentation; Esc clears overlay first',()=>{
 const locations={'planet.p':[15,9,2],'building.b':[5,0,-3]},formal=[['building.b','building.c']];
 const bytes=JSON.stringify({locations,formal});
 const n=createNavigation({workspaceId:WORK,initial:view('surface','planet.p',{pos:[27,19,-26],fov:49},{filters:{study:false}})});
 const base=n.current(),baseVisit=n.describe().entryId;
 n.enter(view('focus','planet.p',{pos:[27,19,-26],fov:49},{filters:{study:true,numbers:[1,2]}}),{causeId:'enter-exam-focus'});
 assert.notEqual(n.describe().entryId,baseVisit);
 assert.equal(n.goTo('planet.p'),null,'an entity ID is not a visited breadcrumb');
 assert.throws(()=>n.replace({layer:'surface'}),/changing layer/);
 assert.throws(()=>n.replace({workspaceId:'other'}),/cross workspace/);
 assert.equal(n.replace({projection:'list'},{expectEntryId:baseVisit}),null,'stale async callback ignored');
 assert.equal(n.escape(()=>true).kind,'overlay');assert.equal(n.current().layer,'focus');
 n.replace({camera:{pos:[99,92,53],fov:49}});
 assert.deepEqual(n.escape(()=>false),{kind:'return',view:base});
 assert.equal(JSON.stringify({locations,formal}),bytes);
});

test('cold note respects stable exact ID, no invented origin, no stale redirect or workspace leak',()=>{
 const note={id:'note.only',workspaceId:WORK,visible:true,buildingId:'building.source',buildingAccess:true};
 const good=resolveDeepLink({workspaceId:WORK,noteId:'note.only',lookup:()=>note});
 assert.equal(good.status,'ready');assert.equal(good.navigation.current().entityId,note.id);
 assert.equal(good.navigation.describe().hasActualOrigin,false);assert.equal(good.navigation.back(),null);
 assert.equal(good.navigation.describe().coldStart,true);
 assert.equal(good.destinations[0].entityId,note.buildingId);
 // '所属建筑' is an explicit new destination, not a synthetic back target.
 good.navigation.enter(good.destinations[0],{causeId:'clicked-owned-building'});
 assert.equal(good.navigation.back().entityId,note.id);assert.equal(good.navigation.back(),null);
 for(const bad of [{...note,id:'note.similar'},{...note,workspaceId:'other'},{...note,deleted:true},{...note,visible:false}]){
   const v=resolveDeepLink({workspaceId:WORK,noteId:note.id,lookup:()=>bad});
   assert.equal(v.status,'unavailable');assert.equal(v.destinations.length,1);assert.equal(v.returnAvailable,false);
 }
});

