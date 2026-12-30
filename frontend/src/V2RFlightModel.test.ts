import { describe, expect, it } from 'vitest'
import { Quaternion, Vector3 } from 'three'
import {
  createFlightState, flightClearance, flightPose, flightSpeeds, MIN_GROUND_CLEARANCE,
  MAX_ALTITUDE, ORBIT_ALTITUDE, ORBIT_ALTITUDE as orbit, PLANET_RADIUS, planetPoint,
  stepFlight, turnFlight, orbitFrame, type FlightState, type FlightInput, type HeightSampler,
} from './V2RFlightModel'

const sea: HeightSampler = () => 0
const distance=(a: readonly number[],b: readonly number[])=>Math.hypot(...a.map((x,i)=>x-b[i]))
const dot=(a: readonly number[], b: readonly number[])=>a.reduce((s,x,i)=>s+x*b[i],0)
function run(start: FlightState, input: FlightInput, seconds: number, fps: number, heightAt=sea) {
  let state=start
  for(let frame=0; frame<Math.round(seconds*fps); frame++) state=stepFlight(state,input,1/fps,heightAt)
  return state
}
function valid(state: FlightState) {
  const pose=flightPose(state)
  expect(Math.hypot(...state.normal)).toBeCloseTo(1,11)
  expect(Math.hypot(...state.heading)).toBeCloseTo(1,11)
  expect(dot(state.normal,state.heading)).toBeCloseTo(0,11)
  expect(Math.hypot(...pose.position)-PLANET_RADIUS).toBeCloseTo(state.altitude,8)
  expect(Math.hypot(...pose.forward)).toBeCloseTo(1,11)
  expect(Math.hypot(...pose.up)).toBeCloseTo(1,11)
  expect(dot(pose.forward,pose.up)).toBeCloseTo(0,11)
  expect(Math.hypot(...pose.quaternion)).toBeCloseTo(1,11)
  expect(pose.near).toBeGreaterThan(0)
  expect(pose.far).toBeGreaterThan(PLANET_RADIUS+state.altitude)
}

describe('B2 meter-scale continuous flight contract',()=>{
  it('derives a repeatable origin/heading only from stable planet identity',()=>{
    const a=createFlightState('personal-p-01'), b=createFlightState('personal-p-01')
    expect(a).toEqual(b)
    expect(a.planetId).toBe('personal-p-01')
    expect(a.altitude).toBe(ORBIT_ALTITUDE)
    expect(a.normal).not.toEqual(createFlightState('personal-p-02').normal)
    expect(a.travelMeters).toBe(0)
    expect(a.elapsed).toBe(0)
    expect(()=>createFlightState('')).toThrow()
    expect(()=>createFlightState('id',{normal:[0,0,0]})).toThrow()
    valid(a)
  })
  it('accepts the actual selected orbit direction, even at both poles',()=>{
    for(const normal of [[0,1,0],[0,-1,0],[8,-9,12]] as const){
      const frame=orbitFrame('p-01',normal)
      const a=createFlightState('p-01',{normal,heading:normal})
      expect(a.normal).toEqual(frame.up)
      expect(distance(planetPoint(a.normal,orbit),flightPose(a).position)).toBeLessThan(1e-7)
      valid(a)
    }
  })
  it('yaw and direct mouse look create a correct Three camera basis without moving',()=>{
    const a=createFlightState('p',{normal:[0,1,0],heading:[0,0,-1],pitch:0})
    const right=turnFlight(a,Math.PI/2,0)
    expect(distance(right.heading,[1,0,0])).toBeLessThan(1e-10)
    expect(right.normal).toEqual(a.normal)
    expect(right.altitude).toBe(a.altitude)
    expect(right.travelMeters).toBe(0)
    const tilted=turnFlight(right,0,Math.PI)
    expect(tilted.pitch).toBeCloseTo(88*Math.PI/180,12)
    const pose=flightPose(tilted)
    const q=new Quaternion(...pose.quaternion)
    expect(distance(new Vector3(0,0,-1).applyQuaternion(q).toArray(),pose.forward)).toBeLessThan(1e-10)
    expect(distance(new Vector3(0,1,0).applyQuaternion(q).toArray(),pose.up)).toBeLessThan(1e-10)
    valid(tilted)
  })
  it('propagates geodesics across a full great circle, including the antipode and poles',()=>{
    const start=createFlightState('p',{normal:[0,1,0],heading:[1,0,0],pitch:-.5})
    const radius=PLANET_RADIUS+start.altitude
    const quarter=Math.PI*radius/2/flightSpeeds(start.altitude).horizontal
    let next=start
    for(const expected of [[1,0,0],[0,-1,0],[-1,0,0],[0,1,0]] as const){
      next=stepFlight(next,{forward:1},quarter,sea)
      expect(distance(next.normal,expected)).toBeLessThan(1e-9)
      expect(next.altitude).toBe(start.altitude)
      valid(next)
    }
    expect(distance(next.heading,start.heading)).toBeLessThan(1e-9)
    expect(next.travelMeters).toBeCloseTo(2*Math.PI*radius,6)
  })
  it('descends through the geometric atmosphere to clearance and climbs back without jumps',()=>{
    let state=createFlightState('p-01')
    const normal=state.normal
    let descending=state.altitude
    const visited = new Set<number>()
    for(let i=0;i<30*30;i++){
      const old=state.altitude
      state=stepFlight(state,{lift:-1},1/30,sea)
      expect(state.altitude).toBeLessThanOrEqual(old)
      expect(old-state.altitude).toBeLessThanOrEqual(600.00001)
      if (old>=1000&&state.altitude<1000) visited.add(1000)
      if (old>=430&&state.altitude<430) visited.add(430)
      descending=Math.min(descending,state.altitude)
    }
    expect([...visited]).toEqual([1000,430])
    expect(descending).toBe(MIN_GROUND_CLEARANCE)
    expect(flightClearance(state,sea)).toBe(MIN_GROUND_CLEARANCE)
    expect(state.normal).toEqual(normal)
    const landed=state
    state=run(landed,{lift:1},22,30)
    expect(state.altitude).toBeGreaterThan(ORBIT_ALTITUDE)
    expect(state.altitude).toBeLessThanOrEqual(MAX_ALTITUDE)
    expect(state.normal).toEqual(normal)
    expect(landed.altitude).toBe(MIN_GROUND_CLEARANCE)
    valid(state)
  })
  it('honours independent routes from the same initial orbit rather than snapping to a prescribed destination',()=>{
    const initial=createFlightState('b2-real-planet')
    const surface:HeightSampler=()=>150
    const forward=run(initial,{forward:.85,lift:-1},23,30,surface)
    const sideAndTurn=run(initial,{strafe:.85,yaw:.35,lift:-1},23,45,surface)
    for(const state of [forward,sideAndTurn]){
      expect(state.planetId).toBe(initial.planetId)
      expect(state.altitude).toBe(150+MIN_GROUND_CLEARANCE)
      expect(state.travelMeters).toBeGreaterThan(41000)
      valid(state)
    }
    expect(distance(flightPose(forward).position,flightPose(sideAndTurn).position)).toBeGreaterThan(1000)
    expect(distance(forward.heading,sideAndTurn.heading)).toBeGreaterThan(.1)
  })
  it('checks rising terrain and sea surfaces while travelling close to the ground',()=>{
    const h:HeightSampler=n=>300+8000*n[0]
    const init=createFlightState('hills',{normal:[0,1,0],heading:[1,0,0],altitude:304})
    let state=init
    for(let i=0;i<8*60;i++){
      state=stepFlight(state,{forward:1,lift:-1},1/60,h)
      expect(flightClearance(state,h)).toBeGreaterThanOrEqual(3.999999999)
    }
    expect(state.altitude).toBeGreaterThan(init.altitude+10)
    expect(state.travelMeters).toBeGreaterThan(50)
    const ocean=createFlightState('p',{altitude:MIN_GROUND_CLEARANCE})
    expect(stepFlight(ocean,{lift:-1},10,()=>-100).altitude).toBe(MIN_GROUND_CLEARANCE)
    valid(state)
  })
  it('gives consistent results at 30, 60 and 144 Hz and does not multiply diagonal speed',()=>{
    const start=createFlightState('p-01')
    const input={forward:.55,strafe:.21,lift:-.6,yaw:.45,pitch:.11}
    const a=run(start,input,6,30), b=run(start,input,6,60), c=run(start,input,6,144)
    expect(distance(flightPose(a).position,flightPose(b).position)).toBeLessThan(.001)
    expect(distance(flightPose(a).position,flightPose(c).position)).toBeLessThan(35)
    expect(Math.abs(a.altitude-c.altitude)).toBeLessThan(35)
    expect(distance(a.heading,c.heading)).toBeLessThan(.002)
    const diagonal=stepFlight(start,{forward:1,strafe:1},1,sea)
    const straight=stepFlight(start,{forward:1},1,sea)
    expect(diagonal.travelMeters).toBeCloseTo(straight.travelMeters,7)
    for(const state of [a,b,c,diagonal,straight]) valid(state)
  })
  it('does not mutate caller state and does not travel if all controls are released',()=>{
    const a=createFlightState('read-only')
    Object.freeze(a.normal);Object.freeze(a.heading);Object.freeze(a)
    const initial=JSON.stringify(a)
    expect(stepFlight(a,{forward:1},0,sea)).toBe(a)
    const idle=stepFlight(a,{},.5,sea)
    expect(idle.normal).toEqual(a.normal)
    expect(idle.altitude).toBe(a.altitude)
    expect(idle.travelMeters).toBe(0)
    expect(idle.elapsed).toBeCloseTo(.5)
    const moved=stepFlight(a,{forward:1,lift:-1},1,sea)
    expect(moved.travelMeters).toBeGreaterThan(0)
    expect(JSON.stringify(a)).toBe(initial)
    expect(moved.planetId).toBe(a.planetId)
  })
  it('rejects malformed terrain/duration, clamps look and altitude, and sanitizes nonfinite control axes',()=>{
    const a=createFlightState('p')
    expect(()=>stepFlight(a,{},-1,sea)).toThrow()
    expect(()=>stepFlight(a,{},Infinity,sea)).toThrow()
    expect(()=>stepFlight(a,{},121,sea)).toThrow()
    expect(()=>stepFlight(a,{},.1,()=>NaN)).toThrow()
    const top=createFlightState('p',{altitude:MAX_ALTITUDE+100,pitch:10})
    const b=stepFlight(top,{lift:1,forward:NaN,pitch:Infinity},1,sea)
    expect(b.altitude).toBe(MAX_ALTITUDE)
    expect(b.travelMeters).toBe(0)
    expect(b.pitch).toBeCloseTo(88*Math.PI/180)
    valid(b)
  })
})

