export const ROOT='/docs/v2r/evidence/A7/';
export const LANES=Object.freeze(['landmark','research','generic','guide','celestial']);
export const W=2560,H=1600;
export const STAGES=Object.freeze(['地块','基础','骨架','围护','设施','投入运行']);
export const WORLD=Object.freeze({
 simulation:true, persistentWrites:0, evidenceWrites:0, rewards:0, authorizedOperation:false,
 guide:Object.freeze({id:'guide.workspace',personalityId:'guide.default',conversationScope:'模拟工作区'}),
 star:Object.freeze({id:'S-AI-00',kind:'star',managerOf:'AI',count:1}),
 planet:Object.freeze({id:'P-ML-01',kind:'planet',manager:'S-AI-00',position:Object.freeze([225,0,75])})
});
export function need(test,msg){if(!test)throw Error(msg);return test;}
export const round=(n,d=4)=>Math.round(n*10**d)/10**d;
const v3=x=>Array.isArray(x)&&x.length===3&&x.every(Number.isFinite);
const v4=x=>Array.isArray(x)&&x.length===4&&x.every(Number.isFinite);
const key=x=>typeof x==='string'&&x.length>0&&x.length<=120&&!/[\u0000-\u001f]/.test(x);
const ensureUnique=(seq,f,msg)=>need(new Set(seq.map(f)).size===seq.length,msg);
export function localUrl(source,base){
  const u=new URL(source,base), b=new URL(base);
  need(u.origin===b.origin&&!u.username&&!u.password&&!u.search&&!u.hash,'仅允许本地固定资源地址');
  need(u.pathname.startsWith('/docs/v2r/evidence/A7/')||[
    '/docs/v2r/evidence/A5/landmark/landmark-junction.glb',
    '/docs/v2r/evidence/A5/generic/runtime/foldleaf-entry.glb',
    '/docs/v2r/evidence/A5/generic/runtime/matrix-marker.glb'
  ].includes(u.pathname),'资源超出资产边界：'+u.pathname);
  return u.href;
}
export function validateEntry(v,base,{memory=false}={}){
  need(v&&key(v.id)&&key(v.label)&&key(v.kind),'资源目录缺少稳定 ID/标题/类型');
  need(Array.isArray(v.models)&&v.models.length>0&&v.models.length<14,'缺少模型或超出范围');
  const modelIds=new Set(v.models.map(m=>m.id));
  ensureUnique(v.models,m=>m.id,'模型稳定 ID 重复');
  const lod=x=>x===undefined||['both','near','far'].includes(x);
  const models=v.models.map(m=>{
    need(key(m.id)&&lod(m.lod)&&(!m.position||v3(m.position))&&(!m.rotation||v4(m.rotation))&&(!m.scale||v3(m.scale)),'模型变换或 LOD 无效');
    need(!m.parent||modelIds.has(m.parent.split(':')[0])&&m.parent.split(':')[0]!==m.id&&key(m.parent.split(':')[1]),'模型挂载锚点无效');
    need(!m.sha256||/^[a-f0-9]{64}$/i.test(m.sha256),'无效资产哈希');
    const src=memory&&!m.src?null:localUrl(need(m.src,'缺少 GLB 路径'),base);
    return {...m,src,lod:m.lod??'both'};
  });
  for(const m of models){const seen=new Set([m.id]);for(let p=m.parent;p;){const parent=p.split(':')[0];need(!seen.has(parent),'循环挂载关系');seen.add(parent);p=models.find(x=>x.id===parent).parent;}}
  const parts=(v.parts??[]).map(p=>{
    need(key(p.id)&&key(p.label)&&key(p.node)&&modelIds.has(p.model)&&Number.isInteger(p.stage)&&p.stage>=0&&p.stage<=5&&v3(p.explode)&&lod(p.lod),'构件记录无效：'+p.id);
    return {...p,lod:p.lod??'both'};
  });
  ensureUnique(parts,p=>p.id,'构件稳定 ID 重复');
  ensureUnique(parts,p=>p.model+'::'+p.node,'同节点重复定义构件');
  for(const camera of Object.values(v.cameras??{})){
    need(v3(camera.position)&&v3(camera.target)&&camera.position.some((x,i)=>x!==camera.target[i]),'机位无有效坐标或方向');
    need(camera.meters===undefined||Number.isFinite(camera.meters)&&camera.meters>0,'机位距离无效');
    need(camera.fov===undefined||Number.isFinite(camera.fov)&&camera.fov>=1&&camera.fov<=110,'机位 FOV 无效');
  }
  for(const p of Object.values(v.anchors??{}))need(v3(p),'连接锚无效');
  for(const l of v.loops??[])need(modelIds.has(l.model)&&key(l.node)&&v3(l.axis)&&l.axis.some(x=>x)&&Number.isFinite(l.radiansPerSecond),'设备动效无效');
  if(v.clips)for(const c of v.clips)need(modelIds.has(c.model)&&key(c.name)&&['loop','assemble'].includes(c.mode),'动画片段契约无效');
  if(v.growth)for(const g of v.growth){need(key(g.id)&&Array.isArray(g.visibleParts),'无效成熟级');need(g.visibleParts.every(id=>parts.some(p=>p.id===id)),'成熟级引用未知构件');}
  if(v.variants){
    ensureUnique(v.variants,x=>x.id,'重复变体组');
    for(const group of v.variants){
      need(key(group.id)&&key(group.label)&&group.options?.length>=2&&group.options.some(o=>o.id===group.defaultId),'变体组无效');
      ensureUnique(group.options,o=>o.id,'重复变体');
      for(const o of group.options){
        need(key(o.id)&&key(o.label)&&Array.isArray(o.visibleParts)&&o.visibleParts.length&&o.visibleParts.every(id=>parts.some(p=>p.id===id)),'变体构件无效');
      }
    }
  }
  if(v.kind==='guide')need(['solid','hologram','icon'].includes(v.form)&&v.identity?.id===WORLD.guide.id,'向导形态或共用身份不符');
  if(v.kind==='star')need(v.identity?.id===WORLD.star.id&&v.identity.kind==='star','管理恒星身份不符');
  if(v.kind==='planet')need(v.identity?.id===WORLD.planet.id&&v.identity.kind==='planet','既有行星身份不符');
  return {...v,models,parts,cameras:v.cameras??{},anchors:v.anchors??{}};
}
export function partState(part,{stage,lod,growth,explode}){
  const future=part.stage>0&&stage<=part.stage-0.85;
  return {
    visible:!future&&(part.lod==='both'||part.lod===lod)&&(!growth||growth.has(part.id)),
    offset:explode+(part.stage>0&&stage<part.stage?Math.min(1,(part.stage-stage)/.85):0)
  };
}
export function validateGenericInput(domain,seed){
  domain=String(domain).normalize('NFC').trim();seed=String(seed).trim();
  need(domain.length>0&&domain.length<=36&&!/[\u0000-\u001f\u007f]/.test(domain),'请输入 1–36 字的领域名称。');
  need(/^-?\d{1,10}$/.test(seed)&&Number.isSafeInteger(Number(seed))&&Math.abs(Number(seed))<=0x7fffffff,'请输入有效 32 位整数种子。');
  return {domain,seed:Number(seed)};
}
export async function digest(bytes){const h=await crypto.subtle.digest('SHA-256',bytes);return Array.from(new Uint8Array(h),b=>b.toString(16).padStart(2,'0')).join('');}
export function equalIdentity(a,b){return a.identity?.id===b.identity?.id&&a.identity?.kind===b.identity?.kind&&a.identity?.profileId===b.identity?.profileId;}

