// Project-original Cognisphere A6 comparison input; repository LICENSE.
// JavaScript Number time, specified Math.imul PRNG; output is little-endian host Float32 XYZ points.
export const RAIN_SEED=620118, MAX_RAIN=2048;
const base=new Float64Array(MAX_RAIN*5);
let state=RAIN_SEED>>>0;
function u(){state=(Math.imul(state,1664525)+1013904223)>>>0;return (state+.5)/4294967296;}
for(let i=0;i<MAX_RAIN;i++){const j=i*5;base[j]=u()*66;base[j+1]=u()*36;base[j+2]=u()*66;base[j+3]=.78+.42*u();base[j+4]=.34+.58*u();}
function wrap(x,n){return x-Math.floor(x/n)*n;}
// Rain is fixed in world coordinates. Wrapping with eye bounds preserves global phase as camera flies.
// Individual deterministically varied fall speed; stalk is prior position, input/output arrays may be reused.
export function rainFrame(count,timeSec,eye,out=new Float32Array(count*6)){
 if(!Number.isInteger(count)||count<0||count>MAX_RAIN||out.length<count*6||!Number.isFinite(timeSec))throw new RangeError("A6 rain frame");
 const x0=eye[0]-33,y0=eye[1]-11,z0=eye[2]-33;
 for(let i=0;i<count;i++){let j=i*5,k=i*6;let v=base[j+3],len=base[j+4];
  let x=x0+wrap(base[j]+3.1*v*timeSec-x0,66), y=y0+wrap(base[j+1]-17*v*timeSec-y0,36),z=z0+wrap(base[j+2]+1.4*v*timeSec-z0,66);
  out[k]=x;out[k+1]=y;out[k+2]=z;out[k+3]=x-len*3.1/17;out[k+4]=y+len;out[k+5]=z-len*1.4/17;
 }
 return out;
}
