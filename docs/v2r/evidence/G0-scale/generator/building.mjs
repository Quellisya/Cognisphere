// Metres, +Y up, entrance +Z. Recipes are persisted externally, never inferred from a title.
import {palette} from '../../A9/neighborhood/district-kit.mjs';
import {ART_REVISION, colors, enrich} from './art-revision-2.mjs';
export {ART_REVISION};
export const VERSION=1, ARCHETYPES=['arcade','terrace','rotunda'], STYLES=['jade','copper','slate'];
export const materials={...palette, ...colors, jade:palette.roof, patina:palette.copper, slate:palette.metal, glass:[0x9ccfd2,.16,.1]};
const pick=(seed,salt)=>{let v=(seed^Math.imul(salt,0x9e3779b1))>>>0;v=Math.imul(v^(v>>>16),0x85ebca6b);return (v^(v>>>13))>>>0};
export function describeBuilding(record,{lod='near',revision=record.recipe?.artRevision??1}={}){
 if(![1,2].includes(revision)||![1,2].includes(record.recipe?.artRevision??1))throw Error('Unsupported art revision');
 const {recipe:r,stage,knowledgeId}=record;
 if(r?.version!==1||!Number.isInteger(r.seed)||r.seed<0||r.seed>4294967295||!ARCHETYPES.includes(r.archetype)||!STYLES.includes(r.style)||!Number.isInteger(stage)||stage<0||stage>4||!['near','mid','far'].includes(lod))throw Error('Unsupported building recipe/stage/LOD');
 const v=(name,i)=>{const n=r.components?.[name]??pick(r.seed,i)%3;if(!Number.isInteger(n)||n<0||n>2)throw Error('Invalid '+name);return n};
 const a=r.archetype,coat={jade:'jade',copper:'patina',slate:'slate'}[r.style], win=v('window',1),roof=v('roof',2),eq=v('equipment',3);
 const w=7+pick(r.seed,4)%4*.4,d=5+pick(r.seed,5)%4*.35,h=3.1+pick(r.seed,6)%3*.27,front=d/2,near=lod==='near',detail=lod!=='far',parts=[];
 const add=(role,material,x,y,z,sx,sy,sz,shape='box',rz=0)=>parts.push({role,material,shape,position:[x,y,z],scale:[sx,sy,sz],rotation:[0,0,rz]});
 add('parcel',revision===2?'sandstone':'stone',0,.08,0,w+2,.16,d+2);
 if(stage===0){add('earth','soil',0,.18,0,w,.14,d);if(detail){for(const x of [-1,1])for(const z of [-1,1])add('survey','wood',x*w*.47,.43,z*d*.45,.14,.55,.14);}return {knowledgeId,lod,stage,parts}}
 add('foundation',revision===2?'darktile':'tile',0,.28,0,w,.35,d);
 for(const x of [-1,1])for(const z of [-1,1])add('frame','metal',x*(w/2-.22),stage===1?1:.46+h/2,z*(front-.23),.32,stage===1?1.1:h,.32);
 if(stage===1){add('construction','wood',0,.64,-front*.7,w*.57,.35,.55);if(detail)for(const x of [-1,1])add('brace','copper',x*w*.32,.91,front*.85,.12,1.3,.15,'box',x*.55);return {knowledgeId,lod,stage,parts}}
 const deck=.46, ceiling=deck+h;
 add('rear-wall',revision===2?'tealpanel':'ceramic',0,deck+h/2,-front+.15,w,h,.3);
 for(const x of [-1,1])add('side-wall',revision===2?'darktile':'chalk',x*(w/2-.14),deck+h/2,0,.28,h,d);
 add('roof','metal',0,ceiling,0,w+.35,.28,d+.35);
 if(a==='arcade'){for(const x of [-1,1])add('roof-wing',coat,x*w*.25,ceiling+.45,0,w*.53,.25,d+.46,'box',x*(revision===2?-.20:.20));
 if(revision===2)add('gable-fill',coat,0,ceiling+.12,0,w,.72,d,'gable');
 add('porch',coat,0,ceiling-.42,front+.4,w*.8,.16,1);}
 if(a==='terrace'){add('setback','ceramic',w*.15,ceiling+.65,-.45,w*.55,1.1,d*.67);add('upper-roof',coat,w*.15,ceiling+1.27,-.45,w*.6,.22,d*.72);}
 if(a==='rotunda'){add('lantern-drum','chalk',0,ceiling+.5,0,w*.65,.9,d*.75,'drum');add('lantern-dome',coat,0,ceiling+.92,0,w*.73,1.5,d*.84,'dome')}
 if(roof===1)add('cornice',coat,0,ceiling+.16,front,w+.47,.22,.32);
 if(roof===2)add('ridge','copper',-w*.35,ceiling+.34,0,.23,.34,d+.43);
 if(detail){const door=1.5;
 for(const s of [-1,1]){add('door-jamb','copper',s*door*.5,deck+h*.42,front,.14,h*.84,.19);const width=w*.5-door*.5-.25,mid=s*(door*.5+width*.5);
 add('window','glass',mid,deck+h*.49,front,width,h*.8,.065);
 for(let k=1;k<=1+win;k++)add('mullion','metal',s*(door*.5+width*k/(win+2)),deck+h*.48,front+.03,.09,h*.83,.1);}
 add('door-header','metal',0,deck+h*.83,front,door+.25,.18,.24);
 add('signboard',coat,0,ceiling-.17,front+.13,2.1,.34,.14);
 add('desk','wood',-.8,deck+.72,0,2.4,.18,.8);
 add('desk-base',revision===2?'darkwood':'chalk',-.8,deck+.35,0,1.7,.68,.47);
 add('rear-shelf','wood',w*.22,deck+1.1,-front+.56,w*.32,.15,.8);
 if(near){for(let k=0;k<5;k++)add('folio',k%2?'chalk':'roof',w*.11+k*.23,deck+1.37,-front+.54,.15,.42,.48);
 for(const x of [-1,1])add('porch-lamp','lamp',x*(w/2-.3),deck+2.2,front+.11,.21,.4,.15);
 for(let k=0;k<3;k++)add('entry-step','stone',0,.13+k*.1,front+.77-k*.19,2.2,.10+k*.1,.32);}}
 if(stage>=3){const x=-w*.35;add('service-core','metal',x,ceiling+.54,-d*.21,1.2,1.0,1.15,eq===1?'drum':'box');
 if(detail){for(let j=0;j<2+eq;j++)add('vent-vane','chalk',x,ceiling+.31+j*.18,-d*.21+.59,.86,.065,.09);
 add('service-duct','copper',x,ceiling+.2,-d*.04,.34,.3,d*.32);}}
 if(stage===4){add('beacon-mast','copper',w*.32,ceiling+1.03,d*.23,.22,2.05,.22);add('beacon','lamp',w*.32,ceiling+2.04,d*.23,.65,.5,.65,'drum');
 if(detail){add('terrace-bed','wood',-w*.3,.62,front+.38,1.75,.46,.61);for(const k of [-.55,0,.55])add('plant','leaf',-w*.3+k,1,front+.38,.55,.72,.54,'dome');}}
 if(revision===2&&detail){if(near)enrich(add,{a,w,d,h,front,deck,ceiling,coat,stage,near});else{
 add('facade-belt',coat,0,ceiling-.15,front+.12,w,.3,.25);add('portal-hood',coat,0,deck+2.73,front+.37,2.4,.23,.81);
 for(const s of [-1,1])add('side-base','darktile',s*(w/2+.05),deck+.18,0,.18,.34,d-.14);
 }}
 return {knowledgeId,lod,stage,parts};
}
export function createBuildingKit(T){
 const geom=(kind)=>{const v=[];const tri=(a,b,c)=>v.push(...a,...b,...c);const quad=(a,b,c,d)=>{tri(a,b,c);tri(a,c,d)};
 if(kind==='box'){for(const [axis,sign] of [[0,1],[0,-1],[1,1],[1,-1],[2,1],[2,-1]]){const at=(u,w)=>{const p=[0,0,0];p[axis]=sign*.5;p[(axis+1)%3]=u;p[(axis+2)%3]=w*sign;return p};quad(at(-.5,-.5),at(.5,-.5),at(.5,.5),at(-.5,.5));}}
 else if(kind==='gable'){const a=[-.5,0,-.5],b=[.5,0,-.5],c=[0,1,-.5],d=[-.5,0,.5],e=[.5,0,.5],f=[0,1,.5];tri(a,c,b);tri(d,e,f);quad(a,b,e,d);quad(a,d,f,c);quad(b,c,f,e);}
 else{const point=(i,r,y)=>[r*Math.cos(i*Math.PI/6),y,r*Math.sin(i*Math.PI/6)];
 for(let i=0;i<12;i++){if(kind==='drum'){const a=point(i,.5,-.5),b=point(i+1,.5,-.5),c=point(i+1,.5,.5),d=point(i,.5,.5);quad(a,d,c,b);tri([0,.5,0],c,d);tri([0,-.5,0],a,b);}
 else{const ring=(i,j)=>point(i,.5*Math.cos(j*Math.PI/8),Math.sin(j*Math.PI/8));for(let j=0;j<3;j++)quad(ring(i,j),ring(i,j+1),ring(i+1,j+1),ring(i+1,j));tri(ring(i,3),[0,1,0],ring(i+1,3));tri([0,0,0],ring(i,0),ring(i+1,0));}}}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(new Float32Array(v),3));g.computeVertexNormals();g.computeBoundingSphere();return g;};
 const geometry=Object.fromEntries(['box','drum','dome','gable'].map(k=>[k,geom(k)]));
 const material=Object.fromEntries(Object.entries(materials).map(([key,[color,roughness,metalness]])=>[key,new T.MeshStandardMaterial({color,roughness,metalness,...(key==='glass'?{transparent:true,opacity:.23,depthWrite:false,side:T.DoubleSide??2}:{}),...(key==='lamp'?{emissive:color,emissiveIntensity:.68}:{})})]));
 let closed=false;
 return {geometry,material,build(record,opts){if(closed)throw Error('disposed');const result=describeBuilding(record,opts),g=new T.Group();g.userData={knowledgeId:record.knowledgeId,stage:result.stage,lod:result.lod};
 if(opts?.batchNear&&T.InstancedMesh&&T.Object3D){
 const groups=new Map();for(const p of result.parts){const key=p.shape+'|'+p.material;if(!groups.has(key))groups.set(key,[]);groups.get(key).push(p)}
 const obj=new T.Object3D();for(const rows of groups.values()){
 const first=rows[0],m=new T.InstancedMesh(geometry[first.shape],material[first.material],rows.length);
 m.name='merged:'+first.shape+':'+first.material;m.userData.roles=rows.map(p=>p.role);
 rows.forEach((p,i)=>{obj.position.fromArray(p.position);obj.scale.fromArray(p.scale);obj.rotation.set(...p.rotation);obj.updateMatrix();m.setMatrixAt(i,obj.matrix);});m.instanceMatrix.needsUpdate=true;m.computeBoundingSphere?.();g.add(m);
 }return g;}
 for(const p of result.parts){const m=new T.Mesh(geometry[p.shape],material[p.material]);m.name=p.role;m.position.fromArray(p.position);m.scale.fromArray(p.scale);m.rotation.set(...p.rotation);g.add(m)}return g},
 dispose(){if(closed)return;closed=true;Object.values(geometry).forEach(x=>x.dispose());Object.values(material).forEach(x=>x.dispose());}};
}

// Reversible presentation only: assemble from previous actual stage, with old pieces fixed.
// Replay uses absolute progress, never elapsed wall time or gameplay writes.
export function sampleAssembly(record,{lod='near',progress=1,revision=record.recipe?.artRevision??1}={}){
 if(!Number.isFinite(progress)||progress<0||progress>1)throw Error('progress must be [0,1]');
 const target=describeBuilding(record,{lod,revision});
 if(record.stage===0||progress===1)return target;
 const prior=describeBuilding({...record,stage:record.stage-1},{lod,revision});
 if(progress===0)return prior;
 const key=p=>p.role+':'+p.position[0]+':'+p.position[2];
 const old=new Map();for(const p of prior.parts){const k=key(p);if(!old.has(k))old.set(k,[]);old.get(k).push(p);}
 const order=role=>['parcel','earth','foundation','survey','construction','brace'].includes(role)?0:
 ['frame','rear-wall','side-wall','setback','lantern-drum','beacon-mast'].includes(role)?1:
 /roof|cornice|ridge|porch$|dome|door|window|mullion/.test(role)?2:
 /lamp|beacon$|plant|folio/.test(role)?4:3;
 const parts=[];
 for(const p of target.parts){
  const prev=old.get(key(p))?.shift();if(prev){const blend=(v,i)=>v+(p.position[i]-v)*progress;
   parts.push({...p,position:prev.position.map(blend),scale:prev.scale.map((v,i)=>v+(p.scale[i]-v)*progress)});continue;}
  const f=Math.min(1,Math.max(0,progress*3.5-order(p.role)*.61));if(f===0)continue;
  const y=(1-f)*(1-f)*Math.min(1.5,.35+p.scale[1]*.25);parts.push({...p,position:[p.position[0],p.position[1]+y,p.position[2]]});
 }
 return {...target,parts};
}