/* A8 shared metre-scale tangent coordinates of the original P-ML-01 planet. */
export const W=2560,H=1600,RADIUS=36000,CENTER=Object.freeze([0,-RADIUS,0]);
export const PLANET_ID='P-ML-01';
export const WORLD_ID='cognisphere.v2.a8.tidal-arc';
export const CLOUD_BAND=Object.freeze([430,1000]);
export const need=(ok,msg)=>{if(!ok)throw new Error(msg)};
export const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
export const smooth=(a,b,x)=>{const t=clamp((x-a)/(b-a),0,1);return t*t*(3-2*t);};
export const vadd=(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]];
export const vsub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
export const vnorm=a=>{const d=Math.hypot(...a);return d>1e-15?a.map(x=>x/d):[0,1,0];};
export const vdot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
export function planetPoint(east,height,south){
  const r=Math.hypot(east,south),s=r===0?1/RADIUS:Math.sin(r/RADIUS)/r,k=RADIUS+height;
  return [east*s*k,Math.cos(r/RADIUS)*k-RADIUS,south*s*k];
}
export function planetLocal(p){
  const [x,y,z]=Array.isArray(p)||ArrayBuffer.isView(p)?p:[p.x,p.y,p.z];
  const d=Math.hypot(x,z),c=y+RADIUS,h=Math.hypot(d,c)-RADIUS;
  if(d<1e-10)return c<0?[Math.PI*RADIUS,h,0]:[0,h,0];
  const k=RADIUS*Math.atan2(d,c)/d;
  return [x*k,h,z*k];
}
export function tangentAt(east,south){
  const r=Math.hypot(east,south);
  if(r<1e-9)return {east:[1,0,0],up:[0,1,0],south:[0,0,1]};
  const x=east/r,z=south/r,phi=r/RADIUS,c=Math.cos(phi),s=Math.sin(phi),om=c-1;
  return {east:[1+x*x*om,-s*x,om*x*z],up:[s*x,c,s*z],south:[om*x*z,-s*z,1+om*z*z]};
}
export function placeAt(T,obj,east,height,south,yaw=0){
  const q=tangentAt(east,south);
  obj.position.fromArray(planetPoint(east,height,south));
  obj.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(
    new T.Vector3(...q.east),new T.Vector3(...q.up),new T.Vector3(...q.south)));
  if(yaw)obj.rotateY(yaw);
  return obj;
}
export const worldAPI=Object.freeze({RADIUS,CENTER,planetPoint,planetLocal,tangentAt,placeAt});
