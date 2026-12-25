import {saveError,saveFile} from './saveFile'
import {flushSync} from 'react-dom'
import {useMemo,useRef,useState} from 'react'
import type {Body} from './BodyEditor'
import {C4PlanReview} from './C4PlanReview'
import {previewPublic,changeDomainStatus,confirmDomain,listDomain,type C4Plan,type C4Receipt} from './C4DomainClient'
import './v2r-sharing.css'

type Item={id:string,name:string,parent:string}
type PublicAttachment={node:string;name:string;mediaType:string;kind:'metadata-only'}
type AttachmentSelection={id:string;nodeId:string;name:string}
type AttachmentDetail={id:string;name:string;reason:string;nodeIds?:string[];shareEligible?:boolean}
type Template={format:string,nodes:Item[],resources:{node:string;reference:string}[],routes:{source:string;target:string}[];attachments?:PublicAttachment[]}
type Pair=[string,string]
type ExportInput={path:string;selected:string[];appearance:boolean;resources:Pair[];routes:Pair[];rename:Record<string,string>;remove:string[];attachments:AttachmentSelection[];attachmentAliases:Record<string,string>}
type ExportReceipt={previewToken:string;package:Template;items:{id:string;publicId:string;name:string}[];excluded:{personalNotes:number;aiNotes:number;attachments:number;tags?:number|null;tagsAvailable?:boolean;tagNotice?:string;credentials:boolean;attachmentDetails?:AttachmentDetail[]};attachmentDetails?:AttachmentDetail[];includedAttachments?:PublicAttachment[];routeSemantics?:string}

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

export function Sharing({path,token,bodies,onApplied}:{path:string,token:string,bodies:Body[];onApplied?:(receipt:C4Receipt)=>void}){
  const dialog=useRef<HTMLDialogElement>(null)
  const [mode,setMode]=useState<'export'|'import'>('export'),[chosen,choose]=useState<string[]>([])
  const [appearance,style]=useState(false),[pkg,show]=useState<Template>(),[plan,review]=useState<C4Plan>()
  const [refs,setRefs]=useState<Pair[]>([]),[routes,setRoutes]=useState<Pair[]>([])
  const [attachmentSelections,setAttachmentSelections]=useState<AttachmentSelection[]>([]),[attachmentAliases,setAttachmentAliases]=useState<Record<string,string>>({}),[attachmentTargets,setAttachmentTargets]=useState<Record<string,string>>({})
  const [rename,setRename]=useState<Record<string,string>>({}),[remove,setRemove]=useState<string[]>([])
  const [receipt,setReceipt]=useState<ExportReceipt>(),[approvedInput,setApprovedInput]=useState<ExportInput>(),[dirty,setDirty]=useState(false)
  const [node,at]=useState(''),[target,to]=useState(''),[ref,write]=useState('')
  const [busy,wait]=useState(false),[err,warn]=useState(''),[notice,setNotice]=useState('')
  const reset=()=>{review(undefined); if(mode==='export'){setDirty(true);setApprovedInput(undefined)}warn('');setNotice('')}
  const clear=()=>{show(undefined);review(undefined);choose([]);setReceipt(undefined);setApprovedInput(undefined);setRename({});setRemove([]);setAttachmentSelections([]);setAttachmentAliases({});setAttachmentTargets({});setDirty(false);warn('');setNotice('')}
  async function api(action:string,data:unknown,v2=false){
    const r=await fetch('/api/'+(v2?'v2':'v1')+'/public-template/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Workspace':encodeURIComponent(path),'X-Session':token},body:JSON.stringify(data)})
    if(!r.ok){const response=await r.json().catch(()=>null),detail=response?.detail;throw Error(typeof detail==='string'?detail:typeof detail?.message==='string'?detail.message:'操作失败：请检查模板格式、公开标识及工作区后重试。')}return r.json()
  }
  async function run(fn:()=>Promise<void>){wait(true);warn('');setNotice('');try{await fn()}catch(e){warn(e instanceof Error?e.message:'操作失败：请检查模板格式、公开标识及工作区后重试。')}finally{wait(false)}}
  const importCtx={path,token}
  function updateImportSelection(ids:string[]){if(!plan)return;void run(async()=>review(await previewPublic(importCtx,{proposalId:plan.proposalId,expectedVersion:plan.version,selected:ids})))}
  function restoreImport(){if(!plan)return;void run(async()=>{const list=await listDomain(importCtx),latest=list.find(x=>x.proposalId===plan.proposalId);if(!latest)throw Error('无法恢复此候选。');review(await previewPublic(importCtx,{proposalId:latest.proposalId,expectedVersion:latest.version}))})}
  function stopImport(action:'pause'|'cancel'){if(!plan)return;void run(async()=>{review(await changeDomainStatus(importCtx,plan,action));setNotice(action==='pause'?'已保存暂停检查点，可在建域工作台继续恢复。':'已取消导入，原工作区未改变。')})}
  const importLock=useRef(false)
  function commitImport(){if(!plan||importLock.current)return;importLock.current=true;void run(async()=>{try{const result=await confirmDomain(importCtx,plan);review({...plan,status:'committed',summaryOnly:true});setNotice('已正式导入所选项目；模板导航和附件元数据不代表正式知识关系、原文件或学习成果。');onApplied?.(result);if(!onApplied)location.reload()}finally{importLock.current=false}})}
  const [expanded,setExpanded]=useState(false)
  const large=bodies.length>1000
  const renderContents=!large||expanded
  const options=renderContents&&<><option value="">请选择</option>{bodies.map(b=><option value={b.id} key={b.id}>{b.name}</option>)}</>
  const input=():ExportInput=>({path,selected:chosen,appearance,resources:refs,routes,rename,remove,attachments:attachmentSelections,attachmentAliases:Object.fromEntries(Object.entries(attachmentAliases).filter(([,name])=>name.trim()))})
  async function previewExport(){await run(async()=>{setApprovedInput(undefined);const request=input();const next:ExportReceipt=await api('preview-export',request,true)
    if(!next.previewToken||!['cognisphere.public.v1','cognisphere.public.v2'].includes(next.package?.format)||!Array.isArray(next.items)||!next.excluded)throw Error('公开预览无法核对，请重试。')
    setReceipt(next);setApprovedInput(request);setDirty(false);setNotice('已生成最新的公开预览；尚未导出。')})}
  async function download(){
    if(!receipt||!approvedInput||dirty)return
    wait(true);warn('');setNotice('')
    try {
      const saved=await saveFile('cognisphere-public.json',async()=>{
        const actual=await api('confirm-export',{...approvedInput,previewToken:receipt.previewToken},true)
        const final:Template=actual.package??actual
        if(canonical(final)!==canonical(receipt.package))throw Error('最终导出与确认预览不一致，已中止。请重新预览。')
        return new Blob([JSON.stringify(final,null,2)],{type:'application/json'})
      })
      if(saved){setNotice('已导出确认的公开副本，原工作区未修改。');setDirty(true);setApprovedInput(undefined)}else setNotice('已取消导出，未输出资料。')
    } catch(e){warn(e instanceof Error?e.message:saveError);setApprovedInput(undefined);setDirty(true)}
    finally {wait(false)}
  }
  function cancelExport(){setReceipt(undefined);setApprovedInput(undefined);setRename({});setRemove([]);setAttachmentSelections([]);setAttachmentAliases({});setAttachmentTargets({});setDirty(false);setNotice('已取消公开导出，未生成文件，原工作区不变。')}
  const [available,setAvailable]=useState<{resources:Pair[],routes:Pair[]}>({resources:[],routes:[]})
  const title=(id:string)=>bodies.find(b=>b.id===id)?.name??'已移除节点'
  const renameTitle=(id:string,value:string)=>{reset();setRename(old=>({...old,[id]:value}))}
  function descendants(roots:string[]){const ids=new Set(roots);let changed=true;while(changed){changed=false;for(const body of bodies)if(ids.has(body.parent)&&!ids.has(body.id)){ids.add(body.id);changed=true}}return ids}
  function pruneAttachments(keep:Set<string>){const keepSelected=attachmentSelections.filter(a=>keep.has(a.nodeId));const keepDetails=(receipt?.attachmentDetails??receipt?.excluded.attachmentDetails??[]).filter(a=>a.nodeIds?.some(id=>keep.has(id)));const ids=new Set([...keepSelected.map(a=>a.id),...keepDetails.map(a=>a.id)]);setAttachmentSelections(keepSelected);setAttachmentAliases(old=>Object.fromEntries(Object.entries(old).filter(([id])=>ids.has(id))));setAttachmentTargets(old=>Object.fromEntries(Object.entries(old).filter(([id,target])=>ids.has(id)&&keep.has(target))))}
  function chooseBranches(ids:string[]){reset();choose(ids);const keep=descendants(ids);setRename(old=>Object.fromEntries(Object.entries(old).filter(([id])=>keep.has(id))));setRemove(old=>old.filter(id=>keep.has(id)));setRefs(old=>old.filter(([id])=>keep.has(id)));setRoutes(old=>old.filter(([a,b])=>keep.has(a)&&keep.has(b)));pruneAttachments(keep)}
  const setRemoved=(id:string,value:boolean)=>{reset();setRemove(old=>value?[...new Set([...old,id])]:old.filter(x=>x!==id));if(value){const children=descendants([id]);pruneAttachments(new Set([...descendants(chosen)].filter(x=>!children.has(x))))}}
  const setAttachmentAlias=(id:string,name:string)=>{reset();setAttachmentAliases(old=>({...old,[id]:name}));setAttachmentSelections(old=>old.map(a=>a.id===id?{...a,name}:a))}
  const selectAttachment=(row:AttachmentDetail,name:string,nodeId:string)=>{if(!row.shareEligible||!nodeId||!name.trim())return;reset();setAttachmentSelections(old=>[...old.filter(a=>a.id!==row.id),{id:row.id,nodeId,name:name.trim()}]);setAttachmentAliases(old=>({...old,[row.id]:name.trim()}))}
  const removeAttachment=(id:string)=>{reset();setAttachmentSelections(old=>old.filter(a=>a.id!==id))}
  const chosenIds=useMemo(()=>descendants(chosen),[chosen,bodies])
  const attachments=receipt?.attachmentDetails??receipt?.excluded.attachmentDetails??[]
  const nameForPublic=(id:string)=>receipt?.package.nodes.find(n=>n.id===id)?.name??id
  const sourceForPublic=(id:string)=>receipt?.items.find(n=>n.publicId===id)?.id
  function removePublicResource(r:{node:string;reference:string}){reset();setRefs(old=>old.filter(([id,ref])=>id!==sourceForPublic(r.node)||ref!==r.reference))}
  function removePublicRoute(r:{source:string;target:string}){reset();setRoutes(old=>old.filter(([a,b])=>a!==sourceForPublic(r.source)||b!==sourceForPublic(r.target)))}
  return <><button onClick={()=>{clear();setRefs([]);setRoutes([]);style(false);if(large)flushSync(()=>setExpanded(true));dialog.current?.showModal();void run(async()=>setAvailable(await api('catalog',{})))}}>公开模板</button>
  <dialog ref={dialog} onClose={()=>{clear();if(large)setExpanded(false)}} aria-label="公开模板" className="cg-public-dialog">
    {renderContents&&<><header><h2>公开模板</h2><p>先查看实际公开字段，再逐项替换名称或移除不宜公开的对象。私人笔记、AI 原文、附件原件、密钥和学习历史不导出；仅在明确选择时可分享安全的附件名称与类型元数据。</p></header>
    <fieldset disabled={busy} className="cg-public-main"><div className="cg-public-actions"><button aria-pressed={mode==='export'} onClick={()=>{clear();setMode('export')}}>制作模板</button> <button aria-pressed={mode==='import'} onClick={()=>{clear();setMode('import')}}>导入模板</button></div>
    {mode==='export'?<>
    <Pick items={bodies} selected={chosen} change={chooseBranches}/>
    <label className="cg-inline-check"><input type="checkbox" checked={appearance} onChange={e=>{reset();style(e.target.checked)}}/>包含星图外观</label>
    <details><summary>选择公开资源和路线</summary>
    <label>归属或起点<select value={node} onChange={e=>at(e.target.value)}>{options}</select></label>
    <label>公开资源编号<input placeholder="ISBN:9780262033848 或 arXiv:1706.03762" value={ref} onChange={e=>write(e.target.value)}/></label>
    <button disabled={!node||!ref||!chosenIds.has(node)} onClick={()=>{reset();setRefs([...refs,[node,ref.trim()]]);write('')}}>加入公开书目</button>
    <label>路线终点<select value={target} onChange={e=>to(e.target.value)}>{options}</select></label>
    <button disabled={!node||!target||node===target||!chosenIds.has(node)||!chosenIds.has(target)} onClick={()=>{reset();setRoutes([...routes,[node,target]])}}>加入路线</button>
    {available.resources.map(([n,r],i)=><button key={'ar'+i} disabled={!chosenIds.has(n)} onClick={()=>{reset();setRefs([...refs,[n,r]])}}>选择 {title(n)}：{r}</button>)}
    {available.routes.map(([a,b],i)=><button key={'at'+i} disabled={!chosenIds.has(a)||!chosenIds.has(b)} onClick={()=>{reset();setRoutes([...routes,[a,b]])}}>选择 {title(a)} → {title(b)}</button>)}
    {refs.map(([n,r],i)=><p key={'r'+i}>{title(n)}：{r} <button onClick={()=>{reset();setRefs(refs.filter((_,j)=>i!==j))}}>移除资源</button></p>)}
    {routes.map(([a,b],i)=><p key={'t'+i}>{title(a)} → {title(b)} <button onClick={()=>{reset();setRoutes(routes.filter((_,j)=>i!==j))}}>移除路线</button></p>)}
    </details><button disabled={!chosen.length||Object.values(rename).some(n=>!n.trim())||attachmentSelections.some(a=>!a.name.trim())} onClick={()=>void previewExport()}>预览公开内容</button>
    {receipt&&<section className="cg-public-preview" data-testid="v2r-public-preview" data-preview-state={dirty?'changed':'ready'}><h3>逐项核对公开副本</h3>
      {dirty?<p role="status">内容已调整。重新预览后才能确认导出。</p>:<p>以下为本次真实公开内容。修改仅作用于副本；修改后需要重新预览。</p>}
      <div className="cg-public-items">{receipt.items.map((item,index)=><article key={item.id} data-public-source-id={item.id} data-public-id={item.publicId}>
        <p>原名称（本地核对，不导出）：{title(item.id)}</p><label>公开名称 · {title(item.id)}<input value={rename[item.id]??item.name} maxLength={80} disabled={remove.includes(item.id)} onChange={e=>renameTitle(item.id,e.target.value)}/></label>
        <div className="cg-public-actions"><button disabled={remove.includes(item.id)} onClick={()=>renameTitle(item.id,'公开节点 '+(index+1))}>替换为中性名称</button><button onClick={()=>setRemoved(item.id,!remove.includes(item.id))}>{remove.includes(item.id)?'恢复此对象':'移除此对象'}</button></div>
      </article>)}</div>
      {remove.filter(id=>!receipt.items.some(i=>i.id===id)).map(id=><p key={id}>{title(id)} · 已从副本移除 <button onClick={()=>setRemoved(id,false)}>恢复此对象</button></p>)}
      <section className="cg-public-excluded" aria-label="公开书目与关联"><h4>实际公开书目与关联</h4><small>{receipt.routeSemantics||'公开路线仅是模板导航参考，不代表正式知识关系。'}</small>{receipt.package.resources.length?receipt.package.resources.map((r,i)=><p key={i}>{nameForPublic(r.node)} · {r.reference} <button onClick={()=>removePublicResource(r)}>从副本移除此书目</button></p>):<p>没有公开书目。</p>}{receipt.package.routes.length?receipt.package.routes.map((r,i)=><p key={i}>{nameForPublic(r.source)} → {nameForPublic(r.target)} <button onClick={()=>removePublicRoute(r)}>从副本移除此路线</button></p>):<p>没有公开路线。</p>}</section>
      <section className="cg-public-excluded" aria-label="明确排除的私有内容"><h4>不会公开的内容</h4><p>个人笔记 {receipt.excluded.personalNotes} · AI 笔记 {receipt.excluded.aiNotes} · 排除的附件元数据 {receipt.excluded.attachments}（原件全部不公开）</p>{receipt.excluded.tagsAvailable===false?<p>{receipt.excluded.tagNotice||'当前无独立标签存储，不导出标签。'}</p>:<p>标签 {receipt.excluded.tags??'未提供'}</p>}<p>凭据、隐藏配置、原始笔记、学习记录与附件原件均不进入公开文件。附件仅可按许可单独选中、匿名命名，分享名称与类型元数据，不含文件内容、路径或哈希。</p>
      {attachments.length>0&&<details><summary>核对排除的附件</summary><ul className="cg-public-attachment-list">{attachments.map((a,index)=>{const targets=(a.nodeIds??[]).filter(id=>receipt.items.some(item=>item.id===id)&&!remove.includes(id));const name=attachmentAliases[a.id]??'公开附件 '+(index+1),target=attachmentTargets[a.id]??(targets.length===1?targets[0]:'');return <li key={a.id} data-excluded-attachment={a.id}><p>{a.name} · {a.reason||'私有原件不导出'}</p>{a.shareEligible&&targets.length>0?<><label>公开附件名称 · {a.name}<input maxLength={80} value={name} onChange={e=>setAttachmentAlias(a.id,e.target.value)}/></label><label>附件公开归属 · {a.name}<select value={target} onChange={e=>setAttachmentTargets(old=>({...old,[a.id]:e.target.value}))}><option value="">选择已包含节点</option>{targets.map(id=><option key={id} value={id}>{rename[id]??title(id)}</option>)}</select></label><button disabled={!name.trim()||!target||attachmentSelections.some(x=>x.id===a.id)} onClick={()=>selectAttachment(a,name,target)}>加入附件元数据（不含原件）</button></>:<small>本附件无可公开的元数据范围，继续排除。</small>}</li>})}</ul></details>}</section>
      {(attachmentSelections.length>0||receipt.package.attachments?.length!==undefined)&&<section className="cg-public-excluded" aria-label="已选附件元数据"><h4>已选附件元数据（不含文件内容）</h4>{attachmentSelections.map(a=><article key={a.id} data-selected-attachment={a.id}><label>已选公开附件名 · {a.id}<input value={a.name} maxLength={80} onChange={e=>setAttachmentAlias(a.id,e.target.value)}/></label><p>归属：{rename[a.nodeId]??title(a.nodeId)}</p><button onClick={()=>removeAttachment(a.id)}>移除此附件元数据</button></article>)}{receipt.package.attachments?.map((a,i)=><p key={i}>{a.name} · {a.mediaType} · {nameForPublic(a.node)} · 仅元数据</p>)}</section>}
      {receipt.package.format==='cognisphere.public.v2'&&<p>公开模板 v2 支持选择性导入附件名称与类型元数据，不包含可打开的附件原件。</p>}
      <details><summary>核对实际导出 JSON（名称、字段、路线和资源）</summary><pre data-testid="v2r-public-json">{JSON.stringify(receipt.package,null,2)}</pre></details>
      <div className="cg-public-actions"><button className="cg-primary" disabled={dirty||!approvedInput||!receipt.package.nodes.length} onClick={()=>void download()}>确认并下载公开模板</button><button onClick={cancelExport}>取消导出</button></div>
    </section>}
    </>:<>
    <p>导入模板不会还原私人笔记、真实学习证据或附件原件。公开的导航仅是模板参考。请逐项选择节点、资源、路线及附件元数据，依赖未选时须先解决。</p>
    <label>模板文件<input type="file" accept=".json" onChange={e=>{const f=e.target.files?.[0];clear();e.target.value='';if(f)void run(async()=>{
      if(f.size>1000000)throw Error('模板过大。');const p:Template=JSON.parse(await f.text());if(!['cognisphere.public.v1','cognisphere.public.v2'].includes(p?.format)||!Array.isArray(p.nodes)||!p.nodes.length||p.nodes.length>2000)throw Error('模板格式无效。')
      review(await previewPublic(importCtx,{template:p,selected:[]}));show(p)
    })}}/></label>
    {pkg&&plan&&<C4PlanReview plan={plan} busy={busy} onSelect={updateImportSelection} onResume={restoreImport} onStatus={stopImport} onConfirm={commitImport}/>}
    </>}</fieldset>{notice&&<p role="status">{notice}</p>}{err&&<p role="alert">{err}</p>}<button disabled={busy} onClick={()=>dialog.current?.close()}>关闭模板</button>
    </>}
  </dialog></>
}
