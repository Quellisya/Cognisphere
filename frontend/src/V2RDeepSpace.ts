import * as T from 'three'

// Port the original, approved A10 universe particleCloud/background implementation
// (docs/v2r/evidence/A10/universe/universe.mjs), and the A2 orbit dust
// (docs/v2r/evidence/A2/visual/visual.mjs). Only drawing data is shared:
// no sample systems, positions, note IDs, or learning state cross over.
const TAU=Math.PI*2
const seed=(n:number)=>()=>((n=(Math.imul(n,1664525)+1013904223)>>>0)/4294967296)
function hash(x:number,z:number,s=0){let n=Math.imul(x+0x2ee7,0x9e3779b1)^Math.imul(z+0x175,0x27d4eb2d)^Math.imul(s+1,0x85ebca6b);n=Math.imul(n^(n>>>16),0x21f0aaad);return ((n^(n>>>15))>>>0)/4294967296}

export function createDeepSpaceBackdrop(overview:boolean){
 const root=new T.Group();root.name='A2/A10 distinctive layered deep space';root.userData.decorativeOnly=true
 // Resources belong to this mounted scene. No cross-scene texture cache that
 // can be disposed while another interactive canvas is using the resource.
 const pix=new Uint8Array(32*32*4)
 for(let y=0;y<32;y++)for(let x=0;x<32;x++){
   let r=((x+.5)/16-1)**2+((y+.5)/16-1)**2,i=(y*32+x)*4
   pix[i]=pix[i+1]=pix[i+2]=255;pix[i+3]=Math.round(255*Math.max(0,1-r)*Math.exp(-4*r))
 }
 const tex=new T.DataTexture(pix,32,32,T.RGBAFormat)
 tex.magFilter=T.LinearFilter;tex.minFilter=T.LinearFilter;tex.needsUpdate=true
 const vertex:number[]=[],uv:number[]=[],ind:number[]=[]
 for(let axis=0;axis<3;axis++){
  for(const[x,y] of [[-1,-1],[1,-1],[1,1],[-1,1]]){
   vertex.push(...(axis===0?[x,y,0]:axis===1?[0,x,y]:[y,0,x]));uv.push((x+1)/2,(y+1)/2)
  }let n=axis*4;ind.push(n,n+1,n+2,n,n+2,n+3)
 }
 const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(vertex,3));geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));geo.setIndex(ind)
 function cloud(pts:number[],col:number[],size:number,alpha:number,name:string){
  const m=new T.MeshBasicMaterial({map:tex,transparent:true,opacity:alpha,depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending,toneMapped:false});m.forceSinglePass=true
  const o=new T.InstancedMesh(geo,m,pts.length/3),matrix=new T.Matrix4(),color=new T.Color(),half=size/2600
  for(let i=0;i<o.count;i++){matrix.makeScale(half,half,half).setPosition(pts[i*3],pts[i*3+1],pts[i*3+2]);o.setMatrixAt(i,matrix);color.setRGB(col[i*3],col[i*3+1],col[i*3+2]);o.setColorAt(i,color)}
  o.instanceMatrix.needsUpdate=true;if(o.instanceColor)o.instanceColor.needsUpdate=true;o.computeBoundingSphere();o.name=name;o.raycast=()=>{};root.add(o)
 }
 const rand=seed(overview?80127:65091),colors=[0x95b6f3,0xb9d6f7,0xf3c588,0xc1a5e2],c=new T.Color()
 for(let layer=0;layer<3;layer++){
  const p:number[]=[],rgb:number[]=[]
  for(let i=0;i<(layer===2?95:1300);i++){
   let x:number,y:number,z:number
   if(overview){x=(rand()-.5)*225;y=(rand()-.5)*140;z=-90+layer*16-rand()*14}
   else{const a=rand()*TAU,b=rand()*2-1,r=110+22*rand();x=r*Math.sqrt(1-b*b)*Math.cos(a);y=b*r;z=r*Math.sqrt(1-b*b)*Math.sin(a)}
   p.push(x,y,z);c.setHex(colors[Math.floor(rand()*4)]).multiplyScalar(.32+.68*rand());rgb.push(c.r,c.g,c.b)
  }cloud(p,rgb,[255,335,590][layer],.85,'A10 star layer '+layer)
 }
 const p:number[]=[],rgb:number[]=[]
 for(let i=0;i<4900;i++){
  const x=(rand()-.5)*173,k=rand(),side=rand()<.53?-1:1
  const y=.19*x+6*Math.sin(.058*x)+side*(2.6+9*rand()*rand())+(rand()-.5)*3
  p.push(x,y,-39-17*k);c.setHex(side<0?0x647db2:0x866eaf).lerp(new T.Color(0x609eaa),.42+.35*Math.sin(x*.066));rgb.push(c.r,c.g,c.b)
 }cloud(p,rgb,1700,.049,'A10 diffuse filaments')
 const pts:number[]=[],cols:number[]=[]
 for(let i=0;i<440;i++){const a=hash(i,44,9)*TAU,rad=108+68*hash(i,51,17),spread=2*hash(i,72,6)-1,h=spread*spread*spread*.31+.21*Math.sin(a+.6),k=Math.sqrt(1-h*h);pts.push(rad*k*Math.cos(a),rad*h,rad*k*Math.sin(a));const col=new T.Color(i%5===0?0xc8a58b:0x8098ba);cols.push(col.r,col.g,col.b)}
 const g=new T.BufferGeometry().setAttribute('position',new T.Float32BufferAttribute(pts,3)).setAttribute('color',new T.Float32BufferAttribute(cols,3))
 const dust=new T.Points(g,new T.PointsMaterial({vertexColors:true,size:.2,opacity:.46*.86,transparent:true,depthWrite:false}));dust.name='A2 distant dust';dust.raycast=()=>{};root.add(dust)
 return root
}
