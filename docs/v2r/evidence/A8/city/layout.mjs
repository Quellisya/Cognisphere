import {sampleTerrain,shore} from '../terrain/terrain.mjs';
export const CITY_SEED=41717;
export const sites={
 landmark:{id:'landmark.ai.core',x:0,z:0,w:126,d:126},
 matrix:{id:'math.matrix-multiplication.research-center',x:165,z:-75,w:40,d:40},
 foldleaf:{id:'generic.foldleaf.library',x:100,z:50,w:38,d:38},
 eastTerrace:{id:'E17.K-ATTN',x:225,z:-75,w:32,d:28},
 tidalWalk:{id:'surface.ai.tidal-walk',x:-80,z:shore(-80)-6,w:17,d:14}};
export function hash(x,z,s=0){let n=Math.imul(x+0x2ee7,0x9e3779b1)^Math.imul(z+0x175,0x27d4eb2d)^Math.imul(s+1,0x85ebca6b);n=Math.imul(n^(n>>>16),0x21f0aaad);return ((n^(n>>>15))>>>0)/4294967296;}
export function planCity(seed=CITY_SEED){
 const lots=[],parks=[],arteries=[],lamps=[];
 const X=[-280,-224,-168,-112,-56,0,56,112,168,224,280],Z=[-240,-192,-144,-96,-48,0,48,96,144];
 const r=(i,j,k)=>hash(i,j,seed+k);
 for(let i=0;i<X.length-1;i++)for(let j=0;j<Z.length-1;j++){
 const x=(X[i]+X[i+1])/2,z=(Z[j]+Z[j+1])/2, w=23+10*r(i,j,1),d=19+9*r(i,j,2);
 if(Object.values(sites).some(s=>Math.abs(x-s.x)<(s.w+w)/2+7&&Math.abs(z-s.z)<(s.d+d)/2+5))continue;
 const civic=Math.abs(x)<55&&z>0;
 if(civic||r(i,j,3)<.12){parks.push({x,z});continue}
 const type=z>55?'harbor':x< -70?'workshop':z< -114?'courtyard':'archive';
 const h= type==='harbor'?7+7*r(i,j,5):type==='workshop'?10+13*r(i,j,5):type==='courtyard'?14+27*r(i,j,5):15+17*r(i,j,5);
 lots.push({id:'district.'+type+'.'+i+'.'+j,type,x,z,w,d,h,accent:r(i,j,7)>.62})
 }
 // Grid streets leave original facilities intact; gaps at podium become the court's actual pedestrian surface.
 const strip=(x,z,axis,len)=>{const dx=axis==='x'?len/2:0,dz=axis==='z'?len/2:0;
 if(Object.values(sites).some(s=>Math.abs(s.x-x)<s.w/2+dx&&Math.abs(s.z-z)<s.d/2+dz))return;
 arteries.push({x,z,axis,len});};
 for(const x of X){for(let z=-240;z<shore(x)-12;z+=8){strip(x,z+4,'z',8);if((z+240)%48===0&&Math.abs(x)>63)lamps.push([x+4,z])}}
 for(const z of Z){for(let x=-280;x<280;x+=8)strip(x+4,z,'x',8)}
 return {seed,lots,parks,arteries,lamps};
}
