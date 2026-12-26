import {useEffect,useRef,useState} from 'react'
import {E3VerificationPanel} from './E3VerificationPanel'
import {listProjects,readProject,createProject,saveProjectVersion,type E4Access,type E4List,type E4Detail,type E4Project,type E4Version,type E4VersionInput,type E4Classification,type E4Purpose} from './E4ProjectClient'
import {E4ArtifactSection} from './E4ArtifactSection'
import {E4ClaimSection} from './E4ClaimSection'
import {E4ItemSection} from './E4ItemSection'
import {e4Message,purposeLabel,classLabel,date,type E4Work,type VerificationTarget,type CandidateTarget} from './E4ProjectPresentation'
import './e4-project.css'
type Props={access:E4Access;initialKnowledgeId?:string;onOpenVerification?:(target:VerificationTarget)=>void;onOpenCandidate?:(target:CandidateTarget)=>void;onChanged?:()=>void}
export function E4ProjectPanel(props:Props){return <ProjectPanel key={JSON.stringify([props.access.path,props.access.workspaceId,props.access.profileInstanceId,props.initialKnowledgeId])} {...props}/>}
function ProjectPanel({access,initialKnowledgeId,onOpenVerification,onOpenCandidate,onChanged}:Props){
 const dialog=useRef<HTMLDialogElement>(null),epoch=useRef(0)
 const [catalog,setCatalog]=useState<E4List>(),[detail,setDetail]=useState<E4Detail>(),[title,setTitle]=useState('')
 const [busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[verify,setVerify]=useState<VerificationTarget>()
 const scoped:E4Access={...access,...(detail?{workspaceId:detail.workspaceId,profileInstanceId:detail.profileInstanceId}:catalog?{workspaceId:catalog.workspaceId,profileInstanceId:catalog.profileInstanceId}:{})}
 const pin=useRef(scoped);pin.current=scoped
 const current=useRef(detail);current.current=detail
 async function load(open=false){
  const e=++epoch.current;setBusy(true);setError('');setNotice('')
  if(open){setVerify(undefined);setDetail(undefined);setCatalog(undefined);if(!dialog.current?.open)dialog.current?.showModal()}
  try{const list=await listProjects(access);if(epoch.current===e)setCatalog(list)}
  catch(err){if(epoch.current===e)setError(e4Message(err))}finally{if(epoch.current===e)setBusy(false)}
 }
 async function choose(id:string){
  if(busy)return
  const e=++epoch.current;setBusy(true);setError('');setNotice('')
  try{const d=await readProject(pin.current,id);if(epoch.current===e){setDetail(d);setVerify(undefined)}}
  catch(err){if(epoch.current===e)setError(e4Message(err))}finally{if(epoch.current===e)setBusy(false)}
 }
 function apply(d:E4Detail){setDetail(d);setCatalog(old=>old?{...old,projects:[{...d.project,versionCount:d.project.versions.length,itemCount:d.project.items.length},...old.projects.filter(p=>p.id!==d.project.id)]}:old)}
 async function work(fn:()=>Promise<E4Detail>,status='实际项目记录已保存'){
  if(busy)return
  setBusy(true);setError('');setNotice('')
  try{const d=await fn();apply(d);setNotice(status);onChanged?.();window.dispatchEvent(new Event('memory-change'))}
  catch(err){setError(e4Message(err));throw err}finally{setBusy(false)}
 }
 async function newProject(){if(!title.trim())return;try{await work(()=>createProject(scoped,title.trim()),'已建立实际项目记录；尚无学习成绩。');setTitle('')}catch{/* The input remains available for correction. */}}
 async function reload(){if(current.current)await choose(current.current.project.id);else await load()}
 function openVerification(t:VerificationTarget){if(onOpenVerification&&t.knowledgeId){dialog.current?.close();onOpenVerification(t)}else setVerify(t)}
 useEffect(()=>()=>{epoch.current++},[])
 return <>
  <button type="button" onClick={()=>void load(true)}>提交成果</button>
  <dialog ref={dialog} className="e4-project-dialog" aria-label="项目成果与证据" data-testid="e4-project-dialog" onCancel={e=>{if(busy)e.preventDefault();else epoch.current++}}>
   <div className="e4-project">
    <header><div><h2>项目成果与证据</h2><p>按真实个人成果核验。上传资料、团队交付和未读内容不会直接产生掌握度。</p></div><button type="button" disabled={busy} onClick={()=>dialog.current?.close()}>关闭</button></header>
    {notice&&<p role="status" className="e4-notice">{notice}</p>}{error&&<p role="alert" className="e4-error">{error} <button type="button" disabled={busy} onClick={()=>void reload()}>重新读取真实记录</button></p>}
    {verify?<section className="e4-card"><button type="button" disabled={busy} onClick={()=>{setVerify(undefined);void reload()}}>返回项目证据</button><E3VerificationPanel {...scoped} taskId={verify.taskId} criterionIndex={verify.criterionIndex} onChanged={onChanged}/></section>:
    detail?<><button type="button" disabled={busy} onClick={()=>{setDetail(undefined);void load()}}>返回项目列表</button><ProjectDetail key={detail.project.id} access={scoped} detail={detail} busy={busy} work={work} initialKnowledgeId={initialKnowledgeId} onOpenVerification={openVerification} onOpenCandidate={onOpenCandidate?target=>{dialog.current?.close();onOpenCandidate(target)}:undefined}/></>:
     <div className="e4-project-list"><section className="e4-card"><h3>新增项目</h3><label>项目名称<input value={title} maxLength={200} onChange={e=>setTitle(e.target.value)} disabled={busy}/></label><button type="button" className="e4-primary" disabled={busy||!title.trim()||!catalog} onClick={()=>void newProject()}>创建项目记录</button></section>
      <section className="e4-card"><h3>已有成果</h3>{catalog?.projects.length===0&&<p>还没有项目成果记录。</p>}{catalog?.projects.map(p=><article className="e4-list-row" key={p.id}><div><strong>{p.title}</strong><p>{p.versionCount??0} 个版本 · {p.itemCount??0} 项核验</p></div><button disabled={busy} type="button" onClick={()=>void choose(p.id)}>查看项目</button></article>)}</section>
     </div>}
    {busy&&<p role="status">正在读取或保存实际记录…</p>}
   </div>
  </dialog>
 </>
}
function ProjectDetail({access,detail,busy,work,initialKnowledgeId,onOpenVerification,onOpenCandidate}:{access:E4Access;detail:E4Detail;busy:boolean;work:E4Work;initialKnowledgeId?:string;onOpenVerification:(t:VerificationTarget)=>void;onOpenCandidate?:(t:CandidateTarget)=>void}){
 const p=detail.project
 const [versionId,setVersionId]=useState(p.versions[0]?.id??'')
 const [artifacts,setArtifacts]=useState<string[]>([])
 const v=p.versions.find(x=>x.id===versionId)??p.versions[0]
 const oldIds=useRef(p.versions.map(x=>x.id))
 useEffect(()=>{const fresh=p.versions.find(x=>!oldIds.current.includes(x.id));if(fresh)setVersionId(fresh.id);oldIds.current=p.versions.map(x=>x.id)},[p.versions])
 const counts={verified:p.items.filter(i=>i.verification.status==='verified'&&i.verification.formalEligible!==false).length,waiting:p.items.filter(i=>i.verification.status==='pending'||i.verification.status==='needs-evidence').length}
 return <section data-testid="e4-project-detail" data-project-id={p.id} data-project-revision={p.revision}>
  <header className="e4-project-heading"><div><h3>{p.title}</h3><p>真实修订 {p.revision} · {date(p.createdAt)}</p></div><div className="e4-metrics"><span><strong>{p.versions.length}</strong> 个版本</span><span><strong>{counts.verified}</strong> 项有效核验</span><span><strong>{counts.waiting}</strong> 项待补证</span></div></header>
  <VersionTimeline p={p} version={v} choose={setVersionId}/>
  <div className="e4-columns"><div>
    <E4ArtifactSection access={access} p={p} options={detail} busy={busy} work={work} selected={artifacts} onSelected={setArtifacts}/>
    <VersionCreate access={access} p={p} busy={busy} work={work} artifacts={artifacts} setArtifacts={setArtifacts}/>
   </div><div>{v?<><E4ClaimSection key={v.id} access={access} p={p} version={v} work={work} busy={busy}/>
    <E4ItemSection key={v.id} access={access} p={p} version={v} options={detail} work={work} busy={busy} initialKnowledgeId={initialKnowledgeId} onOpenVerification={onOpenVerification} onOpenCandidate={onOpenCandidate}/></>:<section className="e4-card"><h3>下一步</h3><p>先保存证据与项目版本。只有明确用途为个人成果的版本才可进入独立核验。</p></section>}</div></div>
 </section>
}
function VersionTimeline({p,version,choose}:{p:E4Project;version?:E4Version;choose:(id:string)=>void}){
 return <section className="e4-card" data-testid="e4-project-versions"><h3>项目版本与个人贡献</h3>{!p.versions.length&&<p>还没有冻结的项目版本。</p>}
  <div className="e4-version-tabs">{p.versions.map(v=><button type="button" key={v.id} aria-pressed={v.id===version?.id} data-version-id={v.id} onClick={()=>choose(v.id)}>{v.label} · {classLabel(v.classification)}</button>)}</div>
  {version&&<div data-testid="e4-version-detail"><p>{purposeLabel(version.purpose)} · {version.team?'团队成果':'个人成果'} · {date(version.createdAt)}</p><p>关联实际证据 {version.artifactVersionIds.length} 项{version.previousVersionId?' · 保留前一版本':''}</p>
   {version.personalContribution&&<p><strong>个人贡献声明：</strong>{version.personalContribution}</p>}{version.deltaDescription&&<p><strong>版本差异：</strong>{version.deltaDescription}</p>}
   {version.team&&<p className="e4-muted">团队交付只作为背景；仅有个人独立理解或实践证据才进入实际核验。</p>}
  </div>}
 </section>
}
function VersionCreate({access,p,busy,work,artifacts,setArtifacts}:{access:E4Access;p:E4Project;busy:boolean;work:E4Work;artifacts:string[];setArtifacts:(ids:string[])=>void}){
 const [label,setLabel]=useState(''),[purpose,setPurpose]=useState<E4Purpose>('undecided'),[classification,setClassification]=useState<E4Classification>('uncertain')
 const [team,setTeam]=useState(false),[person,setPerson]=useState(''),[delta,setDelta]=useState(''),[previous,setPrevious]=useState('')
 const selected=artifacts.filter(id=>p.artifacts.some(a=>a.versionId===id&&!a.withdrawn))
 const valid=label.trim()&&selected.length>0&&(purpose!=='outcome'||person.trim())&&(purpose==='outcome'||classification!=='new')&&(classification!=='new'||!p.versions.length||previous&&delta.trim())
 async function save(){if(!valid)return;const input:E4VersionInput={label:label.trim(),purpose,classification,team,personalContribution:purpose==="outcome"?person.trim():"",deltaDescription:delta.trim(),previousVersionId:previous||null,artifactVersionIds:selected}
  try{await work(()=>saveProjectVersion(access,p,input),'已保存不可变项目版本；没有新增成绩。');setLabel('')}catch{/* Preserve the draft. */}
 }
 return <details className="e4-card" open={!p.versions.length}><summary>保存新的项目版本</summary>
  <fieldset disabled={busy}><label>版本名称<input value={label} maxLength={200} onChange={e=>setLabel(e.target.value)}/></label>
   <div className="e4-form-grid"><label>用途<select value={purpose} onChange={e=>{setPurpose(e.target.value as E4Purpose);if(e.target.value!=="outcome")setClassification("uncertain")}}><option value="undecided">尚未确定</option><option value="material">学习资料</option><option value="outcome">个人学习成果</option></select></label>
    <label>历史或新增<select value={classification} onChange={e=>setClassification(e.target.value as E4Classification)}><option value="uncertain">待确认</option><option value="historical">历史成果</option><option value="new" disabled={purpose!=="outcome"}>新增成果</option></select></label></div>
   <label className="e4-check"><input type="checkbox" checked={team} onChange={e=>setTeam(e.target.checked)}/>团队成果（不会自动推断个人贡献）</label>
   <label>个人贡献声明<textarea disabled={purpose!=="outcome"} value={purpose==="outcome"?person:""} rows={3} maxLength={2000} onChange={e=>setPerson(e.target.value)} placeholder="明确自己完成、理解、实现或能独立复现的部分。"/></label>
   <label>前一项目版本<select value={previous} onChange={e=>setPrevious(e.target.value)}><option value="">独立初次版本 / 未确定</option>{p.versions.map(v=><option value={v.id} key={v.id}>{v.label}</option>)}</select></label>
   {previous&&<button type="button" onClick={()=>{const old=p.versions.find(v=>v.id===previous);if(old)setArtifacts([...new Set([...artifacts,...old.artifactVersionIds.filter(id=>p.artifacts.some(a=>a.versionId===id&&!a.withdrawn))])])}}>沿用前版有效证据</button>}
   <label>新增范围与版本差异<textarea value={delta} rows={3} maxLength={2000} onChange={e=>setDelta(e.target.value)} placeholder="哪些新功能、个人贡献或证据与旧版不同？"/></label>
   <p>已选入新版本 {selected.length} 项证据。选择资料不会直接计为学习成果。</p>
   <button type="button" className="e4-primary" disabled={!valid} onClick={()=>void save()}>保存项目版本</button>
  </fieldset>
 </details>
}