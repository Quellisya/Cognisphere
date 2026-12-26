import {expect,test} from 'vitest'
import {createFlightState,flightPose,stepFlight} from './V2RFlightModel'
import {copyFlight,locateFeature,lookAtFeature,locateOverview,overviewFits} from './V2RFeatureFlight'

test('click focus rotates toward picked coordinates without translating the actual camera or simulated travel',()=>{
  const before=createFlightState('real-planet',{normal:[0,1,0],altitude:200,heading:[0,0,1]})
  const target:[number,number,number]=[52,36010,0]
  const focused=lookAtFeature(before,target)
  expect(flightPose(focused).position).toEqual(flightPose(before).position)
  expect(focused.elapsed).toBe(before.elapsed);expect(focused.travelMeters).toBe(before.travelMeters)
  expect(focused.heading).not.toEqual(before.heading)
  const p=flightPose(focused),d=target.map((x,i)=>x-p.position[i])
  const alignment=d.reduce((n,x,i)=>n+x*p.forward[i],0)/Math.hypot(...d)
  expect(alignment).toBeCloseTo(1)
})

test('explicit near locate uses real target geometry and prior side, leaves model free flight active',()=>{
  const initial=createFlightState('real-planet',{normal:[0,.8,.6]})
  const saved=copyFlight(initial)
  const target:[number,number,number]=[0,36030,0]
  const height=(_normal:readonly [number,number,number])=>30
  const near=locateFeature(initial,target,height,42,36)
  expect(near.planetId).toBe(initial.planetId)
  expect(near.altitude-height(near.normal)).toBeCloseTo(36)
  expect(Math.hypot(...flightPose(near).position.map((v,i)=>v-target[i]))).toBeLessThan(60)
  expect(near.travelMeters).toBe(initial.travelMeters)
  const moved=stepFlight(near,{forward:1,strafe:1,yaw:1},.1,height)
  expect(moved.normal).not.toEqual(near.normal)
  expect(flightPose(copyFlight(saved))).toEqual(flightPose(initial))
})

test('same target located from two genuinely different prior hemispherical positions',()=>{
  const a=createFlightState('real-planet',{normal:[0,0,1]})
  const b=createFlightState('real-planet',{normal:[1,0,0]})
  const target:[number,number,number]=[0,36030,0]
  const q1=locateFeature(a,target,()=>30),q2=locateFeature(b,target,()=>30)
  expect(q1.normal).not.toEqual(q2.normal)
  expect(q1.heading).not.toEqual(q2.heading)
})


test('actual town bounds fit an oblique overview on wide and portrait screens without changing elapsed or travel',()=>{
  const initial=createFlightState('real-planet',{normal:[0,.8,.6]})
  initial.elapsed=42;initial.travelMeters=1337
  const saved=copyFlight(initial),height=()=>30,target:[number,number,number]=[0,36037,0]
  const corners:[number,number,number][]=[]
  for(const x of [-145,145])for(const z of [-90,90])for(const y of [36030,36049])corners.push([x,y,z])
  const normal=locateOverview(initial,target,corners,height,2.4)
  const portrait=locateOverview(initial,target,corners,height,.55)
  if(!normal||!portrait)throw Error('real bounds could not be framed')
  expect(normal.altitude-height()).toBeGreaterThanOrEqual(250)
  expect(normal.altitude-height()).toBeLessThanOrEqual(300)
  expect(overviewFits(normal,corners,2.4)).toBe(true)
  expect(overviewFits(portrait,corners,.55)).toBe(true)
  expect(portrait.altitude).toBeGreaterThanOrEqual(normal.altitude)
  for(const view of [normal,portrait]){
    expect(view.pitch).toBeLessThan(-.62);expect(view.pitch).toBeGreaterThan(-1.25)
    expect(view.planetId).toBe(initial.planetId);expect(view.elapsed).toBe(initial.elapsed);expect(view.travelMeters).toBe(initial.travelMeters)
    expect(stepFlight(view,{forward:1},.05,height).normal).not.toEqual(view.normal)
  }
  expect(initial).toEqual(saved)
  expect(flightPose(copyFlight(saved))).toEqual(flightPose(initial))
})

test('town overview picks a physically clear approach without replacing terrain or changing flight history',()=>{
  const initial=createFlightState('real-planet',{normal:[0,.8,.6]})
  const target:[number,number,number]=[0,36030,0],corners:[number,number,number][]=[[-50,36050,40],[50,36024,-40]]
  const cloudDensity=(view:ReturnType<typeof createFlightState>)=>view.normal[2]>0?.8:0
  const next=locateOverview(initial,target,corners,()=>30,1.6,cloudDensity)
  if(!next)throw Error('no clear real approach')
  expect(cloudDensity(next)).toBe(0)
  expect(overviewFits(next,corners,1.6)).toBe(true)
  expect(initial.normal[2]).toBeGreaterThan(0)
  expect(locateOverview(initial,target,corners,()=>30,0)).toBeUndefined()
  expect(locateOverview(initial,target,[],()=>30,1.6)).toBeUndefined()
})


test('real highland overview stays within a verified cloud floor, snapshots retain FOV, and knowledge locate restores the ordinary FOV',()=>{
  const original=createFlightState('real-highland',{normal:[0,.8,.6]})
  original.elapsed=12;original.travelMeters=640
  const target:[number,number,number]=[0,36422,0],corners:[number,number,number][]=[]
  for(const x of [-160,160])for(const z of [-110,110])for(const y of [36414,36442])corners.push([x,y,z])
  const located=locateOverview(original,target,corners,()=>414,906/621,()=>0,822)
  if(!located)throw Error('valid highland town could not be framed below physical clouds')
  expect(located.altitude-414).toBeGreaterThanOrEqual(250)
  expect(located.altitude-414).toBeLessThanOrEqual(360)
  expect(located.altitude).toBeLessThanOrEqual(822)
  expect(flightPose(located).fov).toBeGreaterThanOrEqual(54)
  expect(flightPose(located).fov).toBeLessThanOrEqual(62)
  expect(overviewFits(located,corners,906/621)).toBe(true)
  const saved=copyFlight(located)
  expect(flightPose(saved)).toEqual(flightPose(located))
  expect(stepFlight(located,{forward:1},.1,()=>414).normal).not.toEqual(located.normal)
  const near=locateFeature(saved,target,()=>414,42,36)
  expect(near.altitude-414).toBeCloseTo(36)
  expect(flightPose(near).fov).toBe(46)
  expect(near.travelMeters).toBe(original.travelMeters)
  expect(flightPose(copyFlight(saved))).toEqual(flightPose(located))
})

test('all-cloud or too-large overview must preserve the previous pose rather than rise kilometres or pretend a cloud is transparent',()=>{
  const original=createFlightState('p',{normal:[0,.8,.6]}),saved=copyFlight(original)
  const target:[number,number,number]=[0,36040,0], small:[number,number,number][]=[[-60,36050,-60],[60,36050,60]]
  const huge:[number,number,number][]=[[-2400,36050,-2400],[2400,36050,-2400],[-2400,36050,2400],[2400,36050,2400]]
  expect(locateOverview(original,target,small,()=>30,1.4,()=>.000001,822)).toBeUndefined()
  expect(locateOverview(original,target,huge,()=>30,1.4,()=>0,822)).toBeUndefined()
  expect(locateOverview(original,target,small,()=>800,1.4,()=>0,822)).toBeUndefined()
  expect(original).toEqual(saved)
})
