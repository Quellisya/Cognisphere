import type { SceneBody } from './V2RSceneModel'
import {visualTypes,type C4Recipe} from './C4DomainClient'

type Vec3=[number,number,number]
export type OrbitPose={position:Vec3;target:Vec3}
export type FlightLaunch={planet:SceneBody;direction:Vec3;orbitPose:OrbitPose}

// Use only the persisted recipe, never a topic name, display color, or loose
// visualType field. An original planet without a recipe keeps its A8 world.
export function persistedFlightEnvironment(body?:Pick<SceneBody,'environmentRecipe'>):C4Recipe|undefined {
  const recipe=body?.environmentRecipe
  if(!recipe||recipe.version!==1||!visualTypes.includes(recipe.visualType)||
    !Number.isInteger(recipe.seed)||recipe.seed<0||recipe.seed>0xffffffff)return undefined
  return {version:recipe.version,visualType:recipe.visualType,seed:recipe.seed}
}

export function isFlightPlanet(bodies:readonly SceneBody[],scopeId:string) {
  const planet=bodies.find(body=>body.id===scopeId)
  if(!planet||planet.kind!=='天体'||planet.celestial==='卫星') return false
  const parent=bodies.find(body=>body.id===planet.parent)
  if(planet.archived||parent?.archived)return false
  // Existing projects may have untyped planets at the root or directly under a
  // galaxy. An untyped child of a planet is a satellite, not a flight target.
  if(planet.celestial==='行星') return true
  return !planet.parent || parent?.kind==='星系'
}

const clonePose=({position,target}:OrbitPose):OrbitPose=>({position:[...position],target:[...target]})
export function prepareFlightLaunch(
  bodies:readonly SceneBody[],scopeId:string,center:Vec3,pose:OrbitPose|undefined,ready:boolean
):FlightLaunch|undefined {
  if(!ready||!pose||!isFlightPlanet(bodies,scopeId))return
  if(![...pose.position,...pose.target,...center].every(Number.isFinite))return
  const delta:Vec3=[pose.position[0]-center[0],pose.position[1]-center[1],pose.position[2]-center[2]]
  const length=Math.hypot(...delta)
  if(length<1e-8)return
  const direction=delta.map(value=>value/length) as Vec3
  const body=bodies.find(body=>body.id===scopeId)!
  const environmentRecipe=persistedFlightEnvironment(body)
  const planet={...body}
  if(environmentRecipe)planet.environmentRecipe=environmentRecipe
  else delete planet.environmentRecipe
  return {planet,direction,orbitPose:clonePose(pose)}
}

/** Return to the actual prior display frame; never create a synthetic visit. */
export function returnOrbitPose(launch:FlightLaunch):OrbitPose {
  return clonePose(launch.orbitPose)
}
