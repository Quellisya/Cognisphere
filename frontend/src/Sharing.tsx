import {saveError,saveFile} from './saveFile'
import {flushSync} from 'react-dom'
import {useRef,useState} from 'react'
import type {Body} from './BodyEditor'

type Item={id:string,name:string,parent:string}
type Template={format:string,nodes:Item[],resources:unknown[],routes:unknown[]}
type Pair=[string,string]
type Plan={added:number,duplicates:string[],resources:number,routes:number}

function Pick({items,selected,change}:{items:Item[],selected:string[],change:(ids:string[])=>void}){
  return <fieldset><legend>选择分支（包含子节点）</legend>{items.map(n=><label key={n.id} style={{display:'block'}}>
    <input type="checkbox" checked={selected.includes(n.id)} onChange={e=>change(e.target.checked?[...selected,n.id]:selected.filter(id=>id!==n.id))}/>
    {n.parent ? (items.find(b=>b.id===n.parent)?.name??'')+' / ' : ''}{n.name}</label>)}</fieldset>
}

export function Sharing({path,token,bodies}:{path:string,token:string,bodies:Body[]}){
  const dialog=useRef<HTMLDialogElement>(null)
  const [mode,setMode]=useState<'export'|'import'>('export'),[chosen,choose]=useState<string[]>([])
  const [appearance,style]=useState(false),[pkg,show]=useState<Template>(),[plan,review]=useState<Plan>()
  const [refs,setRefs]=useState<Pair[]>([]),[routes,setRoutes]=useState<Pair[]>([])
  const [node,at]=useState(''),[target,to]=useState(''),[ref,write]=useState('')
  const [busy,wait]=useState(false),[err,warn]=useState('')
  const reset=()=>{review(undefined); if(mode==='export')show(undefined);warn('')}
  const clear=()=>{show(undefined);review(undefined);choose([]);warn('')}
  async function api(action:string,data:unknown){
    const r=await fetch('/api/v1/public-template/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Workspace':encodeURIComponent(path),'X-Session':token},body:JSON.stringify(data)})
    if(!r.ok)throw Error();return r.json()
  }
  async function run(fn:()=>Promise<void>){wait(true);warn('');try{await fn()}catch{warn('操作失败：请检查模板格式、公开标识及工作区后重试。')}finally{wait(false)}}
  const [expanded,setExpanded]=useState(false)
  const large=bodies.length>1000
  const renderContents=!large||expanded
  const options=renderContents&&<><option value="">请选择</option>{bodies.map(b=><option value={b.id} key={b.id}>{b.name}</option>)}</>
  async function download(){
    wait(true)
    warn('')
    try {
      await saveFile('cognisphere-public.json',()=>new Blob([JSON.stringify(pkg,null,2)],{type:'application/json'}))
    } catch {warn(saveError)}
    finally {wait(false)}
  }
  const [available,setAvailable]=useState<{resources:Pair[],routes:Pair[]}>({resources:[],routes:[]})
  const title=(id:string)=>bodies.find(b=>b.id===id)?.name??'已移除节点'
  return <><button onClick={()=>{clear();setRefs([]);setRoutes([]);if(large)flushSync(()=>setExpanded(true));dialog.current?.showModal();void run(async()=>setAvailable(await api('catalog',{})))}}>公开模板</button>
  <dialog ref={dialog} onClose={()=>{if(large)setExpanded(false)}} aria-label="公开模板" style={{maxHeight:'85vh',maxWidth:'min(640px,90vw)',overflow:'auto'}}>
    {renderContents&&<><h2>公开模板</h2><p>仅分享选中的星图名称、结构、公开书目编号与路线端点。私人笔记、附件、密钥和学习历史不会导出。下载前请核对公开名称。</p>
    <fieldset disabled={busy}><button onClick={()=>{clear();setMode('export')}}>制作模板</button> <button onClick={()=>{clear();setMode('import')}}>导入模板</button>
    {mode==='export'?<>
    <Pick items={bodies} selected={chosen} change={x=>{reset();choose(x)}}/>
    <label><input type="checkbox" checked={appearance} onChange={e=>{reset();style(e.target.checked)}}/>包含星图外观</label>
    <details><summary>选择公开资源和路线</summary>
    <label>归属或起点<select value={node} onChange={e=>at(e.target.value)}>{options}</select></label>
    <label>公开资源编号<input placeholder="ISBN:9780262033848 或 arXiv:1706.03762" value={ref} onChange={e=>write(e.target.value)}/></label>
    <button disabled={!node||!ref} onClick={()=>{reset();setRefs([...refs,[node,ref.trim()]]);write('')}}>加入公开书目</button>
    <label>路线终点<select value={target} onChange={e=>to(e.target.value)}>{options}</select></label>
    <button disabled={!node||!target||node===target} onClick={()=>{reset();setRoutes([...routes,[node,target]])}}>加入路线</button>
    {available.resources.map(([n,r],i)=><button key={'ar'+i} onClick={()=>{reset();setRefs([...refs,[n,r]])}}>选择 {title(n)}：{r}</button>)}
    {available.routes.map(([a,b],i)=><button key={'at'+i} onClick={()=>{reset();setRoutes([...routes,[a,b]])}}>选择 {title(a)} → {title(b)}</button>)}
    {refs.map(([n,r],i)=><p key={'r'+i}>{title(n)}：{r} <button onClick={()=>{reset();setRefs(refs.filter((_,j)=>i!==j))}}>移除资源</button></p>)}
    {routes.map(([a,b],i)=><p key={'t'+i}>{title(a)} → {title(b)} <button onClick={()=>{reset();setRoutes(routes.filter((_,j)=>i!==j))}}>移除路线</button></p>)}
    </details><button disabled={!chosen.length} onClick={()=>run(async()=>show(await api('export',{selected:chosen,appearance,resources:refs,routes})))}>
    预览公开内容</button>{pkg&&<><pre style={{whiteSpace:'pre-wrap'}}>{JSON.stringify(pkg,null,2)}</pre><button onClick={download}>下载公开模板</button></>}
    </>:<>
    <label>模板文件<input type="file" accept=".json" onChange={e=>{const f=e.target.files?.[0];clear();e.target.value='';if(f)void run(async()=>{
      if(f.size>1000000)throw Error();const p:Template=JSON.parse(await f.text());if(p?.format!=='cognisphere.public.v1'||!Array.isArray(p.nodes)||!p.nodes.length||p.nodes.length>2000)throw Error()
      await api('preview',{template:p,selected:[p.nodes[0].id]});show(p)
    })}}/></label>
    {pkg&&<><Pick items={pkg.nodes} selected={chosen} change={x=>{review(undefined);choose(x)}}/>
    <button disabled={!chosen.length} onClick={()=>run(async()=>review(await api('preview',{template:pkg,selected:chosen})))}>检查重复项</button></>}
    {plan&&<><p>新增 {plan.added} · 重复 {plan.duplicates.length}：{plan.duplicates.join('、')||'无'} · 资源 {plan.resources} · 路线 {plan.routes}</p>
    <button onClick={()=>run(async()=>{await api('import',{template:pkg,selected:chosen});location.reload()})}>确认导入分支</button></>}
    </>}</fieldset>{err&&<p role="alert">{err}</p>}<button disabled={busy} onClick={()=>dialog.current?.close()}>关闭模板</button>
    </>}
  </dialog></>
}
