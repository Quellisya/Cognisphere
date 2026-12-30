import {test,expect} from 'vitest'
import * as T from 'three'
import {createOrbitalRails,createOrbitPlanetPreview,createTransferCraft,disposeC5Visuals} from './C5OrbitArt'
import {projectBodies,type SceneBody} from './V2RSceneModel'
const gal:SceneBody={id:'gal',name:'real',kind:'星系',parent:'',x:20,y:30,color:'#bbccff'}
const planet:SceneBody={id:'planet',name:'real',kind:'天体',celestial:'行星',parent:'gal',x:40,y:60,color:'#bbccff',environmentRecipe:{version:1,seed:99,visualType:'rocky-highland'}}
test('real orbital rails preserve exact authored radius/height; no business IDs on geometry',()=>{
 const visible=projectBodies([gal,planet],'gal'),before=JSON.stringify(visible),xyz=visible.find(x=>x.id===planet.id)!.xyz
 const group=createOrbitalRails(visible,'gal')
 const rail=group.getObjectByName('orbit:planet') as T.LineLoop
 expect(rail).toBeInstanceOf(T.LineLoop)
 const coords=rail.geometry.attributes.position
 expect(coords.count).toBe(160)
 for(let i=0;i<coords.count;i++){expect(Math.hypot(coords.getX(i),coords.getZ(i))).toBeCloseTo(Math.hypot(xyz[0],xyz[2]),4);expect(coords.getY(i)).toBeCloseTo(xyz[1],5)}
 group.traverse(o=>expect(Object.hasOwn(o.userData,'entityId')).toBe(false))
 expect(JSON.stringify(visible)).toBe(before)
 disposeC5Visuals(group)
})
test('concept geometry is deterministic by saved recipe, not an invented data entity; fine traveler is actual geometry',()=>{
 const a=createOrbitPlanetPreview(planet),b=createOrbitPlanetPreview(planet)
 const c=createOrbitPlanetPreview({...planet,environmentRecipe:{version:1,seed:99,visualType:'polar-ice'}})
 const vertices=(o:T.Group)=>Array.from((o.children[0] as T.Mesh).geometry.attributes.position.array)
 expect(vertices(a)).toEqual(vertices(b));expect(vertices(a)).not.toEqual(vertices(c))
 const craft=createTransferCraft();expect(craft.children.length).toBeGreaterThan(4);expect(craft.position.toArray()).toEqual([0,0,0])
 disposeC5Visuals(a,b,c,craft)
})
