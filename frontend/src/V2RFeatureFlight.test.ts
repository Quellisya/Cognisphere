import {expect,test} from 'vitest'
import {createFlightState,flightPose,stepFlight} from './V2RFlightModel'
import {copyFlight,locateFeature,lookAtFeature} from './V2RFeatureFlight'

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
