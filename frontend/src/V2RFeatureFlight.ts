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

/** True frustum coverage for a requested public-town overview, not a change
 * to the plot position or a scripted path. Prefer a close, oblique ground
 * pose; enlarge only when the actual bounds or viewport require it. */
const cross=(a:Vec3,b:Vec3):Vec3=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
export function overviewFits(state:FlightState,corners:readonly Vec3[],aspect:number,margin=.88){
  if(!corners.length||!Number.isFinite(aspect)||aspect<=0||!(margin>0&&margin<=1))return false
  const pose=flightPose(state),right=cross(pose.forward,pose.up),half=Math.tan(pose.fov*Math.PI/360)
  return corners.every(point=>{
    const d=add(point,scale(pose.position,-1)),depth=dot(d,pose.forward)
    return depth>pose.near&&depth<pose.far&&Math.abs(dot(d,right))<=margin*depth*half*aspect&&
      Math.abs(dot(d,pose.up))<=margin*depth*half
  })
}
export function locateOverview(
  state:FlightState,target:Vec3,corners:readonly Vec3[],heightAt:HeightSampler,aspect:number,
  obscuration?:(pose:FlightState)=>number,maxAltitude=Infinity,
):FlightState|undefined {
  if(!corners.length||!Number.isFinite(aspect)||aspect<=0||!target.every(Number.isFinite)||!corners.every(c=>c.every(Number.isFinite))||Number.isNaN(maxAltitude))return
  if(corners.some(c=>Math.hypot(...c)-PLANET_RADIUS>maxAltitude)||Math.hypot(...target)-PLANET_RADIUS>maxAltitude)return
  const normal=unit(target),side=tangent(normal,state.normal)??tangent(normal,scale(state.heading,-1))??
    tangent(normal,[1,0,0])??tangent(normal,[0,0,1])!,around=cross(normal,side)
  // A readable town view, not a command to climb above every cloud. Choose
  // an actual compatible side and modest FOV; if the genuine group is too
  // broad, the caller can retry its real neighborhood rather than a distant
  // dot. Never claim an obscured overview succeeded.
  for(const clearance of [275,250,300,330,360,230,210,190]){
    for(const yaw of [0,Math.PI/4,-Math.PI/4,Math.PI/2,-Math.PI/2,3*Math.PI/4,-3*Math.PI/4,Math.PI]){
      const approach=add(scale(side,Math.cos(yaw)),scale(around,Math.sin(yaw)))
      for(const run of [.72,.5,.94]){
        const a=clearance*run/PLANET_RADIUS
        const cameraNormal=unit(add(scale(normal,Math.cos(a)),scale(approach,Math.sin(a))))
        const ground=heightAt(cameraNormal)
        if(!Number.isFinite(ground)||Math.max(0,ground)+clearance>maxAltitude)continue
        const moved=createFlightState(state.planetId,{normal:cameraNormal,heading:state.heading,altitude:Math.max(0,ground)+clearance})
        const aimed=lookAtFeature({...moved,elapsed:state.elapsed,travelMeters:state.travelMeters},target)
        if(aimed.pitch>-.62||aimed.pitch< -1.25)continue
        for(const fov of [54,58,62]){
          const view={...aimed,overviewFov:fov}
          if(!overviewFits(view,corners,aspect))continue
          if((obscuration?.(view)??0)===0)return view
        }
      }
    }
  }
  return undefined
}
