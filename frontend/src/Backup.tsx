import {saveError,saveFile} from './saveFile'
import {useText} from './Display'
import {useEffect,useRef,useState} from 'react'
import {useLocation} from './WorkspacePicker'

type Classification={format:string;packageSha256:string;counts:Record<string,unknown>;restores:string[];notRestored:string[];managedSnapshotsExcluded?:true}
type RestoreSummary=Classification&{workspaceId:string;destination:string;previewToken:string}
const hash=/^[0-9a-f]{64}$/
const tagLabels={celestialTags:'天体私有标签',celestialTagBodies:'有标签的天体',celestialTagStates:'保留标签编辑历史的天体',celestialTagImportBindings:'标签导入去重记录'}
const countLabels:Record<string,string>={notes:'笔记',attachments:'附件',celestialRecords:'天体',plots:'知识地块',goals:'学习目标',verificationRecords:'核验记录',reviewEvents:'复习回执',historicalTaskRecords:'只读历史任务',projectRecords:'成果项目',projectArtifactVersions:'成果材料版本',growthWalletRecords:'成长账本',confirmedExplorationBindings:'已确认探索绑定'}
function classification(value:unknown):value is Classification{
 if(!value||typeof value!=='object')return false
 const v=value as Classification
 return ['cognisphere.backup.v1','cognisphere.backup.v2','cognisphere.backup.v3'].includes(v.format)&&typeof v.packageSha256==='string'&&hash.test(v.packageSha256)&&!!v.counts&&typeof v.counts==='object'&&!Array.isArray(v.counts)&&(v.format!=='cognisphere.backup.v3'||Object.keys(tagLabels).every(k=>typeof v.counts[k]==='number'&&Number.isSafeInteger(v.counts[k])&&(v.counts[k] as number)>=0))&&(v.managedSnapshotsExcluded===undefined||v.managedSnapshotsExcluded===true)&&Array.isArray(v.restores)&&v.restores.every(x=>typeof x==='string')&&Array.isArray(v.notRestored)&&v.notRestored.every(x=>typeof x==='string')
}
function Summary({data,language}:{data:Classification;language?:'zh-CN'|'en'}){return <section aria-label="备份数据分类"><small>实际包格式：{data.format} · SHA-256 <code>{data.packageSha256}</code></small>
 <dl>{Object.entries(data.format==='cognisphere.backup.v3'?{...countLabels,...tagLabels}:countLabels).map(([key,label])=>typeof data.counts[key]==='number'?<div key={key}><dt>{label}</dt><dd>{String(data.counts[key])}</dd></div>:null)}</dl>
 {data.managedSnapshotsExcluded===true&&<p className="f2-managed-backup-notice">{language==='en'?'This package explicitly excludes managed snapshots. It contains sources only; restore using a version that supports this marker.':'此包明确排除受管快照，仅备份原始资料；请使用支持该标记的新版本恢复。'}</p>}
 <h4>将恢复的数据</h4><ul>{data.restores.map(item=><li key={item}>{item}</li>)}</ul><h4>不会恢复的运行设置和权限</h4><ul>{data.notRestored.map(item=><li key={item}>{item}</li>)}</ul></section>}
function validName(name:string){return !!name&&name.trim()===name&&name.length<=100&&!/[<>:"/\\|?*\u0000-\u001f]/.test(name)&&!/[. ]$/.test(name)&&!/^\.{1,2}$/.test(name)}
function join(parent:string,name:string){if(!parent.trim()||!validName(name))return '';const win=/^[A-Za-z]:[\\/]|^\\\\/.test(parent)||parent.includes('\\');const base=parent.trim().replace(/[\\/]+$/,'');return base+(win?'\\':'/')+name}

type BackupProps={token:string;active:boolean;workspacePath?:string;workspaceId?:string;profileInstanceId?:string|null;activationEpoch?:number;language?:'zh-CN'|'en'}
type ExclusionPrompt={receipt:string;expiresAt:number}
export function Backup(p:BackupProps){
 const tokenEpoch=useRef({token:p.token,serial:0})
 if(tokenEpoch.current.token!==p.token)tokenEpoch.current={token:p.token,serial:tokenEpoch.current.serial+1}
 // Same path and profile can be reactivated after switching away. The local
 // App epoch forces a fresh component; the server receipt independently binds
 // its actual activation, revision, identity and route.
 const key=JSON.stringify([p.workspacePath??null,p.workspaceId??null,p.profileInstanceId??null,p.activationEpoch??null,tokenEpoch.current.serial])
 return <BackupState key={key} {...p}/>
}
function BackupState({token,active,workspacePath,workspaceId,profileInstanceId,activationEpoch,language}:BackupProps){
 const tr=(zh:string,en:string)=>language==='en'?en:zh
 const t=useText(),{path:managedPath,managed}=useLocation(token)
 const [file,setFile]=useState<File>(),[parent,setParent]=useState(''),[name,setName]=useState(''),[pickedPath,setPickedPath]=useState('')
 const [prepared,setPrepared]=useState<{data:RestoreSummary;file:File;requested:string}>(),[exported,setExported]=useState<Classification>(),[status,setStatus]=useState(''),[busy,setBusy]=useState(false),[excludePrompt,setExcludePrompt]=useState<ExclusionPrompt>()
 const action=useRef<AbortController|null>(null),mounted=useRef(true)
 const scopeBound=!!workspacePath&&!!workspaceId&&typeof activationEpoch==='number'&&Number.isSafeInteger(activationEpoch)&&activationEpoch>=0&&
   (profileInstanceId===undefined||profileInstanceId===null||typeof profileInstanceId==='string')
 const mayExclude=scopeBound&&!!excludePrompt&&Date.now()<excludePrompt.expiresAt
 const destination=managed?managedPath:pickedPath||join(parent,name)
 const current=prepared?.file===file&&prepared?.requested===destination?prepared:undefined
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;const old=action.current;action.current=null;old?.abort()}},[])
 useEffect(()=>{
  if(!excludePrompt)return
  const timer=window.setTimeout(()=>{if(mounted.current){setExcludePrompt(undefined);setStatus(tr('备份排除确认已过期，请重新发起普通备份。','Backup exclusion confirmation expired. Start a new ordinary backup.'))}},Math.max(0,excludePrompt.expiresAt-Date.now()))
  return ()=>window.clearTimeout(timer)
 },[excludePrompt])
 function clear(){setPrepared(undefined);setStatus('')}
 async function run(operation:(signal:AbortSignal)=>Promise<void>,failure:string){
  if(action.current||!mounted.current)return
  const controller=new AbortController();action.current=controller;setBusy(true);setStatus('')
  try{await operation(controller.signal)}catch{if(mounted.current&&action.current===controller&&!controller.signal.aborted){setPrepared(undefined);setStatus(t(failure))}}
  finally{if(action.current===controller){action.current=null;if(mounted.current)setBusy(false)}}
 }
 function exportBackup(exclude=false){
  if(action.current||exclude&&(!mayExclude||!excludePrompt||Date.now()>=excludePrompt.expiresAt))return
  const approval=exclude?excludePrompt:undefined
  setExcludePrompt(undefined)
  void run(async signal=>{
   setExported(undefined);let receipt:Classification|undefined,managedBlocked=false,offered:ExclusionPrompt|undefined,saved:boolean
   try{
    saved=await saveFile(exclude?'cognisphere-source-only.zip':'cognisphere.zip',async()=>{
     const query=new URLSearchParams({preview:'true',...(workspacePath?{path:workspacePath}:{}),...(exclude?{excludeManagedSnapshots:'true'}:{})})
     if(signal.aborted||exclude&&(!approval||Date.now()>=approval.expiresAt))throw Error()
     const response=await fetch('/api/v2/portable/backup?'+query,{method:'POST',headers:{'X-Session':token,
       ...(approval?{'X-Managed-Exclusion-Receipt':approval.receipt}:{})},signal})
     if(response.status===409&&!exclude){
      const v=await response.json().catch(()=>null)
      if(v?.detail?.code==='managed-snapshots-excluded'){
       managedBlocked=true
       const value=v.detail.exclusionReceipt,ttl=v.detail.expiresInSeconds
       if(scopeBound&&typeof value==='string'&&/^[\x21-\x7e]{1,8192}$/.test(value)&&
         Number.isSafeInteger(ttl)&&ttl>0&&ttl<=300)offered={receipt:value,expiresAt:Date.now()+ttl*1000}
      }
     }
     if(!response.ok||signal.aborted)throw Error()
     const value=await response.json()
     if(!classification(value)||!['cognisphere.backup.v2','cognisphere.backup.v3'].includes(value.format)||
       typeof (value as Classification&{data?:unknown}).data!=='string'||(value.managedSnapshotsExcluded===true)!==exclude||signal.aborted)throw Error()
     const raw=(value as Classification&{data:string}).data,chunks:BlobPart[]=[]
     for(let offset=0;offset<raw.length;offset+=65536){const binary=atob(raw.slice(offset,offset+65536));chunks.push(Uint8Array.from(binary,c=>c.charCodeAt(0)))}
     receipt={format:value.format,packageSha256:value.packageSha256,counts:value.counts,restores:value.restores,notRestored:value.notRestored,
        ...(value.managedSnapshotsExcluded===true?{managedSnapshotsExcluded:true as const}:{})};return new Blob(chunks,{type:'application/zip'})
    })
   }catch(error){
    if(managedBlocked&&mounted.current&&!signal.aborted){
     setExcludePrompt(offered)
     setStatus(offered?tr('普通备份已阻止，不会静默遗漏受管快照。','Ordinary backup blocked; managed snapshots will not be silently omitted.'):
      tr('普通备份已阻止，当前无法安全确认排除范围。请重新打开主工作台后再试。','Ordinary backup blocked. Exclusion scope cannot be safely confirmed; reopen the main workbench and retry.'))
     return
    }
    throw error
   }
   if(saved&&!signal.aborted&&receipt){setExported(receipt);setStatus(t('备份已生成'))}
  },saveError)
 }
 function browse(){if(!validName(name))return;void run(async signal=>{
  const response=await fetch('/api/workspace/restore-location?'+new URLSearchParams({name}),{method:'POST',headers:{'X-Session':token},signal})
  if(!response.ok)throw Error();const value=await response.json();if(typeof value.path!=='string')throw Error()
  if(value.path&&!signal.aborted){setPickedPath(value.path);setPrepared(undefined)}
 },'无法打开系统选择框，请手动填写目录。')}
 function preview(){if(!file||!destination)return;const selected=file,requested=destination;void run(async signal=>{
  setPrepared(undefined)
  const response=await fetch('/api/v2/portable/restore/preview?'+new URLSearchParams({destination:requested}),{method:'POST',headers:{'X-Session':token},body:selected,signal})
  if(!response.ok)throw Error();const value=await response.json()
  if(!classification(value)||typeof (value as RestoreSummary).workspaceId!=='string'||typeof (value as RestoreSummary).destination!=='string'||!(value as RestoreSummary).destination||typeof (value as RestoreSummary).previewToken!=='string'||!(value as RestoreSummary).previewToken)throw Error()
  if(!signal.aborted)setPrepared({data:value as RestoreSummary,file:selected,requested})
 },'操作失败。请检查备份文件和新目录；原工作区未被替换。')}
 function confirm(){if(!current)return;const selected=current;void run(async signal=>{
  const {data,file}=selected
  const response=await fetch('/api/v2/portable/restore/confirm?'+new URLSearchParams({destination:data.destination,previewToken:data.previewToken}),{method:'POST',headers:{'X-Session':token},body:file,signal})
  if(response.status===409){const detail=(await response.json()).detail;if(detail?.code==='restored_not_activated'&&typeof detail.restored_path==='string'){setPrepared(undefined);setStatus(t('备份已恢复到 ')+detail.restored_path+t('，但未切换工作区。请从“打开工作区”选择该目录，无需再次导入。'));return}throw Error()}
  if(!response.ok)throw Error();const result=await response.json();if(result.workspaceId!==data.workspaceId||typeof result.profileInstanceId!=='string'||!result.profileInstanceId||result.path!==data.destination)throw Error()
  if(!signal.aborted){setPrepared(undefined);window.location.reload()}
 },'操作未完成，恢复预览可能已过期或目录已变化。请重新查看预览；不会覆盖原工作区。')}
 return <details data-testid="f1-private-backup"><summary>{t('备份与迁移')}</summary>
  {active&&<><p>个人迁移备份包含私人笔记和附件，不适合公开分享。公开模板请通过匿名化预览。</p><button disabled={busy} onClick={()=>exportBackup()}>{t('导出工作区备份')}</button>
    {mayExclude&&<section aria-label={tr("受管快照备份限制","Managed snapshot backup limits")}><p>{tr("受管快照不能随此包迁移。仅在你明确同意排除全部受管快照后，才可备份原始资料；本机快照保持不变。请使用支持新标记的版本恢复，新工作区受管模式默认停用。","Managed snapshots cannot migrate in this package. Explicitly approve excluding all snapshots to back up sources only; local snapshots remain intact. Restore with a version supporting the new marker. Managed mode starts disabled.")}</p>
      <button type="button" disabled={busy} onClick={()=>exportBackup(true)}>{tr("确认排除受管快照，仅导出原始资料","Confirm exclusion; export source files only")}</button><button type="button" disabled={busy} onClick={()=>{setExcludePrompt(undefined);setStatus(tr('已取消导出。','Export cancelled.'))}}>{tr("取消本次导出","Cancel export")}</button></section>}
    {exported&&<Summary data={exported} language={language}/>}</>}
  <p>{t('只恢复到尚不存在的新目录。不会替换已有工作区，不含服务密钥。')}</p>
  <label>{t('备份文件')}<input type="file" accept=".zip" disabled={busy} onChange={e=>{setFile(e.target.files?.[0]);clear()}}/></label>
  {managed?<p>{t('自动保存到 Docker 持久卷，无需填写本机路径。')}</p>:<>
   <label>新工作区名称<input value={name} disabled={busy} onChange={e=>{setName(e.target.value);setPickedPath('');clear()}}/></label>
   <button type="button" disabled={busy||!validName(name)} onClick={browse}>选择现有父目录</button>
   <label>或手动填写现有父目录<input value={parent} disabled={busy} onChange={e=>{setParent(e.target.value);setPickedPath('');clear()}}/></label>
  </>}
  {destination&&<p>新工作区位置：<code>{destination}</code></p>}
  {!current&&<button type="button" disabled={busy||!file||!destination} onClick={preview}>查看恢复预览</button>}
  {current&&<section data-testid="f1-restore-preview"><h3>恢复影响 · 尚未写入</h3><p>正式新目录：{current.data.destination}</p><Summary data={current.data} language={language}/><p>恢复后需重新配置服务和授权，不自动执行旧任务。</p><button type="button" disabled={busy} onClick={clear}>取消预览</button><button type="button" disabled={busy} onClick={confirm}>确认恢复并打开新工作区</button></section>}
  <p role="status">{status}</p>
 </details>
}
