// Original A7 foldleaf kit. No network, Three or Node APIs: usable in a browser worker or main thread.
const enc=new TextEncoder(), norm=v=>{let l=Math.hypot(...v); return v.map(x=>x/(l||1))};
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],sub=(a,b)=>a.map((x,i)=>x-b[i]);
function hash(v){let n=2166136261;for(const b of enc.encode(v))n=Math.imul(n^b,16777619);n=Math.imul(n^(n>>>16),0x85ebca6b);n=Math.imul(n^(n>>>13),0xc2b2ae35);return (n^(n>>>16))>>>0}
const palettes=[
 ['G01 foundation basalt',[.083,.106,.12],.76,.13],['G02 shell ceramic',[.66,.69,.63],.38,.34],
 ['G03 rail gunmetal',[.092,.145,.147],.33,.69],['G04 seamed jade roof',[.072,.218,.19],.45,.48],
 ['G05 warm brass',[.68,.38,.145],.31,.72],['G06 vestibule light',[1,.69,.27],.4,0,[.89,.52,.17]],
 ['G07 clear laminated glass',[.40,.63,.65,.22],.13,.02],['G08 bench timber',[.26,.129,.065],.58,.05],
 ['G09 planting patina',[.115,.27,.195],.81,0],['G10 blue instrument',[.12,.57,.63],.32,.34,[.09,.28,.32]],
 ['G11 sandstone pathway',[.50,.46,.374],.74,.01],['G12 inset soil',[.13,.112,.077],.95,0],
 ['G13 page stacks',[.74,.68,.48],.72,.04],['G14 roof underside',[.15,.211,.208],.64,.2]];
export function buildGeneric(domain='潮汐声学',seed=41,{lod='near',profile={}}={}){
 domain=String(domain).normalize('NFC'); seed=String(seed); let fine=lod!=='far',choices={};
 const choose=(key,n)=>{let skip=profile.modules?.[key];let k=Number.isInteger(skip)&&skip>=0&&skip<n?skip:hash(domain+'|'+seed+'|'+key)%n;choices[key]=k;return k};
 const wc=choose('window',3),rc=choose('canopy',3),ic=choose('interior',3),pc=choose('plant',3),uc=choose('service',3),gc=choose('garden',3);
 // Optional capability/needs input controls content without needing a hardcoded field name.
 const purposes=['archive','instrument','exhibit'],purpose=purposes.includes(profile.purpose)?profile.purpose:purposes[ic];
 const groups=[]; let g;
 function slot(id,stage,kind,variant,idPos=[0,0,0]){g={id,stage,kind,variant,idPos,bat:new Map()};groups.push(g)}
 function tri(m,a,b,c){const n=norm(cross(sub(b,a),sub(c,a)));if(!n.some(x=>x))return;let bucket=g.bat.get(m);if(!bucket){g.bat.set(m,bucket={p:[],n:[]})}bucket.p.push(...a,...b,...c);bucket.n.push(...n,...n,...n)}
 function quad(m,a,b,c,d){tri(m,a,b,c);tri(m,a,c,d)}
 // XZ contour clockwise when seen from above => top polygon normal +Y.
 function prism(m,pts,lo,hi){const n=pts.length,cx=pts.reduce((s,p)=>s+p[0],0)/n,cz=pts.reduce((s,p)=>s+p[1],0)/n;
 for(let i=0;i<n;i++){let a=pts[i],b=pts[(i+1)%n],A=[a[0],lo,a[1]],B=[b[0],lo,b[1]],C=[b[0],hi,b[1]],D=[a[0],hi,a[1]];
  tri(m,[cx,hi,cz],D,C);tri(m,[cx,lo,cz],B,A);quad(m,A,B,C,D)}}
 function box(m,x,y,z,w,h,d,cut=0){if(w<=0||h<=0||d<=0)return; const a=w/2,b=d/2,c=Math.min(cut,a*.48,b*.48);
 let p=c?[[x-a+c,z-b],[x-a,z-b+c],[x-a,z+b-c],[x-a+c,z+b],[x+a-c,z+b],[x+a,z+b-c],[x+a,z-b+c],[x+a-c,z-b]]:[[x-a,z-b],[x-a,z+b],[x+a,z+b],[x+a,z-b]];prism(m,p,y-h/2,y+h/2)}
 function rod(m,A,B,r,n=8,r2=r){let d=norm(sub(B,A));let u=norm(cross(Math.abs(d[1])>.8?[1,0,0]:[0,1,0],d)),v=cross(d,u);
 const pt=(q,k,j)=>q.map((x,i)=>x+k*(u[i]*Math.cos(2*Math.PI*j/n)+v[i]*Math.sin(2*Math.PI*j/n)));
 for(let j=0;j<n;j++){let a=pt(A,r,j),b=pt(A,r,j+1),c=pt(B,r2,j+1),dd=pt(B,r2,j);quad(m,a,b,c,dd);tri(m,A,b,a);tri(m,B,dd,c)}}
 function shell(m,left,ridge,right,front,back,t){for(let k=0;k<2;k++){let [a,b]=k?[ridge,right]:[left,ridge];const A=[...a,back],B=[...b,back],C=[...b,front],D=[...a,front];const lo=v=>[v[0],v[1]-t,v[2]];quad(m,D,C,B,A);quad(13,lo(A),lo(B),lo(C),lo(D));quad(1,A,B,lo(B),lo(A));quad(1,D,lo(D),lo(C),C);if(k===0)quad(2,A,lo(A),lo(D),D);if(k===1)quad(2,B,C,lo(C),lo(B));}}
 slot('plot.base',0,'environment','terraced-plinth');box(0,0,-.16,0,24,.32,20,.45);box(11,0,.045,0,23.82,.09,19.82,.4);box(0,0,.3,-.12,21.3,.45,15.36,.32);box(11,0,.555,-.12,21.08,.09,15.17,.26);
 // Frontage terminates at plot border without hanging past neighbouring parcels.
 for(let j=0;j<4;j++)box(11,0,.09+j*.065,9.6-j*.46,5.5,.13+j*.13,.47,.07);
 slot('street.apron',0,'decoration','walk-drains');for(let s of [-1,1]){box(2,s*9.2,.1,8.45,3.8,.04,.14); if(fine)for(let i=0;i<9;i++)box(0,s*9.2+(i-4)*.39,.127,8.45,.22,.013,.085)}
 for(let s of [-1,1])for(let j=0;j<4;j++)box(11,s*11.05,.11,6.6-j*3.65,1.53,.06,3.49,.11);
 slot('frame.primary',1,'knowledge','three-nave-frame');
 for(let x of [-9.9,-3.42,3.76,9.9])for(let z of [-6.9,-3.5,0,3.5,6.85]){let h=Math.abs(x)<5?7.25:6.33;box(2,x,.6+h/2,z,.28,h,.37,.035);box(4,x,.79,z,.39,.26,.49,.045);if(fine)box(1,x,.91+h*.45,z,.16,h*.82,.42,.02)}
 box(7,0,.67,0,19.94,.1,13.75,.16);
 slot('envelope.west',2,'knowledge',['ribbon','fins','x-brace'][wc]); side(-1);
 slot('envelope.east',2,'knowledge',['ribbon','fins','x-brace'][wc]); side(1);
 function side(s){let x=s*9.98;box(1,x,1,-.03,.28,.86,14.20);box(2,x,5.86,-.03,.34,.28,14.20);
 for(let j=0;j<4;j++){let z=-5.28+j*3.50;box(6,x,3.53,z,.08,4.08,3.27);box(2,x,3.63,z-1.56,.24,4.30,.105);
 box(4,x+s*.10,4.72,z,.10,.085,3.29);box(3,x+s*.14,1.56,z,.35,.13,3.42,.04);
 if(wc===1&&fine)for(let q of [-1,0,1])box(1,x+s*.23,3.58,z+q*.88,.51,3.80,.09);
 if(wc===2)rod(2,[x+s*.16,1.63,z-1.50],[x+s*.16,5.52,z+1.5],.074,6);
 if(wc===0&&fine)box(2,x,3.70,z,.21,.075,3.27)}}
 slot('envelope.rear',2,'knowledge','service-facade');box(1,0,2.86,-6.95,19.9,4.64,.28);for(let x of [-8.7,-4.3,0,4.3,8.7]){box(2,x,3.25,-7.12,.22,5.14,.34,.04);if(fine)box(2,x+1.52,2.20,-7.19,1.9,1.85,.13,.06)}
 box(2,1.66,1.95,-7.20,1.5,2.68,.15,.05);box(4,2.05,1.75,-7.32,.07,.43,.08);
 slot('envelope.front',2,'knowledge','paired-glazed-bays');for(let s of [-1,1]){let x=s*6.67;box(1,x,1.03,6.92,6.4,.86,.30);box(6,x,3.45,6.94,6.2,3.92,.07);box(2,x,5.52,6.95,6.48,.29,.29,.055);
 for(let j of [-1,0,1])box(2,x+j*2.98,3.48,7.02,.14,4.18,.22,.023);
 box(4,x,4.75,7.025,6.18,.09,.17);box(3,x,1.53,7.08,6.65,.16,.46,.045)}
 slot('entry.portal',2,'knowledge','double-reveal');for(let s of [-1,1]){box(1,s*2.53,2.95,6.98,1.70,4.7,.45,.045);box(2,s*1.76,2.79,7.04,.26,4.37,.48,.035);
 let x=s*.82;box(2,x,1.12,7.075,1.55,.98,.17,.03);box(6,x,3.06,7.085,1.49,2.86,.07);
 for(let d of [-.744,.744])box(2,x+d,2.84,7.09,.086,4.28,.18,.012);box(2,x,4.98,7.09,1.54,.11,.18);box(2,x,1.64,7.1,1.55,.11,.20);
 rod(4,[s*.24,1.66,7.27],[s*.24,2.16,7.27],.054,8);for(let y of [1.68,2.14])rod(4,[s*.24,y,7.13],[s*.24,y,7.27],.052,8)}
 box(1,0,5.38,7.0,6.77,.57,.52,.055);box(5,0,5.12,7.12,3.15,.05,.22);
 slot('entry.canopy',3,'functional',['cantilever','strut','louver'][rc]);box(3,0,5.62,7.55,6.73,.25,1.88,.18);box(4,0,5.53,8.43,6.49,.06,.10);
 for(let s of [-1,1])rod(2,[s*2.85,4.55,7.14],[s*2.85,5.48,8.16],.074,8);
 if(rc===1)for(let s of [-1,1])rod(1,[s*3.07,.56,8.10],[s*3.07,5.49,8.10],.095,8);
 if(rc===2)for(let j=-4;j<=4;j++)box(1,j*.66,5.86,7.65,.09,.21,1.67);
 const wings=[[-10.64,6.72,-7,9.7,-3.30,7.02],[-3.87,8.35,.12,12.63,4.18,8.75],[3.88,7.12,7.3,10.48,10.64,6.86]];
 wings.forEach(([x1,y1,x2,y2,x3,y3],i)=>{slot('roof.'+['west','nave','east'][i],3,'knowledge','folded-bay-'+i);shell(3,[x1,y1],[x2,y2],[x3,y3],7.75,-8.02,.35);rod(4,[x2,y2+.045,-8.01],[x2,y2+.045,7.74],.098,8);
 for(let x of [x1,x3]){let y=x===x1?y1:y3;rod(2,[x,y-.21,-8.02],[x,y-.21,7.75],.12,8);}
 for(let z of [-7.92,7.68]){rod(1,[x1,y1-.19,z],[x2,y2-.19,z],.145,5);rod(1,[x2,y2-.19,z],[x3,y3-.19,z],.145,5);}
 // Gable in-fill, front transom glass, dropped clerestories between raised folds.
 for(let z of [-6.9,6.9]){tri(z>0?6:1,[x1,y1-.34,z],[x3,y3-.34,z],[x2,y2-.34,z]);box(z>0?6:1,(x1+x3)/2,(Math.min(y1,y3)-.32+5.50)/2,z,x3-x1,Math.min(y1,y3)-.32-5.50,.1)}
 if(fine)for(let z=-7.2;z<7.4;z+=2.0){rod(2,[x1,y1+.024,z],[x2,y2+.024,z],.033,5);rod(2,[x2,y2+.024,z],[x3,y3+.024,z],.033,5)}
 if(i===1)for(let x of [x1,x3]){box(6,x,7.5,-.13,.09,1.22,15.18);for(let z of [-7,-3.5,0,3.5,7])box(1,x,7.55,z,.22,1.45,.14)}});
 slot('annex.east',3,'functional',['arcade','solar-lattice','sawtooth'][rc]);
 for(let j=0;j<3;j++){let z=3.6-j*3.68;
 if(rc===0){box(3,10.78,4.38,z,1.5,.23,3.53,.12);rod(4,[11.4,.3,z-1.43],[11.4,4.33,z-1.43],.102,8);rod(1,[10.04,3.10,z+1.42],[11.4,4.22,z+1.42],.091,8)}
 else if(rc===1){for(let k=0;k<5;k++){let zz=z-1.47+k*.73;rod(1,[10.03,5.73,zz],[11.58,4.76,zz],.115,5);box(3,10.93,5.1,zz,1.2,.095,.37,.065)}rod(4,[11.53,4.77,z-1.57],[11.53,4.77,z+1.57],.074,8)}
 else{for(let k of [-1,0,1]){let zz=z+k*.96;rod(1,[10.02,1.73,zz-.26],[11.58,5.80,zz+.30],.16,5);rod(4,[10.05,5.81,zz+.34],[11.58,5.8,zz+.30],.08,6)}}}
 slot('exhaust.twins',4,'functional','offset-wind-catchers');for(let i=0;i<2;i++){let x=-1.53+i*.82,z=-5.13,h=18-i*.68;box(1,x,(h+10)/2,z,.53,h-10,1.48,.07);box(2,x,h-.2,z,.61,.4,1.55,.08);if(fine)for(let j=0;j<7;j++)box(2,x,h-.64-j*.39,z+.738,.35,.12,.10)}
 slot('interior.furniture',4,'decoration',purpose);if(fine){for(let s of [-1,1]){let x=s*6.60;for(let z of [3.86,-1.14]){box(7,x,1.72,z,4.10,.21,1.32,.11);for(let t of [-1,1])box(2,x+t*1.48,1.20,z,.12,1.0,.89);
 if(purpose==='archive')for(let k=-2;k<=2;k++){box(12,x+k*.51,2.014,z,.37,.38,.54,.028);box(3,x+k*.51,2.016,z+.27,.35,.19,.035)}
 else if(purpose==='instrument'){for(let k of [-1,1]){rod(9,[x+k*.72,1.82,z],[x+k*.72,2.49,z],.28,8,.12);rod(4,[x+k*.72,2.47,z],[x+k*.72+.35,2.72,z],.07)}}
 else {for(let k of [-1,0,1]){rod(4,[x+k*.77,1.83,z],[x+k*.77,2.06,z],.26,8);rod(9,[x+k*.77,2.06,z],[x+k*.77,2.78,z],.29,5,.04)}}
 for(let k of [-1,1]){box(7,x+k*.93,1.08,z-1.1,.72,.12,.68,.07);box(2,x+k*.93,.85,z-1.1,.34,.36,.38)}}}
 for(let x of [-6,0,6])for(let z of [-2.8,3.7]){rod(2,[x,5.1,z],[x,6.04,z],.047,6);box(5,x,5.02,z,2.6,.12,.43,.07)}} else {for(let x of [-6,6])box(7,x,1.40,3.6,3,.72,1)}
 slot('service.rear',4,'functional',['radiator','catalyst','accumulator'][uc]);for(let i=0;i<2+uc;i++){let x=4.2+i*1.48;box(2,x,.91,-8.23,1.26,1.2,1.29,.14);
 if(uc===1)rod(4,[x,1.40,-8.23],[x,2.15,-8.23],.48,8,.35);else if(uc===2)box(9,x,1.78,-8.2,.82,.62,.87,.16);else if(fine)for(let j=0;j<5;j++)box(1,x,1.24+j*.115,-8.23,1.40,.065,1.43,.07)}
 for(let s of [-1,1])rod(2,[s*9.98,.55,-6.84],[s*9.98,6.43,-6.84],.124,8);
 slot('garden.edges',4,'decoration',['columnar','low-terrace','grove'][gc]);
 for(let s of [-1,1]){for(let j=0;j<2;j++){let x=s*(6.82+2.86*j),z=8.45;box(1,x,.34,z,2.48,.46,.99,.13);box(11,x,.59,z,2.44,.1,.96,.13);box(11,x,.67,z,2.03,.09,.67,.12);
 for(let k=0;k<2+(pc%2);k++){let xx=x+(k-.5*(1+pc%2))*.60,h=.80+.33*((j+k+gc)%3);rod(7,[xx,.67,z],[xx,.85+h*.35,z],.063,5);rod(8,[xx,.80,z],[xx,.80+h*.7,z],.19,6,.35);rod(8,[xx,.80+h*.7,z],[xx,.91+h,z],.35,6,.02)}}
 box(7,s*4.66,.63,8.62,1.66,.14,.53,.045);for(let k of [-.59,.59])box(2,s*4.66+k,.36,8.62,.12,.44,.48);
 rod(2,[s*3.43,.19,9.03],[s*3.43,2.63,9.03],.083,8);box(2,s*3.43,2.69,9.03,.39,.33,.39,.07);box(5,s*3.43,2.66,9.03,.42,.16,.42,.08)}
 const mats=palettes.map(([name,c,r,m,e])=>({name,doubleSided:true,pbrMetallicRoughness:{baseColorFactor:[...c.slice(0,3),c[3]??1],metallicFactor:m,roughnessFactor:r},...(c[3]?{alphaMode:'BLEND'}:{}),...(e?{emissiveFactor:e}:{})}));
 const bin=[],views=[],accessors=[];let size=0;
 function acc(a,type,range=false){const arr=new Float32Array(a),u=new Uint8Array(arr.buffer),i=views.length;views.push({buffer:0,byteOffset:size,byteLength:u.byteLength});bin.push(u);size+=u.byteLength;let k=type==='SCALAR'?1:3,o={bufferView:i,componentType:5126,count:a.length/k,type};if(range){let mn=Array(k).fill(Infinity),mx=Array(k).fill(-Infinity);for(let j=0;j<arr.length;j++){mn[j%k]=Math.min(mn[j%k],arr[j]);mx[j%k]=Math.max(mx[j%k],arr[j])}o.min=mn;o.max=mx}accessors.push(o);return accessors.length-1}
 const nodes=[{name:'generic.foldleaf.library',children:[],extras:{kind:'knowledge',grantsMastery:false}}],meshes=[],samplers=[],channels=[],slots=[];let triangles=0;
 const pivots={'plot.base':[0,0,0],'street.apron':[0,0,9.05],'frame.primary':[0,.6,0],'envelope.west':[-9.98,.6,0],'envelope.east':[9.98,.6,0],'envelope.rear':[0,.6,-6.95],'envelope.front':[0,.6,6.92],'entry.portal':[0,.6,7.075],'entry.canopy':[0,5.5,7.1],'roof.west':[-7,6.37,0],'roof.nave':[.12,8,0],'roof.east':[7.3,6.51,0],'annex.east':[10.04,.3,0],'exhaust.twins':[-1.12,10,-5.13],'interior.furniture':[0,.67,0],'service.rear':[4.2,.31,-8.23],'garden.edges':[0,.19,8.45]};
 for(const [i,s] of groups.entries()){let pivot=pivots[s.id];if(!pivot)throw Error('Unregistered slot '+s.id);let prim=[];for(let [m,b] of s.bat){triangles+=b.p.length/9;prim.push({attributes:{POSITION:acc(b.p.map((v,j)=>v-pivot[j%3]),'VEC3',true),NORMAL:acc(b.n,'VEC3')},material:m,mode:4})}
 const ni=nodes.length;nodes[0].children.push(ni);nodes.push({name:s.id,mesh:meshes.length,translation:pivot,extras:{stage:s.stage,kind:s.kind,variant:s.variant,stableSlot:s.id}});meshes.push({name:s.id,primitives:prim});
 const t=.16+s.stage*.80+(i%4)*.055, end=t+.67, dis=.6+s.stage*.35;
 const times=acc([0,t-.01,t,end,4.95],'SCALAR',true);
 for(let [path,values] of [['scale',[0,0,0,0,0,0,1,1,1,1,1,1,1,1,1]],['translation',[0,dis,0,0,dis,0,0,dis,0,0,0,0,0,0,0].map((v,j)=>v+pivot[j%3])]]){samplers.push({input:times,output:acc(values,'VEC3'),interpolation:'LINEAR'});channels.push({sampler:samplers.length-1,target:{node:ni,path}})}
 slots.push({id:s.id,stage:s.stage,kind:s.kind,variant:s.variant,mount:pivot,node:ni,mesh:meshes.length-1})}
 const manifest={schema:'a7-generic/1',assetId:'generic.foldleaf.library',domain,seed,profile:{purpose},lod,source:'A4 three-fold roof / 24x20m site; original A7 surfaces',axis:'glTF Y-up; outside +Z; metres',bounds:[[-12,-.32,-10],[12,18,10]],entranceAnchor:[0,1,7.85],entryInspection:{eye:[.824,1.20,11.17],target:[.824,1.20,7.16],surfaceDistanceM:4.01},streetSocket:[0,0,10],stageClip:'assemble.detached-preview',duration:4.95,grantsMastery:false,slots,choices,triangles};
 const parts=slots.map(s=>({id:s.id,label:s.id,model:'building',node:s.id,stage:s.stage,explode:[s.id.includes('west')?-4:s.id.includes('east')?4:0,1.2+s.stage*.9,s.id.includes('front')||s.id.includes('entry')?3:s.id.includes('rear')?-3:0],lod:'both'}));
 Object.assign(manifest,{id:manifest.assetId,label:'折页馆 · '+domain,kind:'generic',identity:{id:manifest.assetId,kind:'knowledge',grantsMastery:false},models:[{id:'building',lod:'both'}],parts,anchors:{entrance:manifest.entranceAnchor,road:manifest.streetSocket,focus:[0,5.4,0]},cameras:{overview:{position:[26,22,34],target:[0,5,0]},back:{position:[-24,15,-30],target:[0,5,0]},near:{position:manifest.entryInspection.eye,target:manifest.entryInspection.target,meters:4.01}},loops:[]});
 const js={asset:{version:'2.0',generator:'Cognisphere A7 Foldleaf kit'},scene:0,scenes:[{nodes:[0]}],nodes,meshes,materials:mats,bufferViews:views,accessors,buffers:[{byteLength:size}],animations:[{name:manifest.stageClip,samplers,channels}],extras:{assetId:manifest.assetId,choices,purpose}};
 const jb=enc.encode(JSON.stringify(js)),jl=(jb.length+3)&~3;let bytes=new Uint8Array(28+jl+size),v=new DataView(bytes.buffer);v.setUint32(0,0x46546c67,true);v.setUint32(4,2,true);v.setUint32(8,bytes.length,true);v.setUint32(12,jl,true);v.setUint32(16,0x4e4f534a,true);bytes.fill(32,20,20+jl);bytes.set(jb,20);v.setUint32(20+jl,size,true);v.setUint32(24+jl,0x004e4942,true);let pos=28+jl;for(let u of bin){bytes.set(u,pos);pos+=u.length}return {glb:bytes,manifest};
}
