// Original deterministic geometry/weather helpers. World-space y is radial height at the bay.
export const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
export const smooth=(a,b,x)=>{const t=clamp((x-a)/(b-a));return t*t*(3-2*t)};
export function random32(seed){let s=seed>>>0;return ()=>{s=(Math.imul(1664525,s)+1013904223)>>>0;return s/4294967296}}
export const drift=(t)=>[122*Math.sin(t*.008),78*Math.sin(t*.011)];
export function cloudBanks(R=36000){
 const rand=random32(0x438be1), clouds=[];
 function bank(e,s,h,w,d,y){clouds.push({e,s,h,w,d,y,seed:Math.floor(rand()*1e7)})}
 bank(-458,1170,735,435,340,232);bank(-125,-40,700,480,360,225);bank(480,-690,775,515,335,176);bank(-870,580,620,475,440,165);
 for(let i=0;i<46;i++){const a=rand()*6.28318,r=1000+16500*rand();bank(Math.cos(a)*r,Math.sin(a)*r,535+rand()*310,380+rand()*1080,300+rand()*560,105+rand()*113)}
 for(let i=0;i<105;i++){const a=rand()*6.28318,r=R*Math.acos(1-2*rand());bank(Math.cos(a)*r,Math.sin(a)*r,650+rand()*150,650+rand()*1500,600+rand()*700,110+rand()*150)}
 return clouds
}
export function expPoint(e,h,s,R,C){const d=Math.hypot(e,s),a=d/R,k=d?(R+h)*Math.sin(a)/d:1+h/R;return [C[0]+e*k,C[1]+(R+h)*Math.cos(a),C[2]+s*k]}
export function localCloudDensity(e,h,s,t,banks){
 const [dx,dz]=drift(t);let cloud=0;
 for(const b of banks){const q=((e-b.e-dx)/b.w)**2+((s-b.s-dz)/b.d)**2+((h-b.h)/b.y)**2; cloud=Math.max(cloud,1-smooth(.20,1.10,q))}
 return cloud;
}
export function wetness(kind,surface){const v=clamp(kind);return surface==='water'?1:surface==='sheltered'?v*.16:surface==='exposed'?v:0}
export function profile(env={}){const id=String(env.weather??env.preset??env.id??'clear').toLowerCase();const rainy=/rain|storm|shower|雨/.test(id),after=/post|after|雨后/.test(id);const num=(...xs)=>xs.find(Number.isFinite);return {rain:clamp(num(env.rainIntensity,env.precipitation,env.rain,after?0:rainy?.75:0)),wet:clamp(num(env.wetness,env.surfaceWetness,rainy?1:.03)),coverage:clamp(num(env.cloudCoverage,env.cloudCover,rainy?.87:.44))}}

