import {useEffect,useRef,useState,type ReactNode} from 'react'
import {readLibraryVersion,restoreLibraryVersion,type LibraryDetail,type LibraryNote,type LibraryHit} from './V2RLibraryClient'
import './v2r-library.css'

export function LibraryPrivacyCard({detail,error,onRetry}:{detail?:LibraryDetail;error?:string;onRetry?:()=>void}){
 return <section className="v2r-library-privacy" aria-label="来源与权限" data-v2r-library-privacy data-library-state={detail?'ready':error?'unavailable':'loading'}>
  <h3>来源与权限</h3>
  {detail?<><div className="v2r-library-privacy-flags" data-strict={detail.strict} data-agent-readable={detail.agentReadable} data-share-eligible={detail.shareEligible}>
    <span>{detail.strict?'严格本地':'非严格本地'}</span><span>{detail.agentReadable?'允许模型读取范围':'模型读取受限'}</span><span>{detail.shareEligible&&!detail.strict?'可申请外发授权':'禁止外发'}</span></div>
    <p>本页读取本地原文。符合外发条件不代表已授权；在线发送需另行确认范围与服务。</p></>:<p>{error?'权限信息暂时无法读取；不会因此授予外发权限。':'正在读取本地来源权限…'} {error&&onRetry&&<button type="button" onClick={onRetry}>重试读取权限</button>}</p>}
 </section>
}
export function LibraryOwnership({detail,locate}:{detail:LibraryDetail;locate?:(planetId:string,plotId:string)=>void}){
 if(!detail.references.length)return <p className="v2r-library-caption">未挂载知识地块。此笔记仍可独立阅读，不代表已核验。</p>
 return <section className="v2r-library-ownership" data-v2r-library-ownership aria-label="知识建筑引用"><h3>知识建筑引用</h3>
  <ul>{detail.references.map(item=><li key={item.plotId} data-library-plot-id={item.plotId} data-primary={item.primary}>
   <span>{item.primary?'主归属':'引用'} · {item.name}</span>{locate&&<button type="button" onClick={()=>locate(item.planetId,item.plotId)}>定位 · {item.name}</button>}
  </li>)}</ul><p>多个建筑引用同一个原始笔记，不复制原文或重复计入掌握度。</p></section>
}
export function LibraryHistory({path,token,detail,onRestored}:{path:string;token:string;detail?:LibraryDetail;onRestored:(note:LibraryNote)=>void}){
 const [preview,setPreview]=useState<LibraryNote>(),[error,setError]=useState(''),[busy,setBusy]=useState(false),[status,setStatus]=useState('')
 const current=detail?.note.expected_version,active=useRef<AbortController|undefined>(undefined),key=useRef<{signature:string,id:string}|undefined>(undefined)
 useEffect(()=>{setPreview(undefined);setError('');setBusy(false);return()=>active.current?.abort()},[detail?.resolvedId,current])
 async function inspect(version:string){if(!detail||busy)return;active.current?.abort();const controller=new AbortController();active.current=controller;setBusy(true);setPreview(undefined);setStatus('');setError('')
  try{const result=await readLibraryVersion(path,detail.resolvedId,version,controller.signal);if(!controller.signal.aborted)setPreview(result)}catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:'历史版本无法读取。')}finally{if(!controller.signal.aborted)setBusy(false)}
 }
 async function restore(){if(!detail||!current||!preview||busy)return;setBusy(true);setError('');const signature=[detail.resolvedId,preview.expected_version,current].join('|');if(key.current?.signature!==signature)key.current={signature,id:crypto.randomUUID()}
  try {const saved=await restoreLibraryVersion(path,detail.resolvedId,preview.expected_version,current,token,key.current.id);setPreview(undefined);setStatus('已恢复所选历史原文，保留同一笔记 ID 与引用。');onRestored(saved)}
  catch(e){setError(e instanceof Error?e.message:'恢复失败，请刷新检查当前版本。')}finally{setBusy(false)}
 }
 return <details className="v2r-library-history" data-v2r-note-history><summary>版本历史</summary>
  {!detail?<p>暂不能读取真实历史。</p>:detail.versions.length?<ol>{detail.versions.map(item=><li key={item.version} data-note-version={item.version}>
   <div><strong>{item.current?'当前版本':item.operation}</strong><small>{item.at} · {item.version.slice(0,12)}</small></div>{!item.current&&<button type="button" disabled={busy} onClick={()=>void inspect(item.version)}>预览版本</button>}
  </li>)}</ol>:<p>尚无可恢复的历史版本。</p>}
  {preview&&<section className="v2r-library-version-preview" data-v2r-history-preview data-version={preview.expected_version}>
    <h4>历史原文预览（尚未写入）</h4><p>来源：{preview.source||'未注明来源'}</p><pre data-version-original>{preview.body}</pre>
    <p>恢复后保持原笔记 ID 与已有引用；此次操作需明确确认，当前版本也会保留。</p>
    <div><button type="button" disabled={busy} className="cg-primary" onClick={()=>void restore()}>确认恢复此版本</button><button type="button" disabled={busy} onClick={()=>setPreview(undefined)}>取消版本预览</button></div>
  </section>}
  {busy&&<p role="status">正在处理…</p>}{status&&<p role="status">{status}</p>}{error&&<p role="alert">{error}</p>}
 </details>
}
/** Use a bounded detail panel for advanced tools. This keeps the primary reader
 * focused; rendering actual actions only after explicit expansion is optional. */
export function LibraryDisclosure({label,children,defaultOpen=false}:{label:string;children:ReactNode;defaultOpen?:boolean}){
 return <details className="v2r-library-disclosure" open={defaultOpen?true:undefined}><summary>{label}</summary>{children}</details>
}

export function LibraryMatchSnippet({hit}:{hit:LibraryHit}){
 const field=hit.matchField,offset=hit.matchOffset,start=hit.excerptOffset,length=hit.matchLength
 const chars=Array.from(hit.excerpt??'')
 const precise=field==='body'&&typeof offset==='number'&&Number.isInteger(offset)&&typeof start==='number'&&Number.isInteger(start)&&typeof length==='number'&&Number.isInteger(length)&&length>0&&offset>=start&&offset-start<chars.length
 const begin=precise?offset!-start!:0,end=precise?Math.min(chars.length,begin+length!):0
 return <span className="v2r-library-match" data-library-match-offset={precise?offset:undefined} data-library-match-field={field??'none'}>
  <small>{precise?'正文命中 · 原文偏移 '+offset:field==='id'?'笔记 ID 命中':field==='title'?'标题命中':field==='source'?'来源命中':'原文片段'}</small>
  {chars.length>0&&<span className="v2r-library-match-excerpt">{precise?<>{start!>0?'…':''}{chars.slice(0,begin).join('')}<mark data-library-match-fragment>{chars.slice(begin,end).join('')}</mark>{chars.slice(end).join('')}</>:hit.excerpt}</span>}
 </span>
}
