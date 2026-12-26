import {expect,test} from 'vitest'
import {isFlightPlanet,persistedFlightEnvironment,prepareFlightLaunch,returnOrbitPose,type OrbitPose} from './V2RFlightEntry'
import type {SceneBody} from './V2RSceneModel'

const galaxy:SceneBody={id:'science',name:'Science',kind:'星系',parent:'',color:'#88ccff',x:10,y:20}
const planet:SceneBody={...galaxy,id:'mechanics',name:'Mechanics',kind:'天体',celestial:'行星',parent:galaxy.id,x:35}
const second:SceneBody={...planet,id:'systems',name:'Systems',x:80}
const moon:SceneBody={...planet,id:'orbit',name:'Orbit',celestial:'卫星',parent:planet.id}
const legacyMoon:SceneBody={...moon,id:'legacy-moon',celestial:undefined}
const legacyPlanet:SceneBody={...planet,id:'legacy-planet',celestial:undefined}
const bodies=[galaxy,planet,second,moon,legacyMoon,legacyPlanet]
test('only a real actual planet with a completed orbit view may enter flight',()=>{
  const pose:OrbitPose={position:[12,4,8],target:[1,2,.5]}
  expect(isFlightPlanet(bodies,galaxy.id)).toBe(false)
  expect(isFlightPlanet(bodies,moon.id)).toBe(false)
  expect(isFlightPlanet(bodies,legacyMoon.id)).toBe(false)
  expect(isFlightPlanet(bodies,legacyPlanet.id)).toBe(true)
  expect(prepareFlightLaunch(bodies,'', [0,0,0],pose,true)).toBeUndefined()
  expect(prepareFlightLaunch(bodies,planet.id,[0,0,0],pose,false)).toBeUndefined()
  expect(prepareFlightLaunch(bodies,planet.id,[0,0,0],undefined,true)).toBeUndefined()
  expect(prepareFlightLaunch(bodies,moon.id,[0,0,0],pose,true)).toBeUndefined()
  expect(prepareFlightLaunch(bodies,planet.id,[12,4,8],pose,true)).toBeUndefined()
  expect(prepareFlightLaunch(bodies,planet.id,[0,0,0],{...pose,position:[NaN,0,0]},true)).toBeUndefined()
})
test('different real planet launches keep identity, actual viewing direction and prior pose independently',()=>{
  const pose:OrbitPose={position:[12,4,8],target:[1,2,.5]}
  const launch=prepareFlightLaunch(bodies,planet.id,[3,4,8],pose,true)!
  expect(launch.planet.id).toBe(planet.id)
  expect(launch.planet).toEqual(planet)
  expect(launch.direction).toEqual([1,0,0])
  const other=prepareFlightLaunch(bodies,second.id,[0,0,0],{position:[0,0,20],target:[-3,2,0]},true)!
  expect(other.planet.id).toBe(second.id)
  expect(other.direction).toEqual([0,0,1])
  // The caller's mutable vectors and later flights cannot modify the old frame.
  pose.position[0]=99
  const restore=returnOrbitPose(launch)
  expect(restore).toEqual({position:[12,4,8],target:[1,2,.5]})
  restore.target[1]=100
  expect(returnOrbitPose(launch)).toEqual({position:[12,4,8],target:[1,2,.5]})
  expect(returnOrbitPose(other)).toEqual({position:[0,0,20],target:[-3,2,0]})
})
test('orbit launches snapshot the real recipe only, not an inferred type from name or visual metadata',()=>{
  const recipe={version:1,visualType:'wetland-archipelago',seed:18272643} as const
  const typed={...planet,name:'Temperate coast',color:'#88ccff',visualType:'temperate-coast',environmentRecipe:{...recipe}} as SceneBody
  const old={...legacyPlanet,name:'岩谷高地',visualType:'rocky-highland'} as SceneBody
  expect(persistedFlightEnvironment(old)).toBeUndefined()
  expect(persistedFlightEnvironment({...typed,environmentRecipe:{...recipe,seed:-1}})).toBeUndefined()
  const pose:OrbitPose={position:[9,5,2],target:[0,0,0]}
  const launch=prepareFlightLaunch([galaxy,typed],typed.id,[0,0,0],pose,true)!
  expect(launch.planet.id).toBe(typed.id)
  expect(launch.planet.environmentRecipe).toEqual(recipe)
  typed.environmentRecipe!.seed=0
  expect(launch.planet.environmentRecipe?.seed).toBe(recipe.seed)
  expect(prepareFlightLaunch([galaxy,old],old.id,[0,0,0],pose,true)?.planet.environmentRecipe).toBeUndefined()
})
test('archived bodies do not launch; restoring the same identity permits entry without changing its recipe',()=>{
  const current={...planet,environmentRecipe:{version:1,visualType:'rocky-highland',seed:719}} as SceneBody
  const archived={...current,archived:true} as SceneBody
  const pose:OrbitPose={position:[9,5,2],target:[0,0,0]}
  expect(isFlightPlanet([galaxy,archived],archived.id)).toBe(false)
  expect(prepareFlightLaunch([galaxy,archived],archived.id,[0,0,0],pose,true)).toBeUndefined()
  expect(prepareFlightLaunch([galaxy,current],current.id,[0,0,0],pose,true)?.planet).toEqual(current)
})
