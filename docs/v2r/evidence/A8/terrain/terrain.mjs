// P-ML-01 / Arclight Tidebay. Units: local east, radial altitude, south in metres.
export const R=36000, TAU=2*Math.PI;
const {sin,cos,exp,abs,max,min,hypot,floor}=Math;
const clamp=t=>min(1,max(0,t)), sm=t=>{t=clamp(t);return t*t*(3-2*t)}, mix=(a,b,t)=>a+(b-a)*t;
export const coastKnots=[[-2600,355],[-1250,270],[-950,420],[-770,615],[-710,760],[-655,805],[-595,612],[-475,400],[-365,255],[-215,190],[-100,205],[0,169],[155,207],[280,255],[395,415],[485,405],[555,595],[635,545],[740,430],[890,360],[1100,293],[2500,325]];
export function shore(x){for(let i=1;i<coastKnots.length;i++){let [a,b]=coastKnots[i-1],[c,d]=coastKnots[i];if(x<=c)return mix(b,d,sm((x-a)/(c-a)));}return 325}
const ga=(x,y,a,b,c,d)=>exp(-(((x-a)/c)**2)-((y-b)/d)**2);
export function localSurvey(x,z){
 const y=-z,d=shore(x)-z, island=1-((x-308+.26*(y+464))/78)**2-((y+464)/32)**2;
 if(d<0){const shelf=max(-36,d*.22),h=max(shelf,7*island);return [h,h]}
 const ridge=273*ga(x,y,-685,250,240,650)+150*ga(x,y,-495,315,140,335)+111*ga(x,y,-770,-470,165,250)+183*ga(x,y,700,260,218,700)+76*ga(x,y,507,-355,80,220)+93*ga(x,y,0,900,560,310)+110*ga(x,y,450,780,270,315);
 const detail=sin(x*.031+y*.016)+.6*sin(-x*.073+y*.036)+.3*cos(x*.097+y*.029);
 const flat=max(sm((abs(x)-285)/160),sm((y-240)/200),sm((-y-220)/120));
 const h=sm(d/58)*(.35+max(0,ridge+(5+.047*ridge)*detail*sm((ridge-7)/45)))*flat;
 return [h,max(h,min(12,d*.22))];
}
// World-wide fields are A7's original seamless 3-D lattice sampled on the SAME globe;
// local atlas basis: east is increasing longitude, north increases latitude at 24E/17N.
const lat0=17*Math.PI/180, lon0=24*Math.PI/180;
function noise(x,y,z,f,s){let a=x*f+13.95,b=y*f+19.45,c=z*f+7.06;
 const i=floor(a),j=floor(b),k=floor(c);a=sm(a-i);b=sm(b-j);c=sm(c-k);let v=0;
 for(let h=0;h<8;h++){const u=h&1,t=h>>1&1,w=h>>2,q=sin((i+u)*127.1+(j+t)*311.7+(k+w)*93.9+s*.181)*43758.5453;
 v+=(q-floor(q))*(u?a:1-a)*(t?b:1-b)*(w?c:1-c);}return v;}
function atlas(e,s,r){const a=r/R, n=r?(-s/r)*sin(a):0, east=r?(e/r)*sin(a):0, up=cos(a);
 const radial=cos(lat0)*up-sin(lat0)*n, z=sin(lat0)*up+cos(lat0)*n;
 const x=radial*cos(lon0)-east*sin(lon0),y=radial*sin(lon0)+east*cos(lon0);
 const lat=Math.asin(max(-1,min(1,z))),lon=Math.atan2(y,x),dx=Math.atan2(sin(lon-lon0),cos(lon-lon0))*cos(lat0),dy=lat-lat0;
 const rough=noise(x,y,z,11,7),field=.65*noise(x,y,z,2.2,19)+.20*noise(x,y,z,5.5,30)+.10*rough+.05*noise(x,y,z,26,16)-.497;
 const guide=dy-.10*exp(-((dx/.09)**2))+.032*sin(16*dx)+.022*(rough-.5);
 const v=mix(field,guide,exp(-((dx/.28)**4)-((dy/.23)**4)));
 // The shared local sheet overrides the orbital map near the harbour, not a separate planet.
 return [v*2650,abs(lat)*180/Math.PI];
}
export function sampleTerrain(east,south){
 const r=hypot(east,south),blend=sm((r-1450)/6500);
 const [local,land]=blend<1?localSurvey(east,south):[0,0];
 const [far,lat]=blend>0?atlas(east,south,r):[0,17];
 // Broad flanking foothills keep a sheltered valley in view until the outer continental field takes over.
 const extra=blend<1?sm((r-1450)/1100)*(350*ga(east,south,-2750,-1300,820,2300)+295*ga(east,south,2850,-1700,770,1850)+230*ga(east,south,0,-3800,2400,760)):0;
 const height=mix(local+extra,far,blend),coast=mix(land+extra,far,blend);
 const water=coast<0,biome=water?(height< -24?'deep-ocean':'tidal-shallows'):lat>68?'ice-cap':height>200?'alpine-rock':height>65?'montane-forest':(r<1450 && abs(shore(east)-south)<44)?'salt-marsh':r<650?'civic-lowland':'inland-meadow';
 return {height,biome,water,coast,latitudeAbs:lat};
}
export const anchorXZ={podium:[0,0],westCape:[-655,805],eastHook:[555,595],tideIslet:[308,464],forkSaddle:[-480,-280],eastTerrace:[225,-75],foldleaf:[100,50]};


// Nested rings share every adjacent vertex: higher radial sampling at the port, lower in orbit.
// A ray from center to antipode is sampled once; no duplicate polar ring or longitude seam.
export function radii(){let rs=[0];for(const [end,step] of [[600,8],[1200,13],[2100,26],[4000,58],[8000,120],[16000,240],[42000,560],[Math.PI*R,810]]){let a=rs.at(-1),n=Math.ceil((end-a)/step);for(let i=1;i<=n;i++)rs.push(a+(end-a)*i/n)}return rs}
const palette={'deep-ocean':[.018,.069,.100],'tidal-shallows':[.085,.188,.167],'salt-marsh':[.28,.30,.173],'civic-lowland':[.154,.218,.18],'inland-meadow':[.157,.244,.155],'montane-forest':[.083,.164,.121],'alpine-rock':[.252,.275,.26],'ice-cap':[.70,.79,.81]};
export function surfaceColor(q,e,z){
 const r=hypot(e,z),h=q.height, relief=sin(e*.012+z*.007)*.005+cos(z*.029-e*.009)*.004;
 const gray=(a,b,t)=>a.map((v,i)=>mix(v,b[i],sm(t)));
 let c=gray([.167,.249,.176],[.090,.165,.124],(h-15)/125);
 c=gray(c,[.231,.248,.216],(h-110)/320);
 c=gray(c,[.385,.381,.318],(h-380)/440);
 const localShoreDistance=abs(shore(e)-z),nearCoast=(1-sm((localShoreDistance-4)/50))*(1-sm((r-1150)/950));
 c=gray(c,[.305,.304,.209],nearCoast);
 c=gray(c,[.72,.80,.82],(q.latitudeAbs-65)/14);
 c=gray(c,[.163,.22,.22],-q.coast/12);
 return c.map(v=>Math.max(.01,v+relief*(1-sm((r-1600)/1800))));
}
export function makeSurfaceData(planetPoint,segments=192){
 const pos=[],rgb=[],tri=[],waterPos=[],waterCol=[],waterTri=[],wetCache=new Map();
 const rs=radii(),N=rs.length-1,heights=[],weights=[],wetIDs=[];
 const id=(j,k)=>j===0?0:j===N?1+(N-1)*segments:1+(j-1)*segments+(k%segments);
 const coastSnap=1e-7;
 function vertex(e,z){const q=sampleTerrain(e,z),p=planetPoint(e,q.height,z),c=surfaceColor(q,e,z),r=hypot(e,z);
  const grain=(r<6500?.036*sin(e*.019+z*.013)+.02*cos(z*.051-e*.011):0)+.055*sin(e/750+z/540)*sin(r/1250);
  pos.push(...p);rgb.push(...c.map(v=>v*(1+grain)));heights.push(q.height);weights.push(abs(q.coast)<coastSnap?0:q.coast);wetIDs.push(-1);
 }
 vertex(0,0);for(let j=1;j<N;j++)for(let k=0;k<segments;k++){let a=k*TAU/segments;vertex(rs[j]*cos(a),rs[j]*sin(a));}vertex(rs[N],0);
 // Each water vertex is projected radially from the very same mesh directions. Interpolate in
 // 3-D (never local x/z), including the final antipodal triangle, so no spurious cap seam.
 function wetVertex(a,b,t){if(a===b&&wetIDs[a]>=0)return wetIDs[a];
  const key=a===b?null:Math.min(a,b)+','+Math.max(a,b);if(key!==null&&wetCache.has(key))return wetCache.get(key);
  let x=mix(pos[3*a],pos[3*b],t),y=mix(pos[3*a+1]+R,pos[3*b+1]+R,t),z=mix(pos[3*a+2],pos[3*b+2],t);
  const fac=R/hypot(x,y,z),i=waterPos.length/3;waterPos.push(x*fac,y*fac-R,z*fac);
  const depth=clamp(-mix(heights[a],heights[b],t)/65),co=[.108,.345,.335],oc=[.025,.139,.202];
  waterCol.push(...co.map((v,j)=>mix(v,oc[j],depth)));if(key!==null)wetCache.set(key,i);else wetIDs[a]=i;return i}
 function face(a,b,c){tri.push(a,b,c);const vs=[a,b,c],poly=[];
  if(weights[a]>=0&&weights[b]>=0&&weights[c]>=0)return;
  for(let i=0;i<3;i++){let p=vs[i],q=vs[(i+1)%3],v=weights[p],w=weights[q];
   if(v<=0)poly.push(wetVertex(p,p,0));if(v*w<0)poly.push(wetVertex(p,q,v/(v-w)));
  }for(let i=1;i+1<poly.length;i++)waterTri.push(poly[0],poly[i],poly[i+1]);}
 for(let j=0;j<N;j++)for(let k=0;k<segments;k++){if(j===0){face(id(0,0),id(1,k+1),id(1,k));continue}
 const a=id(j,k),b=id(j,k+1),c=id(j+1,k),d=id(j+1,k+1);face(a,b,c);if(j<N-1)face(b,d,c);}
 return {land:{positions:pos,colors:rgb,indices:tri},ocean:{positions:waterPos,colors:waterCol,indices:waterTri},segments,rings:rs.length};
}
/** Original, seamless periodic texture data. Common standard-material PBR on GL2 and WebGPU.
 * Every sample is in tile-space; no external image, random driver or camera-dependent geometry. */
export function texturePixels(kind,size=256){
 const water=kind==='water',a=new Uint8Array(size*size*4),n=new Uint8Array(size*size*4);
 // Separate wave trains; ground blends angular fractured rock ridges and soft tufts.
 const field=(u,v)=>{
  const S=(x,y,p=0)=>sin(TAU*(x*u+y*v)+p);
  if(water){const drift=.77*S(1,-1,.7)+.44*S(2,1,2.3);return .105*S(5,12,drift)+.035*S(9,20,1.2+drift*.8)+.018*S(15,38,2.1+drift*1.7)+.024*S(2,5,.9+drift*.4);}
  const warp=.23*S(2,3,1.7)+.15*S(5,-4,.5);
  const ridge=1-abs(S(8,3,warp*12+.65*S(1,-2)));
  return .19*ridge+.10*S(15,-9,warp*6)+.06*S(23,17,.8)+.04*S(41,-26,warp*3)+.14*S(3,-2,2.3);
 };
 for(let j=0;j<size;j++)for(let i=0;i<size;i++){
  const u=i/size,v=j/size,h=field(u,v),eps=1/size;
  const dx=(field(u+eps,v)-field(u-eps,v))/(eps*2),dy=(field(u,v+eps)-field(u,v-eps))/(eps*2);
  const gain=water?.030:.008,div=hypot(dx*gain,dy*gain,1),id=4*(j*size+i);
  n.set([Math.round(127.5*(1-dx*gain/div)),Math.round(127.5*(1-dy*gain/div)),Math.round(127.5*(1+1/div)),255],id);
  // Albedo calls the same two wave trains for tangible far ripples without hard white lines.
  const value=water?clamp(.91+.48*h):clamp(.89+.18*h);
  a.set([Math.round(255*value),Math.round(255*value),Math.round(255*value),255],id);
 }
 return {a,n};
}
function applyTextures(T,mesh,kind,positions){
 const water=kind==='water',tile=water?245:210,uv=new Float32Array(positions.length/3*2);
 // World tangent-plane coordinates are continuous globally, including the single antipode.
 // Around the datum projection error is tiny; orbital transitions are mip-filtered, not swapped.
 for(let i=0,k=0;i<positions.length;i+=3,k+=2){uv[k]=positions[i]/tile;uv[k+1]=-positions[i+2]/tile}
 mesh.geometry.setAttribute('uv',new T.BufferAttribute(uv,2));
 const {a,n}=texturePixels(kind);
 function tex(bytes,label){
  const t=new T.DataTexture(bytes,256,256,T.RGBAFormat,T.UnsignedByteType);
  t.name='P-ML-01.'+kind+'.'+label;t.wrapS=t.wrapT=T.RepeatWrapping;
  t.generateMipmaps=true;t.minFilter=T.LinearMipmapLinearFilter;t.magFilter=T.LinearFilter;
  t.anisotropy=4;t.needsUpdate=true;return t;
 }
 mesh.material.map=tex(a,'linear-albedo');mesh.material.normalMap=tex(n,'normal');
 mesh.material.normalScale.set(water?.34:.53,water?.34:.53);
 mesh.material.needsUpdate=true;
}
export function buildTerrain(T,{planetPoint,RADIUS=R}){
 if(Math.abs(RADIUS-R)>1e-5||typeof planetPoint!=='function')throw Error('P-ML-01 projection contract mismatch');
 const group=new T.Group();group.name='P-ML-01.physical-globe';const sheets=makeSurfaceData(planetPoint);
 function make(name,src,roughness,metalness){const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(src.positions,3));g.setAttribute('color',new T.Float32BufferAttribute(src.colors,3));g.setIndex(src.indices);g.computeVertexNormals();g.computeBoundingSphere();
 const m=new T.MeshStandardMaterial({vertexColors:true,roughness,metalness});const mesh=new T.Mesh(g,m);mesh.name=name;mesh.receiveShadow=true;mesh.userData.protectedTerrain=true;group.add(mesh);return mesh}
 const bed=make('terrain/solid/coast-ridge-valley',sheets.land,.91,.025),sea=make('terrain/sea/clipped-at-physical-shore',sheets.ocean,.38,.12);
 applyTextures(T,bed,"land",sheets.land.positions);applyTextures(T,sea,"water",sheets.ocean.positions);
 const landmarks=Object.fromEntries(Object.entries(anchorXZ).map(([id,[e,s]])=>[id,[e,sampleTerrain(e,s).height,s]]));
 return {group,sample:sampleTerrain,landmarks,bed,sea,update(env){if(!env)return;const w=clamp(Number(env.wetness)||0);bed.material.color.setRGB(1-.21*w,1-.17*w,1-.12*w);bed.material.roughness=.91-.19*w;sea.material.roughness=.38-.07*w;const t=Number(env.weatherT??env.elapsedSec??0);if(Number.isFinite(t)){sea.material.map.offset.set((t*.021)%1,(t*.014)%1);sea.material.normalMap.offset.set((t*.031)%1,(t*.017)%1);}},statistics:{rings:sheets.rings,segments:sheets.segments,landTriangles:sheets.land.indices.length/3,oceanTriangles:sheets.ocean.indices.length/3}};
}





