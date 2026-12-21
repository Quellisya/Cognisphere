import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { useMemo, useRef } from 'react'
import { Color, DoubleSide, Mesh } from 'three'
import type { Planet as Model } from './Celestials'

const vertexShader = `
  varying vec3 point, facing;
  void main() {
    point = position;
    facing = normalMatrix * normal;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
  }
`

const fragmentShader = `
  varying vec3 point, facing;
  uniform vec3 tint;
  uniform float seed;
  uniform int kind;

  float hash(vec3 p) {
    p = fract(p * .1031);
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
  }
  float noise(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    f = f*f*(3.-2.*f);
    vec3 x = vec3(1,0,0), y = x.zxy, z = x.yzx;
    return mix(
      mix(mix(hash(i),hash(i+x),f.x),mix(hash(i+y),hash(i+x+y),f.x),f.y),
      mix(mix(hash(i+z),hash(i+x+z),f.x),mix(hash(i+y+z),hash(i+1.),f.x),f.y),f.z);
  }
  float terrain(vec3 p) {
    float h = 0., weight = .5;
    for(int i=0;i<6;i++) {
      h += weight * noise(p);
      p = p*2.09 + 7.;
      weight *= .5;
    }
    return h;
  }
  void main() {
    vec3 n = normalize(facing);
    vec3 light = normalize(vec3(-.85,.58,.42));
    float h = terrain(point*3. + seed);
    vec3 base;
    if(kind == 0) {
      vec3 water = mix(vec3(.006,.045,.21), tint, smoothstep(.34,.52,h));
      base = mix(water, mix(vec3(.45,.38,.21),vec3(.04,.18,.12),smoothstep(.54,.62,h)),smoothstep(.52,.54,h));
      float clouds = terrain(point*5. + h*3.);
      base = mix(base, vec3(1.), smoothstep(.52,.71,clouds));
    } else if(kind == 1) {
      float latitude = point.y + .09*h;
      float bands = noise(vec3(latitude*32., seed, 0.)) + .13*sin(latitude*176.);
      base = mix(tint*.28, vec3(1.,.85,.63), bands*.85 + .15*h);
    } else {
      base = tint * (.15 + 1.25*smoothstep(.34,.67,h));
      base += .25 * noise(point*75.);
    }
    float diffuse = max(0.,dot(n,light));
    float rim = pow(1.-max(0.,n.z), 3.);
    vec3 atmosphere = tint * rim * (.23 + 1.6*diffuse);
    gl_FragColor = vec4(base*(.036 + 1.22*diffuse) + atmosphere,1.);
    #include <colorspace_fragment>
  }
`

function Planet({ planet: p, kind }: { planet: Model, kind: number }) {
  const { width, height } = useThree(state => state.size)
  const sphere = useRef<Mesh>(null)
  const uniforms = useMemo(() => ({
    seed: { value: p.seed }, tint: { value: new Color(p.color) }, kind: { value: kind },
  }), [p, kind])
  useFrame(({ clock, frameloop }) => {
    sphere.current!.rotation.y = frameloop === 'demand' ? 0 : clock.elapsedTime * .055
  })
  const radius = Math.min(width*.08, height*.12, 84) * p.scale
  return (
    <group position={[(p.x-.5)*width,(.5-p.y)*height,0]} scale={radius} rotation-z={.31}>
      <mesh ref={sphere}>
        <sphereGeometry args={[1, 80, 56]} />
        <shaderMaterial uniforms={uniforms} vertexShader={vertexShader} fragmentShader={fragmentShader} />
      </mesh>
      {(kind === 1 || p.ring) && [[1.22,1.43,.34],[1.45,1.74,.8],[1.8,1.9,.54],[1.93,2,.26]].map(([a,b,opacity]) =>
        <mesh key={a} rotation-x={1.29}>
          <ringGeometry args={[a,b,128]} />
          <meshBasicMaterial side={DoubleSide} transparent opacity={opacity} color="#f3d9b3" />
        </mesh>
      )}
    </group>
  )
}

export default function PlanetScene({planets}:{planets:readonly Model[]}) {
  return (
    <Canvas orthographic camera={{ position: [0,0,500], far: 1000 }} dpr={[1,2]}
      frameloop={window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'demand' : 'always'}>
      {planets.map(planet => <Planet key={planet.id} planet={planet} kind={planet.kind} />)}
    </Canvas>
  )
}
