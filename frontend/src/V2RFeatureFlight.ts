import {createFlightState, flightPose, PLANET_RADIUS, type FlightState, type Vec3, type HeightSampler} from './V2RFlightModel'

const scale=(v:Vec3,k:number):Vec3=>[v[0]*k,v[1]*k,v[2]*k]
const add=(a:Vec3,b:Vec3):Vec3=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]]
const dot=(a:Vec3,b:Vec3)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
const unit=(v:Vec3):Vec3=>{const n=Math.hypot(...v);if(n<1e-8)throw Error('degenerate direction');return scale(v,1/n)}
const tangent=(n:Vec3,v:Vec3):Vec3|undefined=>{
  const t=add(v,scale(n,-dot(v,n))),l=Math.hypot(...t)
  return l>1e-7?scale(t,1/l):undefined
}
export function copyFlight(state:FlightState):FlightState{return {...state,normal:[...state.normal],heading:[...state.heading]}}

/** For a real clicked feature, look toward its actual world coordinate without moving the camera. */
export function lookAtFeature(state:FlightState,target:Vec3):FlightState {
  const current=flightPose(state).position
  const relative=add(target,scale(current,-1))
  if(Math.hypot(...relative)<1e-7)return copyFlight(state)
  const direction=unit(relative)
  const pitch=Math.asin(Math.max(-1,Math.min(1,dot(direction,state.normal))))
  const heading=tangent(state.normal,direction)??state.heading
  // Keep accumulated real travel/time; changing the view is not physical travel.
  return {...createFlightState(state.planetId,{normal:state.normal,altitude:state.altitude,heading,pitch}),
    elapsed:state.elapsed,travelMeters:state.travelMeters}
}

/** User-initiated locate jump (not an autonomous flight or a prescribed route). */
export function locateFeature(state:FlightState,target:Vec3,heightAt:HeightSampler,distance=46,clearance=34):FlightState {
  const normal=unit(target)
  // Approach from the actual current side. At coincident radial directions use
  // the prior camera's facing direction rather than a hard-coded itinerary.
  const side=tangent(normal,state.normal)??tangent(normal,scale(state.heading,-1))??
    tangent(normal,[1,0,0])??tangent(normal,[0,0,1])!
  const radius=Math.max(20,Math.min(2400,distance)),a=radius/PLANET_RADIUS
  const cameraNormal=unit(add(scale(normal,Math.cos(a)),scale(side,Math.sin(a))))
  const altitude=heightAt(cameraNormal)+Math.max(8,Math.min(2200,clearance))
  const moved=createFlightState(state.planetId,{normal:cameraNormal,heading:state.heading,altitude})
  return lookAtFeature({...moved,elapsed:state.elapsed,travelMeters:state.travelMeters},target)
}
