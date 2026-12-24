/* A10 authored, isolated note examples. This module has no product or storage adapter. */
export const NOTE_LIMIT = 12000;
const buildings = [
  {id:'K-ATTN', title:'注意力机制', label:'东台 · 注意力观测所', definition:'按查询与键的匹配程度给不同位置分配权重，再汇总对应的值。这样模型能根据当前上下文选择该关注的信息。', status:'隔离样板'},
  {id:'K-MATMUL', title:'矩阵乘法', label:'海湾 · 矩阵研究中心', definition:'把左矩阵的一行与右矩阵的一列逐项相乘再求和，得到结果矩阵的一个元素。内侧维度必须一致。', status:'隔离样板'},
  {id:'K-TRANSFORMER', title:'Transformer', label:'西侧 · 序列实验站', definition:'以注意力层和逐位置的前馈层为主要构件的网络架构。位置信息帮助区分序列中的先后关系。', status:'隔离样板'},
  {id:'K-GENERIC', title:'折页馆', label:'通用领域 · 折页馆', definition:'把同一问题的基本术语、可核对的例子和未解问题分开放置，便于从概念回到证据。', status:'隔离通用样板'}
];
const noteSpecs = [
  {id:'note.attn.personal',kind:'personal',buildingId:'K-ATTN',title:'我的注意力例题',version:1,source:'合成示例 · 人工撰写',
    body:'先问「这一项在找什么？」再决定哪个位置值得关注。\n\n查询和键做点积；分数经缩放后做 softmax，成为一组总和为 1 的权重。把对应的值做加权和，就得到当前位置的输出。\n\n手算一个小例子：如果两个位置的权重分别是 0.8 和 0.2，值向量分别是 [2, 0] 和 [0, 1]，输出就是 [1.6, 0.2]。注意权重不是输出本身。\n\n我容易把「产生权重的键」和「被汇总的值」混成一件事。下次复习先画出 Q、K、V 三组输入，再逐步检查各自的形状。',
    links:[{noteId:'note.matrix.personal',title:'矩阵乘法 · 行与列的点积'}]},
  {id:'note.attn.ai',kind:'ai',buildingId:'K-ATTN',title:'缩放点积的分步解释',version:1,source:'预置的合成 AI 来源样例 · A10 / attention-v1',
    body:'从一个查询向量出发，先分别和所有键作内积，然后把分数除以键维度的平方根。维度较大时，这一步能限制分数幅度。\n\n沿键所在的轴作 softmax，使每个查询得到一组权重。最后用这组权重对所有值加权求和。此条仅用于展示独立 AI 笔记，与个人原稿不是同一文档，也不构成核验证据。',
    links:[]},
  {id:'note.matrix.personal',kind:'personal',buildingId:'K-MATMUL',title:'矩阵乘法 · 行与列的点积',version:1,source:'合成示例 · 人工撰写',
    body:'设 A 为 m × k，B 为 k × n，结果 C 为 m × n。第 i 行第 j 列等于 A 的第 i 行与 B 的第 j 列的点积。\n\n例：A 的一行为 [1, 2]，B 的一列为 [3, 4]，对应元素为 1×3 + 2×4 = 11。先确定行与列，不要误把对应元素相乘当成矩阵乘法。\n\n应用到注意力：QKᵀ 的每一个元素对应一个查询与一个键的分数；权重矩阵与 V 相乘，才得到逐位置的输出。',
    links:[{noteId:'note.attn.personal',title:'注意力例题'}],referencedFrom:['K-ATTN']},
  {id:'note.matrix.ai',kind:'ai',buildingId:'K-MATMUL',title:'形状检查 · 解释样例',version:1,source:'预置的合成 AI 来源样例 · A10 / shapes-v1',
    body:'如果两个矩阵相乘时内侧维度不同，先检查转置的方向与数据实际语义，不要为凑形状随意转置。此条没有写入任何真实学习数据。',links:[]},
  {id:'note.transformer.personal',kind:'personal',buildingId:'K-TRANSFORMER',title:'把一层拆开看',version:1,source:'合成示例 · 人工撰写',
    body:'先画输入与输出，再分别追踪注意力和逐位置前馈网络。不要把整层的作用归给单一算子。',links:[{noteId:'note.attn.personal',title:'注意力例题'}]},
  {id:'note.generic.personal',kind:'personal',buildingId:'K-GENERIC',title:'白纸上的概念关系',version:1,source:'合成示例 · 人工撰写',
    body:'先写定义，再写可以验证定义的例子和不属于该概念的反例。\n\n这个通用馆可以换建筑外观，但原始笔记 ID、概念关系和阅读进度不随外观变化。',links:[]}
];
function freezeRecords(values) {
  return Object.freeze(values.map(x=>Object.freeze({...x,
    ...(x.links?{links:Object.freeze(x.links.map(r=>Object.freeze({...r})))}:{}),
    ...(x.referencedFrom?{referencedFrom:Object.freeze([...x.referencedFrom])}:{})
  })));
}
export const DEMO_NOTES = freezeRecords(noteSpecs);
export const DEMO_KNOWLEDGE = Object.freeze(Object.fromEntries(freezeRecords(buildings).map(x=>[x.id,x])));
const copy = n => n ? {...n,links:n.links.map(r=>({...r})),referencedFrom:[...(n.referencedFrom??[])]} : null;

export function createSyntheticNoteSession({records=DEMO_NOTES}={}) {
  const byId=new Map();
  for(const n of records){
    if(!n || typeof n.id!=='string' || !n.id || byId.has(n.id) || !['personal','ai'].includes(n.kind) ||
      typeof n.body!=='string' || n.body.length>NOTE_LIMIT || !Number.isSafeInteger(n.version) || n.version<1)
      throw new TypeError('Invalid or duplicate synthetic note');
    byId.set(n.id,copy({...n,links:n.links??[]}));
  }
  const allowed=n=>n && n.access!=='denied' && n.deleted!==true;
  const get=id=>{const n=byId.get(id);return allowed(n)?copy(n):null};
  const notesForBuilding=id=>id ? [...byId.values()].filter(n=>allowed(n) && (n.buildingId===id || n.referencedFrom.includes(id)))
    .map(n=>({...copy(n),isReference:n.buildingId!==id})) : [];
  const save=({noteId,value,expectedVersion}={})=>{
    const n=byId.get(noteId);
    if(!allowed(n))return {ok:false,reason:'unavailable'};
    if(n.kind!=='personal')return {ok:false,reason:'read-only'};
    if(typeof value!=='string'||value.length>NOTE_LIMIT)return {ok:false,reason:'invalid'};
    if(expectedVersion!==n.version)return {ok:false,reason:'version-conflict',currentVersion:n.version};
    if(value===n.body)return {ok:true,changed:false,note:copy(n)};
    const next={...n,body:value,version:n.version+1};
    byId.set(noteId,next);
    return {ok:true,changed:true,note:copy(next)};
  };
  return Object.freeze({get,notesForBuilding,save});
}
export function demoBuilding(id,session,relations=[]) {
  const b=Object.hasOwn(DEMO_KNOWLEDGE,id)?DEMO_KNOWLEDGE[id]:null;
  return b ? {...b,notes:session?.notesForBuilding(id)??[],relations:relations.map(x=>({...x}))} : null;
}
