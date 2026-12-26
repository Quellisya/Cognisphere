import {useEffect,useMemo,useRef,useState,type ReactNode} from 'react'
import katex from 'katex'
import 'katex/dist/katex.min.css'
import {noteReferences} from './StableNoteLink'
import './v2r-note-reader.css'
export type ReaderNote={id?:string;body:string;source:string;expected_version?:string;metadata?:{kind?:string;origin?:string;[key:string]:unknown}}
export type ReaderReference={noteId:string;title:string;missing?:boolean}
export type ReaderAttachment={id?:string;source:string;body?:string;name?:string;href?:string;size?:number;digest?:string;mediaType?:string}
type Props={note:ReaderNote;workspaceId?:string;references?:readonly ReaderReference[];attachments?:readonly ReaderAttachment[];onReference?:(id:string)=>void;onAttachment?:(item:ReaderAttachment)=>void;children?:ReactNode;actions?:ReactNode;language?:'zh-CN'|'en';hideTitle?:boolean;hideMetadata?:boolean;privacy?:{strict:boolean;agentReadable:boolean;shareEligible:boolean};match?:{offset:number;length:number}}
type Block=
 |{kind:'heading';body:string;level:number}
 |{kind:'paragraph'|'quote'|'math';body:string}
 |{kind:'fence';body:string;language:string}
 |{kind:'list';ordered:boolean;items:string[]}
 |{kind:'table';rows:string[][]}
 |{kind:'rule'}
const tableRow=(line:string)=>line.trim().replace(/^\|/,'').replace(/\|$/,'').split('|').map(s=>s.trim())
const divider=(line:string)=>/^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(line)
function blockStart(lines:string[],i:number){const x=lines[i]??'';return !x.trim()||/^\s{0,3}(?:#{1,6}\s|\x60{3,}|~{3,}|>\s?|[-*+]\s+|\d+\.\s+|\$\$|\\\[|---\s*$)/.test(x)||x.includes('|')&&divider(lines[i+1]??'')}
export function parseReaderMarkdown(markdown:string):Block[]{
 const lines=markdown.replace(/\r\n?/g,'\n').split('\n'),out:Block[]=[]
 for(let i=0;i<lines.length;){
  const x=lines[i];if(!x.trim()){i++;continue}
  const fence=x.match(/^\s{0,3}(\x60{3,}|~{3,})\s*([\w.+-]*)\s*$/)
  if(fence){let j=i+1;while(j<lines.length&&!new RegExp('^\\s{0,3}'+fence[1][0]+'{'+fence[1].length+',}\\s*$').test(lines[j]))j++
   out.push({kind:'fence',language:fence[2],body:lines.slice(i+1,j).join('\n')});i=Math.min(lines.length,j+1);continue}
  const math=x.trim()
  if(math.startsWith('$$')||math.startsWith('\\[')){
   const end=math.startsWith('$$')?'$$':'\\]',start=math.slice(2)
   if(start.endsWith(end)&&start.length>2){out.push({kind:'math',body:start.slice(0,-2)});i++;continue}
   let j=i+1,parts=[start],closed=false
   while(j<lines.length){const line=lines[j];if(line.trimEnd().endsWith(end)){parts.push(line.trimEnd().slice(0,-2));closed=true;break}parts.push(line);j++}
   if(closed){out.push({kind:'math',body:parts.join('\n')});i=j+1;continue}
  }
  const h=x.match(/^\s{0,3}(#{1,6})\s+(.+)$/)
  if(h){out.push({kind:'heading',level:h[1].length,body:h[2]});i++;continue}
  if(/^\s{0,3}---+\s*$/.test(x)){out.push({kind:'rule'});i++;continue}
  if(x.includes('|')&&divider(lines[i+1]??'')){
   const rows=[tableRow(x)];i+=2
   while(i<lines.length&&lines[i].includes('|')&&lines[i].trim()){rows.push(tableRow(lines[i++]));}
   out.push({kind:'table',rows});continue
  }
  const li=x.match(/^\s{0,3}(?:([-*+])|(\d+)\.)\s+(.+)$/)
  if(li){const ordered=!!li[2],items=[li[3]];let j=i+1
   while(j<lines.length){const m=lines[j].match(/^\s{0,3}(?:([-*+])|(\d+)\.)\s+(.+)$/);if(!m||!!m[2]!==ordered)break;items.push(m[3]);j++}
   out.push({kind:'list',ordered,items});i=j;continue
  }
  if(/^\s{0,3}>/.test(x)){const words=[];while(i<lines.length&&/^\s{0,3}>/.test(lines[i]))words.push(lines[i++].replace(/^\s{0,3}>\s?/,''));out.push({kind:'quote',body:words.join('\n')});continue}
  const words=[x];i++;while(i<lines.length&&!blockStart(lines,i))words.push(lines[i++])
  out.push({kind:'paragraph',body:words.join('\n')})
 }
 return out
}
function MathExpression({body,display=false}:{body:string;display?:boolean}){
 let html:string|undefined
 try{html=katex.renderToString(body,{throwOnError:false,trust:false,displayMode:display,maxSize:10,maxExpand:512,strict:'ignore'})}catch{}
 return <span className={display?'v2r-reader-math-block':'v2r-reader-math-inline'} data-math={display?'block':'inline'}>{html?<span dangerouslySetInnerHTML={{__html:html}}/>:<code>{body}</code>}</span>
}
const inlinePattern=/(!?\[[^\]\r\n]{1,160}\]\([^\)\r\n]{1,600}\)|\x60[^\x60\r\n]+\x60|\$[^$\r\n]+\$|\\\([^\r\n]+?\\\)|\*\*[^*\r\n]+\*\*|(?<![\p{L}\p{N}_])__[^_\r\n]+__(?![\p{L}\p{N}_])|\*[^*\r\n]+\*|(?<![\p{L}\p{N}_])_[^_\r\n]+_(?![\p{L}\p{N}_]))/gu
function inline(content:string,workspaceId:string|undefined,follow:Props['onReference'],missing:Set<string>,en:boolean){
 const result:ReactNode[]=[];let offset=0
 for(const match of content.matchAll(inlinePattern)){
  const idx=match.index??0,s=match[0]
  if(idx>offset)result.push(content.slice(offset,idx));offset=idx+s.length
  if(s.startsWith('`')){result.push(<code key={idx}>{s.slice(1,-1)}</code>);continue}
  if(s.startsWith('$')){result.push(<MathExpression key={idx} body={s.slice(1,-1)}/>);continue}
  if(s.startsWith('\\(')){result.push(<MathExpression key={idx} body={s.slice(2,-2)}/>);continue}
  if(s.startsWith('**')||s.startsWith('__')){result.push(<strong key={idx}>{s.slice(2,-2)}</strong>);continue}
  if(s.startsWith('*')||s.startsWith('_')){result.push(<em key={idx}>{s.slice(1,-1)}</em>);continue}
  const link=s.match(/^(!?)\[([^\]]+)\]\(([^)]+)\)$/)
  if(link){
   const [,image,title,target]=link
   const ref=!image?noteReferences(s,workspaceId)[0]:undefined
   if(ref){
    result.push(<button key={idx} type="button" className="v2r-reader-inline-ref" disabled={!follow||missing.has(ref.noteId)} data-reader-reference={ref.noteId} onClick={()=>follow?.(ref.noteId)}>{title}{missing.has(ref.noteId)?(en?' (unavailable)':'（已失效）'): ' ↗'}</button>)
   }else{
    // Raw markdown URLs are untrusted. No network/image requests, script URLs,
    // local host file paths, or HTML are executed just by reading a note.
    result.push(<span key={idx} className="v2r-reader-source-text" title={target}>{image?'▧ ': '↗ '}{title}<small>{image?(en?' · image reference':' · 图像引用'):(en?' · source link':' · 来源链接')}</small></span>)
   }
  }
 }
 if(offset<content.length)result.push(content.slice(offset))
 return result
}
type ChartRow={label:string;value:number}
export function readChart(source:string):ChartRow[]|undefined{
 // A declarative authored data block only; never run Mermaid, JS or HTML.
 // Accept JSON [{label,value}] or two-column CSV lines label,value.
 let data:unknown
 try{data=JSON.parse(source)}catch{
  const lines=source.trim().split('\n').map(line=>line.split(','))
  data=lines.filter((row,i)=>i!==0||!/^value$/i.test(row[1]?.trim()??'')).map(row=>({label:row[0]?.trim(),value:row.length===2&&row[1].trim()?Number(row[1]):NaN}))
 }
 if(!Array.isArray(data)||data.length<1||data.length>24)return
 if(!data.every(row=>row&&typeof row.label==='string'&&row.label.trim()&&row.label.length<=80&&typeof row.value==='number'&&Number.isFinite(row.value)))return
 return data.map(row=>({label:row.label,value:row.value}))
}
function Chart({rows,en}:{rows:ChartRow[];en:boolean}){
 const min=Math.min(0,...rows.map(r=>r.value)),max=Math.max(0,...rows.map(r=>r.value)),span=max-min||1
 const origin=-min/span
 return <figure className="v2r-reader-chart" data-reader-chart="">
  <figcaption>{en?'Authored chart data':'原文图表数据'}</figcaption>
  <div className="v2r-reader-chart-rows">{rows.map((row,i)=>{
   const at=(Math.min(0,row.value)-min)/span,width=Math.abs(row.value)/span
   return <div key={i} className="v2r-reader-chart-row"><span>{row.label}</span><div className="v2r-reader-bar"><b style={{left:(at*100)+'%',width:(width*100)+'%'}}/><i style={{left:origin*100+'%'}}/></div><output>{row.value}</output></div>
  })}</div>
 </figure>
}
function BlockView({block,workspaceId,follow,missing,en}:{block:Block;workspaceId?:string;follow?:Props['onReference'];missing:Set<string>;en:boolean}){
 const text=(s:string)=>inline(s,workspaceId,follow,missing,en)
 switch(block.kind){
  case 'heading':{const H=(['h1','h2','h3','h4','h5','h6'][Math.max(0,Math.min(5,block.level-1))]) as 'h1'|'h2'|'h3'|'h4'|'h5'|'h6';return <H>{text(block.body)}</H>}
  case 'paragraph':return <p>{text(block.body)}</p>
  case 'quote':return <blockquote>{text(block.body)}</blockquote>
  case 'math':return <MathExpression body={block.body} display/>
  case 'rule':return <hr/>
  case 'list':{const Tag=block.ordered?'ol':'ul';return <Tag>{block.items.map((x,i)=><li key={i}>{text(x)}</li>)}</Tag>}
  case 'table':return <div className="v2r-reader-table-wrap" tabIndex={0} aria-label={en?'Table':'表格'}><table><thead><tr>{block.rows[0].map((x,j)=><th key={j} scope="col">{text(x)}</th>)}</tr></thead><tbody>{block.rows.slice(1).map((row,i)=><tr key={i}>{row.map((x,j)=><td key={j}>{text(x)}</td>)}</tr>)}</tbody></table></div>
  case 'fence':{
   const data=block.language.toLowerCase()==='chart'?readChart(block.body):undefined
   if(data)return <Chart rows={data} en={en}/>
   return <figure className="v2r-reader-code" data-reader-code={block.language||'text'}><figcaption>{block.language|| (en?'Code / text':'代码 / 原文')}</figcaption><pre tabIndex={0}><code>{block.body}</code></pre></figure>
  }
 }
}
const EMPTY_ATTACHMENTS:readonly ReaderAttachment[]=[]
export function V2RNoteReader({note,workspaceId,references,attachments=EMPTY_ATTACHMENTS,onReference,onAttachment,children,actions,language='zh-CN',hideTitle=false,hideMetadata=false,privacy,match}:Props){
 const en=language==='en'
 const blocks=useMemo(()=>parseReaderMarkdown(note.body),[note.body])
 const ai=note.metadata?.kind==='ai'&&note.metadata?.origin==='guide-reply'
 const authoredRefs=useMemo(()=>{
  const refs=new Map<string,ReaderReference>()
  function collect(value:string){for(const token of value.matchAll(inlinePattern)){
   if(!token[0].startsWith('['))continue
   for(const ref of noteReferences(token[0],workspaceId))if(!refs.has(ref.noteId))refs.set(ref.noteId,ref)
  }}
  for(const block of blocks){
   if(block.kind==='paragraph'||block.kind==='heading'||block.kind==='quote')collect(block.body)
   else if(block.kind==='list')block.items.forEach(collect)
   else if(block.kind==='table')block.rows.flat().forEach(collect)
  }
  return [...refs.values()]
 },[blocks,workspaceId])
 const refs:readonly ReaderReference[]=references??authoredRefs,missing=new Set(refs.filter(r=>r.missing).map(r=>r.noteId))
 const chars=useMemo(()=>Array.from(note.body),[note.body])
 const validMatch=!!match&&Number.isSafeInteger(match.offset)&&Number.isSafeInteger(match.length)&&match.offset>=0&&match.length>0&&match.offset+match.length<=chars.length
 const matchKey=validMatch?String(note.id??'')+':'+String(note.expected_version??'')+':'+match!.offset+':'+match!.length:''
 const [raw,setRaw]=useState(validMatch)
 const markRef=useRef<HTMLElement>(null),scrolled=useRef('')
 useEffect(()=>{if(matchKey){setRaw(true);scrolled.current=''}},[matchKey])
 useEffect(()=>{
  if(!raw||!matchKey||scrolled.current===matchKey)return
  const id=requestAnimationFrame(()=>{const mark=markRef.current;if(mark?.scrollIntoView){mark.scrollIntoView({block:'nearest',inline:'nearest'});scrolled.current=matchKey}})
  return()=>cancelAnimationFrame(id)
 },[raw,matchKey])
 const rawText=validMatch?<>{chars.slice(0,match!.offset).join('')}<mark ref={markRef} data-note-match-offset={match!.offset}>{chars.slice(match!.offset,match!.offset+match!.length).join('')}</mark>{chars.slice(match!.offset+match!.length).join('')}</>:note.body
 return <section className="v2r-note-reader" data-testid="v2r-note-reader" data-note-id={note.id??''} data-note-kind={ai?'ai':'personal'}>
  <header className="v2r-reader-header">
   {!hideMetadata&&<div className="v2r-reader-labels"><span className="v2r-reader-kind" data-kind={ai?'ai':'personal'}>{ai?(en?'AI note':'AI 笔记'):(en?'Personal note':'个人笔记')}</span><span className="v2r-reader-source">{note.source|| (en?'Source not specified':'未注明来源')}</span></div>}
   <div className="v2r-reader-actions">{actions}<button type="button" aria-pressed={raw} onClick={()=>setRaw(v=>!v)}>{raw?(en?'Reading view':'返回阅读'):(en?'Markdown source':'查看原文')}</button></div>
  </header>
  {ai&&!hideMetadata&&<p className="v2r-reader-provenance">{en?'Saved from a requested assistant response; separate from personal authorship.':'由主动要求保存的向导回复形成，与个人原文分开。'}</p>}
  {privacy&&<div className="v2r-reader-privacy" aria-label={en?'Source permissions':'来源权限'}><span>{privacy.strict?(en?'Strictly local':'严格本地'):(en?'Local record':'本地记录')}</span><span>{privacy.agentReadable?(en?'Agent reading eligible':'可供向导读取'):(en?'Agent access disabled':'向导不可读取')}</span><span>{privacy.shareEligible?(en?'Eligible for explicit approval to send':'外发仍需授权'):(en?'Not eligible to share':'不可外发')}</span></div>}
  <article className="v2r-reader-article" aria-label={en?'Note content':'笔记内容'}>
   {raw?<pre className="v2r-reader-raw" data-testid="v2r-reader-raw" data-note-markdown-original="">{rawText}</pre>:blocks.map((block,i)=>hideTitle&&i===0&&block.kind==='heading'?null:<BlockView key={i} block={block} workspaceId={workspaceId} follow={onReference} missing={missing} en={en}/>)}
   {!note.body.trim()&&<p>{en?'This note is empty.':'这条笔记暂时为空。'}</p>}
  </article>
  {(refs.length>0||attachments.length>0||children)&&<footer className="v2r-reader-footer">
   {refs.length>0&&<details open><summary>{en?'Knowledge references':'知识引用'} · {refs.length}</summary><p className="v2r-reader-provenance">{en?'Authored links point to original notes; mentions and references are not confirmed relations.':'原文明示引用可打开同一笔记；普通提及和引用都不是正式知识关系。'}</p><ul className="v2r-reader-links">{refs.map(ref=><li key={ref.noteId}><button type="button" disabled={ref.missing||!onReference} data-reader-reference-card={ref.noteId} onClick={()=>onReference?.(ref.noteId)}>{ref.title} {ref.missing?(en?'Unavailable':'已失效'):'↗'}</button></li>)}</ul></details>}
   {attachments.length>0&&<details open><summary>{en?'Local attachments':'本地附件'} · {attachments.length}</summary><ul className="v2r-reader-attachments">{attachments.map((a,i)=><li key={a.id??a.source+i}>
    <details><summary><span aria-hidden="true">▤</span> {a.name??a.source}</summary>{a.body!==undefined?<pre>{a.body}</pre>:<p>{a.source}{a.size!==undefined?' · '+a.size.toLocaleString()+' B':''}{a.mediaType?' · '+a.mediaType:''}</p>}{onAttachment&&<button type="button" onClick={()=>onAttachment(a)}>{en?'Open attachment':'打开附件'}</button>}</details>
   </li>)}</ul></details>}
   {children}
  </footer>}
 </section>
}
export default V2RNoteReader

