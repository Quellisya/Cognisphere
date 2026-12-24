// Generates visual evidence from the same live sampling, not a runtime texture.
import fs from 'node:fs';import {sampleTerrain,R,anchorXZ,surfaceColor} from './terrain.mjs';
const color={'deep-ocean':[43,86,111],'tidal-shallows':[87,153,157],'salt-marsh':[172,168,112],'civic-lowland':[133,157,122],'inland-meadow':[113,150,107],'montane-forest':[72,117,102],'alpine-rock':[151,151,134],'ice-cap':[213,225,227]};
const W=960,H=336,raw=Buffer.alloc(W*H*3);
for(let y=0;y<H;y++)for(let x=0;x<W;x++){const left=x<480;let e,s,spacing;
 if(left){e=(x-240)*10;s=(y-150)*10;spacing=10}else{const a=(x-480-240)/158,b=(y-168)/158,d=Math.hypot(a,b);if(d>=1){raw.set([10,19,29],3*(y*W+x));continue}let theta=Math.asin(d);e=a*theta/(d||1)*R;s=b*theta/(d||1)*R;spacing=150}
 const v=sampleTerrain(e,s),m=sampleTerrain(e-spacing,s-spacing).height,sh=1+Math.max(-.36,Math.min(.32,(v.height-m)/spacing*.3));
 let c=(v.water?color[v.biome]:surfaceColor(v,e,s).map(t=>255*t**.45)).map(i=>Math.min(255,Math.round(i*sh)));
 if(left){for(const [ex,sz] of Object.values(anchorXZ)){const d=Math.hypot(e-ex,s-sz);if(d>=35&&d<46)c=[248,194,86]}}
 raw.set(c,3*(y*W+x));}
const {deflateSync}=await import('node:zlib');const table=Uint32Array.from({length:256},(_,i)=>{let j=i;for(let k=0;k<8;k++)j=(j&1)?(0xedb88320^(j>>>1)):(j>>>1);return j>>>0});
function chunk(name,data){let type=Buffer.from(name),cr=0xffffffff;for(const c of Buffer.concat([type,data]))cr=table[(cr^c)&255]^(cr>>>8);let buf=Buffer.alloc(12+data.length);buf.writeUInt32BE(data.length);type.copy(buf,4);data.copy(buf,8);buf.writeUInt32BE((cr^0xffffffff)>>>0,8+data.length);return buf}
const ihdr=Buffer.alloc(13);ihdr.writeUInt32BE(W);ihdr.writeUInt32BE(H,4);ihdr[8]=8;ihdr[9]=2;
const rows=Buffer.alloc((3*W+1)*H);for(let y=0;y<H;y++)raw.copy(rows,(3*W+1)*y+1,3*W*y,3*W*(y+1));
fs.writeFileSync(new URL('./survey.png',import.meta.url),Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]),chunk('IHDR',ihdr),chunk('IDAT',deflateSync(rows)),chunk('IEND',Buffer.alloc(0))]));

