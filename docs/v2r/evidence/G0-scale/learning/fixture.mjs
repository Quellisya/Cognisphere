// The learning fixture is intentionally independent of geometry and any user vault.
export const FIXTURE_CLOCK = Date.UTC(2026,11,24,12,0);
const context = [
 ['缓存组索引',['组索引','cache set index'],'组索引从地址中选中一个缓存组；命中还要比较该组缓存行的标记。','只知道两个地址的组索引相同，能否断言它们命中同一缓存行？','不能。还需要比较标记以及有效位。'],
 ['直接映射缓存',['direct mapped cache','一组一行'],'直接映射缓存的每个组只有一行。两个块映射到同一组时不能同时留在那一行。','直接映射与组相联的主要差别是什么？','每组候选缓存行的数量不同；直接映射每组只有一行。'],
 ['组相联缓存',['set associative cache','组相联'],'组相联让同一个组容纳多行；组内标记查找决定是否命中。','四路组相联的一个组有几行？','四行。'],
 ['缓存写策略',['write policy','写回与直写'],'写回通常在淘汰脏行时更新下层；直写将写入传给下层。写分配是另一项决策。','写回是否与写分配是同一个概念？','不是。前者描述如何传播写入，后者处理写不命中时是否装入缓存行。'],
 ['局部性',['locality','时间与空间局部性'],'时间局部性是短期重复访问同一位置；空间局部性是访问邻近位置。','顺序扫描连续数组主要利用什么局部性？','空间局部性。'],
 ['分块转置',['blocked transpose','Cache Lab'],'转置时将矩阵分成小块有助于在缓存里复用 A 和 B 的行；需另外检查直接映射冲突。','分块以后是否一定没有冲突不命中？','不会。若两个数组块的地址映射到同一组，仍可能冲突。'],
 ['虚拟页与页框',['VPN','page frame'],'虚拟页号通过页表转换成物理页框号；页内偏移不变。','虚拟地址转换时哪部分通常直接沿用？','页内偏移。'],
 ['页表项',['PTE','page table entry'],'页表项记录映射及所需状态，例如是否存在、访问权限和物理页框号。','页表项记录的权限为什么重要？','它约束用户或内核对该页面的读、写和执行访问。'],
 ['TLB',['地址转换后备缓冲区','translation lookaside buffer'],'TLB 缓存最近的地址转换结果。TLB 不命中通常需要遍历页表，不等于缺页。','TLB 不命中就是缺页吗？','不是。页表仍可能有有效且在内存中的映射。'],
 ['数据冒险',['data hazard','流水线依赖'],'当后续指令需要尚未写回的计算结果时，可能需要转发或停顿。','为什么 load-use 依赖可能仍要停一个周期？','所需值直到读内存阶段末才产生，可能来不及交给下一条指令。'],
 ['矩阵乘法',['matrix multiplication','matmul'],'结果矩阵中的一个值是左矩阵一行与右矩阵一列的点积。','A 是 2×3，B 是 3×4，AB 的形状是什么？','2×4。'],
 ['注意力机制',['attention','缩放点积'],'查询与键决定权重，结果按权重汇总值向量。','查询和键的匹配分数是否就是注意力输出？','不是。分数经归一化成为权重，输出由值向量加权汇总。']
];
const byName=new Map(context.map(row=>[row[0],row]));
const byKnownId=new Map([['K-MATMUL',context[10]],['K-ATTN',context[11]]]);
const labels=Object.freeze(['存储层次','机器级表示','虚拟内存','程序链接','流水线','并发','模型基础','线性代数']);
const asArray = rows => Array.isArray(rows)?rows:Array.from(rows??[]);
const pad = i => String(i).padStart(6,'0');
const clockFrom = now => Number.isFinite(now)?now:FIXTURE_CLOCK;

function mappedView(row,i) {
 const knowledgeId=row?.knowledgeId??row?.id, name=row?.name??row?.title??'知识点 '+pad(i+1), content=byKnownId.get(knowledgeId)??byName.get(name);
 return {...row,knowledgeId,name,aliases:[...new Set([...(Array.isArray(row?.aliases)?row.aliases:[]),...(content?.[1]??[])])],synthetic:true};
}
function syntheticRecord(i) {
 const num=pad(i+1),category=i%8,planet=Math.floor(i/8)%4, district=Math.floor(i/32)%5;
 const topicId='IDX-T'+category,planetId='IDX-P'+planet,districtId=planetId+'/'+topicId+'/D'+district;
 const base=i<context.length?context[i]:null;
 return {knowledgeId:'G0-IDX-'+num,name:base?.[0]??labels[category]+'索引示例 '+num,
  aliases:base?.[1]??['index sample '+num,'样例编号 '+num],planetId,planetName:'索引样本星球 '+(planet+1),
  topicId,topicName:labels[category],districtId,districtName:labels[category]+'样本区 '+(district+1),
  stage:'index-only',synthetic:true,indexOnly:true,canLocate:false};
}

export function fixtureContent(knowledgeId, record) {
 const i=/^G0-IDX-(\d{6})$/.exec(knowledgeId??'');
 const tuple=byKnownId.get(knowledgeId)??byName.get(record?.name)??(i?context[Number(i[1])-1]:null);
 const name=record?.name??knowledgeId;
 return {title:name,summary:tuple?.[2]||(record?.summary??'')||'这是隔离知识索引中的合成条目，供搜索、阅读和复习流程测试。',
  personalNotes:tuple?[{title:'本地学习材料 · 示例',body:tuple[2]}]:[],
  aiNotes:[], prompt:tuple?.[3]??'先不看材料，试着说出「'+name+'」的适用范围，再与索引条目对照。',
  reference:tuple?.[4]??'该索引条目用于演示日常复习流程，没有预设学业判定或自动奖励。',
  source:'知穹 G0 隔离合成资料；不是个人笔记或学业证据'};
}

export function createLearningFixture({mappedRecords=[],count=100000,at=FIXTURE_CLOCK,reviewCount=10}={}){
 const mapped=asArray(mappedRecords),total=Math.max(0,mapped.length,Math.min(100000,Math.floor(Number(count)||0))),now=clockFrom(at);
 const extras=Math.max(0,total-mapped.length), rec=i=>i<mapped.length?mappedView(mapped[i],i):syntheticRecord(i-mapped.length);
 const records=Object.freeze({length:total,*[Symbol.iterator](){
  for(let i=0;i<total;i++)yield rec(i);
 }});
 const firstRecords=[];const limit=Math.min(total,Math.max(0,Math.min(50,Math.floor(Number(reviewCount)||0))));
 for(let i=0;i<limit;i++)firstRecords.push(rec(i));
 const tasks=firstRecords.filter(r=>r.knowledgeId).map((r,i)=>({taskId:'G0-review-'+(i+1),knowledgeId:r.knowledgeId,
  targetId:'G0-active-study',targetStatus:'active',status:'pending',dueAt:now-7200000+i*60000}));
 if(tasks[0]){
  const t=tasks[0];
  // A shared knowledge appears under two active goals, plus a paused and a future negative control.
  tasks.push({...t,taskId:'G0-shared-review',targetId:'G0-second-active',dueAt:t.dueAt+1000},
    {...t,taskId:'G0-paused',targetId:'G0-paused',targetStatus:'paused'},
    {...t,taskId:'G0-future',targetId:'G0-future',dueAt:now+86400000});
 }
 return {records,tasks,at:now,getContent:fixtureContent,recordCount:total,mappedInputCount:mapped.length,indexOnlyCount:extras};
}
