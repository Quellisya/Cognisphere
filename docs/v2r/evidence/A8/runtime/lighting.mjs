/* Perspective on one spherical, sun-lit world: same colour/lighting on r187 WebGPU and WebGL2. */
import {smooth, clamp,tangentAt} from './world.mjs';
export function createLighting(T,scene,renderer){
  const sun=new T.DirectionalLight(0xffead6,2.4),hemi=new T.HemisphereLight(0xbcd9fd,0x587970,1);
  const moon=new T.DirectionalLight(0x9dbdff,.4);moon.position.set(-640,410,-570);
  const colors={space:new T.Color(0x030817),sky:new T.Color(0x438ec8),horizon:new T.Color(0xb2c9cc),
    twilight:new T.Color(0xd88b74),nightHorizon:new T.Color(0x16283f),nightZenith:new T.Color(0x050c20),
    storm:new T.Color(0x697d8f),sundown:new T.Color(0xffb47a),solar:new T.Color(0xfff1da),solarHalo:new T.Color(0xf7c594)};
  scene.background=colors.space.clone();scene.fog=new T.FogExp2(0x9facb0,.00014);
  sun.castShadow=true;
  Object.assign(sun.shadow.camera,{left:-258,right:258,bottom:-258,top:258,near:10,far:1790});
  sun.shadow.camera.updateProjectionMatrix();sun.shadow.bias=-.00013;sun.shadow.normalBias=.23;
  sun.shadow.mapSize.set(2048,2048);sun.shadow.radius=2;
  scene.add(sun,sun.target,hemi,moon,moon.target);
  const geometry=new T.SphereGeometry(1,68,42),vertex=geometry.getAttribute('position');
  const arr=new Float32Array(vertex.count*3);
  geometry.setAttribute('color',new T.BufferAttribute(arr,3));
  const sky=new T.Mesh(geometry,new T.MeshBasicMaterial({vertexColors:true,side:T.BackSide,
    depthWrite:false,depthTest:false,toneMapped:false,fog:false}));
  sky.name='P-ML-01.sky.integrated-horizon';sky.scale.setScalar(218000);sky.renderOrder=-120;sky.frustumCulled=false;
  scene.add(sky);
  const horizon=new T.Color(),zenith=new T.Color(),sample=new T.Color();
  let last=null,prevKey='';
  async function loadSkyReflection(){
    const path=new URL('../../A6/common/reflection/',import.meta.url).href;
    const cube=await new T.CubeTextureLoader().setPath(path).loadAsync(['px.png','nx.png','py.png','ny.png','pz.png','nz.png']);
    cube.colorSpace=T.SRGBColorSpace;scene.environment=cube;return cube;
  }
  function update(e,local,camera){
    const h=local[1],visible=1-smooth(1250,14000,h),kind=e.weather,
      day=clamp(e.daylight,0,1),twilight=1-smooth(.10,.44,Math.abs(e.solarElevation)),
      cloud=e.cloudCover??0,precip=e.precipitation??0,wet=e.wetness??0,
      [sx,sy,sz]=e.sunDirection, {up}=tangentAt(local[0],local[2]);
    const storm=(.15+.66*cloud)*(kind==='rain'?.90:kind==='after-rain'?.52:.40);
    horizon.copy(colors.nightHorizon).lerp(colors.horizon,smooth(.09,.78,day))
      .lerp(colors.twilight,twilight*.59).lerp(colors.storm,storm*smooth(.12,.7,day));
    zenith.copy(colors.nightZenith).lerp(colors.sky,smooth(.06,.92,day))
      .lerp(colors.storm,cloud*.44).lerp(colors.twilight,.11*twilight);
    scene.fog.color.copy(horizon).lerp(colors.space,1-visible);
    const fog=(1+Math.max(0,e.haze??0)*2.4+precip*.62)/(5700+Math.max(0,h)*9.7);
    scene.fog.density=fog*(.10+.90*visible);
    sun.position.fromArray(e.sunDirection).multiplyScalar(810);
    sun.color.copy(colors.solar).lerp(colors.sundown,twilight*.84);
    sun.intensity=(.012+2.64*smooth(-.071,.61,sy))*(1-.75*cloud);
    sun.shadow.intensity=.83*(1-.64*cloud)*smooth(-.01,.24,sy)*(1-smooth(3000,5800,h));
    hemi.intensity=.36+.92*day+visible*.22*(.4+.6*day)+cloud*.21;
    moon.intensity=.09+.44*(1-day);
    scene.environmentIntensity=.28+.52*day+.18*wet;
    renderer.toneMappingExposure=1.11+.16*(1-day);
    if(camera)sky.position.copy(camera.position);
    const key=[...up.map(x=>Math.round(x*120)),Math.round(visible*256),horizon.getHex(),zenith.getHex(),
      Math.round(sx*160),Math.round(sy*160),Math.round(sz*160)].join(',');
    if(key!==prevKey){
      prevKey=key;
      for(let i=0;i<vertex.count;i++){
        const x=vertex.getX(i),y=vertex.getY(i),z=vertex.getZ(i);
        const height=x*up[0]+y*up[1]+z*up[2];
        const ds=x*sx+y*sy+z*sz,glow=Math.pow(Math.max(0,ds),26)*(.12+.31*twilight)*(1-.65*cloud);
        sample.copy(horizon).lerp(zenith,smooth(-.035,.87,height))
          .lerp(colors.solarHalo,glow*smooth(-.37,.11,height))
          .lerp(colors.space,1-visible);
        const j=i*3;arr[j]=sample.r;arr[j+1]=sample.g;arr[j+2]=sample.b;
      }
      geometry.getAttribute('color').needsUpdate=true;
    }
    last={sky:('#'+zenith.getHexString()),horizon:('#'+horizon.getHexString()),sunIntensity:sun.intensity,hemisphere:hemi.intensity,
      sunDirection:e.sunDirection.slice(),fogDensity:scene.fog.density,skyVisibility:visible,shadowIntensity:sun.shadow.intensity,
      reflectionIntensity:scene.environmentIntensity,gradientVertices:vertex.count};
  }
  return {update,loadSkyReflection,describe:()=>last};
}
