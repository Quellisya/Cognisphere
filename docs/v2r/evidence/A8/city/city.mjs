import {sampleTerrain,shore} from '../terrain/terrain.mjs';
import {planetPoint as point,placeAt as orient} from '../runtime/world.mjs';
import {planCity,sites,hash} from './layout.mjs';
export const assetURLs={court:'../../A7/landmark/meridian-court.glb',cartridge:'../../A7/landmark/north-exchanger.glb',shell:'../../A7/research/research-center.glb',door:'../../A5/generic/runtime/foldleaf-entry.glb',plaque:'../../A5/generic/runtime/matrix-marker.glb',fold:'../../A7/generic/foldleaf.glb',walk:'../../A7/celestial/tidal-walk.glb',farShell:'../../A7/research/research-center-far.glb',farFold:'../../A7/generic/foldleaf-far.glb',farWalk:'../../A7/celestial/tidal-walk-far.glb'};
export async function createCity({THREE:T,loadGLB,placeAt=orient,seed}){
 const root=new T.Group();root.name='P-ML-01/A8/Tidebay'; const p=planCity(seed),anchors={},collisionBoxes=[],roofs=[],renders=[],bins=new Map();
 const ground=(x,z)=>sampleTerrain(x,z).height;
 const xyz=(x,z)=>[x,ground(x,z),z], add=(role,shape,x,y,z,a,b,c,rot=0)=>{const key=role+'|'+shape;if(!bins.has(key))bins.set(key,[]);bins.get(key).push([x,y,z,a,b,c,rot])};
 const B=(role,x,y,z,w,h,d)=>add(role,'box',x,y,z,w,h,d);
 function bounds(id,x,base,z,w,h,d,roof=false){const b={id,min:[x-w/2,base,z-d/2],max:[x+w/2,base+h,z+d/2],minX:x-w/2,maxX:x+w/2,minZ:z-d/2,maxZ:z+d/2,yTop:base+h};collisionBoxes.push(b);if(roof)roofs.push(b);}
 const g={}; for(const [k,s] of Object.entries(sites)){const a=xyz(s.x,s.z); anchors[k]=a;g[k]=new T.Group();g[k].name=s.id;placeAt(T,g[k],...a);root.add(g[k])}
 anchors.research=anchors.matrix;anchors.podium=anchors.landmark;anchors.ring=anchors.landmark;
 const glbs=await Promise.all(Object.entries(assetURLs).map(async([k,v])=>[k,await loadGLB(new URL(v,import.meta.url).href)]));const gl=Object.fromEntries(glbs);
 function asset(holder,key,pos){const s=gl[key].scene;holder.add(s);if(pos)s.position.fromArray(pos);s.traverse(o=>{if(o.isMesh){o.receiveShadow=true;o.castShadow=!o.material?.transparent}});return s}
 asset(g.landmark,'court');asset(g.landmark,'cartridge',[0,3,-32.5]);
 const nearResearch=new T.Group();g.matrix.add(nearResearch);asset(nearResearch,'shell');const door=asset(nearResearch,'door',[0,.91,7.18]);
 let leaf;door.traverse(o=>{if(o.name==='P01_RightLeaf'||gl.door.parser?.json.nodes?.[gl.door.parser?.associations?.get(o)?.nodes]?.name==='P01_RightLeaf')leaf=o});
 if(!leaf)throw Error('A5 entrance right leaf connector missing');asset(leaf,'plaque',[-1.015,2.91,-.018]);
 const lod=[['matrix',nearResearch,asset(g.matrix,'farShell'),360],['foldleaf',asset(g.foldleaf,'fold'),asset(g.foldleaf,'farFold'),270],['tidalWalk',asset(g.tidalWalk,'walk'),asset(g.tidalWalk,'farWalk'),220]];
 for(const [,near,far] of lod)far.visible=false;
 bounds('court-envelope',0,0,0,121,106,121);bounds('research-parcel',165,-.4,-75,25,18.8,21);bounds('foldleaf-parcel',100,-.5,50,25,19,21);bounds('tidal-pavilion',sites.tidalWalk.x,0,sites.tidalWalk.z,16,5,12);
 // Streets form a connected loop around the podium while the seaward axis stays open.
 for(const {x,z,axis,len} of p.arteries){const h=ground(x,z);B('road',x,h+.09,z,axis==='x'?len+.04:6.4,.19,axis==='z'?len+.04:6.4)}
 for(let x=-370;x<370;x+=5){const z=shore(x)-7,h=ground(x,z),slope=(shore(x+2.5)-shore(x-2.5))/5,ang=-Math.atan(slope),len=5*Math.hypot(1,slope);if(Math.abs(x-sites.tidalWalk.x)<10)continue;
 add('quay','box',x,h+.14,z,len+.14,.35,5,ang);add('rail','box',x,h+1.05,z+2.2,len+.14,.16,.14,ang);B('rail',x,h+.62,z+2.2,.17,1.3,.17)}
 for(const [x,z] of p.lamps){let h=ground(x,z);B('rail',x,h+2.6,z,.23,5.3,.23);B('lamp',x,h+5.25,z,.95,.48,.95)}
 function tree(x,z,scale=1){const h=ground(x,z);add('wood','trunk',x,h+2*scale,z,.67*scale,4.4*scale,.67*scale);add('foliage','leaf',x,h+5.3*scale,z,3.4*scale,5.5*scale,3.2*scale);add('sage','leaf',x+.38*scale,h+7.5*scale,z,2.4*scale,4*scale,2.6*scale)}
 for(const {x,z} of p.parks){B('garden',x,ground(x,z)+.07,z,39,.2,31);for(const xx of [-11,11])for(const zz of [-8,8])tree(x+xx,z+zz,.7+hash(x,z,zz)*.7);B('quay',x,ground(x,z)+.16,z,30,.2,3)}
 // Each district has a distinct massing, roof profile, entrances, windows and service yards.
 for(const l of p.lots){const {id,x,z,w,d,h,type,accent}=l;
 let corners=[[-1,-1],[-1,1],[1,-1],[1,1]].map(([a,b])=>ground(x+a*w/2,z+b*d/2)),lo=Math.min(...corners),y=Math.max(...corners)+.22;
 B('quay',x,(lo+y)/2-.04,z,w+1,y-lo+.16,d+1);bounds(id,x,lo,z,w,h+y-lo+(type==='workshop'?5.2:2.8),d); const regRoof=(xx,zz,ww,dd,top)=>roofs.push({minX:xx-ww/2,maxX:xx+ww/2,minZ:zz-dd/2,maxZ:zz+dd/2,yTop:top}); if(type==='courtyard'){regRoof(x,z-d*.32,w,d*.35,y+h+.6);for(const side of [-1,1])regRoof(x+side*w*.37,z+d*.1,w*.26,d*.75,y+h*.84+.6)}else regRoof(x,z,w,d,y+h+.8);
 const wall=type==='workshop'?'brick':type==='harbor'?'harborWall':'limestone',roof=accent?'verdigris':'slate';
 if(type==='courtyard'){const arm=w*.26;B(wall,x,y+h*.5,z-d*.32,w,h,d*.35);for(const side of [-1,1]){const xx=x+side*(w-arm)/2;B(wall,xx,y+h*.42,z+d*.1,arm,h*.84,d*.75);B(roof,xx,y+h*.84+.3,z+d*.1,arm+.8,.6,d*.75+.8);B('window',xx,y+h*.53,z+d*.478,arm*.78,1.1,.19)}B(roof,x,y+h+.3,z-d*.32,w+.8,.6,d*.35+1)}
 else {B(wall,x,y+h*.5,z,w,h,d);B(roof,x,y+h+.4,z,w+1,.8,d+1);
 if(type==='harbor'){for(let k=-1;k<=1;k++)add('verdigris','hip',x+k*w*.30,y+h+1.45,z,w*.36,2.4,d*.97);B('wood',x,y+2,z+d*.504,w*.4,4,.32)}
 if(type==='workshop'){add('rail','trunk',x-w*.27,y+h+2.4,z-d*.26,1.1,5,1.1);B('slate',x+w*.2,y+h+1.05,z,w*.24,1.9,d*.28)}
 if(type==='archive'){B('glass',x,y+h+1.1,z,w*.55,1.7,d*.46);B('verdigris',x,y+3.7,z+d*.54,w*.47,.6,3)}
 for(let floor=4;floor<h-1;floor+=4.9)for(const side of [-1,1])B('window',x,y+floor,z+side*d*.503,w*.83,.87,.22)}
 }
 // East terrace is the static A4 instrument at its own original site, never the matrix center.
 const ex=225,ez=-75;B('quay',ex,.3,ez,15,.6,13);B('limestone',ex,2.4,ez-1.4,7.6,3.86,4.8);B('glass',ex,2.45,ez+1.05,5.9,1.8,.2);B('verdigris',ex,4.42,ez-1.4,8,.32,5.4);bounds('E17',ex,0,ez-1.4,8,4.6,5.4,true);
 // Independent pedestrian spurs meet the original facility aprons.
 for(const [x,z,w,d] of [[165,-56.5,3.4,18],[100,76,3.4,40],[225,-55,3.5,16],[-80,shore(-80)-23,3.4,26]])B('quay',x,ground(x,z)+.13,z,w,.26,d);
 for(let k=0;k<80;k++){const x=-306-k%7*5+(k%2?645:0),z=-225+(k*29)%350;tree(x,z,.6+hash(k,0,12)*.65)}
 // A8 hillside woodland: deterministic patches, irregular spacing, open rocky ridge crowns.
 // Single canopy per 17m cell, sparse wetland coppice. Same terrain sample as the bay.
 let woodland=0,coastalCoppice=0; const planted=[];
 for(let ix=-53;ix<=53;ix++)for(let iz=-51;iz<=46;iz++){
   const x=ix*17.5+(hash(ix,iz,812)-.5)*12,z=iz*17.5+(hash(ix,iz,813)-.5)*12;
   if(Math.abs(x)<320&&z>-310&&z<shore(x)+24)continue;
   if(Math.hypot(x,z)>1200)continue;
   const a=sampleTerrain(x,z),h=a.height;
   if(a.water||h<1||h>225||z>shore(x)-12)continue;
   if(Object.values(sites).some(s=>Math.abs(s.x-x)<s.w/2+18&&Math.abs(s.z-z)<s.d/2+18))continue;
   // A4 cape, hook, islet, fork retain open arrival sight-lines.
   if([[-655,805],[555,595],[308,464],[-480,-280]].some(([ax,az])=>Math.hypot(x-ax,z-az)<35))continue;
   if(Math.abs(x)>286&&Math.abs(x)<365&&z>-250&&z<140)continue;
   const slope=Math.max(Math.abs(ground(x+3,z)-ground(x-3,z)),Math.abs(ground(x,z+3)-ground(x,z-3)))/6;
   if(slope>.75)continue;
   const pocket=(Math.sin(x*.019+z*.010)+Math.cos(z*.021-x*.009)+.7*Math.sin(x*.046-z*.036))/2.7;
   let density=(pocket+.35)*.64; if(h<20)density*=.46;
   if(hash(ix,iz,815)>density)continue;
   const sc=h>32?1.10+1.12*hash(ix,iz,816):.45+.6*hash(ix,iz,816);
   planted.push([x,z]);tree(x,z,sc);
   if(h>32)woodland++;else coastalCoppice++;
 }
 // Small paving details at intersections: corner planting, street markings and bench pockets.
 for(let x=-224;x<=224;x+=56)for(let z=-192;z<=96;z+=48){
   if(Object.values(sites).some(s=>Math.abs(s.x-x)<s.w/2+10&&Math.abs(s.z-z)<s.d/2+10))continue;
   if(z>=shore(x)-10)continue;
   const h=ground(x,z);B('quay',x,h+.19,z+4.6,6.4,.05,.18);
   B('quay',x+4.6,h+.19,z,.18,.05,6.4);
 }
 // Harbor silhouettes: working cranes at the wharves, supported lookout and separate tethered AI decks.
 for(const x of [-222,174]){const z=shore(x)-14,y=ground(x,z);B('quay',x,y+.35,z,8,.7,7);B('rail',x,y+5,z,1.1,10,1.3);B('verdigris',x+3.2,y+9.6,z,9,.46,.78);B('rail',x+7,y+7.1,z,.13,5,.15);B('wood',x-2,y+1,z+3,2.2,2,2);}
 for(const [x,z,y] of [[-293,-123,15],[293,-128,20]]){const h=ground(x,z);
 // Off the central viewing corridor; pylons, tethers and aft fins make suspension intentional rather than accidental.
 add('quay','trunk',x,h+.27,z,4.6,.55,4.6);for(const dx of [-2,2]){B('rail',x+dx,h+y*.50,z,.14,y,.14);B('rail',x+dx,h+y+.95,z,.13,1.75,.13)}
 add('verdigris','trunk',x,h+y,z,8.5,1,8.5);add('glass','trunk',x,h+y+.9,z,4,1.1,4);B('lamp',x,h+y+1.55,z,2.5,.22,2.5);bounds('tethered-deck.'+x,x,h,z,9,y+2,9);}
 const accessZ=shore(-80)-15;B('quay',-80,ground(-80,accessZ)+.14,(accessZ+144)*.5,3.6,.26,accessZ-144);
 const colors={road:0x46596a,quay:0xc0b6a4,rail:0x4a6266,lamp:0xffd388,garden:0x879d79,foliage:0x51796a,sage:0x829a7b,wood:0x826b53,brick:0xa28c74,harborWall:0xa2aea1,limestone:0xd9ccad,verdigris:0x568c8d,slate:0x536d80,window:0xffdc91,glass:0x91c3bb};
 const geos={box:new T.BoxGeometry(1,1,1),trunk:new T.CylinderGeometry(.48,.51,1,6),hip:new T.ConeGeometry(.7,1,4),leaf:new T.ConeGeometry(.61,1,7)};
 const mats={};for(const [key,rows] of bins){const [role,shape]=key.split('|'),m=mats[role]??=new T.MeshStandardMaterial({color:colors[role],roughness:.78,metalness:role==='rail'?.35:.05,emissive:role==='window'||role==='lamp'?colors[role]:0,emissiveIntensity:.15}),mesh=new T.InstancedMesh(geos[shape],m,rows.length);
 mesh.name='bay.'+key;const temp=new T.Object3D();rows.forEach(([x,y,z,w,h,d,rot],i)=>{placeAt(T,temp,x,y,z,rot);temp.scale.set(w,h,d);temp.updateMatrix();mesh.setMatrixAt(i,temp.matrix)});mesh.instanceMatrix.needsUpdate=true;mesh.computeBoundingSphere();mesh.receiveShadow=true;mesh.castShadow=!['road','quay','window','lamp','garden'].includes(role);root.add(mesh)}
 let lastWet=-1,lastNight=-1;function setEnvironment(f={}){let wet=f.wetness??0,night=f.nightFraction??(1-(f.daylight??1));if(wet!==lastWet){for(const k of ['road','quay','slate','verdigris'])if(mats[k])mats[k].roughness=.79-.50*wet;lastWet=wet}if(night!==lastNight){for(const k of ['lamp','window'])if(mats[k])mats[k].emissiveIntensity=.16+.99*night;lastNight=night}}
 function update(cameraLocal,f){if(f)setEnvironment(f);if(!cameraLocal)return;const a=Array.isArray(cameraLocal)||ArrayBuffer.isView(cameraLocal)?cameraLocal:[cameraLocal.x,cameraLocal.y,cameraLocal.z];for(const [k,near,far,cut] of lod){const at=anchors[k],dist=Math.hypot(...at.map((v,i)=>v-a[i]));near.visible=dist<cut*(near.visible?1.1:.94);far.visible=!near.visible}}
 const roofHeightAt=(x,z)=>{let res=null;for(const b of roofs){if(x>b.minX&&x<b.maxX&&z>b.minZ&&z<b.maxZ)res=Math.max(res??-Infinity,b.yTop)}return res};
 return {root,anchors,collisionBoxes,roofHeightAt,setEnvironment,update,layout:p,woodland,coastalCoppice,disposed:false,dispose(){root.removeFromParent();for(const geo of Object.values(geos))geo.dispose();for(const m of Object.values(mats))m.dispose();}};
}
