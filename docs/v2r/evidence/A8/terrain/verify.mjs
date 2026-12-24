import assert from 'node:assert/strict';
import {sampleTerrain,shore,anchorXZ,makeSurfaceData,R,coastKnots,texturePixels} from './terrain.mjs';
import {planetPoint,planetLocal,tangentAt} from '../runtime/world.mjs';
const near=(a,b,eps=1e-6)=>assert.ok(Math.abs(a-b)<=eps, a+' != '+b);
const dist=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]));
const anchorHeights={};for(const [k,[x,z]] of Object.entries(anchorXZ)){let h=sampleTerrain(x,z).height;anchorHeights[k]=h;assert(!sampleTerrain(x,z).water);let p=planetLocal(planetPoint(x,h,z));near(p[0],x);near(p[1],h);near(p[2],z)}
for(const k of ['podium','eastTerrace','foldleaf'])near(anchorHeights[k],0);
near(anchorHeights.tideIslet,7);assert(anchorHeights.forkSaddle>150);
for(const [e,s] of coastKnots.filter(([e])=>Math.abs(e)<1100)){near(shore(e),s);near(sampleTerrain(e,s).height,0);assert(sampleTerrain(e,s+1).water);assert(!sampleTerrain(e,s-1).water)}
for(const r of [1450,7950])for(let k=0;k<64;k++){const a=k*Math.PI/32;const q=[-.001,.001].map(d=>sampleTerrain((r+d)*Math.cos(a),(r+d)*Math.sin(a)).height);assert(Math.abs(q[1]-q[0])<.04)}
let biomes=new Set(),maxCivicSlope=0,heights=[Infinity,-Infinity];
for(let j=0;j<91;j++)for(let k=0;k<120;k++){const r=R*Math.PI*j/90,a=Math.PI*k/60, q=sampleTerrain(r*Math.cos(a),r*Math.sin(a));biomes.add(q.biome);heights=[Math.min(heights[0],q.height),Math.max(heights[1],q.height)];}
for(let e=-200;e<=200;e+=10)for(let s=-200;s<=140;s+=10){let h=sampleTerrain(e,s).height;maxCivicSlope=Math.max(maxCivicSlope,Math.abs(sampleTerrain(e+1,s).height-h),Math.abs(sampleTerrain(e,s+1).height-h))}
for(const biome of ['deep-ocean','montane-forest','alpine-rock','inland-meadow','ice-cap'])assert(biomes.has(biome));
near(maxCivicSlope,0);const mesh=makeSurfaceData(planetPoint);const edges=new Map();
const analyses={};for(const [name,g] of Object.entries({land:mesh.land,ocean:mesh.ocean})){const n=g.positions.length/3;let badNormals=0,degenerate=0;
 for(let i=0;i<g.indices.length;i+=3){const ids=g.indices.slice(i,i+3);assert(ids.every(x=>x>=0&&x<n));let [a,b,c]=ids.map(i=>g.positions.slice(i*3,i*3+3));
 const u=b.map((v,j)=>v-a[j]),v=c.map((w,j)=>w-a[j]),N=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];
 if(Math.hypot(...N)<1e-9)degenerate++;if(N[0]*a[0]+N[1]*(a[1]+R)+N[2]*a[2]<=0)badNormals++;
 if(name==='land')for(let j=0;j<3;j++){const x=ids[j],y=ids[(j+1)%3],key=Math.min(x,y)*n+Math.max(x,y);edges.set(key,(edges.get(key)||0)+1)}
 }const badEdges=name==='land'?[...edges.values()].filter(c=>c!==2).length:null;
 assert.equal(degenerate,0);assert.equal(badNormals,0);if(name==='land')assert.equal(badEdges,0);
 analyses[name]={vertices:n,triangles:g.indices.length/3,degenerate,badNormals,badEdges};}
function meshAltitude(sheet,e,s){
 const P=planetPoint(e,0,s),axes=tangentAt(e,s),pick=(p,t)=>p[0]*t[0]+p[1]*t[1]+p[2]*t[2],g=sheet;
 const coords=new Float64Array(g.positions.length);for(let i=0;i<coords.length;i+=3){const p=[g.positions[i]-P[0],g.positions[i+1]-P[1],g.positions[i+2]-P[2]];coords[i]=pick(p,axes.east);coords[i+1]=pick(p,axes.south);coords[i+2]=pick(p,axes.up)}
 let best=-Infinity;for(let i=0;i<g.indices.length;i+=3){const [a,b,c]=[3*g.indices[i],3*g.indices[i+1],3*g.indices[i+2]],x=coords[a],z=coords[a+1],dx=coords[b]-x,dz=coords[b+1]-z,ex=coords[c]-x,ez=coords[c+1]-z,det=dx*ez-dz*ex;if(Math.abs(det)<1e-11)continue;
 const u=(-x*ez+z*ex)/det,v=(-dx*z+dz*x)/det;if(u< -1e-8||v< -1e-8||u+v>1+1e-8)continue;
 best=Math.max(best,coords[a+2]*(1-u-v)+coords[b+2]*u+coords[c+2]*v)}
 return best}
const actualMeshErrors={};for(const [k,[x,z]] of Object.entries(anchorXZ)){const a=meshAltitude(mesh.land,x,z);actualMeshErrors[k]=+(a-anchorHeights[k]).toFixed(4)}
for(const k of ['podium','eastTerrace','foldleaf'])assert(Math.abs(actualMeshErrors[k])<.002);
assert(Math.abs(actualMeshErrors.tideIslet)<1.1);assert(Math.abs(actualMeshErrors.forkSaddle)<10);
for(const [x,z] of [[0,0],[225,-75],[100,50],[308,464]])assert(meshAltitude(mesh.ocean,x,z)<-1000,'no ocean drawn on terrace/land/islet');
assert(Math.abs(meshAltitude(mesh.ocean,0,550))<.01,'water in harbour');
const opposite=Array.from({length:16},(_,k)=>sampleTerrain(Math.PI*R*Math.cos(k),Math.PI*R*Math.sin(k)).height);assert(Math.max(...opposite)-Math.min(...opposite)<1e-6);
const textureVerification={};for(const type of ['land','water']){
 const {a,n}=texturePixels(type),again=texturePixels(type);assert.deepEqual(a,again.a);assert.deepEqual(n,again.n);
 let low=255,high=0,normalMin=255,normalMax=0;let normError=0,wrapDelta=0,ordinaryDelta=0;
 for(let i=0;i<a.length;i+=4){low=Math.min(low,a[i]);high=Math.max(high,a[i]);normalMin=Math.min(normalMin,n[i]);normalMax=Math.max(normalMax,n[i]);normError=Math.max(normError,Math.abs(Math.hypot(...[0,1,2].map(k=>n[i+k]/127.5-1))-1));assert.equal(a[i+3],255);assert.equal(n[i+3],255)}
 for(let j=0;j<256;j++){wrapDelta+=Math.abs(a[j*1024]-a[j*1024+1020]);ordinaryDelta+=Math.abs(a[j*1024+4]-a[j*1024]);}
 assert(high-low>20);assert(normalMax-normalMin>50);assert(normError<.015);assert(wrapDelta<=ordinaryDelta*3+64);
 textureVerification[type]={textureSidePx:256,albedoValueRange:[low,high],normalXRange:[normalMin,normalMax],maxQuantizedNormalLengthError:normError,horizontalEdgeDeltaRatio:wrapDelta/ordinaryDelta};
}
console.log(JSON.stringify({version:2,textureVerification,actualMeshErrors,anchorHeights,coastKnotsChecked:coastKnots.filter(([e])=>Math.abs(e)<1100).length,biomes:[...biomes].sort(),surveyedHeightRangeM:heights,maxCivicSlope,analyses},null,2));


