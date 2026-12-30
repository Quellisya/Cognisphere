import {useState} from 'react'
import {readArtifactRange,createProjectClaim,type E4Access,type E4Project,type E4Version,type E4ClaimInput,type E4ClaimMethod,type E4Locator} from './E4ProjectClient'
import {e4Message,roleLabel,toggle,type E4Work} from './E4ProjectPresentation'
export function E4ClaimSection({access,p,version,work,busy}:{access:E4Access;p:E4Project;version:E4Version;work:E4Work;busy:boolean}){
 const [artifactId,setArtifact]=useState(''),[part,setPart]=useState(''),[offset,setOffset]=useState(0),[length,setLength]=useState(0)
 const [conclusion,setConclusion]=useState(''),[conditions,setConditions]=useState(''),[statement,setStatement]=useState(''),[method,setMethod]=useState<E4ClaimMethod>('original'),[stance,setStance]=useState<'support'|'contradict'>('support'),[originIds,setOrigins]=useState<string[]>([])
 const [reading,setReading]=useState<string>(),[readKey,setReadKey]=useState(''),[error,setError]=useState(''),[loading,setLoading]=useState(false)
 const sources=p.artifacts.filter(a=>version.artifactVersionIds.includes(a.versionId)),source=sources.find(a=>a.versionId===artifactId),range=source?.readRanges.find(r=>r.part===part)
 const claims=p.claims.filter(c=>c.versionId===version.id||!c.versionId&&version.artifactVersionIds.includes(c.artifactVersionId))
 const locator:E4Locator={part,offset,length},fingerprint=JSON.stringify([artifactId,locator])
 const canRead=!!source&&!source.withdrawn&&source.sourceCurrent!==false&&source.readStatus==='readable'&&!!range&&Number.isInteger(offset)&&Number.isInteger(length)&&offset>=0&&length>0&&length<=12000&&offset+length<=range.characters
 const contextual=method==='context'||method==='unknown'
 const valid=!!source&&!source.withdrawn&&(contextual||canRead&&source.role==='evidence')&&conclusion.trim()&&conditions.trim()&&statement.trim()&&(method!=='derivative'||originIds.length>0)
 async function read(){if(!canRead||loading||busy)return;setLoading(true);setError('')
  try{const result=await readArtifactRange(access,p,artifactId,locator);setReading(result.text);setReadKey(fingerprint)}catch(err){setError(e4Message(err))}finally{setLoading(false)}
 }
 async function submit(){if(!valid)return
  const input:E4ClaimInput={artifactVersionId:artifactId,locator:canRead?locator:null,conclusionKey:conclusion.trim(),conditions:conditions.trim(),statement:statement.trim(),method,originClaimIds:originIds,stance}
  try{await work(()=>createProjectClaim(access,p,version.id,input),'依据定位已保存，不会因此直接获得掌握分。');setStatement('')}catch{/* Keep draft. */}
 }
 return <section className="e4-card" data-testid="e4-project-claims"><h3>逐项依据 · {version.label}</h3><p className="e4-muted">结论、适用条件、来源范围和证据根分开记录。转引与团队背景不等于独立证明。</p>
  {claims.map(c=><article className="e4-list-row" key={c.claimId} data-claim-id={c.claimId}><div><strong>{c.statement}</strong><p>{c.conclusionKey} · {c.conditions} · {c.valid?(c.independent?'有效独立来源':'非独立引用'):c.method==='context'?'仅背景，不独立计分':c.method==='unknown'?'独立性待确认':'无效 / 待复核'}</p><details><summary>实际结论与来源定位</summary><p>{c.artifactVersionId} {c.locator&&<> · {c.locator.part} · {c.locator.offset}–{c.locator.offset+c.locator.length}</>}</p><p>证据根：{c.rootIds.join('、')||'无'} · 摘要 {c.anchorDigest??"未获得原始锚点"}</p></details></div></article>)}
  {version.purpose!=='outcome'?<p>当前版本用途不是学习成果；仅保留材料，不发起逐项独立核验。</p>:<details open={!claims.length}><summary>标记这份成果中的一条具体依据</summary>
   <fieldset disabled={busy||loading}>
    <div className="e4-form-grid"><label>来源性质<select value={method} onChange={e=>{setMethod(e.target.value as E4ClaimMethod);setOrigins([])}}><option value="original">实际原始依据</option><option value="derivative">转引其他依据</option><option value="context">团队 / 背景资料</option><option value="unknown">独立性未知</option></select></label><label>对结论的作用<select value={stance} onChange={e=>setStance(e.target.value as 'support'|'contradict')}><option value="support">支持</option><option value="contradict">反例 / 矛盾</option></select></label></div>
    <label>选择实际证据来源<select value={artifactId} onChange={e=>{setArtifact(e.target.value);setPart('');setLength(0);setReading(undefined)}}><option value="">选择已读来源</option>{sources.filter(a=>!a.withdrawn&&(contextual||a.readStatus==='readable'&&a.role==='evidence'&&a.sourceCurrent!==false)).map(a=><option value={a.versionId} key={a.versionId}>{a.title} · {roleLabel(a.role)}</option>)}</select></label>
    {contextual&&<p>背景或未知来源可保存引用，无实际可读定位时不算独立证据。</p>}<label>证据位置<select value={part} onChange={e=>{setPart(e.target.value);setOffset(0);setLength(Math.min(12000,source?.readRanges.find(r=>r.part===e.target.value)?.characters??0));setReading(undefined)}}><option value="">选择实际读取范围</option>{source?.readRanges.map(r=><option value={r.part} key={r.part}>{r.label} · {r.characters} 字符</option>)}</select></label>
    <div className="e4-form-grid"><label>起始字符<input type="number" min="0" value={offset} onChange={e=>setOffset(+e.target.value)}/></label><label>长度（字符）<input type="number" min="1" max="12000" value={length} onChange={e=>setLength(+e.target.value)}/></label></div>
    <button type="button" disabled={!canRead} onClick={()=>void read()}>查看这段实际依据</button>{reading!==undefined&&readKey===fingerprint&&<pre className="e4-source-text">{reading}</pre>}
    <label>具体结论标识<input value={conclusion} maxLength={160} onChange={e=>{setConclusion(e.target.value);setOrigins([])}} placeholder="例如：训练集与验证集严格隔离"/></label>
    <label>适用条件<input value={conditions} maxLength={500} onChange={e=>{setConditions(e.target.value);setOrigins([])}}/></label>
    <label>证据声明<textarea value={statement} maxLength={500} rows={2} onChange={e=>setStatement(e.target.value)}/></label>

    {method==='derivative'&&<div><p>实际转引来源：</p>{p.claims.filter(c=>c.conclusionKey===conclusion&&c.conditions===conditions&&c.valid).map(c=><label className="e4-check" key={c.claimId}><input type="checkbox" checked={originIds.includes(c.claimId)} onChange={e=>setOrigins(old=>toggle(old,c.claimId,e.target.checked))}/>{c.statement}</label>)}</div>}
    <button type="button" disabled={!valid} onClick={()=>void submit()}>保存结论依据</button>
   </fieldset>
  </details>}
  {error&&<p role="alert">{error}</p>}
 </section>
}