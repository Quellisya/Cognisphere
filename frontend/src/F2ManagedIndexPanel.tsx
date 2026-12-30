import {useEffect,useRef,useState} from 'react'
import {confirmManaged,MANAGED_BATCH,ManagedHttpError,previewManaged,readManagedItems,readManagedSnapshot,readManagedSources,
  readManagedStatus,type ManagedAccess,type ManagedAction,type ManagedChoice,type ManagedItem,type ManagedPreview,type ManagedSnapshot,type ManagedSource,type ManagedStatus} from './F2ManagedIndexClient'
import {F2ManagedBulkPanel} from './F2ManagedBulkPanel'
import './f2-title-lookup.css'

type Props=ManagedAccess&{name:string;onBack:()=>void;language?:'zh-CN'|'en';suspended?:boolean;bulkAvailable?:boolean;publishAvailable?:boolean;activationEpoch?:number;policyRevision?:number}
const actionText:Record<ManagedAction,string>={enable:'启用本机受管索引',disable:'停用本机受管索引',import:'登记所选原始记录快照',refresh:'刷新所选快照',withdraw:'撤回所选快照'}
const effects:Record<ManagedAction,string>={
  enable:'仅开启可选的本机快照模式，不自动登记任何原始 Markdown。',
  disable:'暂停受管快照访问；现有快照保留，重新启用后方可访问或撤回。',
  import:'仅复制明确选中的当前可读取记录快照；原始 Markdown 保持不变。',
  refresh:'只更新所选快照为当前可读取原文的已确认副本，不修改原文。',
  withdraw:'撤回所选快照的访问，不删除原始 Markdown，不改变核验或学习成果。'}
const managedEnglish:Record<string,string>={
  "返回原始记录检索": "Back to original record search",
  "本机受管快照（可选）": "Managed local snapshots (optional)",
  "本机受管快照": "Managed local snapshots",
  "原始 Markdown 仍是默认方式。受管副本是已确认的本机快照，不是实时原文、知识核验或学习成果。": "Original Markdown remains the default. Managed copies are confirmed local snapshots, not live sources, verified knowledge or learning results.",
  "受管快照尚不能随普通迁移备份跨设备恢复。存在快照时普通备份会阻止静默遗漏；仅在明确同意排除快照后可导出原始资料。新工作区恢复后受管模式默认停用；源资料备份的排除标记需支持该标记的新版本恢复。": "Managed snapshots cannot yet migrate across devices. If snapshots exist, ordinary backup blocks silent omission. Explicit approval is required for source-only backup. Restored workspaces start with managed mode disabled; a newer version that supports the exclusion marker is required.",
  "已暂停显示。返回当前工作区后重新读取状态。": "Display paused. Return to this workspace and reload the status.",
  "正在读取本机受管状态…": "Reading managed status…",
  "当前受管范围或权限不可用。请重新读取状态。": "Current scope or permission is unavailable. Reload the status.",
  "范围、版本或预览已变化，请重新读取状态。": "Scope, version or preview changed. Reload the status.",
  "当前选择不能执行，请重新读取状态并检查选择。": "The selection cannot be applied. Reload the status and check the selection.",
  "本机受管索引暂不可用。请重新读取状态；不会自动重试写入。": "Managed index unavailable. Reload the status; writes will not retry automatically.",
  "已读取当前受管状态。": "Current managed status loaded.",
  "正在读取下一页快照…": "Reading the next snapshot page…",
  "已读取下一页。": "Next page loaded.",
  "正在生成预览，尚未确认…": "Preparing preview; not yet confirmed…",
  "请核对本次范围后明确确认。": "Review this scope before confirming.",
  "预览已过期，请重新生成。": "Preview expired. Generate a new preview.",
  "正在确认，请等待结果。": "Confirming. Wait for the result.",
  "正在读取已确认快照…": "Reading the confirmed snapshot…",
  "显示已确认快照，非实时原文。": "Showing the confirmed snapshot, not the live source.",
  "已取消预览，未执行确认。": "Preview cancelled; no confirmation sent.",
  "重新读取状态": "Reload status",
  "受管索引状态": "Managed index status",
  "受管索引已启用": "Managed index enabled",
  "当前使用原始 Markdown": "Original Markdown is in use",
  "已登记的有效快照：": "Registered active snapshots: ",
  " 项。": " items.",
  "停用时不能读取快照；可按需启用。不会自动搬迁原始文件。": "Snapshots are inaccessible while disabled. Enable only if needed; source files never migrate automatically.",
  "预览启用": "Preview enable",
  "外部文件变化不会自动同步。每次登记、刷新或撤回最多 ": "External changes do not sync automatically. Register, refresh or withdraw at most ",
  " 项；需预览并确认。": " items at a time, with preview and confirmation.",
  "收起原始记录选择": "Close source selection",
  "从原始记录选择": "Select from source records",
  "预览停用": "Preview disable",
  "选择待登记原始记录": "Select source records to register",
  "选择待登记的原始记录": "Select source records to register",
  "已选 ": "Selected ",
  " 项。选择不会写入原文或快照。": " items. Selection does not change sources or snapshots.",
  "核对已选原始记录 ": "Review selected source records ",
  "移除选择": "Remove selection",
  "预览登记所选记录": "Preview selected records",
  "已登记快照目录": "Registered snapshot directory",
  " 项。已撤回项保留状态记录但不能阅读。": " items. Withdrawn items retain their status but are not readable.",
  "当前页没有快照。": "No snapshots on this page.",
  "选择快照 · ": "Select snapshot · ",
  "已确认快照": "Confirmed snapshot",
  "已撤回": "Withdrawn",
  "查看快照 · ": "View snapshot · ",
  "下一页快照": "Next snapshot page",
  "核对已选快照 ": "Review selected snapshots ",
  "预览刷新所选快照": "Preview refresh of selected snapshots",
  "预览撤回所选快照": "Preview withdrawal of selected snapshots",
  "受管索引操作预览": "Managed index operation preview",
  "待确认 · ": "Awaiting confirmation · ",
  "本预览仅涉及已选择的本机快照，不改变知识关系、学习成果或奖励。": "This preview covers selected local snapshots only; it changes no knowledge relations, learning outcomes or rewards.",
  "· 快照版本 ": "· Snapshot version ",
  "确认": "Confirm ",
  "取消预览": "Cancel preview",
  "已确认受管快照正文": "Confirmed managed snapshot text",
  "已确认的本机副本，不是实时原文或学习核验记录。": "Confirmed local copy, not live source text or learning verification.",
  "版本 ": "Version ",
  "关闭快照正文": "Close snapshot text",
  "启用本机受管索引": "Enable managed index",
  "停用本机受管索引": "Disable managed index",
  "登记所选原始记录快照": "Register selected source snapshots",
  "刷新所选快照": "Refresh selected snapshots",
  "撤回所选快照": "Withdraw selected snapshots",
  "仅开启可选的本机快照模式，不自动登记任何原始 Markdown。": "Enable optional local snapshots only; do not register any Markdown automatically.",
  "暂停受管快照访问；现有快照保留，重新启用后方可访问或撤回。": "Pause snapshot access. Existing snapshots remain; re-enable to read or withdraw them.",
  "仅复制明确选中的当前可读取记录快照；原始 Markdown 保持不变。": "Copy explicitly selected readable source records only. Original Markdown stays unchanged.",
  "只更新所选快照为当前可读取原文的已确认副本，不修改原文。": "Refresh selected snapshots from current readable source records without editing originals.",
  "撤回所选快照的访问，不删除原始 Markdown，不改变核验或学习成果。": "Withdraw access to selected snapshots without deleting originals or changing learning outcomes.",
  "已确认。": " confirmed.",
  "按标题筛选原始记录": "Filter source records by title",
  "查找原始记录": "Find source records",
  "可留空查看首 50 项；结果超出时缩小标题范围。": "Leave blank to show the first 50 items. Narrow the title if there are more results.",
  "正在读取当前授权原始记录…": "Reading source records in the current authorized scope…",
  "已读取可选择的原始记录。": "Readable source choices loaded.",
  "匹配项较多，请继续缩小标题范围。": "More results exist; narrow the title.",
  "没有匹配的原始记录。": "No matching source records.",
  "选择原始记录 · ": "Select source · ",
  "已登记，无需重复": "Already registered",
  "当前不可登记": "Currently unavailable for registration"
}
function errorText(e:unknown){
  if(e instanceof ManagedHttpError){
    if(e.status===401||e.status===403||e.status===404)return '当前受管范围或权限不可用。请重新读取状态。'
    if(e.status===409)return '范围、版本或预览已变化，请重新读取状态。'
    if(e.status===422)return '当前选择不能执行，请重新读取状态并检查选择。'
  }
  return '本机受管索引暂不可用。请重新读取状态；不会自动重试写入。'
}
function toggle(values:readonly ManagedChoice[],choice:ManagedChoice,on:boolean){
  if(!on)return values.filter(x=>x.id!==choice.id)
  return values.some(x=>x.id===choice.id)||values.length>=MANAGED_BATCH?[...values]:[...values,choice]
}

export function F2ManagedIndexPanel(props:Props){
  const t=(v:string)=>props.language==='en'?managedEnglish[v]??v:v
  // Remount and erase local preview/body on scope/token/policy, blur or page visibility changes.
  const tokenEpoch=useRef({token:props.token,serial:0})
  if(tokenEpoch.current.token!==props.token)tokenEpoch.current={token:props.token,serial:tokenEpoch.current.serial+1}
  const [paused,pause]=useState(Boolean(document.hidden)),[revision,change]=useState(0),[bulk,setBulk]=useState<false|'normal'|'recovery'>(false)
  useEffect(()=>{
    const invalidate=()=>change(n=>n+1)
    const lost=()=>{pause(true);invalidate()}
    const returned=()=>{pause(Boolean(document.hidden));invalidate()}
    window.addEventListener('blur',lost);window.addEventListener('focus',returned);window.addEventListener('pagehide',lost)
    window.addEventListener('pageshow',returned);window.addEventListener('memory-change',invalidate)
    document.addEventListener('visibilitychange',returned)
    return ()=>{
      window.removeEventListener('blur',lost);window.removeEventListener('focus',returned);window.removeEventListener('pagehide',lost)
      window.removeEventListener('pageshow',returned);window.removeEventListener('memory-change',invalidate)
      document.removeEventListener('visibilitychange',returned)
    }
  },[])
  const key=JSON.stringify([props.path,props.workspaceId,props.profileInstanceId??null,props.activationEpoch,tokenEpoch.current.serial,props.policyRevision,props.publishAvailable,paused,!!props.suspended,revision])
  return <main className="v2rw-f2-page f2-managed-page" aria-label={t("本机受管快照")}>
    <header><button type="button" onClick={props.onBack}>{t("返回原始记录检索")}</button><h1>{t("本机受管快照（可选）")}</h1>
      <p>{props.name} · {t("原始 Markdown 仍是默认方式。受管副本是已确认的本机快照，不是实时原文、知识核验或学习成果。")}</p></header>
    <p className="f2-managed-backup-notice">{t("受管快照尚不能随普通迁移备份跨设备恢复。存在快照时普通备份会阻止静默遗漏；仅在明确同意排除快照后可导出原始资料。新工作区恢复后受管模式默认停用；源资料备份的排除标记需支持该标记的新版本恢复。")}</p>
    {paused||props.suspended?<p role="status">{t("已暂停显示。返回当前工作区后重新读取状态。")}</p>:
      bulk&&props.bulkAvailable?<F2ManagedBulkPanel key={'bulk:'+key} {...props} initialRecovery={bulk==='recovery'} onBack={()=>setBulk(false)}/>:
      <ManagedContent key={key} {...props} onOpenBulk={props.bulkAvailable?()=>setBulk('normal'):undefined} onOpenRecovery={props.bulkAvailable&&props.publishAvailable?()=>setBulk('recovery'):undefined}/>}
  </main>
}
function ManagedContent(p:Props&{onOpenBulk?:()=>void;onOpenRecovery?:()=>void}){
  const t=(v:string)=>p.language==='en'?managedEnglish[v]??v:v
  const [status,setStatus]=useState<ManagedStatus|null>(null),[items,setItems]=useState<ManagedItem[]>([]),[cursor,setCursor]=useState<string|null>(null)
  const [sources,setSources]=useState<ManagedChoice[]>([]),[selected,setSelected]=useState<ManagedChoice[]>([]),[chooseSource,setChooseSource]=useState(false)
  const [sourceQuery,setSourceQuery]=useState(''),[sourceItems,setSourceItems]=useState<ManagedSource[]>([]),[sourceTruncated,setSourceTruncated]=useState(false),[sourceSearched,setSourceSearched]=useState(false)
  const [preview,setPreview]=useState<ManagedPreview|null>(null),[snapshot,setSnapshot]=useState<ManagedSnapshot|null>(null)
  const [recoveryEntry,setRecoveryEntry]=useState(false)
  const [busy,setBusy]=useState(false),[message,setMessage]=useState('正在读取本机受管状态…')
  const active=useRef<AbortController|null>(null),timer=useRef<number|undefined>(undefined)
  const scopeLive=useRef(true)
  useEffect(()=>{scopeLive.current=true;void reload();return()=>{scopeLive.current=false;const ctl=active.current;active.current=null;ctl?.abort();window.clearTimeout(timer.current)}},[])
  const live=(ctl:AbortController)=>scopeLive.current&&active.current===ctl&&!ctl.signal.aborted&&!document.hidden
  function dropPreview(){window.clearTimeout(timer.current);setPreview(null)}
  function clearSourceResults(){setSourceItems([]);setSourceTruncated(false);setSourceSearched(false)}
  function clean(){dropPreview();setItems([]);setCursor(null);setSnapshot(null);setSources([]);setSelected([]);setChooseSource(false);setSourceQuery('');clearSourceResults()}
  function failed(e:unknown){clean();setStatus(null);setMessage(errorText(e))}
  async function run(task:(ctl:AbortController)=>Promise<void>){
    if(active.current||!scopeLive.current||document.hidden)return
    const ctl=new AbortController();active.current=ctl;setBusy(true)
    try{await task(ctl)}catch(e){if(live(ctl))failed(e)}
    finally{if(active.current===ctl){active.current=null;if(scopeLive.current)setBusy(false)}}
  }
  async function applyStatus(s:ManagedStatus,ctl:AbortController,notice:string){
    if(!live(ctl))return
    setStatus(s);setItems([]);setCursor(null);setSnapshot(null)
    if(s.enabled){
      const pg=await readManagedItems(p,s,null,ctl.signal)
      if(!live(ctl))return
      setItems(pg.items);setCursor(pg.nextCursor)
    }
    if(live(ctl))setMessage(notice)
  }
  async function reload(){
    clean();setStatus(null);setRecoveryEntry(false);setMessage('正在读取本机受管状态…')
    await run(async ctl=>{let s:ManagedStatus;try{s=await readManagedStatus(p,ctl.signal)}catch(e){if(live(ctl)&&e instanceof ManagedHttpError&&e.status===409)setRecoveryEntry(true);throw e}await applyStatus(s,ctl,'已读取当前受管状态。')})
  }
  async function next(){
    if(!status?.enabled||!cursor||preview||busy)return
    const s=status,after=cursor;setSnapshot(null);setMessage('正在读取下一页快照…')
    await run(async ctl=>{
      const pg=await readManagedItems(p,s,after,ctl.signal)
      if(!live(ctl))return
      setItems(pg.items);setCursor(pg.nextCursor);setMessage('已读取下一页。')
    })
  }
  async function searchSources(){
    if(!status?.enabled||preview||busy)return
    const s=status,query=sourceQuery.trim()
    clearSourceResults();setSnapshot(null);setMessage('正在读取当前授权原始记录…')
    await run(async ctl=>{
      const value=await readManagedSources(p,s,query,ctl.signal)
      if(!live(ctl))return
      setSourceItems(value.items);setSourceTruncated(value.truncated);setSourceSearched(true)
      setMessage('已读取可选择的原始记录。')
    })
  }
  async function propose(action:ManagedAction){
    if(!status||preview||busy)return
    const s=status,ids=(action==='import'?sources:action==='refresh'||action==='withdraw'?selected:[]).map(x=>x.id)
    setSnapshot(null);setMessage('正在生成预览，尚未确认…')
    await run(async ctl=>{
      const result=await previewManaged(p,s,action,ids,ctl.signal)
      if(!live(ctl))return
      setPreview(result);setMessage('请核对本次范围后明确确认。')
      timer.current=window.setTimeout(()=>{if(scopeLive.current){setPreview(null);setMessage('预览已过期，请重新生成。')}},result.expiresInSeconds*1000)
    })
  }
  async function confirm(){
    if(!preview||busy)return
    const chosen=preview
    dropPreview();setSnapshot(null);setItems([]);setCursor(null);setSources([]);setSelected([]);setChooseSource(false);setSourceQuery('');clearSourceResults()
    setMessage('正在确认，请等待结果。')
    await run(async ctl=>{
      const receipt=await confirmManaged(p,chosen,ctl.signal)
      await applyStatus(receipt,ctl,t(actionText[chosen.action])+t('已确认。'))
    })
  }
  async function read(item:ManagedItem){
    if(!status?.enabled||item.state!=='active'||preview||busy)return
    const s=status;setSnapshot(null);setMessage('正在读取已确认快照…')
    await run(async ctl=>{
      const value=await readManagedSnapshot(p,s,item,ctl.signal)
      if(!live(ctl))return
      setSnapshot(value);setMessage('显示已确认快照，非实时原文。')
    })
  }
  function cancel(){dropPreview();setMessage('已取消预览，未执行确认。')}
  const locked=busy||!!preview
  return <section className="f2-managed-content" data-testid="f2-managed-index">
    <p role="status" aria-live="polite">{t(message)}</p>
    <div className="f2-managed-actions"><button type="button" disabled={busy} onClick={()=>void reload()}>{t("重新读取状态")}</button></div>
    {!status&&recoveryEntry&&p.onOpenRecovery&&<button type="button" disabled={busy} onClick={p.onOpenRecovery}>{p.language==='en'?'Check for interrupted publication':'检查是否存在待核对的发布'}</button>}
    {status&&<section className="f2-managed-card" aria-label={t("受管索引状态")}>
      <h2>{t(status.enabled?'受管索引已启用':'当前使用原始 Markdown')}</h2><p>{t("已登记的有效快照：")}{status.activeCount}{t(" 项。")}</p>
      {!status.enabled?<><p>{t("停用时不能读取快照；可按需启用。不会自动搬迁原始文件。")}</p>
        <div className="f2-managed-actions"><button type="button" disabled={locked} onClick={()=>void propose('enable')}>{t("预览启用")}</button>
          {p.onOpenBulk&&<button type="button" disabled={locked} onClick={p.onOpenBulk}>{p.language==='en'?'Bulk manifest preparation (candidate)':'批量清单准备（候选）'}</button>}</div></>:
        <><p>{t("外部文件变化不会自动同步。每次登记、刷新或撤回最多 ")}{MANAGED_BATCH}{t(" 项；需预览并确认。")}</p>
          <div className="f2-managed-actions"><button type="button" disabled={locked} onClick={()=>{setChooseSource(x=>!x);setSnapshot(null)}}>{t(chooseSource?'收起原始记录选择':'从原始记录选择')}</button>
            <button type="button" disabled={locked} onClick={()=>void propose('disable')}>{t("预览停用")}</button>
            {p.onOpenBulk&&<button type="button" disabled={locked} onClick={p.onOpenBulk}>{p.language==='en'?'Bulk manifest preparation (candidate)':'批量清单准备（候选）'}</button>}</div></>}
    </section>}
    {status?.enabled&&chooseSource&&<section className="f2-managed-card" aria-label={t("选择待登记原始记录")}>
      <h2>{t("选择待登记的原始记录")}</h2><p>{t("已选 ")}{sources.length}/{MANAGED_BATCH}{t(" 项。选择不会写入原文或快照。")}</p>
      <p>{t("可留空查看首 50 项；结果超出时缩小标题范围。")}</p>
      <form role="search" aria-label={t("按标题筛选原始记录")} onSubmit={e=>{e.preventDefault();void searchSources()}}>
        <label>{t("按标题筛选原始记录")}<input type="search" maxLength={160} disabled={locked} value={sourceQuery}
          onChange={e=>{setSourceQuery(e.target.value);clearSourceResults()}}/></label>
        <button type="submit" disabled={locked}>{t("查找原始记录")}</button>
      </form>
      {sourceTruncated&&<p>{t("匹配项较多，请继续缩小标题范围。")}</p>}
      {sourceSearched&&!sourceItems.length&&<p>{t("没有匹配的原始记录。")}</p>}
      {!!sourceItems.length&&<ul>{sourceItems.map(item=>{
        const checked=sources.some(x=>x.id===item.sourceNoteId)
        const label=item.title+(sourceItems.some(x=>x.sourceNoteId!==item.sourceNoteId&&x.title===item.title)?'（'+item.sourceNoteId.slice(0,8)+'）':'')
        return <li key={item.sourceNoteId} className="f2-managed-row"><label><input type="checkbox" aria-label={t("选择原始记录 · ")+label} checked={checked}
          disabled={locked||!item.selectable||!checked&&sources.length>=MANAGED_BATCH}
          onChange={e=>setSources(v=>toggle(v,{id:item.sourceNoteId,title:label},e.target.checked))}/>
          <span>{label}{item.registered?' · '+t("已登记，无需重复"):!item.selectable?' · '+t("当前不可登记"):''}</span></label></li>
      })}</ul>}
      {!!sources.length&&<details><summary>{t("核对已选原始记录 ")}({sources.length})</summary><ul>{sources.map(x=><li key={x.id}>{x.title} <button type="button" disabled={locked} onClick={()=>setSources(v=>toggle(v,x,false))}>{t("移除选择")}</button></li>)}</ul></details>}
      <button type="button" disabled={locked||!sources.length} onClick={()=>void propose('import')}>{t("预览登记所选记录")}</button>
    </section>}
    {status?.enabled&&<section className="f2-managed-card" aria-label={t("已登记快照目录")}>
      <h2>{t("已登记快照目录")}</h2><p>{t("已选 ")}{selected.length}/{MANAGED_BATCH}{t(" 项。已撤回项保留状态记录但不能阅读。")}</p>
      {!items.length?<p>{t("当前页没有快照。")}</p>:<ul>{items.map(item=>{
        const checked=selected.some(x=>x.id===item.managedId)
        const label=item.title+(items.some(x=>x.managedId!==item.managedId&&x.title===item.title)?'（'+item.managedId.slice(0,8)+'）':'')
        return <li key={item.managedId} className="f2-managed-row"><label><input type="checkbox" aria-label={t('选择快照 · ')+label} checked={checked}
          disabled={locked||item.state!=='active'||!checked&&selected.length>=MANAGED_BATCH} onChange={e=>setSelected(v=>toggle(v,{id:item.managedId,title:label},e.target.checked))}/><span>{label} · {t(item.state==='active'?'已确认快照':'已撤回')}</span></label>
          <button type="button" disabled={locked||item.state!=='active'} onClick={()=>void read(item)}>{t("查看快照 · ")}{label}</button></li>
      })}</ul>}
      {cursor&&<button type="button" disabled={locked} onClick={()=>void next()}>{t("下一页快照")}</button>}
      {!!selected.length&&<details><summary>{t("核对已选快照 ")}({selected.length})</summary><ul>{selected.map(x=><li key={x.id}>{x.title} <button type="button" disabled={locked} onClick={()=>setSelected(v=>toggle(v,x,false))}>{t("移除选择")}</button></li>)}</ul></details>}
      <div className="f2-managed-actions"><button type="button" disabled={locked||!selected.length} onClick={()=>void propose('refresh')}>{t("预览刷新所选快照")}</button>
        <button type="button" disabled={locked||!selected.length} onClick={()=>void propose('withdraw')}>{t("预览撤回所选快照")}</button></div>
    </section>}
    {preview&&<section className="f2-managed-card f2-managed-preview" aria-label={t("受管索引操作预览")}>
      <h2>{t("待确认 · ")}{t(actionText[preview.action])}</h2><p>{t(effects[preview.action])}</p>
      <p>{t("本预览仅涉及已选择的本机快照，不改变知识关系、学习成果或奖励。")}</p>
      {!!preview.items.length&&<ul>{preview.items.map(item=>{
        const key=item.managedId??item.sourceNoteId
        const label=item.title+(preview.items.some(x=>(x.managedId??x.sourceNoteId)!==key&&x.title===item.title)?'（'+key.slice(0,8)+'）':'')
        return <li key={key}>{label} <small>{t("· 快照版本 ")}{item.version.slice(0,12)}</small></li>
      })}</ul>}
      <div className="f2-managed-actions"><button type="button" disabled={busy} onClick={()=>void confirm()}>{t("确认")}{t(actionText[preview.action])}</button><button type="button" disabled={busy} onClick={cancel}>{t("取消预览")}</button></div>
    </section>}
    {snapshot&&<article className="f2-managed-card" aria-label={t("已确认受管快照正文")}><h2>{snapshot.title}</h2>
      <p>{t("已确认的本机副本，不是实时原文或学习核验记录。")}</p><small>{t("版本 ")}{snapshot.version.slice(0,12)}</small>
      <pre className="f2-managed-body">{snapshot.body}</pre><button type="button" onClick={()=>setSnapshot(null)}>{t("关闭快照正文")}</button>
    </article>}
  </section>
}
