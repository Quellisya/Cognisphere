import assert from 'node:assert/strict';
import {makeVisualPlan,createVisualLayer,createOrbitBackdrop} from './visual.mjs';
import * as T from '../../A8/runtime/vendor/three.r187.js';
import {planCity,sites} from '../../A8/city/layout.mjs';
const p=makeVisualPlan();assert.deepEqual(p,makeVisualPlan());assert.equal(planCity().lots.length,59);
for(const v of p){for(const k of ['x','y','z','sx','sy','sz','rot'])assert(Number.isFinite(v[k]));for(const a of Object.values(sites))assert(!(Math.abs(v.x-a.x)<a.w/2+Math.max(v.sx,v.sz)/2+1&&Math.abs(v.z-a.z)<a.d/2+Math.max(v.sx,v.sz)/2+1));}
const parent=new T.Group(),city=createVisualLayer(T,{parent}),back=createOrbitBackdrop(T,{parent});assert.equal(parent.children.length,2);assert.equal(city.root.children.length,3);
city.update({distance:3000});assert(!city.root.visible);city.update({distance:1000});assert(city.root.visible);back.update({strength:0});assert(!back.root.visible);
console.log(JSON.stringify({instances:p.length,geometries:2,cityBatches:3,skyPoints:440,skyBatches:1,types:Object.fromEntries([...new Set(p.map(v=>v.kind))].map(k=>[k,p.filter(v=>v.kind===k).length]))},null,2));city.dispose();back.dispose();assert.equal(parent.children.length,0);