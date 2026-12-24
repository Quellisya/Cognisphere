import {createKnowledgeSpace as baseline} from '../../A10/knowledge/knowledge-space.mjs';
export {getKnowledgeContent} from '../../A10/knowledge/knowledge-space.mjs';

// Cutaway shell: stays behind the exhibits. Everything is batched by material;
// architecture is scenery, never a knowledge entity or a second picking target.
export function createKnowledgeSpace(T,opts={}) {
 const room=baseline(T,opts), theme=room.describe().theme, ai=theme==='attention', mat=theme==='matrix';
 const shell=new T.Group(); shell.name='walkable-'+theme; room.root.add(shell);
 const palette=[0x28323b,ai?0x305466:mat?0x535364:0x66503b,0xa39581,ai?0x67cbd9:mat?0xd7ab75:0xe7bc82,0xbfcbd0,0x736f76,0x394956,0x876753];
 const ms=palette.map((color,i)=>new T.MeshStandardMaterial({color,roughness:i===4?.33:.72,metalness:i===2?.47:.12,emissive:i===3?color:0,emissiveIntensity:i===3?.72:0}));
 const bins=ms.map(()=>[]), geo=new T.BoxGeometry(1,1,1), dummy=new T.Object3D();
 const box=(x,y,z,w,h,d,c=0,angle=0)=>{dummy.position.set(x,y,z);dummy.scale.set(w,h,d);dummy.rotation.set(0,0,angle);dummy.updateMatrix();bins[c].push(dummy.matrix.clone());};
 // Rear cutaway with panel relief, cornice and an actual open portal on centerline.
 for(const sign of [-1,1]){box(sign*4.5,2.25,-6.45,6.6,4.5,.34,1);box(sign*4.52,.28,-6.17,6.56,.46,.34,0);box(sign*4.55,4.46,-6.1,6.68,.31,.57,2);
 box(sign*1.26,1.8,-6.08,.19,3.62,.58,2);box(sign*1.05,1.65,-6.03,.07,3.23,.42,3);
 for(let j=0;j<4;j++){const x=sign*(2.25+1.39*j);box(x,2.26,-6.18,.10,3.63,.19,2);box(x,4.02,-6.2,.97,.07,.21,3);}
 box(sign*7.55,1.4,-3.25,.36,2.8,5.95,1);box(sign*7.54,2.88,-3.25,.46,.18,6.12,2);
 for(const z of [-5.6,-3.65,-1.7]){box(sign*7.34,1.58,z,.35,3.15,.22,2);box(sign*7.13,1.65,z,.06,1.28,.14,3);}
 }
 box(0,3.77,-6.24,2.68,.48,.75,0);box(0,3.64,-5.84,1.99,.08,.06,3);
 // Threshold, aisle and contrasting inlaid tile joints reveal pedestrian scale.
 for(let j=0;j<8;j++){const z=-6.3+j*1.53;box(0,.085,z,1.55,.065,1.40,1);for(const x of [-.88,.88])box(x,.094,z,.065,.052,1.31,2);}
 for(const x of [-5.22,5.22]){box(x,.56,-4.56,3.18,1.07,1.06,0);box(x,1.15,-4.56,3.35,.14,1.13,2);
 if(ai){ // signal racks + three staggered patch banks, crossbar bus and ferrules
 for(let i=0;i<8;i++){let xx=x-1.32+i*.37;box(xx,1.69,-4.68,.27,.96,.43,6);for(let j=0;j<4;j++)box(xx,1.35+j*.20,-4.44,.16,.055,.035,j===(i%4)?3:4);}
 box(x,2.28,-4.68,3.18,.13,.31,2);
 }else if(mat){ // optical measuring rail, sliding calipers and graduated vernier
 box(x,1.39,-4.55,2.89,.15,.34,4);for(let j=0;j<13;j++)box(x-1.32+j*.22,1.505,-4.45,.031,.07,j%3===0?.27:.12,0);
 for(const q of [-.87,.62]){box(x+q,1.76,-4.59,.13,.75,.40,2);box(x+q+.14,2.08,-4.59,.34,.12,.40,2);}
 }else{ // two shelves; individual bound volumes separated by catalogue drawers
 for(const y of [1.26,2.16,3.09])box(x,y,-4.65,3.2,.1,.67,7);
 for(const xx of [-1.55,1.55])box(x+xx,2.16,-4.66,.10,1.91,.68,7);
 for(let j=0;j<10;j++)for(let k=0;k<2;k++){const h=.48+((j*7+k)%4)*.083,xx=x-1.32+j*.29,yy=1.32+k*.9;box(xx,yy+h/2,-4.62,.21,h,.43,[1,5,6,7][(j+k)%4]);box(xx,yy+.13,-4.397,.12,.055,.013,4);}
 }}
 for(let i=0;i<bins.length;i++)if(bins[i].length){const a=new T.InstancedMesh(geo,ms[i],bins[i].length);a.name='architecture-material-'+i;bins[i].forEach((m,j)=>a.setMatrixAt(j,m));a.computeBoundingSphere();shell.add(a);}
 const dispose=room.dispose;let closed=false;room.dispose=()=>{if(closed)return;closed=true;shell.traverse(o=>{if(o.isInstancedMesh)o.dispose();});shell.removeFromParent();geo.dispose();ms.forEach(m=>m.dispose());dispose();};
 return room;
}
