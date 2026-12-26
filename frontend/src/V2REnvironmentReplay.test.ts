import {describe,it,expect} from 'vitest'
import {replayEnvironment} from './V2REnvironmentReplay'
import {terrainSampler} from './V2RFlightTerrain'
import {plotNormal} from './V2RKnowledgeLandscape'
import type {SceneBody} from './V2RSceneModel'
const old={version:1,visualType:'rocky-highland',seed:4321} as const
const next={version:1,visualType:'wetland-archipelago',seed:8752} as const
const planet:SceneBody={id:'actual-planet',name:'Physics',kind:'天体',celestial:'行星',parent:'galaxy',x:25,y:32,color:'#88ccff',visualType:old.visualType,environmentRecipe:old}
describe('D4 explicit environment read-only revision projection',()=>{
 it('copies only recipe; cancellation and rename retain actual planet coordinates and old exact recipe',()=>{
  const initial=JSON.stringify(planet),before=replayEnvironment(planet,planet.id,old,'actual-preview','preview')!
  const candidate=replayEnvironment(planet,planet.id,next,'actual-preview','preview')!
  expect(candidate.readOnly).toBe(true);expect(candidate.planet.environmentRecipe).toEqual(next)
  expect(candidate.planet).toMatchObject({id:planet.id,x:planet.x,y:planet.y,parent:planet.parent})
  expect(JSON.stringify(planet)).toBe(initial)
  expect(before.environmentKey).not.toBe(candidate.environmentKey)
  const replay=replayEnvironment({...planet,name:'Renamed',environmentRecipe:next},planet.id,old,'actual-history','history')!
  expect(replay.environmentKey).toEqual(before.environmentKey)
  expect(replay.planet.environmentRecipe).toEqual(old)
  const terrain=terrainSampler(planet.id,old),actual=terrainSampler(replay.planet.id,replay.planet.environmentRecipe)
  for(const [x,z] of [[0,0],[-60,-64],[430,-130],[500,800]]){
   const n=plotNormal(x,z);expect(terrain(n)).toEqual(actual(n))
  }
 })
 it('legacy null is explicit while invalid version seed or other planet cannot accidentally downgrade current recipe',()=>{
  expect(replayEnvironment(planet,planet.id,null,'actual-history','history')?.planet.environmentRecipe).toBeUndefined()
  expect(replayEnvironment(planet,planet.id,undefined,'actual-history','history')).toBeUndefined()
  expect(replayEnvironment(planet,planet.id,{...old,version:99},'actual-history','history')).toBeUndefined()
  expect(replayEnvironment(planet,planet.id,{...old,seed:-1},'actual-history','history')).toBeUndefined()
  expect(replayEnvironment(planet,'other',old,'actual-history','history')).toBeUndefined()
  expect(planet.environmentRecipe).toEqual(old)
 })
})
