import {lazy,Suspense,useEffect,useId,useMemo,useState} from 'react'
import type {G3MapGraph} from './G3KnowledgeMapClient'
import {Viewport} from './V2RNavigationGraph'
import './v2r-navigation-desk.css'

type Props={graph:G3MapGraph; selectedIds:string[]; focusIds:string[]; onToggleSelected:(id:string)=>void; onToggleFocus:(id:string)=>void; disabled?:boolean}
const styles:Record<string,string>={'包含':'#87b8dd','先修':'#f4c677','应用':'#76c6e4','类比':'#bd9bea','对比':'#df9dba','相关':'#9cdbb1'}
const cut=(s:string,n=13)=>Array.from(s).length>n?Array.from(s).slice(0,n-1).join('')+'…':s
const kinds=Object.keys(styles)
const Candidate3D=lazy(()=>import('./G3KnowledgeMap3D'))
export function G3KnowledgeMapView({graph,selectedIds,focusIds,onToggleSelected,onToggleFocus,disabled}:Props){
 const [three,setThree]=useState(false)
 const [active,setActive]=useState(''),[query,setQuery]=useState(''),[page,setPage]=useState(0),[layers,setLayers]=useState(kinds)
 const marker=useId().replace(/[^a-zA-Z0-9_-]/g,'')
 useEffect(()=>{setActive('');setQuery('');setPage(0);setThree(false)},[graph.id])
 const filtered=useMemo(()=>graph.nodes.filter(n=>!query.trim()||n.title.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())),[graph.nodes,query])
 const projected3D=useMemo(()=>{const visible=new Set(filtered.map(n=>n.id));return {...graph,nodes:filtered,edges:graph.edges.filter(e=>visible.has(e.sourceId)&&visible.has(e.targetId)&&layers.includes(e.kind))}},[graph,filtered,layers])
 const pageSize=18, pageCount=Math.max(1,Math.ceil(filtered.length/pageSize)),safePage=Math.min(page,pageCount-1)
 const shown=filtered.slice(safePage*pageSize,(safePage+1)*pageSize),ids=new Set(shown.map(n=>n.id))
 const positions=new Map(shown.map((n,i)=>{const ring=i<6?0:1,ordinal=ring?i-6:i,total=ring?shown.length-6:Math.min(6,shown.length),a=ordinal*2*Math.PI/Math.max(1,total)-Math.PI/2;return [n.id,{x:410+(ring?300:135)*Math.cos(a),y:240+(ring?175:90)*Math.sin(a)}]}))
 const node=graph.nodes.find(n=>n.id===active),incident=graph.edges.filter(e=>e.sourceId===active||e.targetId===active)
 const names=new Map(graph.nodes.map(n=>[n.id,n.title]))
 const edges=graph.edges.filter(e=>ids.has(e.sourceId)&&ids.has(e.targetId)&&layers.includes(e.kind))
 const select=(id:string)=>setActive(id)
 return <section className="v2r-expansion-graph" data-testid="v2r-global-graph" data-graph-id={graph.id} data-graph-version={graph.version}>
  <header><strong>{graph.goal}</strong><p>AI 候选 · 第 {graph.version} 版 · {graph.nodes.length} 节点 / {graph.edges.length} 候选关系 · 未经核验</p></header>
  <div className="v2r-expansion-controls"><label>查找拓展节点 <input value={query} onChange={e=>{setQuery(e.target.value);setPage(0)}} placeholder="概念名称"/></label><span>已选 {selectedIds.length}/100 · 焦点 {focusIds.length}/10</span><button type="button" aria-pressed={three} onClick={()=>setThree(v=>!v)}>{three?'返回二维候选图':'三维候选图'}</button></div>
  <div className="v2r-expansion-layers" aria-label="AI 候选关系层">{kinds.map(k=><button key={k} type="button" aria-pressed={layers.includes(k)} onClick={()=>setLayers(p=>p.includes(k)?p.filter(x=>x!==k):[...p,k])}><span style={{color:styles[k]}}>┄</span> {k}</button>)}</div>
  {three?<Suspense fallback={<p role="status">正在加载三维候选图…</p>}><Candidate3D graph={projected3D} selectedIds={selectedIds} onToggleSelected={onToggleSelected} disabled={disabled}/></Suspense>:<Viewport name="AI 拓展全局知识图" focus={positions.get(active)} focusKey={graph.id+':'+safePage}>
   <defs>{kinds.map(k=><marker key={k} id={marker+k} markerWidth="7" markerHeight="7" refX="7" refY="3" orient="auto"><path d="M 0 0 L 7 3 L 0 6" fill="none" stroke={styles[k]}/></marker>)}</defs>
   {edges.map(e=>{const a=positions.get(e.sourceId)!,b=positions.get(e.targetId)!,dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy)||1;return <line key={e.id} data-candidate-edge-id={e.id} data-kind={e.kind} x1={a.x+dx*25/d} y1={a.y+dy*25/d} x2={b.x-dx*29/d} y2={b.y-dy*29/d} stroke={styles[e.kind]} strokeWidth="1.7" strokeDasharray="4 6" opacity=".78" markerEnd={['类比','对比','相关'].includes(e.kind)?undefined:'url(#'+marker+e.kind+')'}><title>{e.kind}（AI 候选，非正式航道）</title></line>})}
   {shown.map(n=>{const p=positions.get(n.id)!,chosen=selectedIds.includes(n.id),focal=focusIds.includes(n.id);return <g key={n.id} data-candidate-node-id={n.id} role="button" tabIndex={0} aria-label={'拓展节点 · '+n.title} aria-pressed={active===n.id} onClick={()=>select(n.id)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select(n.id)}}}>
    <circle cx={p.x} cy={p.y} r="26" fill={active===n.id?'#36556e':'#152b43'} stroke={chosen?'#f4c677':focal?'#8de9de':'#94b7d4'} strokeWidth={chosen||focal?3:1.4} strokeDasharray="4 3"/>
    <path d={'M '+(p.x-6)+' '+p.y+' l 6 -6 l 6 6 l -6 6 z'} fill={chosen?'#f4c677':focal?'#8de9de':'#9cc9de'}/><text x={p.x} y={p.y+39} textAnchor="middle" fill="#eef6ff" fontSize="12">{cut(n.title)}</text><title>{n.title}（AI 候选）</title></g>})}
  </Viewport>}
  {!three&&pageCount>1&&<nav className="v2r-expansion-controls" aria-label="拓展图分页"><button disabled={safePage===0} onClick={()=>setPage(safePage-1)}>上一组</button><span>{safePage+1}/{pageCount} · {shown.length}/{filtered.length} 节点</span><button disabled={safePage+1>=pageCount} onClick={()=>setPage(safePage+1)}>下一组</button></nav>}
  {!filtered.length&&<p>未找到匹配的拓展节点。</p>}
  {node&&<aside className="v2r-expansion-inspector" aria-label="AI 候选详情"><strong>{node.title}</strong><small>模型建议 · 版本 {node.version}</small><dl><dt>来源声明</dt><dd>{node.source}</dd><dt>拓展理由</dt><dd>{node.reason}</dd><dt>不确定性</dt><dd>{node.uncertainty}</dd></dl><div className="v2r-expansion-controls"><button type="button" aria-pressed={selectedIds.includes(node.id)} disabled={disabled||(!selectedIds.includes(node.id)&&selectedIds.length>=100)} onClick={()=>onToggleSelected(node.id)}>{selectedIds.includes(node.id)?'取消导入选择':'选入导入预览'}</button><button type="button" aria-pressed={focusIds.includes(node.id)} disabled={disabled||(!focusIds.includes(node.id)&&focusIds.length>=10)} onClick={()=>onToggleFocus(node.id)}>{focusIds.includes(node.id)?'取消拓展焦点':'设为拓展焦点'}</button></div>
   {!!incident.length&&<details><summary>候选关系（{incident.length}）</summary>{incident.slice(0,40).map(e=><div key={e.id}><strong>{names.get(e.sourceId)} · {e.kind} · {names.get(e.targetId)}</strong><dl><dt>关系理由</dt><dd>{e.reason}</dd><dt>来源声明</dt><dd>{e.source}</dd><dt>边界与不确定性</dt><dd>{e.uncertainty}</dd></dl></div>)}</details>}</aside>}
  <p className="v2r-graph-hint">所有虚线与菱形均为模型建议，非个人知识或正式航道；选择仅暂存，导入须预览并确认。</p>
 </section>
}
