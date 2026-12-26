import {useState} from 'react'
import {addProjectArtifact,previewSourceChange,confirmSourceChange,fileData,type E4Access,type E4Project,type E4Options,type E4Artifact,type E4ArtifactKind,type E4ArtifactRole,type E4ArtifactInput,type E4SourcePreview} from './E4ProjectClient'
import {e4Message,kindLabel,roleLabel,readLabel,toggle,type E4Work} from './E4ProjectPresentation'
export function E4ArtifactSection({access,p,options,busy,work,selected,onSelected}:{access:E4Access;p:E4Project;options:E4Options;busy:boolean;work:E4Work;selected:string[];onSelected:(ids:string[])=>void}){
 const [kind,setKind]=useState<E4ArtifactKind>('text'),[role,setRole]=useState<E4ArtifactRole>('evidence'),[title,setTitle]=useState(''),[text,setText]=useState('')
 const [url,setUrl]=useState(''),[repoRevision,setRepoRevision]=useState(''),[repoPath,setRepoPath]=useState(''),[examId,setExamId]=useState(''),[file,setFile]=useState<File>()
 const [previous,setPrevious]=useState(''),[preview,setPreview]=useState<E4SourcePreview>(),[loading,setLoading]=useState(false),[error,setError]=useState('')
 const selectedExam=options.examOptions.find(x=>x.examId===examId&&x.submitted)
 const needsFile=kind==='image'||kind==='document',localText=kind==='text'||kind==='code'
 const valid=title.trim()&&(localText?text.trim()||!!file:needsFile?!!file:kind==='exam'?!!selectedExam:kind==='link'?!!url.trim():!!url.trim()&&(!file||!!repoRevision.trim()&&!!repoPath.trim()))
 async function add(){
  if(!valid||busy||loading)return;setLoading(true);setError('')
  try{
   const prior=p.artifacts.find(a=>a.versionId===previous),input:E4ArtifactInput={kind,role,title:title.trim(),...(prior?{artifactId:prior.artifactId,previousVersionId:prior.versionId}:{}),
    ...(text.trim()&&localText&&!file?{text}:{}),...(file?{data:await fileData(file),filename:file.name,mediaType:file.type||'application/octet-stream'}:{}),
    ...(kind==='link'||kind==='repository'?{...(url.trim()?{url:url.trim()}:{}),...(repoRevision.trim()&&kind==='repository'?{repositoryRevision:repoRevision.trim()}:{}),...(repoPath.trim()&&kind==='repository'?{repositoryPath:repoPath.trim()}:{} )}:{}),
    ...(selectedExam&&kind==='exam'?{examId:selectedExam.examId,expectedExamRevision:selectedExam.revision}:{})}
   await work(()=>addProjectArtifact(access,p,input),'实际证据已保存，尚未判定掌握。');setTitle('');setFile(undefined);setText('')
  }catch(e){setError(e4Message(e))}finally{setLoading(false)}
 }
 async function previewSource(a:E4Artifact){
  if(busy||loading)return;setLoading(true);setError('')
  try{setPreview(await previewSourceChange(access,p,a.versionId,!a.withdrawn))}catch(e){setError(e4Message(e))}finally{setLoading(false)}
 }
 async function confirm(){if(!preview)return;try{await work(()=>confirmSourceChange(access,p,preview),preview.withdrawn?'已按实际回执撤回来源。':'已按实际回执恢复来源，不会重复奖励。');setPreview(undefined)}catch{/* Preview remains until reload. */}}
 return <section className="e4-card" data-testid="e4-project-artifacts"><h3>证据来源</h3><p className="e4-muted">勾选需要归入下一个版本的原件。只读实际可读取内容，不自动访问仓库或联网链接。</p>
  {p.artifacts.map(a=><article className="e4-list-row" key={a.versionId} data-artifact-version-id={a.versionId}><div><label className="e4-check"><input type="checkbox" checked={selected.includes(a.versionId)&&!a.withdrawn} disabled={busy||a.withdrawn} onChange={e=>onSelected(toggle(selected,a.versionId,e.target.checked))}/><strong>{a.title}</strong></label>
   <p>{kindLabel(a.kind)} · {roleLabel(a.role)} · {a.withdrawn?'已撤回':a.sourceCurrent===false?'原始来源失效 · 待补证':readLabel(a.readStatus)}</p>{a.reason&&<p className="e4-muted">{a.reason}</p>}{a.filename&&<small>{a.filename}</small>}{a.url&&<small>{a.url}</small>}
   <details><summary>来源版本与读取范围</summary><p>来源 {a.artifactId} · 版本 {a.revision} · 摘要 {a.digest}</p>{a.previousVersionId&&<p>前一证据版本 {a.previousVersionId}</p>}{a.readRanges.map(r=><p key={r.part}>{r.label} · {r.characters} 字符</p>)}</details>
   </div><button type="button" disabled={busy||loading} onClick={()=>void previewSource(a)}>{a.withdrawn?'预览恢复来源':'预览撤回来源'}</button></article>)}
  {preview&&<aside className="e4-preview" data-testid="e4-source-preview"><h4>{preview.withdrawn?'撤回来源':'恢复来源'} · 预览（尚未生效）</h4><p>{preview.reason??'按实际来源状态和独立证据根复算，历史记录保留。'}</p><p>受影响核验项 {preview.affectedItemIds?.length??0} · 保留证据根 {preview.retainedRootIds?.length??0}</p><div className="e4-actions"><button type="button" disabled={busy} onClick={()=>void confirm()}>{preview.withdrawn?'确认撤回来源':'确认恢复来源'}</button><button type="button" onClick={()=>setPreview(undefined)}>取消预览</button></div></aside>}
  {!p.artifacts.length&&<p>暂无已保存证据来源。</p>}
  <details open={!p.artifacts.length}><summary>新增证据</summary><fieldset disabled={busy||loading}>
   <div className="e4-form-grid"><label>证据类型<select value={kind} onChange={e=>{setKind(e.target.value as E4ArtifactKind);if(e.target.value==="exam")setRole("background");setFile(undefined);setText('');setPrevious('')}}>{(['text','code','image','document','repository','exam','link'] as const).map(k=><option value={k} key={k}>{kindLabel(k)}</option>)}</select></label>
    <label>证据用途<select value={role} disabled={kind==="exam"} onChange={e=>setRole(e.target.value as E4ArtifactRole)}>{(['evidence','background','material','certificate'] as const).map(r=><option value={r} key={r}>{roleLabel(r)}</option>)}</select></label></div>
   <label>证据标题<input value={title} maxLength={200} onChange={e=>setTitle(e.target.value)}/></label>
   {localText&&<label>证据文字或代码<textarea rows={4} value={text} maxLength={32000} onChange={e=>setText(e.target.value)}/></label>}
   {(localText||needsFile||kind==='repository')&&<label>证据文件<input type="file" accept={kind==='image'?'.png,.jpg,.jpeg,.webp,.gif,image/*':kind==='document'?'.pdf,.docx,.txt,.md,.csv,.json':undefined} onChange={e=>{setFile(e.target.files?.[0]);e.target.value=''}}/></label>}
   {file&&<p>已选 {file.name}（{file.size} 字节）</p>}
   {(kind==='link'||kind==='repository')&&<label>{kind==='link'?'外部链接地址':'仓库地址（引用）'}<input type="url" value={url} maxLength={1000} onChange={e=>setUrl(e.target.value)}/></label>}
   {kind==='repository'&&<><label>仓库版本 / 提交标识<input value={repoRevision} maxLength={160} onChange={e=>setRepoRevision(e.target.value)}/></label><label>选择的文件相对路径<input value={repoPath} maxLength={300} onChange={e=>setRepoPath(e.target.value)}/></label><p>仅保存引用或你选中的本地文件快照；不会编造远程仓库读取结果。</p></>}
   {kind==='exam'&&<label>已交卷的真实考试<select value={examId} onChange={e=>setExamId(e.target.value)}><option value="">选择实际历史试卷</option>{options.examOptions.filter(x=>x.submitted).map(x=><option value={x.examId} key={x.examId}>{x.title}</option>)}</select></label>}
   <label>同一来源的前一版本（可选）<select value={previous} onChange={e=>setPrevious(e.target.value)}><option value="">新增来源</option>{p.artifacts.filter(a=>a.kind===kind&&!p.artifacts.some(b=>b.artifactId===a.artifactId&&b.revision>a.revision)).map(a=><option key={a.versionId} value={a.versionId}>{a.title} · 版本 {a.revision}</option>)}</select></label>
   <button type="button" className="e4-primary" disabled={!valid} onClick={()=>void add()}>保存证据</button>
  </fieldset></details>
  {error&&<p role="alert">{error}</p>}
 </section>
}