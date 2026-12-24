import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';import {readFile} from 'node:fs/promises';
import * as T from '../../A8/runtime/vendor/three.r187.js';
import {planCity,sites} from '../../A8/city/layout.mjs';import {sampleTerrain} from '../../A8/terrain/terrain.mjs';
import {createCivilization} from './civilization.mjs';import {sampleActors,waterClearance} from './motion.mjs';
const p=planCity();const obstacles=[...p.lots,...Object.values(sites)];let n=0;
for(let t=0;t<=310;t+=.5)for(const a of sampleActors({t,stage:4})){
 n++;if(a.role==='ship'){assert(waterClearance(a.x,a.z)>7);assert(sampleTerrain(a.x,a.z).water);continue;}
 if(a.role==='ferry'){assert(a.y>Math.max(0,...p.lots.filter(l=>Math.abs(a.x-l.x)<l.w/2+5&&Math.abs(a.z-l.z)<l.d/2+5).map(l=>sampleTerrain(l.x,l.z).height+l.h))+3);continue;}
 const edge=a.role==='resident'?.4:2.3;for(const l of obstacles)assert(Math.abs(a.x-l.x)>l.w/2+edge||Math.abs(a.z-l.z)>l.d/2+edge,JSON.stringify([a,l]));
 assert(!sampleTerrain(a.x,a.z).water);
}
const c=createCivilization({THREE:T});const config={cameraLocal:[-195,10,-115],timeSec:10,verifiedGrowthStage:4,environment:{scenicTimeSec:4}};
const a=c.update(config),b=c.update({...config,timeSec:340});assert.deepEqual(a,b);
const d=c.update({...config,environment:{scenicTimeSec:9}});for(let i=0;i<5;i++)assert.notDeepEqual(a.samples[i].local,d.samples[i].local);assert.notEqual(a.energyPulseX,d.energyPulseX);
const far=c.update({...config,cameraLocal:[4500,9900,8000]});assert(far.renderedInstances<a.renderedInstances);assert.equal(a.formalEntitiesCreated,0);
const plot={siteId:'E17',knowledgeId:'K',position:[225,-75],constructionStatus:'authorized',projects:[{id:'job',siteId:'E17',knowledgeId:'K',evidenceId:'src',status:'authorized',stageProgress:.45}]};
const scan=(p)=>c.update({...config,plots:[p]}).construction;
assert.equal(scan(plot).length,1);for(const patch of [{constructionStatus:'natural'},{constructionStatus:'pendingAudit'},{projects:[{...plot.projects[0],evidenceId:null}]},{projects:[{...plot.projects[0],knowledgeId:'other'}]}])assert.deepEqual(scan({...plot,...patch}),[]);
const z=scan({...plot,projects:[{...plot.projects[0],stageProgress:.75}]});assert.notDeepEqual(z[0].local,scan(plot)[0].local);
assert.deepEqual(sampleActors({seed:1}),sampleActors({seed:1}));assert.notDeepEqual(sampleActors({seed:1}),sampleActors({seed:2}));c.dispose();
const hashes={};for(const f of ['civilization.mjs','motion.mjs','PROMPT.md','verify.mjs'])hashes[f]=createHash('sha256').update(await readFile(new URL(f,import.meta.url))).digest('hex');
console.log(JSON.stringify({cpuOnly:true,sampleCount:n,near:a.renderedInstances,far:far.renderedInstances,actors:a.samples,authorized:z,hashes},null,2));