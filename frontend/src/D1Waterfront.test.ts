import {describe,it,expect} from 'vitest'
import {waterfrontPlan} from './D1Waterfront'
import {townPlan} from './D1Town'
import {makeFlightTerrain} from './V2RFlightTerrain'
import * as T from 'three'
import {plotNormal,makeKnowledgeLandscape} from './V2RKnowledgeLandscape'
import type {C4VisualType} from './C4DomainClient'
describe('actual river crossings',()=>{
 it('does not invent a bridge when the world has no water',()=>{
  const pieces=townPlan('temperate-coast',0,0,()=>false)
  expect(waterfrontPlan('temperate-coast',pieces,()=>({water:false,waterSurface:0,waterDepth:0,height:30}),()=>false)).toBeUndefined()
 })
 it('real landscape exposes only a public waterfront and renders instanced mesh; no invented knowledge or legacy bridge',()=>{
  const f='temperate-coast',real=makeFlightTerrain('empty-typed',{version:1,visualType:f,seed:19})
  const lake=makeKnowledgeLandscape('empty-typed',[],real.collisionHeight,f,n=>!real.sampler(n).water,real.meshGroundHeight,new T.Vector3(0,82000,0),real.sampler)
  const b=lake.waterfrontBounds();expect(b).toBeDefined()
  const normal=plotNormal(b!.x,b!.z),center=new T.Vector3(...normal).multiplyScalar(36000+real.meshGroundHeight(normal)+60)
  lake.update(center,true);const group=lake.root.getObjectByName('public-waterfront:'+f)!
  expect(group.userData.bridge.span).toBe(b!.span);expect(group.userData.decorativeOnly).toBe(true)
  expect(group.children.every(n=>n instanceof T.InstancedMesh&&n.count>0)).toBe(true)
  expect(lake.targets()).toHaveLength(0)
  lake.update(new T.Vector3(0,82000,0),true);expect(lake.root.getObjectByName('public-waterfront:'+f)).toBeUndefined()
  const old=makeKnowledgeLandscape('legacy',[],()=>0);expect(old.waterfrontBounds()).toBeUndefined();old.dispose()
  lake.dispose();real.dispose()
 })
 it('anonymous historic outside plots remain dry and are protected from actual public geometry or safe bridge suppression',()=>{
  const points:Record<string,[number,number]>={'temperate-coast':[460,60],'rocky-highland':[448,10],'wetland-archipelago':[416,-30]}
  for(const f of ['temperate-coast','rocky-highland','wetland-archipelago'] as C4VisualType[]){
   const [x,z]=points[f],protection=[{x,z},{x:0,z:35}]
   const real=makeFlightTerrain('planet1',{version:1,visualType:f,seed:87},protection)
   const sample=(a:number,b:number)=>{const n=plotNormal(a,b);return {...real.sampler(n),height:real.meshGroundHeight(n)}}
   for(const old of protection)for(const [dx,dz] of [[0,0],[-12,-12],[12,12],[-12,12],[12,-12]])expect(sample(old.x+dx,old.z+dz).water).toBe(false)
   const lake=makeKnowledgeLandscape('planet1',[],real.collisionHeight,f,n=>!real.sampler(n).water,real.meshGroundHeight,new T.Vector3(0,82000,0),real.sampler,protection)
   const b=lake.waterfrontBounds();expect(lake.targets()).toHaveLength(0)
   // Optional bridge may be suppressed. Actual geometry never writes through
   // the dry historic preserve and never creates a second town anchor.
   if(b){
    expect(sample(...b.west).water).toBe(false);expect(sample(...b.east).water).toBe(false);expect(sample(b.x,b.z).water).toBe(true)
    const normal=plotNormal(b.x,b.z),cam=new T.Vector3(...normal).multiplyScalar(36000+real.meshGroundHeight(normal)+60)
    lake.update(cam,true)
   }else lake.update(new T.Vector3(0,36380,0),true)
   lake.root.updateMatrixWorld(true)
   const groups=lake.root.getObjectByName('district-streets')!.children
   expect(groups.filter(g=>g.name.startsWith('public-settlement:')).map(g=>g.name)).toEqual(['public-settlement:0:0'])
   const m=new T.Matrix4()
   for(const g of groups)for(const o of g.children){if(!(o instanceof T.InstancedMesh))continue
    for(let i=0;i<o.count;i++){
     o.getMatrixAt(i,m);m.premultiply(o.matrixWorld)
     const center=new T.Vector3().setFromMatrixPosition(m).normalize(),l=Math.hypot(center.x,center.z)
     const d=Math.acos(Math.max(-1,Math.min(1,center.y)))*36000
     const cx=l?center.x/l*d:0,cz=l?center.z/l*d:0
     for(const old of protection)expect(Math.abs(cx-old.x)>=11.9||Math.abs(cz-old.z)>=11.9).toBe(true)
    }
   }
   console.log('R07 anonymous preserved',f,b?{bridge:b.span,center:[b.x,b.z]}:'safe no bridge')
   lake.dispose();real.dispose()
  }
 })
 it('on three real planetary families bridges straddle actual water while all public structures avoid durable knowledge lots',()=>{
  for(const family of ['temperate-coast','rocky-highland','wetland-archipelago'] as C4VisualType[]){
   const real=makeFlightTerrain('planet1',{version:1,visualType:family,seed:87})
   const sample=(x:number,z:number)=>{const n=plotNormal(x,z);return {...real.sampler(n),height:real.meshGroundHeight(n)}}
   const reserved=(x:number,z:number,r:number)=>Math.abs(x)<72+r&&z>-148-r&&z<-52+r
   const plan=townPlan(family,0,0,reserved)
   const water=waterfrontPlan(family,plan,sample,reserved)
   console.log('actual waterfront',family,water?.bridge&&{west:water.bridge.west,east:water.bridge.east,span:water.bridge.span,waterId:water.bridge.waterId,route:water.bridge.route.length})
   expect(water).toBeDefined()
   const b=water!.bridge
   expect(sample(...b.west).water).toBe(false);expect(sample(...b.east).water).toBe(false)
   expect(sample((b.west[0]+b.east[0])/2,b.west[1]).water).toBe(true)
   expect(b.route.length).toBeGreaterThan(8)
   expect(b.route[0]).toEqual(b.start);expect(b.route.at(-1)).toEqual(b.west)
   // Every physical connector sample is on actual land; each deck segment
   // is at the planned absolute height, not at an arbitrary local surface.
   for(let i=1;i<b.route.length;i++){const a=b.route[i-1],c=b.route[i]
    for(let j=0;j<=5;j++)expect(sample(a[0]+(c[0]-a[0])*j/5,a[1]+(c[1]-a[1])*j/5).water).toBe(false)}
   const deckParts=water!.pieces.filter(p=>p.shape==='box'&&p.z===b.west[1]&&p.x>b.west[0]&&p.x<b.east[0]&&p.h===.38)
   expect(deckParts.length).toBeGreaterThan(12)
   for(const p of deckParts)expect(Math.abs(sample(p.x,p.z).height+p.y+.18-b.deck)).toBeLessThan(.002)
   expect(b.deck).toBeGreaterThan(b.surface+1);expect(b.span).toBeGreaterThan(40)
   expect(water!.pieces.every(p=>!reserved(p.x,p.z,Math.hypot(p.w,p.d)/2))).toBe(true)
   real.dispose()
  }
 })
})
