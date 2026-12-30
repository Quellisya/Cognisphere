import {useEffect,useState} from 'react'
import {exactText,metricText,readGrowthReport,readGrowthWallet,readWalletEvents,rewardLabels,timeLabel,type E7Access,type E7ReportPeriod,type E7ReportView,type E7SourceSummary,type E7Wallet,type E7EventPage,type E7RewardKind} from './E7GrowthClient'
import {E7GrowthPlayback,eventKey,eventName,type E7GrowthActions} from './E7GrowthPlayback'
import './e7-growth.css'
import './e7-growth-dashboard.css'
import {displayAmount,exactAudit,ContributionBars} from './E7GrowthVisuals'
export type E7ReportProps={access:E7Access;scopeId?:string;scopeName?:string;revision?:number;galaxyNames?:Record<string,string>} & E7GrowthActions
const periods:Record<E7ReportPeriod,string>={week:'周报',month:'月报',year:'年报'}
export function SourceSummary({summary,title='实际来源'}:{summary:E7SourceSummary|null;title?:string}){
 return <section className="e7-card"><h4>{title}</h4>{summary?<><p>合格新增来源 <strong>{summary.eligibleNew}</strong> · 合格历史来源 {summary.eligibleHistorical} · 工作区待核对来源 {summary.pendingCount}</p>
  <ContributionBars summary={summary}/>
  <details className="e7-audit"><summary>原始贡献单位与来源依据</summary><ul className="e7-event-list">{(Object.keys(rewardLabels) as E7RewardKind[]).map(k=><li key={k}>{rewardLabels[k]}：{summary.byKind[k].count} 项 · 原始单位 {exactAudit(summary.byKind[k].rawExact)}<small>{summary.byKind[k].basis}</small></li>)}</ul></details>
  {summary.pending.length>0&&<details><summary>待核对证据（不计为新成果或奖励）</summary><ul className="e7-event-list">{summary.pending.slice(0,20).map((x,i)=><li key={(x.sourceEventId??'pending')+'|'+i}>{x.reason}<small>{x.sourceEventId?'来源 '+x.sourceEventId:'尚缺实际来源标识'}</small></li>)}</ul></details>}
 </>:<p className="e7-muted">实际结算时区或来源记录尚未准备。</p>}</section>
}
export function E7GrowthReports(props:E7ReportProps){
 const {access,scopeId='universe',scopeName,revision,galaxyNames={}}=props
 return <Reports key={JSON.stringify([access.path,access.workspaceId,access.profileInstanceId,scopeId])} {...props} access={access} scopeId={scopeId} scopeName={scopeName} revision={revision} galaxyNames={galaxyNames}/>
}
function Reports({access,scopeId='universe',scopeName,revision,galaxyNames={},...actions}:E7ReportProps){
 const [period,setPeriod]=useState<E7ReportPeriod>('week'),[anchor,setAnchor]=useState(''),[report,setReport]=useState<E7ReportView>(),[error,setError]=useState(''),[loading,setLoading]=useState(true),[reload,setReload]=useState(0)
 const [wallet,setWallet]=useState<E7Wallet>(),[walletError,setWalletError]=useState(''),[page,setPage]=useState<E7EventPage>(),[historyOpen,setHistoryOpen]=useState(false),[historyLoading,setHistoryLoading]=useState(false)
 useEffect(()=>{const ctrl=new AbortController();setReport(undefined);setLoading(true);setError('')
  void readGrowthReport({...access,signal:ctrl.signal},scopeId,period,anchor||undefined).then(x=>{if(!ctrl.signal.aborted)setReport(x)}).catch(e=>{if(!ctrl.signal.aborted)setError(e instanceof Error?e.message:'报告读取失败')}).finally(()=>{if(!ctrl.signal.aborted)setLoading(false)})
  return()=>ctrl.abort()
 },[access.path,access.token,access.workspaceId,access.profileInstanceId,scopeId,period,anchor,revision,reload])
 useEffect(()=>{const ctrl=new AbortController();setWallet(undefined);setWalletError('');setPage(undefined)
  if(!historyOpen)return()=>ctrl.abort()
  setHistoryLoading(true)
  void Promise.all([readGrowthWallet({...access,signal:ctrl.signal}),readWalletEvents({...access,signal:ctrl.signal})]).then(([w,p])=>{if(!ctrl.signal.aborted){setWallet(w);setPage(p)}}).catch(e=>{if(!ctrl.signal.aborted)setWalletError(e instanceof Error?e.message:'钱包读取失败')}).finally(()=>{if(!ctrl.signal.aborted)setHistoryLoading(false)})
  return()=>ctrl.abort()
 },[access.path,access.token,access.workspaceId,access.profileInstanceId,historyOpen,revision,reload])
 async function more(){if(!page||page.nextOffset===null||historyLoading)return;setHistoryLoading(true);setWalletError('');try{const p=await readWalletEvents(access,page.nextOffset);setPage(old=>old?{...p,results:[...old.results,...p.results.filter(e=>!old.results.some(x=>x.id===e.id))]}:p)}catch(e){setWalletError(e instanceof Error?e.message:'账目读取失败')}finally{setHistoryLoading(false)}}
 return <section className="e7-reports" data-testid="e7-growth-reports"><div className="e7-head"><div><h3>本期概览</h3><p className="e7-muted">{scopeName??(scopeId==='universe'?'全宇宙':'实际选定范围')} · 按真实证据追溯；不显示原始笔记、答案或私人附件。</p></div><button type="button" className="e7-text-button" onClick={()=>setReload(n=>n+1)}>重新读取报告</button></div>
 <div className="e7-report-toolbar"><nav className="e7-tabs" aria-label="报告周期">{(Object.keys(periods) as E7ReportPeriod[]).map(p=><button key={p} type="button" aria-pressed={p===period} onClick={()=>setPeriod(p)}>{periods[p]}</button>)}</nav>
 <label>报告所在日期（留空为当前）<input type="date" value={anchor} onChange={e=>setAnchor(e.target.value)}/></label></div>
 {loading?<p role="status">正在读取实际结算周期…</p>:error?<p role="alert">{error}</p>:report?.status==='pending'?<p role="status">尚未配置结算时区，报告暂不可计算，不是零成果。</p>:report&&<>
  <p>{report.start} 至 {report.endExclusive}（结束日不含） · {report.timezone}</p>
  <div className="e7-dash-hero">
  <section className="e7-card"><h3>{periods[period]}成长成果</h3><div className="e7-dash-number">{report.sourceSummary?.eligibleNew??'待记录'} <small>项合格新增来源</small></div><p className="e7-muted">所选范围内实际记录；不代表学习时长。</p></section>
  <section className="e7-card"><h3>全宇宙成长积分</h3><dl className="e7-values"><div><dt>本期已结算积分</dt><dd data-testid="e7-settled-dp">{displayAmount(report.settledDp,'待结算')}</dd></div><div><dt>当前周预计积分</dt><dd data-testid="e7-estimated-dp">{displayAmount(report.estimatedCurrentWeekDp,'不在本期或待估')}</dd></div></dl><p className="e7-muted">预计积分尚未累计，成长积分不可消费。</p></section></div>
  <details className="e7-audit"><summary>精确积分与周期口径</summary><p>已结算 DP {exactAudit(report.settledDp)}；当前周预估 DP {exactAudit(report.estimatedCurrentWeekDp)}；已结算周累计 LDP {exactAudit(report.weeklyLdp)}；历史折算初始 LDP {exactAudit(report.initialLdp)}。</p><p>{typeof report.definition==='string'?report.definition:'DP/LDP 仅按已批准的原 dp-v1 结算周，范围筛选只作用于实际学习来源。'} 积分不可消费。</p></details>
  <SourceSummary summary={report.sourceSummary} title="所选范围、本周期真实贡献"/>
  <details><summary>实际已结算周与纠错修订 · {report.settledWeeks.length}</summary>
   {report.settledWeeks.length?report.settledWeeks.map((w,i)=><WeekRow key={String(w.start??w.week??i)} row={w}/>):<p>此周期没有已结算周。当前周预估不计入 LDP。</p>}
  </details>
  <details><summary>周期真实事件（最多实际返回条数） · {report.events.length}</summary>
   <ul className="e7-event-list">{report.events.map(e=><li key={eventKey(e)}><strong>{eventName(e)}</strong> · {timeLabel(e.at)}{typeof e.detail==='string'&&<p>{e.detail}</p>}
    {e.receiptIds&&e.receiptIds.length>0&&<small>实际回执 {e.receiptIds.join('、')}</small>}
    {e.knowledgeId&&e.taskId&&actions.onOpenVerification&&<button type="button" className="e7-text-button" onClick={()=>actions.onOpenVerification?.({knowledgeId:e.knowledgeId!,taskId:e.taskId!,...(e.plotId?{plotId:e.plotId}:{}),...(e.criterionIndex!=null?{criterionIndex:e.criterionIndex}:{})})}>查看核验证据</button>}
    {e.planetId&&e.plotId&&actions.onLocate&&<button type="button" className="e7-text-button" onClick={()=>actions.onLocate?.({planetId:e.planetId!,plotId:e.plotId!})}>定位建筑</button>}
   </li>)}</ul>
   {!report.events.length&&<p>本期没有可显示的实际成长事件。</p>}
  </details>
  <E7GrowthPlayback events={report.events} actions={actions}/>
 </>}
 <details open={historyOpen} onToggle={e=>setHistoryOpen(e.currentTarget.open)}><summary>全宇宙统一资源账本 · 来源、兑换与核心历史</summary>
  {historyLoading&&!wallet&&<p role="status">正在读取实际账本…</p>}{walletError&&<p role="alert">{walletError}</p>}
  {wallet&&<><p className="e7-muted">余额与历史账目不按当前报告日期切割。消费目的地来自实际放置记录，不从贡献星系推断。</p><dl className="e7-values"><div><dt>实际余额</dt><dd>{exactText(wallet.balance,'待配置')}</dd></div><div><dt>累计实际收入</dt><dd>{exactText(wallet.issued,'待配置')}</dd></div><div><dt>已消费资源</dt><dd>{exactText(wallet.spent,'待配置')}</dd></div><div><dt>已转换能量</dt><dd>{exactText(wallet.energyConverted,'待配置')}</dd></div></dl>
   <h4>按星系的贡献来源（不代表消费目的地）</h4>
   {wallet.galaxyContributions.length?<table className="e7-table"><thead><tr><th>贡献星系</th><th>即时资源</th><th>转换到账</th><th>有限能量</th><th>历史证据数</th></tr></thead><tbody>{wallet.galaxyContributions.map(g=><tr key={g.galaxyId??'unassigned'}><th>{g.galaxyId?galaxyNames[g.galaxyId]??g.galaxyId:'未归属历史来源'}</th><td>{exactText(g.immediate)}</td><td>{exactText(g.convertedIncome)}</td><td>{exactText(g.energyIssued)}</td><td>{g.historicalUnits}</td></tr>)}</tbody></table>:<p>尚无实际分星系账目。</p>}
   {wallet.pendingCorrections.length>0&&<p className="e7-risk">有 {wallet.pendingCorrections.length} 项能量纠错待处理；已到账与历史外观不抹除。</p>}
   <h4>实际钱包事件</h4>{page&&<><ul className="e7-event-list">{page.results.map(e=><li key={e.id}><strong>{eventName(e)}</strong> · {timeLabel(e.at)}{e.resourceIncome!=null&&<p>实际到账 {exactText(e.resourceIncome)}</p>}{e.convertedEnergy!=null&&<p>实际转换 {metricText(e.convertedEnergy)} 能量</p>}{e.cost!=null&&<p>实际消耗 {metricText(e.cost)} 资源</p>}{e.targetId!=null&&<p>实际放置目标 {String(e.targetId)}</p>}{e.galaxyId&&<p>贡献来源 {galaxyNames[e.galaxyId]??e.galaxyId}</p>}<small>记录 {e.id}</small>{e.receiptIds?.length&&<small>核验回执 {e.receiptIds.join('、')}</small>}</li>)}</ul>{page.nextOffset!==null&&<button type="button" disabled={historyLoading} onClick={()=>void more()}>加载更多账目</button>}<E7GrowthPlayback events={page.results.filter(e=>['core-stage','mint','convert','historical-mint'].includes(e.kind))} actions={actions}/></>}
  </>}
 </details>
 </section>
}
function WeekRow({row}:{row:Record<string,unknown>}){
 const corrections=Array.isArray(row.corrections)?row.corrections.filter(x=>x&&typeof x==='object') as Record<string,unknown>[]:[]
 const prior=Array.isArray(row.priorRevisions)?row.priorRevisions as Record<string,unknown>[]:Array.isArray(row.history)?row.history as Record<string,unknown>[]:[]
 return <article className="e7-card"><strong>{String(row.start??row.week??'已结算周')} · 修订 {String(row.revision??'未记录')}</strong><p>实际周 DP {typeof row.dp==='number'&&Number.isFinite(row.dp)?String(row.dp):exactText(row.dp,'尚未记录')}</p>
  {corrections.map((c,i)=><p key={i} className="e7-risk">实际纠错 {typeof c.reason==='string'?c.reason:'已记录修订'}{c.original?' · 来源 '+String(c.original):''}</p>)}
  {prior.length>0&&<details><summary>历史修订版本（不重复累计）</summary>{prior.map((p,i)=><p key={i}>修订 {String(p.revision??'未记录')} · DP {typeof p.dp==='number'?p.dp:exactText(p.dp,'待定')}</p>)}</details>}
 </article>
}
