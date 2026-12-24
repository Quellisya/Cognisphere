// Offline editable exhibit: geometry/selection are an independent projection, never graph writes.
const curricula={
 attention:{title:'注意力机制 · 信号实验室',nodes:[['query','查询 Q','当前词元用查询向量表达它要寻找的信息。'],['keys','键 K','键向量与查询进行点积，给每个位置一个匹配分数。'],['values','值 V','值向量保存参与输出的信息，不是匹配分数。'],['mix','加权汇合','先按维度缩放分数，再用 softmax 归一化；按权重汇总 V。']],edges:[[0,1,'计算相似度','Q 与 K 的转置相乘得到匹配分数。'],[1,3,'归一化权重','缩放匹配分数后做 softmax，而不是把 K 当作输出内容。'],[2,3,'按权重汇总','每个 V 乘对应权重后相加。']]},
 matrix:{title:'矩阵乘法 · 阵列测量厅',nodes:[['row','左矩阵的行','左矩阵 A 取第 i 行作为第一个向量。'],['column','右矩阵的列','右矩阵 B 取第 j 列，与 A 的行拥有相同长度。'],['dot','内积仪','每一对对应分量先相乘，再将乘积相加。'],['cell','结果单元','内积写入结果矩阵 C 的第 i 行、第 j 列。']],edges:[[0,2,'行输入','行向量进入内积仪。'],[1,2,'列输入','列向量进入同一内积仪。'],[2,3,'写入结果','将标量写入选定的结果单元。']]},
 general:{title:'通用知识 · 档案展厅',nodes:[['question','问题','界定要解释的现象与适用范围。'],['source','原始材料','查看材料来源，区分原始依据与转述。'],['claim','候选结论','记录可检验的解释；展出不等于已核验。'],['test','复核台','检查反例、边界及独立证据。']],edges:[[0,2,'提出解释','问题引出候选解释。'],[1,2,'提供依据','材料是依据，而不是自动核验。'],[2,3,'请求复核','在独立复核前保留候选身份。']]}
};
export function getKnowledgeContent(knowledgeId='K-ATTN',domain=''){
 const k=String(knowledgeId), theme=/attn|attention|注意力/i.test(k)?'attention':/matmul|matrix|矩阵/i.test(k)?'matrix':'general', c=curricula[theme];
 const nodes=c.nodes.map(([key,title,description])=>({id:k+'/'+key,title,description,kind:'concept'}));
 const relations=c.edges.map(([a,b,title,description])=>({id:k+'/edge/'+a+'-'+b,from:nodes[a].id,to:nodes[b].id,title,description,kind:'relation'}));
 return {knowledgeId:k,domain,theme,title:c.title,nodes,relations};
}
export function createKnowledgeSpace(T,{knowledgeId='K-ATTN',domain=''}={}){
 const data=getKnowledgeContent(knowledgeId,domain),mode=data.theme,ai=mode==='attention',math=mode==='matrix',root=new T.Group(), picks=[],anchors=[],ms=new Map(),gs=new Map(),look=new Map(),flows=[],heads=[];
 root.name='knowledge:'+data.knowledgeId;
 const P=(x,y,z)=>new T.Vector3(x,y,z), TAU=Math.PI*2;
 const material=(id,color,metal,rough,em=0)=>{let m=new T.MeshStandardMaterial({color,metalness:metal,roughness:rough,emissive:em?color:0,emissiveIntensity:em});ms.set(id,m);return m;};
 const dark=material('basalt',0x182733,.38,.55),floor=material('floor',ai?0x284457:math?0x444451:0x514337,.22,.62),alloy=material('alloy',0x929a99,.64,.29),bronze=material('trim',0xc98a50,.46,.35),ink=material('ink',0x293448,.32,.45),paper=material('vellum',0xe4ca91,.04,.68),lights=[0x65dce8,0xe9aa67,0xa2cea4,0xac9be6].map((x,i)=>material('lamp'+i,x,.15,.35,.65)),white=material('white',0xffe4ac,.08,.3,.85);
 function mesh(key,factory,mat,x,y,z,parent=root){if(!gs.has(key))gs.set(key,factory());let m=new T.Mesh(gs.get(key),mat);m.position.set(x,y,z);parent.add(m);return m;}
 function box(x,y,z,w,h,d,mat){let m=mesh('box',()=>new T.BoxGeometry(1,1,1),mat,x,y,z);m.scale.set(w,h,d);return m;}
 function cyl(x,y,z,r,h,mat,n=32){let m=mesh('c'+n,()=>new T.CylinderGeometry(1,1,1,n),mat,x,y,z);m.scale.set(r,h,r);return m;}
 function ring(x,y,z,r,th,mat,vertical=false){let m=mesh('ring'+r+','+th,()=>new T.TorusGeometry(r,th,6,48),mat,x,y,z);if(!vertical)m.rotation.x=-Math.PI/2;return m;}
 function bar(a,b,r,mat){let m=cyl(...a.toArray(),r,a.distanceTo(b),mat,8);m.position.add(b).multiplyScalar(.5);m.quaternion.setFromUnitVectors(P(0,1,0),b.clone().sub(a).normalize());return m;}
 // Full cutaway base with instrument bays and rear gantry. The front is intentionally open.
 if(ai){cyl(0,-.48,0,9,.8,dark,12);cyl(0,-.045,0,8.78,.13,floor,12);ring(0,.05,0,7.35,.045,bronze);}
 else{box(0,-.47,0,16.8,.86,13.5,dark);box(0,-.015,0,16.5,.14,13.25,floor);
 for(let i=-3;i<=3;i++)box(i*2,.063,0,.035,.015,12.7,alloy);}
 for(let j=-2;j<=2;j++){let x=j*2.65;box(x,.24,-5.42,2.43,.5,.95,dark);box(x,2.35,-5.52,.24,4.25,.29,alloy);box(x,4.43,-5.52,2.62,.21,.45,bronze);box(x,4.26,-5.35,1.75,.085,.10,white);bar(P(x,.65,-5.54),P(x+.95,1.95,-5.54),.055,bronze);}
 for(let side of [-1,1]){let x=side*6.8;box(x,.62,.2,.78,1.12,5.8,ink);for(let q=-2;q<=2;q++){box(x,1.23,q*1.01,.79,.11,.74,alloy);box(x,1.31,q*1.01,.45,.07,.15,lights[q%2===0?0:1]);}}
 let coords=ai?[[-4,2],[-3,-2.55],[3,-2.55],[4,2]]:math?[[-4.5,1.3],[-2,-2.7],[1,1.8],[4.4,-1.6]]:[[-4.5,2],[-3,-2.2],[2.7,-2.35],[4.3,2.25]];
 function target(obj,v,pos){obj.userData.pickId=v.id;picks.push({id:v.id,object:obj});anchors.push({id:v.id,label:v.title,position:pos.toArray()});look.set(v.id,v);}
 let ports=[];
 coords.forEach(([x,z],i)=>{let first=root.children.length,col=lights[i],base=cyl(x,.23,z,1.32,.44,dark,ai?12:8);cyl(x,.54,z,1.13,.18,bronze,12);cyl(x,.77,z,.94,.34,ink,12);ring(x,.97,z,.87,.055,col);
 if(ai){for(let d=-2;d<=2;d++){let h=.57+(1+Math.sin((i+1)*1.3+d))*.46;box(x+d*.24,1.04+h/2,z,.13,h,.28,col);}let hoop=ring(x,1.84,z,1.03,.075,alloy,true);hoop.rotation.y=.24*i;}
 else if(math){for(let rr=0;rr<3;rr++)for(let cc=0;cc<3;cc++){let hi=i===0?rr===1:i===1?cc===1:i===2?rr===cc:rr===1&&cc===1;box(x+(cc-1)*.42,1.27+rr*.38,z,.34,.27,.18,hi?col:alloy);}box(x,1.64,z-.19,1.57,1.36,.11,dark);}
 else{for(let b=0;b<4;b++){box(x-.56+b*.315,1.49,z,.23,.84+(b%2)*.21,.54,b%2?bronze:ink);box(x-.56+b*.315,1.57,z+.277,.16,.07,.025,paper);}for(let s of [-1,1])box(x+s*.82,1.33,z,.085,.65,.7,alloy);}
 let cursor=mesh('gem',()=>new T.IcosahedronGeometry(.2,0),col,x,2.6,z);heads.push(cursor);
 target(base,data.nodes[i],P(x,2.95,z));for(let part of root.children.slice(first)){if(part!==base){part.userData.pickId=data.nodes[i].id;picks.push({id:data.nodes[i].id,object:part});}}ports.push(P(x,.43,z));
 });
 // Pipe topology follows the actual declared relations; each link has selectable equipment.
 data.relations.forEach((e,i)=>{let ai=data.nodes.findIndex(n=>n.id===e.from),bi=data.nodes.findIndex(n=>n.id===e.to),a=ports[ai].clone(),b=ports[bi].clone(),v=b.clone().sub(a).normalize();a.addScaledVector(v,1.1);b.addScaledVector(v,-1.1);let mid=a.clone().lerp(b,.48);mid.y=.89+.31*i;mid.z+=.55*(i-1);let curve=new T.CatmullRomCurve3([a,mid,b]);let pipes=[];for(let q=0;q<8;q++)pipes.push(bar(curve.getPoint(q/8),curve.getPoint((q+1)/8),.095,lights[i]));
 let p=curve.getPoint(.56),hub=cyl(p.x,p.y+1.45,p.z,.35,.24,bronze,8);cyl(p.x,p.y+.72,p.z,.085,1.44,alloy,8);target(hub,e,p.clone().add(P(0,1.84,0)));for(const pipe of pipes){pipe.userData.pickId=e.id;picks.push({id:e.id,object:pipe});}let pulse=mesh('spark',()=>new T.IcosahedronGeometry(.13,0),white,0,0,0);flows.push({curve,pulse});});
 let halo=ring(0,1,0,1.22,.058,white);halo.visible=false;
 let selected=null,focused=false,disposed=false;
 root.add(new T.HemisphereLight(0xe6f3ff,0x58504a,1.65));let key=new T.DirectionalLight(0xffe3bc,2.6);key.position.set(-4,10,5);root.add(key);let fill=new T.DirectionalLight(0x84cfff,1.6);fill.position.set(6,5,-4);root.add(fill);
 function select(id){if(!look.has(id))return null;selected=look.get(id);let i=data.nodes.findIndex(o=>o.id===id),p=anchors.find(a=>a.id===id).position;halo.position.set(p[0],i<0?p[1]-.32:1.04,p[2]);halo.scale.setScalar(i<0?.34:1);halo.visible=true;return {...selected};}
 function update(t=0){if(focused||disposed)return;heads.forEach((o,i)=>{o.position.y=2.58+Math.sin(t*.9+i)*.09;o.rotation.y=t*.4;});flows.forEach(({curve,pulse},i)=>pulse.position.copy(curve.getPoint((t*.15+i*.27)%1)));}
 update(0);
 return {root,picks,anchors,cameraPose:{position:[6.4,11.8,16.4],target:[0,1.0,0],up:[0,1,0],fov:49},select,setFocused(v){focused=!!v;},update,describe(){return {...data,selected:selected?{...selected}:null,focused};},dispose(){if(disposed)return;disposed=true;gs.forEach(g=>g.dispose());ms.forEach(m=>m.dispose());root.removeFromParent();root.clear();}};
}
