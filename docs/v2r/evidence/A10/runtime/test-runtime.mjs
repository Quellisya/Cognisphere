import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from '../../A6/three-webgpu/vendor/three-webgpu.r187.mjs';
import {createSyntheticPreview,planetPoint,CENTER,RADIUS} from './planet-scene.mjs';
import {cameraState,setCamera,blendCamera,bridgePlanet,maxNdcError} from './transitions.mjs';

test('shared physical ground and chart sphere match at four real sampled anchors',()=>{
 const world=new T.PerspectiveCamera(56,1.6,14.72,288000);
 world.position.fromArray(planetPoint(-125,46000,215));world.up.set(0,0,-1);
 world.lookAt(...planetPoint(-100,50,140));world.updateMatrixWorld();
 const p={center:[13.6,.32,6.5],radius:2.45,quaternion:[0,0,0,1]};
 const chart=new T.PerspectiveCamera(56,1.6,.001,19);
 setCamera(chart,bridgePlanet(T,p,cameraState(world),CENTER,RADIUS));
 const candidates=[[0,0,0],[225,8,-75],[165,6,-75],[-125,10,215]].map(v=>planetPoint(...v));
 assert.ok(maxNdcError(T,world,chart,candidates,v=>v.map((x,i)=>p.center[i]+(x-CENTER[i])*p.radius/RADIUS))<1e-10);
});
test('atlas approach interpolates real camera positions, never cuts through spherical center',()=>{
 const c=new T.PerspectiveCamera(56,1.6,.2,950),p=[13.6,.32,6.5];
 c.position.set(22,22,40);c.lookAt(...p);c.updateMatrixWorld();const from=cameraState(c);
 c.position.set(13.6,5.9,6.52);c.lookAt(...p);c.updateMatrixWorld();const to=cameraState(c);
 for(let i=0;i<=100;i++){
  blendCamera(T,c,from,to,i/100,p);
  assert.ok(c.position.distanceTo(new T.Vector3(...p))>=5.5);
  assert.ok(c.position.toArray().every(Number.isFinite));
 }
 const end=cameraState(c);assert.ok(Math.hypot(...end.position.map((x,i)=>x-to.position[i]))<1e-11);assert.ok(Math.abs(end.far-to.far)<1e-9);assert.deepEqual(end.quaternion,to.quaternion);
});
test('A9 adapter constructs verified sandbox projections without opening workspace',()=>{
 const a=createSyntheticPreview(),b=createSyntheticPreview();
 assert.deepEqual(a,b);
 for(const k of ['P-ML-01|E17','P-ML-01|matrix']){
  const x=a.growth.plots.find(p=>p.siteId===k);assert.ok(x&&x.mastery>=70&&x.phase>=3);
 }
 const no=a.growth.plots.find(p=>p.siteId==='P-GENERIC-A9|E17');assert.equal(no.mastery,null);assert.equal(no.phase,1);
});
