/**
 * A10/JR91, JR103. Original, read-only route projection for isolated synthetic scenes.
 * No renderer, fetch, storage, DB, or relationship mutator. All models share the
 * same Three backend and overlay geometry; no screenshot or canvas sprite replaces a line.
 */
const freeze = v => {
  if (v && typeof v === 'object' && !Object.isFrozen(v)) {
    for (const x of Object.values(v)) freeze(x);
    Object.freeze(v);
  }
  return v;
};
const copy = v => JSON.parse(JSON.stringify(v));
const assert = (ok, str) => { if (!ok) throw new Error(str); };
const distinct = items => [...new Set(items)];
const idOK = id => typeof id === 'string' && /^[\w.:-]+(?:\|[\w.:-]+)?$/.test(id) && id.length <= 96;
const scopes = ['universe','galaxy','surface'];
const layerKeys = ['formal','jump','study'];
const field = x => (typeof x === 'string' ? x : '').slice(0,100);
const size = p => Math.hypot(...p);
const add = (a,b) => a.map((x,i) => x+b[i]);
const sub = (a,b) => a.map((x,i) => x-b[i]);
const scaled = (a,s) => a.map(x => x*s);
const unit = (a) => { const d=size(a); return d>1e-12?scaled(a,1/d):[1,0,0]; };
const cross = ([a,b,c],[x,y,z]) => [b*z-c*y,c*x-a*z,a*y-b*x];
const mix = (a,b,q) => a.map((x,i)=>x+(b[i]-x)*q);

export const SURFACE_ANCHORS = freeze([
  {id:'P-ML-01|E17',name:'注意力机制 · 东台',knowledgeId:'K-ATTN',x:225,z:-75,status:'formal'},
  {id:'P-ML-01|matrix',name:'矩阵乘法 · 研究中心',knowledgeId:'K-MATMUL',x:165,z:-75,status:'formal'},
  {id:'P-ML-01|west',name:'Transformer · 西侧投影',knowledgeId:'K-TRANSFORMER',x:-294,z:-59,status:'formal'},
  {id:'P-GENERIC-A9|E17',name:'折页馆 · 比较站',knowledgeId:'K-GENERIC',x:254,z:-72,status:'formal'},
  {id:'P-GENERIC-A9|matrix',name:'矩阵乘法 · 对照投影',knowledgeId:'K-MATMUL',x:308,z:39,status:'formal'},
]);

const route = (id,scope,sourceId,targetId,status,type,title,reason,evidence=[]) =>
  ({id,scope,sourceId,targetId,status,type,title,reason,evidence,
    grant:status==='confirmed'?'granted':'not-confirmed'});
export const REVIEW_GRAPH = freeze({
  fixture:'A10-JR91-JR103-isolated-v1',
  synthetic:true,
  routes:[
    route('R0-AI-MATH','universe','G-AI','G-MATH','confirmed','跨域关联','矩阵学习主航道',
      '矩阵计算辅助人工智能的表示与推断；宇宙尺度聚合展开依据。',['R1-ML-LANGUAGE','R2-MATRIX-ATTENTION']),
    route('R1-ML-LANGUAGE','galaxy','P-ML-01','DEMO-P-LANGUAGE','confirmed','知识关联','表示学习航道',
      '仅隔离样本：向量表示与词向量交叉。',['SIM-EVID-REPR-01']),
    route('R2-MATRIX-ATTENTION','surface','P-ML-01|matrix','P-ML-01|E17','confirmed','前置知识','矩阵乘法 → 注意力机制',
      '用矩阵乘法计算注意力分数和加权汇总。',['SIM-EVID-MATRIX-ATTN-01']),
    route('R2-TRANSFER','surface','P-ML-01|matrix','P-GENERIC-A9|E17','confirmed','实践关联','矩阵乘法 → 对照馆',
      '隔离的共同验证记录；两个位置不复制掌握度。',['SIM-EVID-MATRIX-X-01']),
    route('R2-TRANSFORMER-REVIEW','surface','P-ML-01|E17','P-ML-01|west','review','待复核','注意力机制 ↔ Transformer',
      '最后一份有效例证待复核；保留关系标识但不绘制已确认线。'),
    route('R1-REASON-CANDIDATE','galaxy','P-ML-01','DEMO-P-REASON','candidate','候选','机器学习 ↔ 推理与搜索',
      '待探索建议；本样本不建立正式关系、不计分。')
  ],
  goals:[{
    id:'exam-review', title:'机器学习期末复习',
    order:['P-ML-01|matrix','P-ML-01|E17','P-ML-01|west']
  }]
});

export const LEGENDS = freeze({
  formal:{id:'formal',title:'正式知识航道',style:'double-solid',symbol:'◆',color:0xefd084,swatch:'double'},
  jump:{id:'jump',title:'临时自由跃迁',style:'short-dashes-chevron',symbol:'➤',color:0xa9bffc,swatch:'jump'},
  study:{id:'study',title:'编号学习路线',style:'long-dashes-numbered',symbol:'01',color:0xddf9e9,swatch:'study'},
  review:{id:'review',title:'待复核（未计入）',style:'warning-marker-only',symbol:'!',color:0xe2ba84,swatch:'review'},
  candidate:{id:'candidate',title:'候选（未收录）',style:'open-square-marker-only',symbol:'◇',color:0xc9c2d7,swatch:'candidate'}
});
const presets = freeze({
  universe:{width:.072,lift:1.02,lane:.36,labelRange:195},
  galaxy:{width:.082,lift:1.14,lane:.47,labelRange:170},
  surface:{width:.7,lift:22,lane:5.8,labelRange:1750},
});

function serializedDefinition(input){
  assert(input?.synthetic===true&&Array.isArray(input.routes)&&Array.isArray(input.goals),
    '关系工作台只接收隔离的模拟定义');
  const data=copy(input), seen=new Set();
  assert(data.routes.length<=64&&data.goals.length<=8,'超出关系工作台规模');
  for(const edge of data.routes){
    const {scope,id,sourceId,targetId,status,grant,evidence}=edge;
    assert(scopes.includes(scope)&&idOK(id)&&!seen.has(id)&&idOK(sourceId)&&idOK(targetId)&&
      sourceId!==targetId&&['confirmed','review','candidate'].includes(status)&&Array.isArray(evidence),
      '不合法的隔离关系记录');
    assert(status!=='confirmed' || (grant==='granted'&&evidence.length>0&&evidence.every(idOK)),
      '正式关系必须有明确授权及证据 ID');
    assert(status==='confirmed'||grant!=='granted','待复核或候选不作为授权线');
    seen.add(id);
  }
  data.routes.sort((a,b)=>a.id.localeCompare(b.id,'en'));
  for(const goal of data.goals){
    assert(idOK(goal.id)&&!seen.has(goal.id)&&Array.isArray(goal.order)&&goal.order.length>1&&
      goal.order.length<=20&&goal.order.every(idOK)&&distinct(goal.order).length===goal.order.length,
    '不合法的复习路线');
    seen.add(goal.id);
  }
  data.goals.sort((a,b)=>a.id.localeCompare(b.id,'en'));
  return freeze(data);
}
export function normalizeAnchors(input) {
  assert(Array.isArray(input)&&input.length<=64,'受控锚点列表不合法');
  const out=new Map();
  for(const row of input){
    const id=row?.id, raw=row?.position;
    const p=Array.isArray(raw)||ArrayBuffer.isView(raw)?Array.from(raw):raw?.toArray?.();
    assert(idOK(id)&&!out.has(id)&&p?.length===3&&p.every(x=>Number.isFinite(x)&&Math.abs(x)<=1e7),
      '锚点身份/坐标重复或无效');
    const status=row.status??'formal';
    assert(['formal','candidate'].includes(status),'未知锚点状态');
    out.set(id,freeze({id,name:field(row.name??row.label??id)||id,
      position:p.map(x=>Object.is(x,-0)?0:x),status,knowledgeId:field(row.knowledgeId??'')}));
  }
  return freeze([...out.values()].sort((a,b)=>a.id.localeCompare(b.id,'en')));
}

// One batched mesh per stroke rather than N draw calls; tube geometry (not driver lineWidth).
function stroke(T,pieces,radius,mat,name,order=38){
  if(!pieces.length) return null;
  const p=[], i=[], sides=6;
  for(const [a,b] of pieces){
    if(size(sub(b,a))<1e-7)continue;
    const d=unit(sub(b,a)), u=unit(cross(d,Math.abs(d[1])>.92?[1,0,0]:[0,1,0])), v=cross(d,u);
    const base=p.length/3;
    for(const e of [a,b]) for(let k=0;k<sides;k++){
      const angle=k*2*Math.PI/sides;
      p.push(...add(e,add(scaled(u,radius*Math.cos(angle)),scaled(v,radius*Math.sin(angle)))));
    }
    for(let k=0;k<sides;k++){
      const n=(k+1)%sides;
      i.push(base+k,base+n,base+k+sides,base+n,base+n+sides,base+k+sides);
    }
  }
  if(!i.length)return null;
  const g=new T.BufferGeometry();
  g.setAttribute('position',new T.Float32BufferAttribute(p,3));
  g.setIndex(i);
  g.computeBoundingSphere();
  const m=new T.Mesh(g,mat);
  m.name=name;m.renderOrder=order;
  return m;
}
function pathFunction(a,b,kind,scope,sideOffset=0){
  const v=sub(b,a), dev=unit(cross([0,1,0],v));
  const s=presets[scope], d=size(v), short=scope==='surface'?80:5;
  const lift=s.lift*Math.min(1.25,Math.max(.55,d/short));
  return t=>{
    const arch=Math.sin(Math.PI*t);
    return add(mix(a,b,t),add([0,arch*lift*(kind==='jump'?.71:kind==='study'?1.3:1),0],
      scaled(dev,arch*sideOffset)));
  };
}
const linePieces=(p, start, end, n=12)=>Array.from({length:n},(_,i)=>
  [p(start+(end-start)*i/n),p(start+(end-start)*(i+1)/n)]);
function gapPieces(p,length,scope,kind){
  const isJump=kind==='jump',target=scope==='surface'?(isJump?9:22):(isJump?.74:1.65);
  const count=Math.min(36,Math.max(isJump?6:3,Math.round(length/target)));
  const span=isJump?.43:.76, out=[];
  for(let j=0;j<count;j++)out.push(...linePieces(p,(j+.5*(1-span))/count,(j+.5*(1+span))/count,2));
  return out;
}
function diamond(position,r,kind){
  const on=(x,z)=>add(position,[x,0,z]);
  const points=kind==='diamond'?[on(0,r),on(r,0),on(0,-r),on(-r,0)]:
    kind==='triangle'?[on(r,0),on(-r,.84*r),on(-r,-.84*r)]:
    [on(r,r),on(-r,r),on(-r,-r),on(r,-r)];
  return points.map((p,i)=>[p,points[(i+1)%points.length]]);
}
function chevron(path,t,width){
  const a=path(Math.max(0,t-.032)),b=path(t),d=unit(sub(b,a)),v=unit(cross(d,[0,1,0]));
  const end=sub(b,scaled(d,width*1.46));
  return [[add(end,scaled(v,width*.72)),b],[sub(end,scaled(v,width*.72)),b]];
}
const layerName = k => k==='free'?'jump':k;
const relativeClass = id => id==='jump'?'free':id;
const exportSha = async x => [...new Uint8Array(await globalThis.crypto.subtle.digest('SHA-256', 
  new TextEncoder().encode(x)))].map(it=>it.toString(16).padStart(2,'0')).join('');

export function createRelations({THREE:T, definition=REVIEW_GRAPH}={}) {
  assert(T?.BufferGeometry&&T?.MeshBasicMaterial&&T?.Group,'需要真实 Three 三维接口');
  const data=serializedDefinition(definition);
  const graphJson=JSON.stringify(data), graphHash=exportSha(graphJson);
  const scopesMap=new Map(scopes.map(s=>[s,[]]));
  const roots=new Map();
  const root=new T.Group();
  root.name='A10.Relations.ReadOnly';
  for (const scope of scopes) {
    const g=new T.Group();
    g.name='A10.Relations.'+scope;
    g.visible=false;
    root.add(g);
    roots.set(scope,g);
  }
  let active='surface', selection=null, jump=null, focus=null, gray=false,
      built=[], layer={formal:true,jump:true,study:true}, disposed=false;
  let labels=null,controls=null;
  const materials=new Map();
  function material(kind, f=false) {
    const palette=gray?{formal:0xd4d4d4,jump:0xb6b6b6,study:0xf6f6f6,review:0xcdcdcd,candidate:0xb5b5b5}:null;
    const key=kind+':' +gray+':'+f;
    if(!materials.has(key))materials.set(key,new T.MeshBasicMaterial({
      color:kind==='outline'?(gray?0x202020:0x142132):palette?.[kind]??LEGENDS[kind].color,
      transparent:true,opacity:kind==='outline'?.91:f?1:kind==='candidate'?.60:.94,
      depthWrite:false,depthTest:true,toneMapped:false,side:T.DoubleSide
    }));
    return materials.get(key);
  }
  const byId = s=>new Map(scopesMap.get(s??active).map(a=>[a.id,a]));
  const relationsFor = (id,scope=active) => {
    const anchors=byId(scope);
    if(!anchors.has(id))return [];
    return data.routes.filter(r=>r.scope===scope&&r.status!=='candidate'&&
      [r.sourceId,r.targetId].includes(id)&&anchors.has(r.sourceId)&&anchors.has(r.targetId)&&
      anchors.get(r.sourceId).status==='formal'&&anchors.get(r.targetId).status==='formal')
      .map(r=>({id:r.id,targetId:r.sourceId===id?r.targetId:r.sourceId,title:r.title,type:r.type,
        status:r.status,reason:r.reason,evidence:r.evidence.slice()}));
  };
  function removeGroup(g){
    g.traverse(o=>o.geometry?.dispose()); while(g.children.length)g.remove(g.children[g.children.length-1]);
  }
  function rebuild() {
    assert(!disposed,'关系界面已释放');
    for(const [s,g] of roots){removeGroup(g);g.visible=s===active;}
    built=[];
    const anchor=byId(), target=roots.get(active), p=presets[active];
    const order=focus?.order??[], focusIds=new Set(order);
    const connected=r=>anchor.has(r.sourceId)&&anchor.has(r.targetId);
    const notCandidate=r=>anchor.get(r.sourceId).status==='formal'&&anchor.get(r.targetId).status==='formal';
    const selectGroup=new Set(selection?[selection,...relationsFor(selection).filter(r=>r.status==='confirmed').map(r=>r.targetId)]:[]);
    function draw(id,kind,geometry,markers,meta={}){
      if(!geometry.length)return;
      const g=new T.Group();g.name='route:'+kind+':'+id;
      const strong=!!meta.highlight, r=p.width*(kind==='study'?1.12:kind==='jump'?.78:kind==='formal'?.65:1)*(strong?1.28:1);
      for(const m of [stroke(T,geometry,r*1.66,material('outline'),g.name+':halo',35),
                       stroke(T,geometry,r,material(kind,strong),g.name+':stroke',36)]){
        if(m)g.add(m);
      }
      g.userData={id,kind,phase:meta.phase??'active'};
      target.add(g);
      built.push({id,kind,style:LEGENDS[kind].style,geometry,g,markers,...meta});
    }
    function marker(position,text,kind,id) {return {position:position.slice(),text,kind,id};}
    function edgeParts(r,kind){
      const a=anchor.get(r.sourceId), b=anchor.get(r.targetId);
      const f=pathFunction(a.position,b.position,kind,active,
        kind==='formal'?-p.lane:kind==='jump'?p.lane*.72:p.lane*1.8);
      return {a,b,f};
    }
    // Formal paths are one stable approved edge per input. Aggregate IDs never act as knowledge IDs.
    if(layer.formal){
      for(const e of data.routes.filter(r=>r.scope===active&&connected(r))){
        const {a,b,f}=edgeParts(e,'formal');
        const hit=!!selection&&[e.sourceId,e.targetId].includes(selection);
        if(e.status==='confirmed'&&notCandidate(e)&&(!selection||hit||active!=='surface')&&
            (!focus||active!=='surface'||(focusIds.has(e.sourceId)&&focusIds.has(e.targetId)))){
          const dev=unit(cross([0,1,0],sub(b.position,a.position)));
          const offset = sign => t => add(f(t),scaled(dev,sign*p.width*2.35*Math.sin(Math.PI*t)));
          const geometry=[...linePieces(offset(-1),.044,.956,26),...linePieces(offset(1),.044,.956,26)];
          geometry.push(...diamond(f(.51),p.width*5.2,'diamond'));
          draw(e.id,'formal',geometry,[marker(add(f(.43),[0,p.width*3.45,0]),hit?'◆ 正式关联':'◆ 正式航道','formal',e.id)],
            {sourceId:e.sourceId,targetId:e.targetId,highlight:hit,confirmed:true});
        } else if(e.status==='review'&&notCandidate(e)&&selection&&hit){
          const pt=f(.43);
          draw(e.id,'review',diamond(pt,p.width*5.6,'triangle'),[marker(add(pt,[0,p.width*3.2,0]),'! 待复核','review',e.id)],
            {sourceId:e.sourceId,targetId:e.targetId,phase:'review',confirmed:false});
        } else if(e.status==='candidate'&&selection&&hit){
          const pt=f(.62);
          draw(e.id,'candidate',diamond(pt,p.width*5.3,'square'),[marker(add(pt,[0,p.width*2.8,0]),'◇ 候选 · 未收录','candidate',e.id)],
            {sourceId:e.sourceId,targetId:e.targetId,phase:'candidate',confirmed:false});
        }
      }
    }
    if(layer.jump&&jump?.scope===active&&connected(jump)){
      const {a,b,f}=edgeParts(jump,'jump');
      draw('temporary','jump',[...gapPieces(f,size(sub(b.position,a.position)),active,'jump'),
        ...chevron(f,.79,p.width*6.2),...chevron(f,.9,p.width*6.2)],
        [marker(add(f(.61),[0,p.width*3,0]),'➤ 临时跃迁','jump','temporary')],
        {sourceId:a.id,targetId:b.id,highlight:true,persistent:false});
    }
    if(layer.study&&focus&&active==='surface'){
      for(let j=0;j<order.length-1;j++){
        const e={sourceId:order[j],targetId:order[j+1]}, id=focus.id+':'+(j+1);
        if(!connected(e)||!notCandidate(e)) continue;
        const {a,b,f}=edgeParts(e,'study'), pos=add(f(.23),[0,p.width*2.5,0]);
        const markers=[marker(pos,String(j+1).padStart(2,'0')+' '+focus.shortNames[j],'study',id)];
        const geom=gapPieces(f,size(sub(b.position,a.position)),active,'study');
        geom.push(...diamond(f(.23),p.width*4.3,'square'));
        if(j===order.length-2){
          markers.push(marker(add(f(.92),[0,p.width*2.5,0]),String(j+2).padStart(2,'0')+' '+focus.shortNames[j+1],'study',focus.id+':last'));
          geom.push(...diamond(f(.92),p.width*4.3,'square'));
        }
        draw(id,'study',geom,markers,{sourceId:a.id,targetId:b.id,number:j+1,highlight:false,persistent:false});
      }
    }
    // Selection context is an overlay marker, not a transformed physical building.
    if(selection&&anchor.has(selection)){
      for(const id of selectGroup){
        const a=anchor.get(id), r=p.width*(id===selection?7:5);
        const geom=diamond(add(a.position,[0,p.width*.6,0]),r,'diamond');
        const g=new T.Group();
        g.name='related-marker:'+id;
        const mesh=stroke(T,geom,p.width*.78,material('formal',id===selection),g.name,38);
        if(mesh)g.add(mesh);
        target.add(g);
      }
    }
    syncControls();
    syncLabels();
  }
  function setAnchors(scope, anchors){
    assert(scopes.includes(scope),'未知关系场景');
    const incoming=normalizeAnchors(anchors), old=scopesMap.get(scope);
    if(old.length){
      assert(JSON.stringify(old)===JSON.stringify(incoming),'拒绝在显示操作中改写既有布局或身份');
      return;
    }
    scopesMap.set(scope,incoming);
    if(scope===active)rebuild();
  }
  function setScope(scope){
    assert(scopes.includes(scope),'未知关系场景');
    if(scope===active)return;
    active=scope;
    selection=null;jump=null;rebuild();
  }
  function select(id){
    if(id!==null&&!byId().has(id))return false;
    if(selection!==id){selection=id;rebuild();}
    return true;
  }
  function setJump(fromId,toId){
    const here=byId();
    if(!here.has(fromId)||!here.has(toId)||fromId===toId||
        here.get(fromId).status==='candidate'||here.get(toId).status==='candidate')return false;
    jump={scope:active,sourceId:fromId,targetId:toId};
    rebuild();return true;
  }
  function clearJump(){
    if(jump!==null){jump=null;rebuild();}
  }
  function setLayer(which,enabled){
    const k=layerName(which);
    assert(layerKeys.includes(k)&&typeof enabled==='boolean','未知图层或非布尔开关');
    if(layer[k]!==enabled){layer[k]=enabled;rebuild();}
  }
  function enterFocus(id){
    const goal=data.goals.find(g=>g.id===id);
    if(!goal||active!=='surface')return false;
    const here=byId();
    if(!goal.order.every(x=>here.get(x)?.status==='formal'))return false;
    if(focus?.id===id)return true;
    const shortNames=goal.order.map(x=>here.get(x).name.split(' · ')[0]);
    focus={...copy(goal),shortNames};
    rebuild();return true;
  }
  function exitFocus(){if(focus===null)return false;focus=null;rebuild();return true;}
  function setGrayscale(on){
    assert(typeof on==='boolean','灰度开关不是布尔');
    if(gray!==on){gray=on;rebuild();}
  }
  function layoutCanonical(){
    return JSON.stringify(scopes.map(scope=>[scope,scopesMap.get(scope)]));
  }
  async function fingerprints(){
    const raw=layoutCanonical();
    return {graphSHA256:await graphHash,layoutSHA256:await exportSha(raw),
      relationshipCount:data.routes.length,
      approvedCount:data.routes.filter(r=>r.status==='confirmed').length,
      edgeIds:data.routes.map(r=>r.id),
      positionIds:scopes.flatMap(s=>scopesMap.get(s).map(x=>x.id))};
  }
  function inspect(){
    const visible=built.map(({geometry,g,markers,...rest})=>({
      ...rest,segments:geometry.length,vertices:g.children.reduce((cnt,m)=>cnt+m.geometry.attributes.position.count,0),
      markers:markers.map(m=>({...m,position:m.position.slice()}))
    }));
    const chosen=relationsFor(selection).filter(r=>r.status==='confirmed');
    const state={active,layerVisibility:{formal:layer.formal,free:layer.jump,study:layer.study},gray,selection,
      relatedIds:distinct(chosen.map(r=>r.targetId)),
      focus:focus?{id:focus.id,title:focus.title,relevantIds:focus.order.slice(),order:focus.order.slice()}:null,
      jump:jump?{...jump}:null,
      goals:data.goals.map(g=>({id:g.id,title:g.title})),
      visible,renderedRoots:scopes.filter(x=>roots.get(x).visible),
      pendingIds:data.routes.filter(e=>e.status==='review').map(e=>e.id),
      candidateIds:data.routes.filter(e=>e.status==='candidate').map(e=>e.id),
      labelProof:labels?.proof.map(o=>({...o}))??[]};
    return state;
  }

  // Projection follows the live camera; route numbers stay high contrast and are never used as pick targets.
  function mountLabels(host,canvas){
    unmountLabels();
    assert(host?.ownerDocument&&canvas?.getBoundingClientRect,'无关系标签容器或画布');
    const d=host.ownerDocument, layerNode=d.createElement('div');
    layerNode.className='a10-relation-label-layer';
    layerNode.setAttribute('aria-hidden','true');host.append(layerNode);
    labels={host,canvas,layerNode,nodes:[],proof:[],tmp:new T.Vector3(),n:new T.Vector3(),cam:new T.Vector3()};
    syncLabels();
    return unmountLabels;
  }
  function unmountLabels(){labels?.layerNode.remove();labels=null;}
  function syncLabels(){
    if(!labels)return;
    const {layerNode,nodes}=labels,doc=layerNode.ownerDocument;
    for(const n of nodes)n.el.remove();
    nodes.length=0;labels.proof=[];
    layerNode.classList.toggle('a10-relation-label-gray',gray);
    for(const d of built.flatMap(b=>b.markers)){
      const el=doc.createElement('span');
      el.className='a10-relation-label a10-relation-label-'+d.kind;
      el.dataset.a10RelationLabel=d.kind;
      el.dataset.a10RelationId=d.id;
      el.textContent=d.text;
      el.hidden=true;layerNode.append(el);
      nodes.push({...d,el});
    }
  }
  function updateLabels(camera){
    if(!labels || !camera)return [];
    const {host,canvas,nodes,tmp,n,cam}=labels;
    const a=canvas.getBoundingClientRect(),h=host.getBoundingClientRect();
    const dx=a.left-h.left,dy=a.top-h.top;camera.getWorldPosition(cam);
    // Cache DOM coordinates only for the current real camera pose. Do not fabricate behind-camera labels.
    const taken=[],proof=[];
    const priority = x=>x.kind==='study'?0:x.kind==='jump'?1:x.kind==='formal'?2:3;
    for(const it of [...nodes].sort((u,v)=>priority(u)-priority(v))){
      tmp.fromArray(it.position);n.copy(tmp).applyMatrix4(camera.matrixWorldInverse);
      if(n.z>=0 || tmp.distanceTo(cam)>presets[active].labelRange){it.el.hidden=true;continue;}
      tmp.project(camera);
      const x=dx+(tmp.x*.5+.5)*a.width,
            y=dy+(1-(tmp.y*.5+.5))*a.height;
      if(!Number.isFinite(x+y)||Math.abs(tmp.x)>.94||Math.abs(tmp.y)>.93||tmp.z>1||tmp.z< -1){
        it.el.hidden=true;continue;
      }
      let yy=y-10;
      for(let k=0;k<3 && taken.some(p=>Math.abs(p[0]-x)<85&&Math.abs(p[1]-yy)<19);k++)yy-=22;
      if(yy<dy+6){it.el.hidden=true;continue;}
      taken.push([x,yy]);
      it.el.hidden=false;
      it.el.style.left=x+'px';it.el.style.top=yy+'px';
      proof.push({id:it.id,kind:it.kind,text:it.text,x:Math.round(x),y:Math.round(yy)});
    }
    labels.proof=proof;
    return proof.map(o=>({...o}));
  }

  function mountControls(host,{onFocusChange=()=>{},onLayerChange=()=>{}}={}){
    unmountControls();
    const doc=host?.ownerDocument;assert(doc,'无关系开关容器');
    const wrap=doc.createElement('fieldset'), lg=doc.createElement('legend');
    wrap.className='a10-relation-controls';lg.textContent='地图图层';wrap.append(lg);
    const switchers={};
    for(const k of layerKeys){
      const label=doc.createElement('label'), input=doc.createElement('input'), glyph=doc.createElement('span');
      input.type='checkbox';input.dataset.a10LineLayer=relativeClass(k);
      glyph.className='a10-line-swatch a10-line-swatch-'+k;
      glyph.setAttribute('aria-hidden','true');glyph.textContent=LEGENDS[k].symbol;
      label.append(input,glyph,doc.createTextNode(LEGENDS[k].title));wrap.append(label);
      input.addEventListener('change',()=>{setLayer(k,input.checked);onLayerChange(relativeClass(k),input.checked);});
      switchers[k]=input;
    }
    const enter=doc.createElement('button'), exit=doc.createElement('button'), status=doc.createElement('p');
    enter.type=exit.type='button';enter.dataset.a10Focus='enter';exit.dataset.a10Focus='exit';status.dataset.a10FocusStatus='current';
    enter.textContent='进入备考聚焦';exit.textContent='退出聚焦';
    enter.addEventListener('click',()=>{
      const id=data.goals[0]?.id;
      onFocusChange('before-enter',id);
      if(id&&enterFocus(id))onFocusChange('enter',id);
    });
    exit.addEventListener('click',()=>{
      const id=focus?.id;
      if(exitFocus())onFocusChange('exit',id);
    });
    status.setAttribute('role','status');wrap.append(enter,exit,status);host.append(wrap);
    controls={wrap,switchers,enter,exit,status};
    syncControls();return unmountControls;
  }
  function unmountControls(){controls?.wrap.remove();controls=null;}
  function syncControls(){
    if(!controls)return;
    const {wrap,switchers,enter,exit,status}=controls;
    wrap.classList.toggle('a10-relation-label-gray',gray);
    for(const k of layerKeys)switchers[k].checked=layer[k];
    enter.hidden=active!=='surface'||!!focus;exit.hidden=!focus;
    status.textContent=focus?'临时聚焦：'+focus.title+'。建筑原位；退出恢复视角。':'没有开启备考聚焦。';
  }
  function dispose(){
    if(disposed)return;
    unmountControls();unmountLabels();
    for(const g of roots.values())removeGroup(g);
    root.removeFromParent();
    for(const m of materials.values())m.dispose();
    materials.clear();disposed=true;built=[];
  }
  rebuild();
  return {root,setAnchors,setScope,select,setJump,clearJump,setLayer,enterFocus,exitFocus,
    setGrayscale,mountControls,mountLabels,updateLabels,relationsFor,inspect,fingerprints,dispose};
}
