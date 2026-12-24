// Metres, +X east, +Z south. Deterministic cosmetic state; no writes.
import {sampleTerrain,shore} from '../../A8/terrain/terrain.mjs';
const loops={resident:[[-221.6,-141.6],[-170.4,-141.6],[-170.4,-98.4],[-221.6,-98.4]], shuttle:[[-224,-144],[-168,-144],[-168,-96],[-224,-96]],freight:[[-112,48],[-168,48],[-168,96],[-112,96]],ferry:[[-215,68],[25,103],[255,58],[260,-132],[-196,-151]],ship:[[-280,300],[-100,283],[90,289],[270,310],[130,326],[-90,329]]};
export {loops};
const speed={resident:1.25,shuttle:6.2,freight:3.6,ferry:14,ship:4};
const counts=[[3,1,1,1,1],[7,2,1,1,1],[12,3,2,2,2],[18,4,3,3,2],[24,5,4,4,3]];
function path(points,d){const segments=points.map(([x,z],i)=>Math.hypot(x-points[(i+1)%points.length][0],z-points[(i+1)%points.length][1]));const total=segments.reduce((a,b)=>a+b,0);d=((d%total)+total)%total;for(let i=0;i<segments.length;i++){let [x,z]=points[i],[u,v]=points[(i+1)%points.length],l=segments[i];if(d<l||i===segments.length-1)return {x:x+(u-x)*d/l,z:z+(v-z)*d/l,yaw:Math.atan2(u-x,v-z),phase:d/l};d-=l;}}
export function sampleActors({stage=0,seed=41717,t=0}={}){const actors=[];Object.keys(loops).forEach((role,j)=>{for(let i=0;i<counts[Math.max(0,Math.min(4,Math.floor(stage)))][j];i++){let a=path(loops[role],t*speed[role]+seed%157+i*(role==='resident'?13.71:53.83)+j*19);let y=role==='ship'?.5:role==='ferry'?85+2*Math.sin(t*.12+i):sampleTerrain(a.x,a.z).height+.20;actors.push({...a,y,role,id:role+'.'+i,beat:t*(role==='resident'?5.9:2.2)+i});}});return actors;}
export const waterClearance=(x,z)=>z-shore(x);
