import {useEffect,useRef,useState} from 'react'
import './v2r-skill-editor.css'
export type SkillSummary={id:string;name:string;version:number;builtin:boolean;baseId?:string}
export type Capability={id:string;name?:string;description?:string;confirmation?:string;parameters?:unknown;availableInC1?:boolean;availableInC3?:boolean;availableInC4?:boolean;availableInC5?:boolean}
export type SkillDefinition=SkillSummary&{instructions:string;capabilities:string[]}
export type SkillRegistry={skills:SkillSummary[];capabilities:Capability[]}
type Props={path:string;token:string;onInvoke:(text:string,skill?:{id:string;version:number;capabilities:string[]})=>void;language?:'zh-CN'|'en'}
type Draft={id?:string;fromId?:string;expectedVersion?:number;name:string;instructions:string;capabilities:string[]}
const url='/api/v2/guide/skills'
async function read<T>(path:string,suffix:string,signal?:AbortSignal){
 return checked<T>(await fetch(url+suffix+'?'+new URLSearchParams({path}),{cache:'no-store',signal}))
}
async function write<T>(path:string,token:string,draft:Draft){
 const copying=!!draft.fromId
 const body=copying?{path,sourceId:draft.fromId,name:draft.name.trim()}:
  {path,name:draft.name.trim(),instructions:draft.instructions,capabilities:draft.capabilities,expectedVersion:draft.expectedVersion}
 return checked<T>(await fetch(url+(copying?'/copy':'/'+encodeURIComponent(draft.id!)),{method:copying?'POST':'PUT',headers:{'Content-Type':'application/json','X-Session':token},body:JSON.stringify(body)}))
}
async function checked<T>(r:Response):Promise<T>{
 const data=await r.json().catch(()=>null)
 if(!r.ok){const d=data?.detail;const message=typeof d==='string'?d:typeof d?.message==='string'?d.message:Array.isArray(d)?d.map(x=>x?.msg).filter(Boolean).join('；'):''
 throw Error(message||'无法完成操作，请检查权限或工作区后重试。')}
 return data as T
}
export function V2RSkillEditor({path,token,onInvoke,language='zh-CN'}:Props){
 const en=language==='en'
 const text=(cn:string,eng:string)=>en?eng:cn
 const [catalog,setCatalog]=useState<SkillRegistry>()
 const [query,setQuery]=useState('')
 const [selected,setSelected]=useState<SkillDefinition>()
 const [draft,setDraft]=useState<Draft>()
 const [error,setError]=useState('')
 const [notice,setNotice]=useState('')
 const [loading,setLoading]=useState(false),[saving,setSaving]=useState(false)
 const generation=useRef(0)
 const epoch=useRef(0)
 async function refresh(signal?:AbortSignal){
  const old=epoch.current
  try{
   const data=await read<SkillRegistry>(path,'',signal)
   if(old===epoch.current)setCatalog(data)
  }catch(e){if(old===epoch.current&&!signal?.aborted)setError(e instanceof Error?e.message:String(e))}
 }
 useEffect(()=>{
  epoch.current++;generation.current++;setCatalog(undefined);setSelected(undefined);setDraft(undefined);setError('');setNotice('');setLoading(false);setSaving(false)
  const c=new AbortController();void refresh(c.signal);return ()=>{c.abort();epoch.current++;generation.current++}
 },[path])
 async function select(id:string){
  const g=++generation.current;setLoading(true);setSelected(undefined);setDraft(undefined);setError('');setNotice('')
  try{const value=await read<SkillDefinition>(path,'/'+encodeURIComponent(id));if(g===generation.current)setSelected(value)}
  catch(e){if(g===generation.current)setError(e instanceof Error?e.message:String(e))}
  finally{if(g===generation.current)setLoading(false)}
 }
 function copy(){
  if(!selected)return
  setDraft({fromId:selected.id,name:selected.name+text('（副本）',' (copy)'),instructions:selected.instructions,capabilities:[...selected.capabilities]})
  setNotice('');setError('')
 }
 function edit(){
  if(!selected||selected.builtin)return
  setDraft({id:selected.id,expectedVersion:selected.version,name:selected.name,instructions:selected.instructions,capabilities:[...selected.capabilities]})
  setNotice('');setError('')
 }
 function field<K extends keyof Draft>(key:K,value:Draft[K]){setDraft(d=>d?{...d,[key]:value}:d)}
 async function save(){
  if(!draft||saving)return
  const g=++generation.current,old=epoch.current;setSaving(true);setError('');setNotice('')
  try{
   const result=await write<SkillDefinition>(path,token,draft)
   if(g!==generation.current||old!==epoch.current)return
   setSelected(result)
   setDraft(draft.fromId?{id:result.id,expectedVersion:result.version,name:result.name,instructions:result.instructions,capabilities:[...result.capabilities]}:undefined)
   setNotice(draft.fromId?text('已复制为私有 Skill，可继续编辑。','Private Skill copied; you can now edit it.'):text('私有 Skill 已保存。','Private Skill saved.'));await refresh()
  }catch(e){if(g===generation.current)setError(e instanceof Error?e.message:String(e))}
  finally{if(old===epoch.current)setSaving(false)}
 }
 const skills=(catalog?.skills??[]).filter(s=>(s.name+' '+s.id).toLowerCase().includes(query.toLowerCase()))
 const caps=catalog?.capabilities??[]
 return <section className="v2r-skill-editor" data-testid="v2r-skill-editor" aria-label={text('Skill 注册中心','Skill registry')}>
  <header><strong>{text('Skill 注册中心','Skill registry')}</strong><span>{text('按需加载 · 私有配方','Load on demand · private recipes')}</span></header>
  <p>{text('说明与能力声明共同定义工作流程。加载 Skill 不授予工具权限，不执行操作或增加费用。','Instructions and declared capabilities define workflows. Loading grants no tool permission, performs no action and costs nothing.')}</p>
  <label className="v2r-skill-search">{text('查找 Skill','Find a Skill')}<input type="search" value={query} onChange={e=>setQuery(e.target.value)} placeholder={text('名称或 ID','Name or ID')} /></label>
  {!catalog&&!error&&<p role="status">{text('正在读取本地注册中心…','Loading local registry…')}</p>}
  <div className="v2r-skill-list" role="group" aria-label={text('可用 Skills','Available Skills')}>
   {skills.map(s=><button key={s.id} type="button" onClick={()=>void select(s.id)} disabled={saving} data-skill-id={s.id} aria-pressed={selected?.id===s.id}><span>{s.name}</span><small>{s.builtin?text('内置','Built-in'):text('私有','Private')} · v{s.version}</small></button>)}
  </div>
  {!!catalog&&!skills.length&&<p>{text('没有匹配的 Skill。','No matching Skills.')}</p>}
  {loading&&<p role="status">{text('读取定义…','Loading definition…')}</p>}
  {selected&&!draft&&<article className="v2r-skill-definition" data-testid="v2r-skill-definition">
   <h3>{selected.name} <small>v{selected.version}</small></h3>
   <p><code>{selected.id}</code></p>
   <details><summary>{text('自然语言说明','Natural-language instructions')}</summary><p className="v2r-skill-instructions">{selected.instructions}</p></details>
   <h4>{text('能力声明','Declared capabilities')}</h4>
   <ul>{selected.capabilities.map(id=><li key={id}><code>{id}</code>{caps.find(c=>c.id===id)?.confirmation&&<small>{caps.find(c=>c.id===id)?.confirmation}</small>}</li>)}</ul>
   <p className="v2r-skill-boundary">{selected.builtin?text('内置定义只读；可复制为本工作区私有版本。','Built-in definitions are read-only; make a private copy.'):text('私有定义仅保存在当前工作区。','Private definition belongs to this workspace.')}</p>
   <div className="v2r-skill-actions">
    <button type="button" onClick={()=>{onInvoke('@Skill '+selected.id+' ',{id:selected.id,version:selected.version,capabilities:[...selected.capabilities]});setNotice(text('已插入输入框，尚未发送。','Inserted into draft, not sent.'))}} data-testid="v2r-skill-invoke">{text('在对话中 @Skill','@Skill in chat')}</button>
    <button type="button" onClick={copy}>{text('复制为私有 Skill','Copy as private Skill')}</button>
    {!selected.builtin&&<button type="button" onClick={edit}>{text('编辑私有 Skill','Edit private Skill')}</button>}
   </div>
  </article>}
  {draft&&<form className="v2r-skill-definition" onSubmit={e=>{e.preventDefault();void save()}} data-testid="v2r-skill-form">
   <h3>{draft.id?text('编辑私有 Skill','Edit private Skill'):text('创建私有副本','Create private copy')}</h3>
   <label>{text('名称','Name')}<input required maxLength={80} value={draft.name} onChange={e=>field('name',e.target.value)}/></label>
   {!draft.fromId&&<>
   <label>{text('自然语言说明','Natural-language instructions')}<textarea required value={draft.instructions} rows={5} maxLength={12000} onChange={e=>field('instructions',e.target.value)} /></label>
   <fieldset><legend>{text('可声明的本产品能力（不是授权）','Product capabilities (not authorization)')}</legend>
    {caps.map(c=><label key={c.id} className="v2r-skill-cap"><input type="checkbox" checked={draft.capabilities.includes(c.id)} onChange={e=>field('capabilities',e.target.checked?[...draft.capabilities,c.id]:draft.capabilities.filter(id=>id!==c.id))}/><span><code>{c.id}</code>{c.description&&<small>{c.description}</small>}{c.confirmation&&<small>{text('确认：','Confirmation: ')}{c.confirmation==='required'?text('必须确认','Required'):text('无独立确认','None')}</small>}{c.availableInC1===false&&c.availableInC3!==true&&c.availableInC4!==true&&c.availableInC5!==true&&<small>{text('当前阶段只声明，尚不可执行','Declaration only at this stage')}</small>}{c.parameters!==undefined&&<small>{text('参数：','Parameters: ')}{JSON.stringify(c.parameters)}</small>}</span></label>)}
   </fieldset></>}
   <p>{text('不接受脚本、网络地址、任意命令或额外权限；运行前仍由系统校验。','Scripts, network addresses, arbitrary commands and extra privileges are not supported. Execution remains checked by the system.')}</p>
   <div className="v2r-skill-actions"><button disabled={saving||!draft.name.trim()||(!draft.fromId&&(!draft.instructions.trim()||!draft.capabilities.length))} type="submit">{draft.fromId?text('确认复制并编辑','Copy and edit'):text('保存私有 Skill','Save private Skill')}</button><button type="button" disabled={saving} onClick={()=>{setDraft(undefined);setError('')}}>{text('取消','Cancel')}</button></div>
  </form>}
  {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
 </section>
}
export default V2RSkillEditor

