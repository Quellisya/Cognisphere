import {afterEach, expect, test, vi} from 'vitest'
import {cleanup, fireEvent, render, screen} from '@testing-library/react'
import {createFlightState, flightPose, stepFlight} from './V2RFlightModel'
import * as T from 'three'
import {V2RFlightScene, flightInput, flightKey, cloudVisualDensity, oneHopPlots, refreshLandscapeAtPose} from './V2RFlightScene'

// CPU-only failure-path test. No successful renderer or native frame is faked.
vi.mock('three', async importOriginal => {
  const actual = await importOriginal<typeof import('three')>()
  return {...actual, WebGLRenderer:class {constructor(){throw Error('No WebGL2 in CPU test')}}}
})
afterEach(cleanup)

test('WASD, Q/E and arrows map to independent aircraft controls',()=>{
  expect(['W','S','A','D','Q','E','ArrowRight','ArrowLeft','ArrowUp','ArrowDown'].map(flightKey)).toEqual([
    'forward','back','left','right','down','up','yawRight','yawLeft','pitchUp','pitchDown',
  ])
  expect(flightKey('constructor')).toBeUndefined()
  expect(flightKey('Escape')).toBeUndefined()
  expect(flightInput(new Set(['forward','back','left','up','pitchUp']),{x:0,y:0},.02)).toEqual({
    forward:0,strafe:-1,lift:1,yaw:0,pitch:1,
  })
})

test('bounded pointer drag applies finite independent yaw/pitch over successive real intervals',()=>{
  const held=new Set<'right'|'down'>(['right','down'])
  const drag={x:.035,y:-.015}
  expect(flightInput(held,drag,.02)).toEqual({forward:0,strafe:1,lift:-1,yaw:1,pitch:-.75})
  expect(drag.x).toBeCloseTo(.015)
  expect(drag.y).toBe(0)
  expect(flightInput(held,drag,.02).yaw).toBeCloseTo(.75)
  expect(drag.x).toBe(0)
  expect(flightInput(held,drag,0).yaw).toBe(0)
})

test('control mapping changes actual model heading, position and altitude, rather than a fixed itinerary',()=>{
  const start=createFlightState('local-personal-planet',{normal:[0,1,0]})
  const height=()=>10
  const toEast=flightInput(new Set(['forward','right','down']),{x:0,y:0},.05)
  const toWest=flightInput(new Set(['forward','left','down']),{x:0,y:0},.05)
  const a=stepFlight(start,toEast,.05,height), b=stepFlight(start,toWest,.05,height)
  expect(a.altitude).toBeLessThan(start.altitude)
  expect(a.normal).not.toEqual(b.normal)
  const turn=flightInput(new Set(['yawRight']),{x:0,y:0},.05)
  expect(stepFlight(a,turn,.05,height).heading).not.toEqual(a.heading)
  expect(a.planetId).toBe(start.planetId)
})

test('failed real WebGL setup exposes clear fallback and return without fabricating motion',()=>{
  const onReturn=vi.fn()
  const {container}=render(<V2RFlightScene planet={{
    id:'local-id',kind:'天体',celestial:'行星',name:'真实星球',parent:'galaxy',x:20,y:30,color:'#88ccff'
  }} onReturn={onReturn}/>)
  const flight=container.querySelector('[data-v2r-flight-scene]')!
  expect(flight.getAttribute('data-renderer')).toBe('unavailable')
  expect(flight.getAttribute('data-world-id')).toBe('local-id')
  expect(screen.getByRole('alert')).toBeTruthy()
  expect(container.querySelector('[data-flight-canvas]')?.hasAttribute('data-flight-pose')).toBe(false)
  expect((screen.getByRole('button',{name:'前进'}) as HTMLButtonElement).disabled).toBe(true)
  fireEvent.click(screen.getByRole('button',{name:'返回轨道视角'}))
  fireEvent.keyDown(container.querySelector('[data-flight-canvas]')!,{key:'Escape'})
  expect(onReturn).toHaveBeenCalledTimes(2)
})

test('fog remains clear outside actual cloud geometry, independent of altitude',()=>{
  expect(cloudVisualDensity({inside:false,density:.95})).toBe(0)
  expect(cloudVisualDensity({inside:true,density:.5})).toBe(.5)
  expect(cloudVisualDensity({inside:true,density:2})).toBe(1)
  expect(cloudVisualDensity({inside:true,density:NaN})).toBe(0)
})
test('one-hop overlay contains only actual local formal links; no projections, pending or cross-world duplication',()=>{
  const base={planetId:'local',regionId:'r',cityId:'c',districtId:'d',x:0,z:0,status:'pending' as const,stage:0,
    recipe:{version:1,artRevision:2,seed:5,archetype:'arcade',style:'jade'}}
  const rows=[
    {...base,id:'a',knowledgeId:'ka',name:'A'},
    {...base,id:'b',knowledgeId:'kb',name:'B'},
    {...base,id:'c',knowledgeId:'kc',name:'C'},
    {...base,id:'d',knowledgeId:'kd',name:'D',planetId:'elsewhere'},
  ]
  expect(oneHopPlots('a',rows,[
    {id:'real',node:'ka',target:'kb',kind:'应用'},
    {id:'duplicate',node:'kb',target:'ka',kind:'依赖'},
    {id:'pending',node:'ka',target:'kc',kind:'应用',status:'待复核'},
    {id:'projection',node:'ka',target:'kc',kind:'投影'},
    {id:'cross',node:'ka',target:'kd',kind:'应用'}
  ]).map(p=>p.id)).toEqual(['b'])
})

test('authoritative appearance refresh rebuilds the real selectable mesh at the same physical flight pose',()=>{
  const pose=createFlightState('local',{normal:[0,1,0],altitude:85,heading:[1,0,0]})
  const prior=JSON.stringify(flightPose(pose))
  const row={id:'plot:k',knowledgeId:'k',planetId:'local',regionId:'r',cityId:'c',districtId:'d',
    name:'缓存',x:0,z:-80,status:'unlocked' as const,stage:1,scale:1,
    recipe:{version:1,artRevision:2,seed:21,archetype:'arcade',style:'jade'}}
  function capture(record:typeof row){
    const world=refreshLandscapeAtPose([record],pose,()=>12)
    try{
      const target=world.coordinates(record.id)!
      const center=new T.Vector3(...target.position),normal=new T.Vector3(...target.normal)
      const hit=world.pick(new T.Raycaster(center.clone().addScaledVector(normal,50),normal.clone().negate()))!
      return {target,hit}
    }finally{world.dispose()}
  }
  const before=capture(row),after=capture({...row,scale:1.2,recipe:{...row.recipe,style:'copper'}})
  expect(JSON.stringify(flightPose(pose))).toBe(prior)
  expect(after.target).toEqual(before.target)
  expect(before.hit.plotId).toBe(after.hit.plotId)
  expect(before.hit.knowledgeId).toBe(after.hit.knowledgeId)
  expect(before.hit.geometryWorldScale?.[0]).toBeCloseTo(1)
  expect(after.hit.geometryWorldScale?.[0]).toBeCloseTo(1.2)
  expect(after.hit.geometryPalette).not.toEqual(before.hit.geometryPalette)
})
