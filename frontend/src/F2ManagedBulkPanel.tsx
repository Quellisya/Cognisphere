import {useEffect,useRef,useState} from 'react'
import {readManagedStatus,ManagedHttpError,type ManagedAccess,type ManagedStatus} from './F2ManagedIndexClient'
import {approveBulk,ManagedBulkPathError,ManagedBulkRetiringError,bulkPolling,bulkTerminal,bulkManifestVisible,bulkCancelAvailable,cancelBulk,currentPublication,publishBulk,readRecoveryBulk,resumeRecovery,pollRecovery,readBulkManifest,readBulkStatus,resumeBulk,startBulk,
  type BulkAction,type BulkJob,type BulkManifest,type BulkState} from './F2ManagedBulkClient'

type Props=ManagedAccess&{publishAvailable?:boolean;initialRecovery?:boolean;language?:'zh-CN'|'en';onBack:()=>void}
const pollMs=1800
const stateText:Record<BulkState,[string,string]>={
  capturing:['准备候选清单中','Preparing candidate manifest'],
  'preview-ready':['清单待批准','Manifest awaiting approval'],
  verifying:['已批准 · 正在核对暂存清单','Approved · verifying staged manifest'],
  'approved-paused':['已批准 · 核对已暂停','Approved · verification paused'],
  'approved-staged':['已批准并暂存（尚未发布）','Approved and staged (not published)'],
  publishing:['正在准备并原子发布','Preparing and publishing atomically'],
  'publish-paused':['发布已暂停','Publication paused'],
  published:['发布回执已记录','Publication receipt recorded'],
  'recovery-required':['需要恢复核对','Recovery verification required'],
  cancelled:['作业已取消','Job cancelled'],
  failed:['作业未完成','Job failed'],
  stale:['范围已变化，作业失效','Job stale after scope change']
}
function bytes(n:number){if(n<1024)return String(n)+' B';if(n<1024*1024)return (n/1024).toFixed(1)+' KiB';if(n<1024**3)return (n/1024**2).toFixed(1)+' MiB';return (n/1024**3).toFixed(2)+' GiB'}

export function F2ManagedBulkPanel(p:Props){
  const t=(zh:string,en:string)=>p.language==='en'?en:zh
  const [status,setStatus]=useState<ManagedStatus|null>(null),[job,setJob]=useState<BulkJob|null>(null)
  const [action,setAction]=useState<BulkAction>('import'),[manifest,setManifest]=useState<BulkManifest|null>(null)
  const [recoveryOffer,setRecoveryOffer]=useState(false),[recoveryToken,setRecoveryToken]=useState<string|null>(null)
  const [publicationConfirmed,setPublicationConfirmed]=useState(false)
  const [busy,setBusy]=useState(false),[needRefresh,setNeedRefresh]=useState(false),[message,setMessage]=useState(t('正在读取作业状态…','Reading job status…'))
  const active=useRef<AbortController|null>(null),mounted=useRef(true)
  const live=(ctl:AbortController)=>mounted.current&&active.current===ctl&&!ctl.signal.aborted&&!document.hidden
  useEffect(()=>{mounted.current=true;if(p.initialRecovery&&p.publishAvailable)void checkRecovery(true);else void load();return()=>{mounted.current=false;const ctl=active.current;active.current=null;ctl?.abort()}},[])
  function error(e:unknown){
    setStatus(null);setJob(null);setManifest(null);setPublicationConfirmed(false);setRecoveryToken(null)
    if(e instanceof ManagedBulkRetiringError){
      setRecoveryOffer(false)
      setMessage(t('上一轮读取还没有结束。请稍等，点击「重新读取作业」；确认可以开始后，再点击「开始准备清单」。不会自动重试。','The previous capture has not finished yet. Wait a moment, then choose “Reload job”. When ready, choose “Start manifest preparation”. Nothing will restart automatically.'))
      return
    }
    if(e instanceof ManagedBulkPathError){
      setRecoveryOffer(false)
      setMessage(t('托管批量操作的存储路径过长。请将知穹安装或数据目录设在更短的路径，再重新读取状态并明确重试；没有自动重试。','The bulk storage path is too long. Use a shorter Cognisphere installation or data directory, then reload status and explicitly retry the operation. No automatic retry.'))
      return
    }
    setRecoveryOffer(!!p.publishAvailable&&e instanceof ManagedHttpError&&e.status===409)
    if(e instanceof ManagedHttpError&&[401,403,404,409].includes(e.status))
      setMessage(t('范围、权限或作业状态已变化。请重新读取；未自动停止或重试服务器作业。','Scope, permission or job changed. Reload status; the server job was not automatically stopped or retried.'))
    else setMessage(t('无法读取作业结果。请重新读取状态；不能推断服务器已停止或完成。','Job result unavailable. Reload status; the server job may still be running.'))
  }
  async function run(task:(ctl:AbortController)=>Promise<void>){
    if(active.current||!mounted.current||document.hidden)return
    const ctl=new AbortController();active.current=ctl;setBusy(true)
    try{await task(ctl)}catch(e){if(live(ctl))error(e)}
    finally{if(active.current===ctl){active.current=null;if(mounted.current)setBusy(false)}}
  }
  async function load(){
    if(active.current)return
    setStatus(null);setJob(null);setManifest(null);setNeedRefresh(false);setPublicationConfirmed(false);setRecoveryOffer(false);setRecoveryToken(null);setMessage(t('正在读取作业状态…','Reading job status…'))
    await run(async ctl=>{
      const s=await readManagedStatus(p,ctl.signal)
      if(!live(ctl))return
      setStatus(s)
      const j=await readBulkStatus(p,s,ctl.signal,undefined,!!p.publishAvailable)
      if(!live(ctl))return
      if(j?.state==='published'){await acceptPublication(j,ctl);return}
      setJob(j);if(j?.state==='recovery-required')setRecoveryToken(s.scopeToken);setMessage(s.enabled?t('已读取当前状态。','Current status loaded.'):t('受管模式未启用；可以查看或撤销旧候选。请返回并明确启用以准备新清单。','Managed mode is disabled. You may review/revoke an old candidate; explicitly enable managed mode before starting a new manifest.'))
    })
  }
  async function acceptPublication(result:BulkJob,ctl:AbortController){
    setManifest(null);setPublicationConfirmed(false)
    const fresh=await readManagedStatus(p,ctl.signal)
    if(!live(ctl))return
    const confirmed=currentPublication(fresh,result)
    setStatus(fresh);setJob(result);setRecoveryToken(null);setPublicationConfirmed(confirmed)
    setMessage(confirmed?t('发布已完成，当前可见托管索引已切换到新一代。','Publication complete; the visible managed index now uses the new generation.'):t('仅有历史发布回执，当前状态未匹配，不能确认当前索引已发布。','Historical publication receipt only; the current index does not match.'))
  }
  async function poll(previous:BulkJob,s:ManagedStatus){
    await run(async ctl=>{
      const next=await readBulkStatus(p,s,ctl.signal,previous,!!p.publishAvailable)
      if(!live(ctl))return
      if(!next||!bulkManifestVisible(next.state)||!next.manifestDigest||next.manifestDigest!==previous.manifestDigest)setManifest(null)
      if(next?.state==='published'){await acceptPublication(next,ctl);return}
      setJob(next);setPublicationConfirmed(false);if(next?.state==='recovery-required')setRecoveryToken(s.scopeToken);if(next?.state==='stale')setNeedRefresh(true)
    })
  }
  useEffect(()=>{
    if(!job||!bulkPolling(job.state)||busy||(!status&&!recoveryToken))return
    const timer=window.setTimeout(()=>void (recoveryToken?pollRecovered(job,recoveryToken):status&&poll(job,status)),pollMs)
    return ()=>window.clearTimeout(timer)
  },[job,status,busy,recoveryToken])
  async function checkRecovery(explicitEntry=false){
    if(!p.publishAvailable||(!explicitEntry&&!recoveryOffer)||busy)return
    setRecoveryOffer(false)
    await run(async ctl=>{
      const result=await readRecoveryBulk(p,ctl.signal)
      if(!live(ctl))return
      setRecoveryToken(result.token);setJob(result.job)
      setMessage(t('已识别待核对的发布。未自动恢复。','An interrupted publication was identified. No automatic recovery occurred.'))
    })
  }
  async function pollRecovered(j:BulkJob,token:string){
    await run(async ctl=>{
      const next=await pollRecovery(p,token,j,ctl.signal)
      if(!live(ctl))return
      if(next.state==='published'){await acceptPublication(next,ctl);return}
      setJob(next)
    })
  }
  async function recover(){
    if(!p.publishAvailable||!recoveryToken||!job||job.recoveryAvailable!==true||busy)return
    const j=job,token=recoveryToken
    await run(async ctl=>{
      const next=await resumeRecovery(p,token,j,ctl.signal)
      if(!live(ctl))return
      if(next.state==='published'){await acceptPublication(next,ctl);return}
      setJob(next)
      setMessage(t('已读取恢复操作回执，尚未确认发布结果。','Recovery action acknowledged; publication is not confirmed yet.'))
    })
  }
  async function start(){
    if(!status?.enabled||busy||needRefresh||job&&(!bulkTerminal(job.state)||job.state==='stale')&&job.state!=='published')return
    const s=status,chosen=action
    setPublicationConfirmed(false);setManifest(null);setMessage(t('正在开始候选清单准备…','Starting candidate manifest preparation…'))
    await run(async ctl=>{
      const j=await startBulk(p,s,chosen,ctl.signal,!!p.publishAvailable)
      if(!live(ctl))return
      setJob(j);setMessage(t('仅准备私有暂存清单，未登记或刷新可见快照。','Preparing a private staged manifest only; visible snapshots remain unchanged.'))
    })
  }
  async function manifestPage(after:string|null){
    if(!status?.enabled||!job?.manifestDigest||busy)return
    const s=status,j=job;setManifest(null)
    await run(async ctl=>{
      const value=await readBulkManifest(p,s,j,after,ctl.signal)
      if(!live(ctl))return
      setManifest(value);setMessage(t('已读取清单页；批准范围是完整清单，不仅是当前页。','Manifest page loaded; approval covers the complete manifest, not only this page.'))
    })
  }
  async function control(kind:'approve'|'resume'|'cancel'|'publish'){
    if(!status||!job||busy||needRefresh||kind!=='cancel'&&!status.enabled)return
    const s=status,j=job
    if(kind==='approve'&&(j.state!=='preview-ready'||!manifest||manifest.jobId!==j.jobId||manifest.manifestDigest!==j.manifestDigest))return
    if(kind==='resume'&&j.state!=='approved-paused'&&(!p.publishAvailable||j.state!=='publish-paused'))return
    if(kind==='publish'&&(!p.publishAvailable||!j.promotionAvailable||j.state!=='approved-staged'))return
    if(kind==='cancel'&&!bulkCancelAvailable(j))return
    setManifest(null)
    setMessage(t('正在提交明确操作…','Submitting your explicit action…'))
    await run(async ctl=>{
      const next=kind==='approve'?await approveBulk(p,s,j,ctl.signal,!!p.publishAvailable):kind==='resume'?await resumeBulk(p,s,j,ctl.signal,!!p.publishAvailable):kind==='publish'?await publishBulk(p,s,j,ctl.signal):await cancelBulk(p,s,j,ctl.signal,!!p.publishAvailable)
      if(!live(ctl))return
      if(next.state==='published'){await acceptPublication(next,ctl);return}
      setJob(next);if(next.state==='recovery-required')setRecoveryToken(s.scopeToken);if(next.state==='stale')setNeedRefresh(true);setMessage(t('已读取操作回执，尚未确认新的发布结果。','Action receipt loaded; no new publication result confirmed.'))
    })
  }
  const canStart=!!status?.enabled&&!needRefresh&&(!job||job.state==='cancelled'||job.state==='failed'||job.state==='published')
  return <section className="f2-managed-card f2-bulk-panel" aria-label={t('批量清单准备（候选）','Bulk manifest preparation (candidate)')} data-testid="f2-managed-bulk">
    <div className="f2-managed-actions"><button type="button" onClick={p.onBack}>{t('返回小批量快照','Back to individual snapshots')}</button></div>
    <h2>{p.publishAvailable?t('批量托管索引','Bulk managed index'):t('批量清单准备（候选）','Bulk manifest preparation (candidate)')}</h2>
    <p>{p.publishAvailable?t('在当前授权范围内准备并审阅清单，一次批准暂存后明确发布。原始 Markdown 不变，托管索引仅在原子提交时整体切换。与知识掌握或学习成果无关。','Prepare and review a manifest within the authorized scope, approve staging once, then explicitly publish. Original Markdown is unchanged; the visible managed index switches atomically only on commit. This is not learning or mastery.'):t('这是本机受管索引的候选准备阶段。可以在明确选择后扫描当前授权范围、查看完整暂存清单并一次性批准；当前版本没有发布能力，不会登记、刷新可见快照或计入学习成果。','This is candidate preparation only. Explicitly choose a scope scan, review the full staged manifest and approve once. This version cannot publish, register or refresh visible snapshots, or grant learning results.')}</p>
    <p>{p.publishAvailable?t('离开界面不会取消服务器作业，回来后重新读取。提交前旧索引仍然可见；恢复核对期间可能暂时不能读取。','Leaving does not cancel a server job; return to reload. The old index remains visible before commit; reads may be unavailable during recovery.'):t('离开界面不代表取消；回来可重新读取作业。原始 Markdown 和现有可见受管索引保持不变。','Leaving this view does not cancel the server job. Return to reload it. Original Markdown and existing visible managed indexes stay unchanged.')}</p>
    <p role="status" aria-live="polite">{message}</p>
    <button type="button" disabled={busy} onClick={()=>void load()}>{t('重新读取作业','Reload job')}</button>
    {recoveryOffer&&<button type="button" disabled={busy} onClick={()=>void checkRecovery()}>{t('检查是否存在待核对的发布','Check for interrupted publication')}</button>}
    {canStart&&<section className="f2-managed-card" aria-label={t('选择批量范围','Choose bulk scope')}>
      <h3>{t('准备当前工作区的授权范围','Prepare the authorized scope of this workspace')}</h3>
      <label>{t('操作类型','Operation')}<select value={action} disabled={busy} onChange={e=>setAction(e.target.value==='refresh'?'refresh':'import')}>
        <option value="import">{t('准备未登记原始记录清单','Prepare unregistered source manifest')}</option>
        <option value="refresh">{t('准备现有有效快照刷新清单','Prepare refresh manifest for active snapshots')}</option>
      </select></label>
      <p>{t('只有点击“开始准备清单”才扫描。上限12.5万目录项、8 GiB原始读取、2 GiB暂存、300秒；受权限、源变化和实际资源限制。','Scanning begins only after Start preparation. Bounds: 125k directory entries, 8 GiB source reads, 2 GiB staging, 300 seconds; subject to permission, source changes and resources.')}</p>
      <button type="button" disabled={busy} onClick={()=>void start()}>{t('开始准备清单','Start manifest preparation')}</button>
    </section>}
    {job&&<section className="f2-managed-card" aria-label={t('当前候选作业','Current candidate job')}>
      <h3>{publicationConfirmed?t('已发布到当前托管索引','Published to current managed index'):t(...stateText[job.state])}</h3>
      <p>{job.action==='import'?t('登记候选','Registration candidate'):t('刷新候选','Refresh candidate')} · {t('作业','Job')} {job.jobId.slice(0,8)}</p>
      <dl className="f2-bulk-counts">
        <div><dt>{t('已枚举目录项','Directory entries visited')}</dt><dd>{job.entries}</dd></div><div><dt>{t('已扫描记录','Records scanned')}</dt><dd>{job.scanned}</dd></div>
        <div><dt>{publicationConfirmed?t('本次已发布清单','Published manifest items'):t('已选入清单（非已导入）','Selected for manifest (not imported)')}</dt><dd>{job.selected}</dd></div>
        <div><dt>{t('已跳过','Skipped')}</dt><dd>{job.skipped}</dd></div>
        <div><dt>{t('已核对暂存项','Verified staged items')}</dt><dd>{job.verified}</dd></div>
        <div><dt>{t('原始读取字节','Source bytes read')}</dt><dd>{bytes(job.sourceBytes)}</dd></div>
        <div><dt>{t('候选暂存字节','Candidate staged bytes')}</dt><dd>{bytes(job.stageBytes)}</dd></div>
      </dl>
      {job.state==='capturing'&&<p>{t('正在准备，尚无最终清单或发布结果。','Preparing; no final manifest or published result yet.')}</p>}
      {job.state==='preview-ready'&&<p>{t('请查看已冻结的完整清单。批准仅允许核对并保留这一候选，不发布或修改现有快照。','Review the frozen full manifest. Approval authorizes verification and retention of this candidate, not publishing or modifying existing snapshots.')}</p>}
      {job.state==='verifying'&&<p>{t('一次批准已接受；正在核对同一暂存清单，不需要重复批准。','One approval accepted. Verifying the same staged manifest; no further approval is needed.')}</p>}
      {job.state==='approved-paused'&&<p>{t('可明确恢复同一份已批准清单的核对，不会自动重新扫描或重新批准。','Explicitly resume verification of this exact approved manifest. No automatic recapture or reapproval.')}</p>}
      {job.state==='approved-staged'&&<p>{p.publishAvailable&&job.promotionAvailable?t('已批准并暂存，等待你明确发布。提交成功前不会修改现有可见托管快照。','Approved and staged; awaiting your explicit publication. Visible snapshots do not change before successful commit.'):t('已批准并暂存，尚未发布。没有登记或刷新可见快照；此候选阶段没有发布入口。','Approved and staged, not published. No visible snapshot registered or refreshed; this candidate phase has no publish action.')}</p>}
      {job.state==='publishing'&&<p>{t('正在准备或提交新一代索引。此时尚未确认发布结果。','Preparing or committing the new index generation; publication is not yet confirmed.')}</p>}
      {job.state==='publish-paused'&&<p>{t('可以明确恢复同一发布作业，不重新扫描或批准。','You can explicitly resume this same publication without recapture or reapproval.')}</p>}
      {job.state==='recovery-required'&&<p role="alert">{t('检测到未完成的发布恢复核对。当前不能确认索引状态；不要重复发布或启动新作业。','Publication recovery verification is required. The current index cannot be confirmed; do not publish again or start a new job.')}</p>}
      {job.state==='published'&&<p>{publicationConfirmed?t('已核对当前索引的新一代标识、修订版本和发布回执。返回单项快照即可重新读取。','Verified the current index generation, revision, and publication receipt. Return to individual snapshots for fresh data.'):t('历史回执不表示当前索引仍对应此次发布。','A historical receipt does not mean this publication is still the current index.')}</p>}
      {job.publicationProcessed!==undefined&&job.publicationTotal!==undefined&&<p>{t('发布准备进度（非已发布数量）','Publication preparation progress (not published count)')} {job.publicationProcessed}/{job.publicationTotal}</p>}
      {job.state==='published'&&job.publicationReceiptId&&<details><summary>{t('发布回执','Publication receipt')}</summary><p>{t('发布修订版本','Published revision')} {job.publishedRevision} · {job.publishedGeneration}</p><code>{job.publicationReceiptId}</code></details>}
      {bulkTerminal(job.state)&&<p>{needRefresh?t('未发布可见变化。请先重新读取当前状态。','No visible changes published. Reload current status first.'):job.state==='stale'?t('候选已失效，未发布变化。请明确取消旧候选，再准备新清单。','Candidate is stale. Nothing was published. Explicitly cancel it before preparing a new manifest.'):t('未发布任何可见快照变更。可以重新发起新的明确准备操作。','No visible snapshot changes published. You may explicitly start a new preparation.')}</p>}
      {job.manifestDigest&&<details><summary>{t('清单校验信息','Manifest verification information')}</summary><code>{job.manifestDigest}</code>
        {job.approvalReceiptId&&<p>{t('暂存批准回执','Staging approval receipt')} · {job.approvalReceiptId.slice(0,8)}</p>}</details>}
      <div className="f2-managed-actions">
        {job.manifestDigest&&['preview-ready','verifying','approved-paused','approved-staged'].includes(job.state)&&
          <button type="button" disabled={busy} onClick={()=>void manifestPage(null)}>{t('查看暂存清单','Review staged manifest')}</button>}
        {job.state==='approved-paused'&&<button type="button" disabled={busy} onClick={()=>void control('resume')}>{t('恢复同一清单核对','Resume this manifest verification')}</button>}
        {job.state==='approved-staged'&&p.publishAvailable&&job.promotionAvailable&&<button type="button" disabled={busy||needRefresh} onClick={()=>void control('publish')}>{t('发布已批准清单','Publish approved manifest')}</button>}
        {job.state==='publish-paused'&&p.publishAvailable&&<button type="button" disabled={busy||needRefresh} onClick={()=>void control('resume')}>{t('恢复同一发布作业','Resume this publication')}</button>}
        {job.state==='recovery-required'&&job.recoveryAvailable===true&&recoveryToken&&<button type="button" disabled={busy} onClick={()=>void recover()}>{t('恢复核对同一发布','Recover this exact publication')}</button>}
        {status&&bulkCancelAvailable(job)&&<button type="button" disabled={busy||needRefresh} onClick={()=>void control('cancel')}>{t('取消候选作业','Cancel candidate job')}</button>}
      </div>
      {manifest&&<section className="f2-managed-card" aria-label={t('待核对清单页','Manifest review page')}>
        <h4>{t('完整清单范围','Full manifest scope')} · {job.selected} {t('项','items')}</h4>
        <p>{t('现在显示一页；批准针对同一完整清单，不仅是当前页。以下 ID 仅为候选暂存标识。','One page is visible; approval covers the same complete manifest, not only this page. IDs below are candidate staging identifiers only.')}</p>
        {!manifest.items.length?<p>{t('当前页没有可展示的项。','No items on this page.')}</p>:<ul>{manifest.items.map(row=>{
          const title=row.title+(manifest.items.some(x=>x.sourceNoteId!==row.sourceNoteId&&x.title===row.title)?'（'+row.sourceNoteId.slice(0,8)+'）':'')
          return <li key={row.sourceNoteId}>{title} · {t('版本','Version')} {row.version.slice(0,12)} · {t('候选','Candidate')} {row.managedId.slice(0,8)}</li>
        })}</ul>}
        {manifest.nextCursor&&<button type="button" disabled={busy} onClick={()=>void manifestPage(manifest.nextCursor)}>{t('下一页清单','Next manifest page')}</button>}
        {job.state==='preview-ready'&&<button type="button" disabled={busy} onClick={()=>void control('approve')}>{t('批准完整清单，仅暂存核对','Approve entire manifest for staging only')}</button>}
      </section>}
    </section>}
  </section>
}
