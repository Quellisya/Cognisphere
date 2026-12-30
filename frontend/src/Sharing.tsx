import {saveError,saveFile} from './saveFile'
import {flushSync} from 'react-dom'
import {useEffect,useMemo,useRef,useState} from 'react'
import type {Body} from './BodyEditor'
import {activeWorkbenchBodies} from './V2RActiveCelestials'
import {C4PlanReview} from './C4PlanReview'
import {previewPublic,changeDomainStatus,confirmDomain,listDomain,type C4Plan,type C4Receipt} from './C4DomainClient'
import './v2r-sharing.css'
import {PublicTagPicker,type TagChoice} from './CelestialTags'

type Item={id:string,name:string,parent:string;family?:string;kind?:string}
type PublicRelation={source:string;target:string;kind:string}
type RelationSelection={id:string;sourceId:string;targetId:string}
type RelationOption={id:string;kind:string;sourceIds:string[];targetIds:string[];origin:'confirmed-reference'|'public-reference'}
type FamilyOption={id:string;family:string;label:string}
type Identity={workspaceId:string;profileInstanceId:string|null}
type PublicAttachment={node:string;name:string;mediaType:string;kind:'metadata-only'}
type AttachmentSelection={id:string;nodeId:string;name:string}
type AttachmentDetail={id:string;name:string;reason:string;nodeIds?:string[];shareEligible?:boolean}
type Template={format:string,nodes:Item[],resources:{node:string;reference:string}[],routes:{source:string;target:string}[];attachments?:PublicAttachment[];relations?:PublicRelation[];tags?:{id:string;node:string;name:string}[]}
type Pair=[string,string]
type ExportInput={path:string;expectedProfileInstanceId?:string|null;selected:string[];appearance:boolean;resources:Pair[];routes:Pair[];rename:Record<string,string>;remove:string[];attachments:AttachmentSelection[];attachmentAliases:Record<string,string>;familyIds:string[];relations:RelationSelection[];expectedWorkspaceId?:string;tags?:TagChoice[]}
type ExportReceipt={previewToken:string;workspaceId?:string;profileInstanceId?:string|null;package:Template;content?:string;contentHash?:string;canConfirm?:boolean;issues?:{id:string|null;code:string;message:string}[];familyOptions?:FamilyOption[];relationOptions?:RelationOption[];relationOptionsTotal?:number;items:{id:string;publicId:string;name:string}[];excluded:{personalNotes:number;aiNotes:number;attachments:number;tags?:number|null;tagsAvailable?:boolean;tagNotice?:string;credentials:boolean;attachmentDetails?:AttachmentDetail[]};attachmentDetails?:AttachmentDetail[];includedAttachments?:PublicAttachment[];routeSemantics?:string}

function Pick({items,selected,change}:{items:Item[],selected:string[],change:(ids:string[])=>void}){
  return <fieldset className="cg-public-pick"><legend>选择分支（包含子节点）</legend>{items.map(n=><label key={n.id} style={{display:'block'}}>
    <input type="checkbox" checked={selected.includes(n.id)} onChange={e=>change(e.target.checked?[...selected,n.id]:selected.filter(id=>id!==n.id))}/>
    {n.parent ? (items.find(b=>b.id===n.parent)?.name??'')+' / ' : ''}{n.name}</label>)}</fieldset>
}
function canonical(value:unknown):string{
 if(value===null||typeof value!=='object')return JSON.stringify(value)
 if(Array.isArray(value))return '['+value.map(canonical).join(',')+']'
 return '{'+Object.entries(value).sort(([a],[b])=>a.localeCompare(b)).map(([k,v])=>JSON.stringify(k)+':'+canonical(v)).join(',')+'}'
}

export function Sharing({path,token,bodies,onApplied,tagExport=false,tagImport=false}:{path:string,token:string,bodies:Body[];onApplied?:(receipt:C4Receipt)=>void;tagExport?:boolean;tagImport?:boolean}){
  const dialog=useRef<HTMLDialogElement>(null),identity=useRef<Identity|undefined>(undefined),lastPath=useRef(path),epoch=useRef(0)
  const [mode,setMode]=useState<'export'|'import'>('export'),[chosen,choose]=useState<string[]>([])
  const [appearance,style]=useState(false),[pkg,show]=useState<Template>(),[plan,review]=useState<C4Plan>()
  const [refs,setRefs]=useState<Pair[]>([]),[routes,setRoutes]=useState<Pair[]>([]),[familyIds,setFamilyIds]=useState<string[]>([]),[relationSelection,setRelationSelection]=useState<RelationSelection[]>([]),[relationDraft,setRelationDraft]=useState<Record<string,{sourceId?:string;targetId?:string}>>({}),[relationLimit,setRelationLimit]=useState(30)
  const [attachmentSelections,setAttachmentSelections]=useState<AttachmentSelection[]>([]),[attachmentAliases,setAttachmentAliases]=useState<Record<string,string>>({}),[attachmentTargets,setAttachmentTargets]=useState<Record<string,string>>({})
  const [tagChoices,setTagChoices]=useState<TagChoice[]>([])
  const [rename,setRename]=useState<Record<string,string>>({}),[remove,setRemove]=useState<string[]>([])
  const [receipt,setReceipt]=useState<ExportReceipt>(),[approvedInput,setApprovedInput]=useState<ExportInput>(),[dirty,setDirty]=useState(false)
  const [node,at]=useState(''),[target,to]=useState(''),[ref,write]=useState('')
  const [busy,wait]=useState(false),[err,warn]=useState(''),[notice,setNotice]=useState('')
  const reset=()=>{review(undefined); if(mode==='export'){setDirty(true);setApprovedInput(undefined)}warn('');setNotice('')}
  const clear=()=>{epoch.current++;setTagChoices([]);show(undefined);review(undefined);choose([]);setReceipt(undefined);setApprovedInput(undefined);setRename({});setRemove([]);setAttachmentSelections([]);setAttachmentAliases({});setAttachmentTargets({});setRefs([]);setRoutes([]);setFamilyIds([]);setRelationSelection([]);setRelationDraft({});setRelationLimit(30);setDirty(false);warn('');setNotice('')}
  async function api(action:string,data:unknown,v2=false){
    const r=await fetch('/api/'+(v2?'v2':'v1')+'/public-template/'+action,{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','X-Workspace':encodeURIComponent(path),'X-Session':token},body:JSON.stringify(data)})
    if(!r.ok){const response=await r.json().catch(()=>null),detail=response?.detail;throw Error(typeof detail==='string'?detail:typeof detail?.message==='string'?detail.message:'操作失败：请检查模板格式、公开标识及工作区后重试。')}return r.json()
  }
  async function run(fn:()=>Promise<void>){wait(true);warn('');setNotice('');try{await fn()}catch(e){warn(e instanceof Error?e.message:'操作失败：请检查模板格式、公开标识及工作区后重试。')}finally{wait(false)}}
  const importCtx={path,token}
  function updateImportSelection(ids:string[]){if(!plan)return;void run(async()=>review(await previewPublic(importCtx,{proposalId:plan.proposalId,expectedVersion:plan.version,selected:ids})))}
  function restoreImport(){if(!plan)return;void run(async()=>{const list=await listDomain(importCtx),latest=list.find(x=>x.proposalId===plan.proposalId);if(!latest)throw Error('无法恢复此候选。');review(await previewPublic(importCtx,{proposalId:latest.proposalId,expectedVersion:latest.version}))})}
  function stopImport(action:'pause'|'cancel'){if(!plan)return;void run(async()=>{review(await changeDomainStatus(importCtx,plan,action));setNotice(action==='pause'?'已保存暂停检查点，可在建域工作台继续恢复。':'已取消导入，原工作区未改变。')})}
  const importLock=useRef(false)
  function commitImport(){if(!plan||importLock.current)return;importLock.current=true;void run(async()=>{try{const result=await confirmDomain(importCtx,plan);review({...plan,status:'committed',summaryOnly:true});setNotice('已正式导入所选项目；模板导航和附件元数据不代表正式知识关系、原文件或学习成果。'+(typeof result.publicTagCreated==='number'?' 标签新增 '+result.publicTagCreated+'、复用 '+String(result.publicTagReused??0)+'。':''));onApplied?.(result);if(!onApplied)location.reload()}finally{importLock.current=false}})}
  const activeBodies=useMemo(()=>activeWorkbenchBodies(bodies),[bodies])
  const [expanded,setExpanded]=useState(false)
  const large=activeBodies.length>1000
  const renderContents=!large||expanded
  const options=renderContents&&<><option value="">请选择</option>{activeBodies.map(b=><option value={b.id} key={b.id}>{b.name}</option>)}</>
  const input=():ExportInput=>({path,...(identity.current?{expectedProfileInstanceId:identity.current.profileInstanceId}:{}),selected:chosen,appearance,resources:refs,routes,rename,remove,attachments:attachmentSelections,attachmentAliases:Object.fromEntries(Object.entries(attachmentAliases).filter(([,name])=>name.trim())),familyIds,relations:relationSelection,...(tagExport&&tagChoices.length&&identity.current?{expectedWorkspaceId:identity.current.workspaceId,tags:tagChoices}:{})})
  async function previewExport(){await run(async()=>{setApprovedInput(undefined);const request=input(),generation=epoch.current;const next:ExportReceipt=await api('preview-export',request,true)
    if(generation!==epoch.current||lastPath.current!==path)return
    if(!!request.tags?.length!==(next.package?.format==='cognisphere.public.v4'))throw Error('标签公开预览与选择不一致。')
    if(!next.previewToken||!['cognisphere.public.v1','cognisphere.public.v2','cognisphere.public.v3',...(tagExport&&request.tags?.length?['cognisphere.public.v4']:[])].includes(next.package?.format)||!Array.isArray(next.items)||!next.excluded)throw Error('公开预览无法核对，请重试。')
    if(identity.current&&(next.workspaceId!==identity.current.workspaceId||next.profileInstanceId!==identity.current.profileInstanceId))throw Error('工作区实例已改变，请关闭后重新打开。')
    if(next.content!==undefined&&(typeof next.content!=='string'||canonical(JSON.parse(next.content))!==canonical(next.package)||JSON.stringify(next.package,null,2)!==next.content))throw Error('公开文件字节与字段预览不一致。')
    if(next.contentHash&&typeof globalThis.crypto?.subtle?.digest==='function'&&next.content!==undefined){const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(next.content));const hex=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');if(hex!==next.contentHash)throw Error('公开文件内容校验失败。')}
    if(generation!==epoch.current||lastPath.current!==path)return
    setReceipt(next);setApprovedInput(request);setDirty(false);setNotice(next.canConfirm===false?'预览含待匿名处理项，处理后重新预览；尚未导出。':'已生成最新的公开预览；尚未导出。')})}
  async function download(){
    if(!receipt||!approvedInput||dirty||receipt.canConfirm===false)return
    wait(true);warn('');setNotice('')
    try {
      const saved=await saveFile('cognisphere-public.json',async()=>{
        const actual=await api('confirm-export',{...approvedInput,previewToken:receipt.previewToken},true)
        const final:Template=actual.package??actual
        const text=JSON.stringify(final,null,2),previewBytes=receipt.content??JSON.stringify(receipt.package,null,2)
        if(canonical(final)!==canonical(receipt.package)||text!==previewBytes)throw Error('最终文件字段或字节与确认预览不一致，已中止。请重新预览。')
        return new Blob([previewBytes],{type:'application/json'})
      })
      if(saved){setNotice('已导出确认的公开副本，原工作区未修改。');setDirty(true);setApprovedInput(undefined)}else setNotice('已取消导出，未输出资料。')
    } catch(e){warn(e instanceof Error?e.message:saveError);setApprovedInput(undefined);setDirty(true)}
    finally {wait(false)}
  }
  function releasePreview(){if(receipt?.previewToken&&receipt.workspaceId!==undefined){const payload={path,previewToken:receipt.previewToken,...(receipt.profileInstanceId!==undefined?{expectedProfileInstanceId:receipt.profileInstanceId}:{})};void api('cancel-export',payload,true).catch(()=>{/* Local receipt is discarded; server expiry/instance guards remain. */})}}
  function cancelExport(){epoch.current++;setTagChoices([]);releasePreview();setReceipt(undefined);setApprovedInput(undefined);setRename({});setRemove([]);setAttachmentSelections([]);setAttachmentAliases({});setAttachmentTargets({});setFamilyIds([]);setRelationSelection([]);setRelationDraft({});setDirty(false);setNotice('已取消公开导出，未生成文件，原工作区不变。')}
  const [available,setAvailable]=useState<{resources:Pair[],routes:Pair[]}>({resources:[],routes:[]})
  const title=(id:string)=>activeBodies.find(b=>b.id===id)?.name??'已移除节点'
  const renameTitle=(id:string,value:string)=>{reset();setRename(old=>({...old,[id]:value}))}
  function descendants(roots:string[]){const ids=new Set(roots);let changed=true;while(changed){changed=false;for(const body of activeBodies)if(ids.has(body.parent)&&!ids.has(body.id)){ids.add(body.id);changed=true}}return ids}
  function pruneAttachments(keep:Set<string>){const keepSelected=attachmentSelections.filter(a=>keep.has(a.nodeId));const keepDetails=(receipt?.attachmentDetails??receipt?.excluded.attachmentDetails??[]).filter(a=>a.nodeIds?.some(id=>keep.has(id)));const ids=new Set([...keepSelected.map(a=>a.id),...keepDetails.map(a=>a.id)]);setAttachmentSelections(keepSelected);setAttachmentAliases(old=>Object.fromEntries(Object.entries(old).filter(([id])=>ids.has(id))));setAttachmentTargets(old=>Object.fromEntries(Object.entries(old).filter(([id,target])=>ids.has(id)&&keep.has(target))))}
  function chooseBranches(ids:string[]){reset();choose(ids);const keep=descendants(ids);setTagChoices(old=>old.filter(t=>keep.has(t.nodeId)));setRename(old=>Object.fromEntries(Object.entries(old).filter(([id])=>keep.has(id))));setRemove(old=>old.filter(id=>keep.has(id)));setRefs(old=>old.filter(([id])=>keep.has(id)));setRoutes(old=>old.filter(([a,b])=>keep.has(a)&&keep.has(b)));setFamilyIds(old=>old.filter(id=>keep.has(id)));setRelationSelection(old=>old.filter(r=>keep.has(r.sourceId)&&keep.has(r.targetId)));pruneAttachments(keep)}
  const setRemoved=(id:string,value:boolean)=>{reset();setRemove(old=>value?[...new Set([...old,id])]:old.filter(x=>x!==id));if(value){const children=descendants([id]);setTagChoices(old=>old.filter(t=>!children.has(t.nodeId)));setFamilyIds(old=>old.filter(x=>!children.has(x)));setRelationSelection(old=>old.filter(r=>!children.has(r.sourceId)&&!children.has(r.targetId)));pruneAttachments(new Set([...descendants(chosen)].filter(x=>!children.has(x))))}}
  const setAttachmentAlias=(id:string,name:string)=>{reset();setAttachmentAliases(old=>({...old,[id]:name}));setAttachmentSelections(old=>old.map(a=>a.id===id?{...a,name}:a))}
  const selectAttachment=(row:AttachmentDetail,name:string,nodeId:string)=>{if(!row.shareEligible||!nodeId||!name.trim())return;reset();setAttachmentSelections(old=>[...old.filter(a=>a.id!==row.id),{id:row.id,nodeId,name:name.trim()}]);setAttachmentAliases(old=>({...old,[row.id]:name.trim()}))}
  const removeAttachment=(id:string)=>{reset();setAttachmentSelections(old=>old.filter(a=>a.id!==id))}
  const chosenIds=useMemo(()=>descendants(chosen),[chosen,activeBodies])
  useEffect(()=>{if(lastPath.current!==path){lastPath.current=path;identity.current=undefined;clear();dialog.current?.close()}},[path])
  const attachments=receipt?.attachmentDetails??receipt?.excluded.attachmentDetails??[]
  const nameForPublic=(id:string)=>receipt?.package.nodes.find(n=>n.id===id)?.name??id
  const sourceForPublic=(id:string)=>receipt?.items.find(n=>n.publicId===id)?.id
  function removePublicResource(r:{node:string;reference:string}){reset();setRefs(old=>old.filter(([id,ref])=>id!==sourceForPublic(r.node)||ref!==r.reference))}
  function removePublicRoute(r:{source:string;target:string}){reset();setRoutes(old=>old.filter(([a,b])=>a!==sourceForPublic(r.source)||b!==sourceForPublic(r.target)))}
  function removePublicRelation(r:PublicRelation){reset();setRelationSelection(old=>old.filter(x=>!(x.sourceId===sourceForPublic(r.source)&&x.targetId===sourceForPublic(r.target)&&receipt?.relationOptions?.find(o=>o.id===x.id)?.kind===r.kind)))}
  const removedIds=descendants(remove)
  function relationEndpoints(option:RelationOption){const sources=option.sourceIds.filter(id=>!removedIds.has(id)&&chosenIds.has(id)),targets=option.targetIds.filter(id=>!removedIds.has(id)&&chosenIds.has(id));return {sources,targets,source:relationDraft[option.id]?.sourceId??(sources.length===1?sources[0]:''),target:relationDraft[option.id]?.targetId??(targets.length===1?targets[0]:'')}}
  function addRelation(option:RelationOption){const {source,target,sources,targets}=relationEndpoints(option);if(!source||!target||source===target||!sources.includes(source)||!targets.includes(target)||relationSelection.some(r=>r.sourceId===source&&r.targetId===target&&receipt?.relationOptions?.find(o=>o.id===r.id)?.kind===option.kind))return;reset();setRelationSelection(old=>[...old,{id:option.id,sourceId:source,targetId:target}])}
  return <><button onClick={()=>{clear();identity.current=undefined;style(false);if(large)flushSync(()=>setExpanded(true));dialog.current?.showModal();void run(async()=>{const generation=epoch.current,catalog=await api('catalog',{});if(generation!==epoch.current||lastPath.current!==path)return;setAvailable(catalog);if(typeof catalog.workspaceId==='string'&&(catalog.profileInstanceId===null||typeof catalog.profileInstanceId==='string'))identity.current={workspaceId:catalog.workspaceId,profileInstanceId:catalog.profileInstanceId}})}}>公开模板</button>
  <dialog ref={dialog} onClose={()=>{releasePreview();clear();identity.current=undefined;if(large)setExpanded(false)}} aria-label="公开模板" className="cg-public-dialog">
    {renderContents&&<><header><h2>公开模板</h2><p>先查看实际公开字段，再逐项替换名称或移除不宜公开的对象。私人笔记、AI 原文、附件原件、密钥和学习历史不导出；仅在明确选择时可分享安全的附件名称与类型元数据。</p></header>
    <fieldset disabled={busy} className="cg-public-main"><div className="cg-public-actions"><button aria-pressed={mode==='export'} onClick={()=>{releasePreview();clear();setMode('export')}}>制作模板</button> <button aria-pressed={mode==='import'} onClick={()=>{releasePreview();clear();setMode('import')}}>导入模板</button></div>
    {mode==='export'?<>
    <Pick items={activeBodies} selected={chosen} change={chooseBranches}/>
    <label className="cg-inline-check"><input type="checkbox" checked={appearance} onChange={e=>{reset();style(e.target.checked)}}/>包含星图外观</label><p>只公开认可的安全配色与形态，不复制个人坐标、种子、私有美术或环境文件。已知行星环境族可在预览中逐项选择。</p>
    {tagExport&&identity.current&&<PublicTagPicker key={identity.current.workspaceId+':'+identity.current.profileInstanceId} scope={{path,token,...identity.current}} bodies={activeBodies.filter(b=>chosenIds.has(b.id)&&!removedIds.has(b.id))} choices={tagChoices} change={x=>{reset();setTagChoices(x)}}/>}
    <details><summary>选择公开资源和路线</summary>
    <label>归属或起点<select value={node} onChange={e=>at(e.target.value)}>{options}</select></label>
    <label>公开资源编号<input placeholder="ISBN:9780262033848 或 arXiv:1706.03762" value={ref} onChange={e=>write(e.target.value)}/></label>
    <button disabled={!node||!ref||!chosenIds.has(node)} onClick={()=>{reset();setRefs(old=>old.some(([n,r])=>n===node&&r===ref.trim())?old:[...old,[node,ref.trim()]]);write('')}}>加入公开书目</button>
    <label>路线终点<select value={target} onChange={e=>to(e.target.value)}>{options}</select></label>
    <button disabled={!node||!target||node===target||!chosenIds.has(node)||!chosenIds.has(target)} onClick={()=>{reset();setRoutes(old=>old.some(([a,b])=>a===node&&b===target)?old:[...old,[node,target]])}}>加入路线</button>
    {available.resources.map(([n,r],i)=><button key={'ar'+i} disabled={!chosenIds.has(n)} onClick={()=>{reset();setRefs(old=>old.some(([a,b])=>a===n&&b===r)?old:[...old,[n,r]])}}>选择 {title(n)}：{r}</button>)}
    {available.routes.map(([a,b],i)=><button key={'at'+i} disabled={!chosenIds.has(a)||!chosenIds.has(b)} onClick={()=>{reset();setRoutes(old=>old.some(([n,t])=>n===a&&t===b)?old:[...old,[a,b]])}}>选择 {title(a)} → {title(b)}</button>)}
    {refs.map(([n,r],i)=><p key={'r'+i}>{title(n)}：{r} <button onClick={()=>{reset();setRefs(refs.filter((_,j)=>i!==j))}}>移除资源</button></p>)}
    {routes.map(([a,b],i)=><p key={'t'+i}>{title(a)} → {title(b)} <button onClick={()=>{reset();setRoutes(routes.filter((_,j)=>i!==j))}}>移除路线</button></p>)}
    </details><button disabled={!chosen.length||Object.values(rename).some(n=>!n.trim())||attachmentSelections.some(a=>!a.name.trim())} onClick={()=>void previewExport()}>预览公开内容</button>
    {receipt&&<section className="cg-public-preview" data-testid="v2r-public-preview" data-preview-state={dirty?'changed':'ready'}><h3>逐项核对公开副本</h3>
      {dirty?<p role="status">内容已调整。重新预览后才能确认导出。</p>:<p>以下为本次真实公开内容。修改仅作用于副本；修改后需要重新预览。</p>}
      {receipt.canConfirm===false&&<div role="alert">内容尚不能确认导出。{receipt.issues?.map((issue,i)=><p key={i}>{issue.id?title(issue.id)+' · ':''}{issue.message}</p>)}</div>}
      <div className="cg-public-items">{receipt.items.map((item,index)=><article key={item.id} data-public-source-id={item.id} data-public-id={item.publicId}>
        <p>原名称（本地核对，不导出）：{title(item.id)}</p><label>公开名称 · {title(item.id)}<input value={rename[item.id]??item.name} maxLength={80} disabled={remove.includes(item.id)} onChange={e=>renameTitle(item.id,e.target.value)}/></label>
        {receipt.familyOptions?.find(f=>f.id===item.id)&&<label className="cg-inline-check"><input type="checkbox" checked={familyIds.includes(item.id)} disabled={removedIds.has(item.id)} onChange={e=>{reset();setFamilyIds(old=>e.target.checked?[...new Set([...old,item.id])]:old.filter(id=>id!==item.id))}}/>包含已知环境族 · {receipt.familyOptions.find(f=>f.id===item.id)?.label}（导入生成新本地配方）</label>}
        <div className="cg-public-actions"><button disabled={remove.includes(item.id)} onClick={()=>renameTitle(item.id,'公开节点 '+(index+1))}>替换为中性名称</button><button onClick={()=>setRemoved(item.id,!remove.includes(item.id))}>{remove.includes(item.id)?'恢复此对象':'移除此对象'}</button></div>
      </article>)}</div>
      {remove.filter(id=>!receipt.items.some(i=>i.id===id)).map(id=><p key={id}>{title(id)} · 已从副本移除 <button onClick={()=>setRemoved(id,false)}>恢复此对象</button></p>)}
      <details><summary>选择实际公开关系参考{receipt.relationOptionsTotal!==undefined?' · '+receipt.relationOptionsTotal+' 项可选':''}</summary><p>只选择来自实际已确认关系或既有公开参考的安全类型与天体端点；不含原始笔记名称、证据和掌握记录，接收方不会自动建立正式关系。</p>{receipt.relationOptions?.length?receipt.relationOptions.slice(0,relationLimit).map(option=>{const {sources,targets,source,target}=relationEndpoints(option);return <article key={option.id} data-public-relation-option={option.id}><strong>{option.kind} · {option.origin==='public-reference'?'既有公开参考':'已确认关系的公开参考'}</strong><label>关系起点<select value={source} onChange={e=>setRelationDraft(old=>({...old,[option.id]:{...old[option.id],sourceId:e.target.value}}))}><option value="">选择实际公开节点</option>{sources.map(id=><option key={id} value={id}>{rename[id]??title(id)}</option>)}</select></label><label>关系终点<select value={target} onChange={e=>setRelationDraft(old=>({...old,[option.id]:{...old[option.id],targetId:e.target.value}}))}><option value="">选择实际公开节点</option>{targets.map(id=><option key={id} value={id}>{rename[id]??title(id)}</option>)}</select></label><button disabled={!source||!target||source===target||!sources.includes(source)||!targets.includes(target)||relationSelection.some(r=>r.id===option.id&&r.sourceId===source&&r.targetId===target)} onClick={()=>addRelation(option)}>加入关系参考</button></article>}):<p>当前选定范围无符合公开条件的实际关系。</p>}{(receipt.relationOptions?.length??0)>relationLimit&&<button onClick={()=>setRelationLimit(n=>n+30)}>加载更多关系</button>}{(receipt.relationOptionsTotal??0)>(receipt.relationOptions?.length??0)&&<p>候选过多，请缩小分支后选择其余关系。</p>}{relationSelection.map(r=><p key={r.id+'|'+r.sourceId+'|'+r.targetId}>{title(r.sourceId)} → {title(r.targetId)} · {receipt.relationOptions?.find(o=>o.id===r.id)?.kind}<button onClick={()=>{reset();setRelationSelection(old=>old.filter(x=>!(x.id===r.id&&x.sourceId===r.sourceId&&x.targetId===r.targetId)))}}>撤选关系参考</button></p>)}</details>
      <section className="cg-public-excluded" aria-label="公开书目与关联"><h4>实际公开书目与关联</h4><small>{receipt.routeSemantics||'公开路线仅是模板导航参考，不代表正式知识关系。'}</small>{receipt.package.resources.length?receipt.package.resources.map((r,i)=><p key={i}>{nameForPublic(r.node)} · {r.reference} <button onClick={()=>removePublicResource(r)}>从副本移除此书目</button></p>):<p>没有公开书目。</p>}{receipt.package.routes.length?receipt.package.routes.map((r,i)=><p key={i}>{nameForPublic(r.source)} → {nameForPublic(r.target)} <button onClick={()=>removePublicRoute(r)}>从副本移除此路线</button></p>):<p>没有公开路线。</p>}{receipt.package.relations?.map((r,i)=><p key={'relation-'+i}>{nameForPublic(r.source)} → {nameForPublic(r.target)} · {r.kind}（非正式参考） <button onClick={()=>removePublicRelation(r)}>从副本移除此关系参考</button></p>)}</section>
      {receipt.package.tags?.length?<section aria-label="实际公开标签"><h4>实际公开标签（仅别名）</h4>{receipt.package.tags.map(t=><p key={t.id}>{nameForPublic(t.node)} · {t.name}</p>)}</section>:null}
      <section className="cg-public-excluded" aria-label="明确排除的私有内容"><h4>不会公开的内容</h4><p>个人笔记 {receipt.excluded.personalNotes} · AI 笔记 {receipt.excluded.aiNotes} · 排除的附件元数据 {receipt.excluded.attachments}（原件全部不公开）</p>{receipt.excluded.tagsAvailable===false?<p>{tagExport?'本次未选择公开标签，标签不进入文件。':receipt.excluded.tagNotice||'当前无独立标签存储，不导出标签。'}</p>:<p>{tagExport?'本次仅公开上方列明的别名。':('标签 '+(receipt.excluded.tags??'未提供'))}</p>}<p>凭据、隐藏配置、原始笔记、学习记录与附件原件均不进入公开文件。附件仅可按许可单独选中、匿名命名，分享名称与类型元数据，不含文件内容、路径或哈希。</p>
      {attachments.length>0&&<details><summary>核对排除的附件</summary><ul className="cg-public-attachment-list">{attachments.map((a,index)=>{const targets=(a.nodeIds??[]).filter(id=>receipt.items.some(item=>item.id===id)&&!remove.includes(id));const name=attachmentAliases[a.id]??'公开附件 '+(index+1),target=attachmentTargets[a.id]??(targets.length===1?targets[0]:'');return <li key={a.id} data-excluded-attachment={a.id}><p>{a.name} · {a.reason||'私有原件不导出'}</p>{a.shareEligible&&targets.length>0?<><label>公开附件名称 · {a.name}<input maxLength={80} value={name} onChange={e=>setAttachmentAlias(a.id,e.target.value)}/></label><label>附件公开归属 · {a.name}<select value={target} onChange={e=>setAttachmentTargets(old=>({...old,[a.id]:e.target.value}))}><option value="">选择已包含节点</option>{targets.map(id=><option key={id} value={id}>{rename[id]??title(id)}</option>)}</select></label><button disabled={!name.trim()||!target||attachmentSelections.some(x=>x.id===a.id)} onClick={()=>selectAttachment(a,name,target)}>加入附件元数据（不含原件）</button></>:<small>本附件无可公开的元数据范围，继续排除。</small>}</li>})}</ul></details>}</section>
      {(attachmentSelections.length>0||receipt.package.attachments?.length!==undefined)&&<section className="cg-public-excluded" aria-label="已选附件元数据"><h4>已选附件元数据（不含文件内容）</h4>{attachmentSelections.map(a=><article key={a.id} data-selected-attachment={a.id}><label>已选公开附件名 · {a.id}<input value={a.name} maxLength={80} onChange={e=>setAttachmentAlias(a.id,e.target.value)}/></label><p>归属：{rename[a.nodeId]??title(a.nodeId)}</p><button onClick={()=>removeAttachment(a.id)}>移除此附件元数据</button></article>)}{receipt.package.attachments?.map((a,i)=><p key={i}>{a.name} · {a.mediaType} · {nameForPublic(a.node)} · 仅元数据</p>)}</section>}
      {(receipt.package.format==='cognisphere.public.v2'||receipt.package.format==='cognisphere.public.v3')&&<p>公开模板支持选择性导入附件名称与类型元数据，不包含可打开的附件原件。</p>}
      <details><summary>核对实际导出 JSON（名称、字段、路线和资源）</summary><pre data-testid="v2r-public-json">{receipt.content??JSON.stringify(receipt.package,null,2)}</pre></details>
      <div className="cg-public-actions"><button className="cg-primary" disabled={dirty||!approvedInput||receipt.canConfirm===false||!receipt.package.nodes.length} onClick={()=>void download()}>确认并下载公开模板</button><button onClick={cancelExport}>取消导出</button></div>
    </section>}
    </>:<>
    <p>导入模板不会还原私人笔记、真实学习证据或附件原件。公开的导航和关系仅是模板参考，已知环境族只为新行星生成本地配方，不改旧同名对象。请逐项选择节点、资源、路线、关系及附件元数据，依赖未选时须先解决。</p>
    <label>模板文件<input type="file" accept=".json" onChange={e=>{const f=e.target.files?.[0];clear();e.target.value='';if(f)void run(async()=>{
      if(f.size>1000000)throw Error('模板过大。');const p:Template=JSON.parse(await f.text());if(!['cognisphere.public.v1','cognisphere.public.v2','cognisphere.public.v3',...(tagImport?['cognisphere.public.v4']:[])].includes(p?.format)||!Array.isArray(p.nodes)||!p.nodes.length||p.nodes.length>2000)throw Error('模板格式无效。')
      review(await previewPublic(importCtx,{template:p,selected:[]}));show(p)
    })}}/></label>
    {pkg&&plan&&<C4PlanReview plan={plan} busy={busy} onSelect={updateImportSelection} onResume={restoreImport} onStatus={stopImport} onConfirm={commitImport}/>}
    </>}</fieldset>{notice&&<p role="status">{notice}</p>}{err&&<p role="alert">{err}</p>}<button disabled={busy} onClick={()=>dialog.current?.close()}>关闭模板</button>
    </>}
  </dialog></>
}
