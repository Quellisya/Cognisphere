import {useText} from './Display'
import {useEffect,useRef,useState} from 'react'
import type {Body} from './BodyEditor'
import {searchLibrary,type LibraryHit} from './V2RLibraryClient'
import type {C4MaterialDraft,C4MaterialPurpose} from './C4DomainClient'
const purposes:Record<C4MaterialPurpose,string>={unknown:'尚未确定 · 先澄清',material:'普通学习资料',historical:'历史学习成果',inbox:'待整理笔记与归属'}
export function C4MaterialImport({path,token,bodies,busy,onPreview,onCancel,initial,retained=false}:{path:string;token:string;bodies:Body[];busy:boolean;onPreview:(data:C4MaterialDraft)=>void;onCancel:()=>void;initial?:Partial<C4MaterialDraft>;retained?:boolean}){
 const t=useText()
 const [purpose,setPurpose]=useState(initial?.purpose??'unknown'),[source,setSource]=useState(initial?.source??''),[body,setBody]=useState(initial?.body??''),[noteId,setNote]=useState(initial?.noteId??''),[planetId,setPlanet]=useState(initial?.planetId??'')
 const [matches,showMatches]=useState<LibraryHit[]>([]),[query,setQuery]=useState(''),[choice,setChoice]=useState(retained?'retained':initial?.noteId?'existing':'local'),[reading,setReading]=useState(false),[error,setError]=useState('')
 const abort=useRef<AbortController|undefined>(undefined)
 useEffect(()=>()=>abort.current?.abort(),[])
 async function search(){abort.current?.abort();const c=new AbortController();abort.current=c;setReading(true);setError('');try{const data=await searchLibrary(path,query,undefined,c.signal,token);if(!c.signal.aborted)showMatches(data.results)}catch(e){if(!c.signal.aborted)setError(e instanceof Error?e.message:t('无法检索现有笔记。'))}finally{if(!c.signal.aborted)setReading(false)}}
 async function load(file:File){
  if(file.size>128000){setError(t('文本资料过大；请先分段，不会自动截断原文。'));return}
  try{const value=await file.text();if(Array.from(value).length>32000||value.includes('\u0000'))throw Error('请选择不超过 32000 字符的可读文本资料。')
   setBody(value);setSource(file.name);setError('')
  }catch(e){setError(e instanceof Error?e.message:t('无法读取本地文本。'))}
 }
 const planets=bodies.filter(b=>b.celestial==='行星'||(!b.celestial&&b.kind==='天体'&&bodies.some(g=>g.id===b.parent&&g.kind==='星系')))
 function submit(){setError('');if(choice==='existing'&&!noteId)return setError(t('请明确选择已有的原始笔记。'));if(choice==='local'&&(!body.trim()||!source.trim()))return setError(t('请填写资料来源及本地原文。'))
  onPreview({purpose,planetId:purpose==='inbox'&&planetId?planetId:null,...(choice==='local'?{body,source,noteId:null}:choice==='existing'?{noteId,body:undefined,source:undefined}:{})})
 }
 return <form className="c4-compose" aria-label={t("本地资料导入")} data-c4-material-form onSubmit={e=>{e.preventDefault();submit()}}>
  <h3>{t("资料用途与归属")}</h3><p>{t("原文只留在本地。导入资料不能生成星系、正式关系或成绩；历史成果未经独立核验仍待证。")}</p>
  <fieldset disabled={busy} className="c4-fields">
   <label>{t("导入用途")}<select value={purpose} onChange={e=>setPurpose(e.target.value as C4MaterialPurpose)}>{Object.entries(purposes).map(([key,label])=><option key={key} value={key}>{t(label)}</option>)}</select></label>
   {purpose==='unknown'&&<p>{t("尚不确定时可预览，系统不会把原文当作成果或自动收录知识。")}</p>}
   {purpose==='material'&&<p>{t("匹配已经存在的知识。可选择关联哪些原件，不因内容出现新概念而建图。")}</p>}
   {purpose==='historical'&&<p>{t("只保存原件与待核验成果；不能因此获得建筑成长或已掌握标记。")}</p>}
   {purpose==='inbox'&&<label>{t("归属目标星球（可先留待整理区）")}<select value={planetId} onChange={e=>setPlanet(e.target.value)}><option value="">{t("待整理 · 暂不归类")}</option>{planets.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}</select></label>}
   {!retained&&<label>{t("资料输入方式")}<select value={choice} onChange={e=>{setChoice(e.target.value);setError('');if(e.target.value==='existing')void search()}}><option value="local">{t("新本地原文")}</option><option value="existing">{t("引用已有原件（个人或 AI 笔记）")}</option></select></label>}
   {choice==='retained'?<p>{t("此次仅调整用途及归属，沿用同一服务端候选的本地原件。原文没有复制到审批目录。")}</p>:choice==='local'?<><label>{t("读取本地文本文件")}<input type="file" accept=".md,.markdown,.txt,.csv,.json" onChange={e=>{const file=e.target.files?.[0];e.target.value='';if(file)void load(file)}}/></label><label>{t("原文来源")}<input value={source} maxLength={500} onChange={e=>setSource(e.target.value)}/></label><label>{t("资料原文")}<textarea rows={7} maxLength={32000} value={body} onChange={e=>setBody(e.target.value)}/></label><small>{t("支持可读文本、Markdown。PDF 或图像原件可由现有资料附件入口处理；本处不编造提取结果。")}</small></>:<>
    <label>{t("查找已有原件")}<input type="search" value={query} onChange={e=>setQuery(e.target.value)}/></label><button type="button" disabled={reading} onClick={()=>void search()}>{t("检索本地笔记")}</button>
    <label>{t("原始笔记")}<select value={noteId} onChange={e=>setNote(e.target.value)}><option value="">{t("请选择笔记")}</option>{matches.map(m=><option key={m.noteId} value={m.noteId}>{m.title} · {m.kind==='ai'?t("AI 独立来源"):t("个人")} · {m.source||t("未注明来源")} · {m.noteId.slice(0,8)}</option>)}{noteId&&!matches.some(n=>n.noteId===noteId)&&<option value={noteId}>{t("原件")+" "}{noteId.slice(0,12)}</option>}</select></label>
    {noteId&&<p>{t("将保持原笔记身份及版本，不复制原文或重复贡献。")}</p>}
   </>}
  </fieldset>
  {error&&<p role="alert">{error}</p>}
  <div className="c4-actions"><button type="submit" className="cg-primary" disabled={busy}>{t("预览资料处理")}</button><button type="button" disabled={busy} onClick={onCancel}>{t("取消输入")}</button></div>
 </form>
}
