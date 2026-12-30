/**
 * B2 flight in a metre-scale, planet-centred reference frame.
 * The radial unit vector and a parallel-transported tangent determine the
 * full-sphere pose (including both poles); there is no route or target path.
 * All state is local to the caller; the flight neither creates nor writes
 * knowledge entities. Terrain and collision must sample the same direction.
 */
export const PLANET_RADIUS = 36_000
export const ORBIT_ALTITUDE = 46_000
export const MAX_ALTITUDE = 120_000
export const MIN_GROUND_CLEARANCE = 4
const MAX_STEP = 1 / 120
const MAX_PITCH = 88 * Math.PI / 180
const DEFAULT_PITCH = -52 * Math.PI / 180
const YAW_RATE = 1.2
const PITCH_RATE = 1.05
export type Vec3 = [number, number, number]
export type ReadVec3 = readonly [number, number, number]
export type Quaternion = [number, number, number, number]
export type HeightSampler = (normal: ReadVec3) => number
export type FlightInput = {
  forward?: number
  strafe?: number
  lift?: number
  yaw?: number
  pitch?: number
}
export type FlightState = {
  planetId: string
  normal: Vec3
  heading: Vec3
  altitude: number
  pitch: number
  /** Optional presentation FOV of an explicitly located town, not motion data. */
  overviewFov?: number
  elapsed: number
  travelMeters: number
}
export type FlightInit = {
  normal?: ReadVec3
  heading?: ReadVec3
  altitude?: number
  pitch?: number
}
export type FlightPose = {
  position: Vec3
  target: Vec3
  up: Vec3
  forward: Vec3
  quaternion: Quaternion
  near: number
  far: number
  fov: number
}

const add = (a: ReadVec3, b: ReadVec3): Vec3 => [a[0]+b[0], a[1]+b[1], a[2]+b[2]]
const scale = (a: ReadVec3, n: number): Vec3 => [n*a[0], n*a[1], n*a[2]]
const dot = (a: ReadVec3, b: ReadVec3): number => a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
const cross = (a: ReadVec3, b: ReadVec3): Vec3 => [
  a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0],
]
const length = (a: ReadVec3): number => Math.hypot(...a)
const clamp = (value: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, value))
const axisValue = (value = 0) => Number.isFinite(value) ? clamp(value, -1, 1) : 0

function unit(a: ReadVec3): Vec3 {
  const norm = length(a)
  if (!Number.isFinite(norm) || norm < 1e-12) throw Error('Invalid planet direction')
  return scale(a, 1/norm)
}

function tangent(up: ReadVec3, preferred: ReadVec3): Vec3 {
  let v = add(preferred, scale(up, -dot(up, preferred)))
  if (length(v) < 1e-10) {
    // A deterministic least-parallel axis avoids a singularity at either pole,
    // including caller-specified headings parallel to the radial vector.
    const axis: Vec3 = Math.abs(up[0]) <= Math.abs(up[1]) && Math.abs(up[0]) <= Math.abs(up[2]) ?
      [1,0,0] : Math.abs(up[1]) <= Math.abs(up[2]) ? [0,1,0] : [0,0,1]
    v = add(axis, scale(up, -dot(up, axis)))
  }
  return unit(v)
}

function rotate(v: ReadVec3, axis: ReadVec3, angle: number): Vec3 {
  const c = Math.cos(angle), s = Math.sin(angle)
  return add(add(scale(v, c), scale(cross(axis, v), s)), scale(axis, dot(axis, v)*(1-c)))
}

function stableFraction(value: string) {
  let h = 2166136261
  for (let i = 0; i < value.length; i++) h = Math.imul(h ^ value.charCodeAt(i), 16777619)
  return (h >>> 0) / 4294967296
}

function seedDirection(seed: string): Vec3 {
  const lon = stableFraction(seed+':longitude')*2*Math.PI
  const y = stableFraction(seed+':height')*1.8-.9
  const r = Math.sqrt(1-y*y)
  return [r*Math.cos(lon), y, r*Math.sin(lon)]
}

/** A repeatable initial basis, independent of display names or knowledge count. */
export function orbitFrame(planetId: string, direction?: ReadVec3) {
  const up = direction ? unit(direction) : seedDirection(planetId+':orbit')
  const north = tangent(up, seedDirection(planetId+':heading'))
  return {up, north, east: unit(cross(north, up))}
}

export function createFlightState(planetId: string, init: FlightInit = {}): FlightState {
  if (!planetId) throw Error('Flight requires a stable planet ID')
  const {up, north} = orbitFrame(planetId, init.normal)
  const altitude = init.altitude ?? ORBIT_ALTITUDE
  const pitch = init.pitch ?? DEFAULT_PITCH
  if (!Number.isFinite(altitude) || !Number.isFinite(pitch)) throw Error('Invalid flight pose')
  return {
    planetId, normal: up,
    heading: tangent(up, init.heading ?? north),
    altitude: clamp(altitude, MIN_GROUND_CLEARANCE, MAX_ALTITUDE),
    pitch: clamp(pitch,-MAX_PITCH,MAX_PITCH),
    elapsed: 0, travelMeters: 0,
  }
}

export function planetPoint(normal: ReadVec3, height: number): Vec3 {
  if (!Number.isFinite(height) || PLANET_RADIUS+height <= 0) throw Error('Invalid radial altitude')
  return scale(unit(normal), PLANET_RADIUS+height)
}

function groundHeight(heightAt: HeightSampler, normal: ReadVec3) {
  const h = heightAt(normal)
  if (!Number.isFinite(h) || h + MIN_GROUND_CLEARANCE > MAX_ALTITUDE) {
    throw Error('Invalid terrain height')
  }
  // The sea surface at altitude zero is a real collidable surface too.
  return Math.max(0,h)
}

export function flightClearance(state: FlightState, heightAt: HeightSampler) {
  return state.altitude-groundHeight(heightAt,state.normal)
}

export function flightSpeeds(clearance: number) {
  const above = Math.max(0,clearance-MIN_GROUND_CLEARANCE)
  return {
    horizontal: Math.min(12_000, 8+.42*above),
    vertical: Math.min(18_000, 2.5+.9*above),
  }
}

/** Radians of direct mouse-look; positive yaw turns right, pitch looks up. */
export function turnFlight(state: FlightState, yaw: number, pitch: number): FlightState {
  if (!Number.isFinite(yaw) || !Number.isFinite(pitch)) return state
  return {
    ...state,
    heading: tangent(state.normal,rotate(state.heading,state.normal,-yaw)),
    pitch: clamp(state.pitch+pitch,-MAX_PITCH,MAX_PITCH),
  }
}

/** All axes are independent held inputs in [-1,1]; the integrator uses seconds. */
export function stepFlight(
  state: FlightState, input: FlightInput, dtSeconds: number, heightAt: HeightSampler,
): FlightState {
  if (!Number.isFinite(dtSeconds) || dtSeconds < 0 || dtSeconds > 120) throw Error('Invalid frame duration')
  if (dtSeconds === 0) return state

  const forward = axisValue(input.forward), strafe = axisValue(input.strafe)
  const yaw = axisValue(input.yaw), pitch = axisValue(input.pitch), lift = axisValue(input.lift)
  // Normalize simultaneous forward and lateral input, to avoid faster diagonal flight.
  const horizontalStrength = Math.min(1, Math.hypot(forward,strafe))
  const count = Math.ceil(dtSeconds/MAX_STEP)
  const dt = dtSeconds/count
  let s = state
  for (let i=0; i<count; i++) {
    const attitude = turnFlight(s, yaw*YAW_RATE*dt, pitch*PITCH_RATE*dt)
    const ground = groundHeight(heightAt, attitude.normal)
    const speeds = flightSpeeds(attitude.altitude-ground)
    const requestedAltitude = clamp(
      attitude.altitude + lift*speeds.vertical*dt,
      MIN_GROUND_CLEARANCE, MAX_ALTITUDE,
    )
    let normal = attitude.normal
    let heading = attitude.heading
    const horizontalDistance = speeds.horizontal*horizontalStrength*dt
    if (horizontalDistance > 0) {
      const right = unit(cross(heading,normal))
      const movement = unit(add(scale(heading,forward),scale(right,strafe)))
      const axis = unit(cross(normal,movement))
      const angle = horizontalDistance/(PLANET_RADIUS+(attitude.altitude+requestedAltitude)/2)
      normal = unit(rotate(normal,axis,angle))
      // One rotation transports both the radial and heading vectors through
      // poles and across the anti-meridian; no latitude clamp or artificial wrap.
      heading = tangent(normal, rotate(heading,axis,angle))
    }
    const floor = groundHeight(heightAt,normal)+MIN_GROUND_CLEARANCE
    const altitude = Math.max(floor,requestedAltitude)
    s = {
      ...attitude, normal, heading, altitude,
      elapsed: state.elapsed+(i+1)*dt,
      travelMeters: s.travelMeters+Math.hypot(horizontalDistance,altitude-attitude.altitude),
    }
  }
  return s
}

/** Unit quaternion for a camera whose local axes are +X right, +Y up, -Z forward. */
function cameraQuaternion(right: ReadVec3, up: ReadVec3, back: ReadVec3): Quaternion {
  const m00=right[0],m01=up[0],m02=back[0]
  const m10=right[1],m11=up[1],m12=back[1]
  const m20=right[2],m21=up[2],m22=back[2]
  const trace=m00+m11+m22
  let q: Quaternion
  if (trace > 0) {
    const s=Math.sqrt(trace+1)*2
    q=[(m21-m12)/s,(m02-m20)/s,(m10-m01)/s,s/4]
  } else if (m00>m11 && m00>m22) {
    const s=Math.sqrt(1+m00-m11-m22)*2
    q=[s/4,(m01+m10)/s,(m02+m20)/s,(m21-m12)/s]
  } else if (m11>m22) {
    const s=Math.sqrt(1+m11-m00-m22)*2
    q=[(m01+m10)/s,s/4,(m12+m21)/s,(m02-m20)/s]
  } else {
    const s=Math.sqrt(1+m22-m00-m11)*2
    q=[(m02+m20)/s,(m12+m21)/s,s/4,(m10-m01)/s]
  }
  const norm=Math.hypot(...q)
  return [q[0]/norm,q[1]/norm,q[2]/norm,q[3]/norm]
}

export function flightPose(state: FlightState): FlightPose {
  const position = planetPoint(state.normal,state.altitude)
  const forward = unit(add(scale(state.heading,Math.cos(state.pitch)),scale(state.normal,Math.sin(state.pitch))))
  const right = unit(cross(forward,state.normal))
  const up = unit(cross(right,forward))
  const target = add(position,scale(forward,Math.max(10,state.altitude*.4)))
  const p = clamp((state.altitude-1500)/40000,0,1)
  const overviewFov=state.overviewFov
  const fov = typeof overviewFov==='number'&&Number.isFinite(overviewFov)&&overviewFov>=54&&overviewFov<=62 ? overviewFov : 46+10*p*p*(3-2*p)
  return {
    position, target, forward, up,
    quaternion: cameraQuaternion(right,up,scale(forward,-1)),
    near: Math.max(.24,state.altitude*.00025),
    far: PLANET_RADIUS*12+state.altitude,
    fov,
  }
}

