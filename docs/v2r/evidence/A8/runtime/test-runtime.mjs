import assert from 'node:assert/strict';
import {test} from 'node:test';
import * as T from './vendor/three.r187.js';
import * as G from '../../A6/three-webgpu/vendor/three-webgpu.r187.mjs';
import {worldAPI,RADIUS,CENTER,planetPoint,planetLocal,tangentAt,placeAt,vdot} from './world.mjs';
import {sampleTerrain,buildTerrain,anchorXZ} from '../terrain/terrain.mjs';
import {createLighting} from './lighting.mjs';
import {createFlight,FLIGHT_CHECKPOINTS,sampleDescent,makeTrace} from '../flight/flight.mjs';
import {createEnvironment,environmentStorageKey} from '../environment/environment.mjs';
import {createAtmosphere} from '../atmosphere/atmosphere.mjs';
const length=(a)=>Math.hypot(...a);
const dist=(a,b)=>length(a.map((v,i)=>v-b[i]));
test('shared exact metre / radial round trip and right-handed local frame at original sites',()=>{
  for(const [x,z] of [[0,0],...Object.values(anchorXZ),[24000,-31000],[-21003,71000]]){
    const h=sampleTerrain(x,z).height,w=planetPoint(x,h,z),inv=planetLocal(w);
    assert.ok(dist(inv,[x,h,z])<1e-7);
    assert.ok(Math.abs(dist(w,CENTER)-(RADIUS+h))<1e-8);
    const b=tangentAt(x,z);assert.ok(Math.abs(vdot(b.east,b.up))<1e-12);
    assert.ok(Math.abs(vdot(b.up,b.south))<1e-12);
    assert.ok(Math.abs(vdot(b.south,b.east))<1e-12);
    const o=placeAt(T,new T.Group(),x,h,z);
    assert.ok(dist(o.position.toArray(),w)<1e-10);
    assert.ok(dist(new T.Vector3(0,1,0).applyQuaternion(o.quaternion).toArray(),b.up)<1e-11);
  }
});
test('one persistent sphere and city anchor through entire virtual camera route',()=>{
  const s=buildTerrain(T,worldAPI), uuid=[s.group.uuid,s.bed.geometry.uuid,s.sea.geometry.uuid];
  const core=planetPoint(...s.landmarks.podium);
  const f=createFlight({sampleTerrain});f.startTour();
  const seen=new Set();
  for(let i=0;i<1320;i++){const p=f.step(1/60);seen.add(p.phase);assert.ok(p.clearance>0);assert.ok(dist(planetPoint(...s.landmarks.podium),core)<1e-12);}
  assert.deepEqual([s.group.uuid,s.bed.geometry.uuid,s.sea.geometry.uuid],uuid);
  assert.deepEqual([...seen],['orbit','entry','cloud','bay','low-city']);
  assert.ok(f.getPose().routeComplete);
});
test('same stable light direction and persistent atmosphere on WebGL and WebGPU facades',()=>{
  for(const E of [G,T]){
    const scene=new E.Scene(),camera=new E.PerspectiveCamera(46,1.6,.25,288000), renderer={toneMappingExposure:1};
    const atm=createAtmosphere(E,{scene,...worldAPI}),light=createLighting(E,scene,renderer);
    scene.add(atm.root);
    let t=10;const env=createEnvironment({storage:null,now:()=>t});
    env.apply('P-ML-01',{type:'preset',preset:'noon',biomeId:'civic-lowland'});
    const e=env.frame('P-ML-01','civic-lowland'),p=sampleDescent(14.15);
    camera.position.fromArray(p.position);light.update(e,p.coordinate,camera);
    atm.update({camera,local:p.coordinate,world:p.position,altitude:p.coordinate[1],environment:e,sunDirection:e.sunDirection,nightFraction:1-e.daylight});
    assert.deepEqual(light.describe().sunDirection,e.sunDirection);
    assert.ok(atm.describe().insideCloud>.1);
    assert.ok(light.describe().gradientVertices>2000);
    atm.dispose();
  }
});
