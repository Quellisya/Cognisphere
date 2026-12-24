import assert from 'node:assert/strict';
import {createAtmosphere} from './atmosphere.mjs';
import {expPoint,cloudBanks,localCloudDensity,wetness,profile} from './climate.mjs';
const banks=cloudBanks(),R=36000,C=[0,-R,0];
for(const [e,h,s] of [[0,0,0],[80,688,900],[12000,700,5000],[-65000,0,24000]]){const [x,y,z]=expPoint(e,h,s,R,C);assert.ok(Math.abs(Math.hypot(x,y+R,z)-(R+h))<1e-6)}
assert.equal(profile({weather:'after-rain'}).rain,0);assert.equal(profile({weather:'rain',precipitation:.75}).rain,.75);assert.equal(wetness(.9,'exposed'),.9);assert.ok(wetness(.9,'sheltered')<.2);assert.equal(wetness(.1,'water'),1);
const crossing=[[-470,985,1470,12.8],[-410,730,1150,14.15],[-390,465,960,15.5]].map(q=>localCloudDensity(...q,banks));assert.ok(crossing[0]<.1&&crossing[1]>.74&&crossing[2]<.14);assert.deepEqual(banks,cloudBanks());
const e={elapsed:13,altitude:20,camera:{far:200000},world:[0,20,0],local:[0,20,0],sunDirection:[.6,.8,0],nightFraction:0,environment:{elapsedSec:13,weather:'rain',wind:[2,1],precipitation:.75,wetness:.97,cloudCover:.82}};
for(const path of ['../runtime/vendor/three.r187.js','../../A6/three-webgpu/vendor/three-webgpu.r187.mjs']){
 const T=await import(path),scene=new T.Scene(),a=createAtmosphere(T,{scene,RADIUS:R,CENTER:C});scene.add(a.root);assert.equal(a.root.children.length,4);a.update(e);const rain=a.root.children[3],coords=rain.geometry.attributes.position;assert.equal(rain.visible,true);assert.equal(rain.geometry.drawRange.count,450);const p=Array.from(coords.array);a.update({...e,elapsed:14});assert.deepEqual(Array.from(coords.array),p);
 a.update({...e,environment:{...e.environment,elapsedSec:13.4}});assert.notDeepEqual(Array.from(coords.array),p);a.setRoofHeightQuery(()=>240);a.update(e);for(let i=0;i<rain.geometry.drawRange.count*3;i+=6)assert.deepEqual(Array.from(coords.array.slice(i,i+3)),Array.from(coords.array.slice(i+3,i+6)));
 a.update({...e,environment:{...e.environment,weather:'after-rain',precipitation:0}});assert.equal(rain.visible,false);const first=a.root.children[1];a.update({...e,environment:{...e.environment,elapsedSec:20}});assert.notEqual(first.rotation.x,0);for(const obj of a.root.children)assert.ok(Array.from(obj.geometry.attributes.position.array).every(Number.isFinite));
 a.dispose();assert.equal(scene.children.length,0);console.log('CPU (no GPU/browser):',path,'r'+T.REVISION,'OK');
}
console.log('Cloud corridor sampling:',crossing);

