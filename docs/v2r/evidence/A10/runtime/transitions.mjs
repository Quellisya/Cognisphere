/* Real camera similarity transitions, not interstitial playback. */
export const lerp=(a,b,t)=>a+(b-a)*t;
export const easing=t=>{const q=Math.max(0,Math.min(1,t));return q*q*(3-2*q);};
export function cameraState(c){
 return {position:c.position.toArray(),quaternion:c.quaternion.toArray(),up:c.up.toArray(),fov:c.fov,near:c.near,far:c.far,zoom:c.zoom};
}
export function setCamera(c,v){
 c.position.fromArray(v.position);c.quaternion.fromArray(v.quaternion);c.up.fromArray(v.up);
 c.fov=v.fov;c.near=v.near;c.far=v.far;c.zoom=v.zoom??1;c.updateProjectionMatrix();c.updateMatrixWorld();return c;
}
export function blendCamera(T,c,a,b,t,center=null){
 const u=easing(t),p=new T.Vector3(...a.position).lerp(new T.Vector3(...b.position),u),
  q=new T.Quaternion(...a.quaternion).slerp(new T.Quaternion(...b.quaternion),u);
 if(center&&u>0&&u<1){
  const v=new T.Vector3(...center),x=new T.Vector3(...a.position).sub(v),y=new T.Vector3(...b.position).sub(v);
  const nx=x.length(),ny=y.length();x.normalize();y.normalize();
  // Curved zoom, safe from cutting through the planet at a large off-axis approach.
  const rot=new T.Quaternion().setFromUnitVectors(x,y);
  p.copy(x.applyQuaternion(new T.Quaternion().slerp(rot,u)).multiplyScalar(Math.exp(lerp(Math.log(nx),Math.log(ny),u))).add(v));
 }
 return setCamera(c,{position:p.toArray(),quaternion:q.toArray(),up:a.up.map((x,i)=>lerp(x,b.up[i],u)),fov:lerp(a.fov,b.fov,u),
  near:Math.exp(lerp(Math.log(a.near),Math.log(b.near),u)),far:Math.exp(lerp(Math.log(a.far),Math.log(b.far),u)),zoom:lerp(a.zoom??1,b.zoom??1,u)});
}
export function similarity(T,s,{offset,scale,quaternion=[0,0,0,1],origin=[0,0,0]}){
 if(!Number.isFinite(scale)||scale<=0)throw Error('Invalid camera chart scale');
 const q=new T.Quaternion(...quaternion),v=new T.Vector3(...s.position).sub(new T.Vector3(...origin)).multiplyScalar(scale).applyQuaternion(q).add(new T.Vector3(...offset));
 return {...s,position:v.toArray(),quaternion:q.clone().multiply(new T.Quaternion(...s.quaternion)).toArray(),
  up:new T.Vector3(...s.up).applyQuaternion(q).toArray(),near:s.near*scale,far:s.far*scale};
}
export function bridgePlanet(T,planet,base,center,radius){
 return similarity(T,base,{offset:planet.center,scale:planet.radius/radius,quaternion:planet.quaternion,origin:center});
}
export function maxNdcError(T,worldCamera,chartCamera,positions,transform){
 let e=0;for(const p of positions){
  const a=new T.Vector3(...p).project(worldCamera),b=new T.Vector3(...transform(p)).project(chartCamera);
  e=Math.max(e,Math.hypot(a.x-b.x,a.y-b.y));
 }
 return e;
}
