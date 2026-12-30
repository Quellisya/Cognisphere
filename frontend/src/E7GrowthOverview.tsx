import {useEffect,useRef,useState} from 'react'
import {useText} from './Display'
import {exactText,timeLabel,readGrowthOverview,readGrowthWallet,readGrowthRules,settleGrowthWallet,readGrowthReport,townLabel,
 type E7Access,type E7GrowthView,type E7Wallet,type E7RulesView,type E7ReportView,type E7KnowledgeGrowth,type E7Town,type E7Metrics,type E7Exact} from './E7GrowthClient'
import {E7RuleEditor} from './E7RuleEditor'
import {E7DecorationPanel} from './E7DecorationPanel'
import {E7GrowthPlayback,type E7GrowthActions} from './E7GrowthPlayback'
import {E7GrowthReports} from './E7GrowthReports'
import './e7-growth.css'
import './e7-growth-dashboard.css'
import './e7-core-overview.css'
import {displayAmount,exactAudit,GrowthBar,ContributionBars,subtractAmounts} from './E7GrowthVisuals'
export type E7GrowthOverviewProps={access:E7Access;scopeId?:string;scopeName?:string;revision?:number;compact?:boolean;externalCivilizationSummary?:boolean;settleOnOpen?:boolean;galaxyNames?:Record<string,string>;onOpenReport?:(origin:HTMLElement)=>void;onChanged?:()=>void}&E7GrowthActions
const label=(value:unknown)=>displayAmount(value)
function Value({name,value,unit='',testId}:{name:string;value:unknown;unit?:string;testId?:string}){return <div><dt>{name}</dt><dd data-testid={testId}>{label(value)}{value!=null&&label(value)!=='待配置或待记录'?unit:''}</dd></div>}
function addExact(a:E7Exact,b:E7Exact):E7Exact{let n=BigInt(a.numerator)*BigInt(b.denominator)+BigInt(b.numerator)*BigInt(a.denominator),d=BigInt(a.denominator)*BigInt(b.denominator),x=n<0n?-n:n,y=d;while(y){const t=x%y;x=y;y=t}if(x){n/=x;d/=x}return {numerator:String(n),denominator:String(d)}}
const scoreLabel=(v:unknown)=>v==null?'待配置或待核验':displayAmount(v)+'%'
const periodCount=(report:E7ReportView|undefined)=>report?.status==='recorded'?report.sourceSummary?.eligibleNew:undefined
function BuildingCounts({metrics:m}:{metrics:E7Metrics}){return <dl className="e7-values"><Value name="实际收录知识" value={m.collected}/><Value name="待建" value={m.pendingBuildings}/><Value name="建设中" value={m.constructionBuildings}/><Value name="已建" value={m.completedBuildings}/><Value name="已升级" value={m.upgradedBuildings}/><Value name="实际街区" value={m.districtCount}/></dl>}
function TownProgress({town,scopeName}:{town:E7Town;scopeName:string}){
 const missing=town.remaining.filter(r=>r.status!=='met')
 return <section className="e7-card" data-testid="e7-town-progress"><h3>{scopeName} · 文明下一阶段</h3>
  {town.currentStage?<p>当前批准阶段 <strong>{town.currentStage.label}</strong> {town.nextStage?<>→ {town.nextStage.label}</>:' · 已达最高批准阶段'}</p>:<p>{town.reason??'当前阶段尚未有足够正式建设证据。'}</p>}
  {town.nextStage&&<>{missing.length>0?<ul className="e7-event-list">{missing.slice(0,4).map(r=><li key={r.metric}><GrowthBar label={townLabel[r.metric]} value={r.current} target={r.required}/>尚差 {label(r.remaining)}{r.nextAction&&<small>{r.nextAction}</small>}</li>)}</ul>:<p>等待真实状态记录。</p>}
   <details><summary>全部已批准条件</summary><table className="e7-table"><thead><tr><th>条件</th><th>当前</th><th>门槛</th><th>差额</th></tr></thead><tbody>{town.remaining.map(r=><tr key={r.metric}><th>{townLabel[r.metric]}</th><td>{exactAudit(r.current)}</td><td>{exactAudit(r.required)}</td><td>{exactAudit(r.remaining)}</td></tr>)}</tbody></table></details>
  </>}
 </section>
}
function Verification({row,actions}:{row:E7KnowledgeGrowth;actions:E7GrowthActions}){
 const t=useText()
 return <div className="e7-actions">{actions.onOpenVerification&&<button type="button" className="e7-primary" onClick={()=>actions.onOpenVerification?.({knowledgeId:row.knowledgeId,plotId:row.plotId,noteId:row.noteId,...(row.nextVerification??{})})}>{t("开始核验")}</button>}
  {row.nextReviewUnitId&&actions.onOpenReview&&<button type="button" onClick={()=>actions.onOpenReview?.({reviewUnitId:row.nextReviewUnitId!,knowledgeId:row.knowledgeId})}>复习实际知识点</button>}
  {actions.onLocate&&<button type="button" className="e7-text-button" onClick={()=>actions.onLocate?.({planetId:row.planetId,plotId:row.plotId,knowledgeId:row.knowledgeId})}>在星图定位</button>}</div>
}
const stageNames=['待建','建设中','主体已建','继续升级','阶段 4']
const overdue=(row:E7KnowledgeGrowth)=>typeof row.review?.overdue==='number'?row.review.overdue:0
const due=(row:E7KnowledgeGrowth)=>typeof row.review?.due==='number'?row.review.due:0
function KnowledgeBoard({rows,actions}:{rows:E7KnowledgeGrowth[];actions:E7GrowthActions}){
 const [limit,setLimit]=useState(5),order=[...rows].sort((a,b)=>overdue(b)-overdue(a)||due(b)-due(a)||a.stage-b.stage||a.title.localeCompare(b.title,'zh-CN'))
 const first=order.find(r=>r.currentState==='pending'||r.stage===1||r.nextVerification||r.currentState==='source-missing')
 return <section className="e7-card" data-testid="e7-knowledge-growth"><h3>成长与复习看板</h3>
  {first&&<div className="e7-next"><strong>下一步：{first.title}</strong><p>{first.currentState==='source-missing'?'实际证据已缺失，保留历史成果，需提交补证。':first.stage===0?'独立核验通过后才解锁建设。':first.nextVerification?'继续补齐真实核验缺口。':'当前建设取已批准规则与有效证据，未确认的门槛不会自动计算。'}</p><Verification row={first} actions={actions}/></div>}
  {order.length?<ul className="e7-event-list e7-knowledge-list">{order.slice(0,limit).map(k=><li key={k.knowledgeId}><div className="e7-head"><strong>{k.title}</strong><span>{stageNames[k.stage]??'实际阶段'}</span></div><GrowthBar label="繁荣指数" value={k.prosperity.value} unit="%"/><small>正式掌握 {scoreLabel(k.mastery)}</small><small>实践 {k.practiceCount} · 有效保持 {k.retentionCount} · 正式关系 {k.confirmedRelationCount}</small>
   {k.historicalStage>k.stage&&<p className="e7-risk">保留历史阶段 {k.historicalStage}；当前状态需要复核或补证，不删除历史成果。</p>}
   {k.nextReviewUnitId&&actions.onOpenReview&&<button type="button" className={'e7-text-button'+(due(k)>0?' e7-risk':'')} onClick={()=>actions.onOpenReview?.({reviewUnitId:k.nextReviewUnitId!,knowledgeId:k.knowledgeId})}>{overdue(k)>0?'逾期 '+overdue(k)+' 项 · 继续复习':due(k)>0?'到期 '+due(k)+' 项 · 继续复习':'查看下次复习 '+timeLabel(k.review?.nextDueAt)}</button>}
   {k!==first&&k.nextVerification&&actions.onOpenVerification&&<button type="button" className="e7-text-button" onClick={()=>actions.onOpenVerification?.({knowledgeId:k.knowledgeId,plotId:k.plotId,noteId:k.noteId,...k.nextVerification!})}>核验缺口</button>}
  </li>)}</ul>:<p>当前没有真实知识地块。</p>}{order.length>limit&&<button type="button" className="e7-text-button" onClick={()=>setLimit(n=>n+10)}>继续查看知识 · {Math.min(limit,order.length)}/{order.length}</button>}{limit>5&&<button type="button" className="e7-text-button" onClick={()=>setLimit(5)}>收起知识列表</button>}
  <p className="e7-muted">繁荣是另外的观察指标，不增加正式掌握分；普通遗忘只提示复习风险，不擦除历史建设。</p>
 </section>
}
export function E7GrowthOverview(props:E7GrowthOverviewProps){return <ScopedGrowth key={JSON.stringify([props.access.path,props.access.workspaceId,props.access.profileInstanceId,props.scopeId])} {...props}/>}
function ScopedGrowth({access,scopeId='universe',scopeName,revision,compact=false,externalCivilizationSummary=false,settleOnOpen=true,galaxyNames,onOpenReport,onChanged,...actions}:E7GrowthOverviewProps){
 const [view,setView]=useState<E7GrowthView>(),[wallet,setWallet]=useState<E7Wallet>(),[report,setReport]=useState<E7ReportView>(),[rules,setRules]=useState<E7RulesView>(),[error,setError]=useState(''),[walletError,setWalletError]=useState(''),[ruleError,setRuleError]=useState(''),[loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[reload,setReload]=useState(0),[tab,setTab]=useState<'rules'|'decoration'|'reports'>('rules'),[dialogOpen,setDialogOpen]=useState(false)
 const dialog=useRef<HTMLDialogElement>(null),settled=useRef(false),name=scopeName??(scopeId==='universe'?'全宇宙':'实际范围')
 useEffect(()=>{const ctrl=new AbortController();setLoading(true);setError('');setWalletError('');const a={...access,signal:ctrl.signal}
  void Promise.allSettled([readGrowthOverview(a,scopeId),readGrowthWallet(a),readGrowthReport(a,scopeId,'week')]).then(async ([v,w,r])=>{
   if(ctrl.signal.aborted)return
   if(v.status==='fulfilled')setView(v.value);else{setView(undefined);setError(v.reason instanceof Error?v.reason.message:'文明数据读取失败。')}
   if(r.status==='fulfilled')setReport(r.value);else setReport(undefined)
   if(w.status==='fulfilled'){setWallet(w.value);if(v.status==='fulfilled'&&w.value.status==='ready'&&w.value.ruleVersion===v.value.rule?.version&&settleOnOpen&&!settled.current){
    settled.current=true;try{const value=await settleGrowthWallet({...a,workspaceId:w.value.workspaceId,profileInstanceId:w.value.profileInstanceId});if(!ctrl.signal.aborted)setWallet(value)}catch(e){if(!ctrl.signal.aborted)setWalletError(e instanceof Error?e.message:'自动核对到账未完成；可重新结算。')}
   }}else{setWallet(undefined);setWalletError(w.reason instanceof Error?w.reason.message:'资源账本读取失败。')}
   if(!ctrl.signal.aborted)setLoading(false)
  })
  return()=>ctrl.abort()
 },[access.path,access.token,access.workspaceId,access.profileInstanceId,scopeId,revision,reload,settleOnOpen])
 useEffect(()=>{const change=()=>setReload(n=>n+1);window.addEventListener('memory-change',change);return()=>window.removeEventListener('memory-change',change)},[])
 useEffect(()=>{if(!dialogOpen||tab!=='rules')return;const ctrl=new AbortController();setRules(undefined);setRuleError('')
  void readGrowthRules({...access,signal:ctrl.signal}).then(v=>{if(!ctrl.signal.aborted)setRules(v)}).catch(e=>{if(!ctrl.signal.aborted)setRuleError(e instanceof Error?e.message:'实际规则读取失败。')});return()=>ctrl.abort()
 },[dialogOpen,tab,access.path,access.token,access.workspaceId,access.profileInstanceId,reload])
 const pinned={...access,workspaceId:view?.workspaceId??wallet?.workspaceId??access.workspaceId,profileInstanceId:view?view.profileInstanceId:wallet?wallet.profileInstanceId:access.profileInstanceId}
 function changed(w?:E7Wallet){if(w)setWallet(w);onChanged?.();window.dispatchEvent(new Event('memory-change'))}
 function applyRules(v:E7RulesView){setRules(v);settled.current=false;changed()}
 async function settle(){if(!wallet||wallet.status!=='ready'||busy)return;setBusy(true);setWalletError('');try{setWallet(await settleGrowthWallet(pinned));onChanged?.()}catch(e){setWalletError(e instanceof Error?e.message:'实际结算未完成。')}finally{setBusy(false)}}
 function open(t:'rules'|'decoration'|'reports'){setTab(t);setDialogOpen(true);dialog.current?.showModal()}
 function verifyTarget(target:Parameters<NonNullable<E7GrowthActions['onOpenVerification']>>[0]){dialog.current?.close();actions.onOpenVerification?.(target)}
 const m=view?.metrics,w=wallet,rule=view?.rule,walletReady=w?.status==='ready'&&w.ruleVersion===rule?.version,historyLdp=w?.initialLdp,totalLdp=w&&historyLdp?addExact(w.weeklyLdp,historyLdp):w?.weeklyLdp
 const recent=periodCount(report)
 const core=walletReady?w?.core:undefined
 const coreStage=core?.currentStage
 const nextCoreStage=core?.nextStage
 const coreThreshold=coreStage&&nextCoreStage?subtractAmounts(nextCoreStage.minLdp,coreStage.minLdp):undefined
 const coreProgress=coreThreshold&&core?.remainingLdp?subtractAmounts(coreThreshold,core.remainingLdp):undefined
 const stageProgress=<>
  {nextCoreStage?<p>下一阶段 {nextCoreStage.label} · 尚差 {displayAmount(core?.remainingLdp,'待记录')} 成长积分</p>:coreStage?<p>已达批准最高阶段</p>:null}
  {coreProgress&&<GrowthBar label="核心升阶进度（本阶段）" value={coreProgress} target={coreThreshold}/>}
  {w?.historicalStage!=null&&coreStage&&w.historicalStage>coreStage.stageId&&<p className="e7-risk">历史核心阶段 {w.historicalStage} 已保留；待复核恢复，不追回已到账资源或外观。</p>}
 </>
 const reportButton=<button type="button" className="e7-text-button" onClick={e=>onOpenReport?onOpenReport(e.currentTarget):open('reports')}>成果与成长报告 ↗</button>
 return <section className={'e7-growth'+(compact?' e7-growth-compact':' e7-core-overview')} data-testid="e7-growth-overview" data-scope-id={scopeId}>
  <div className="e7-head"><div><h2>{compact?'真实成长近况':'成长与资源'}</h2>{compact&&<p className="e7-muted">{name} · 真实成果、正式掌握、积分与资源分别记录。</p>}</div>
   {reportButton}</div>
  {error&&<p role="alert">{error}</p>}
  {loading&&!view&&!w?<p role="status">正在读取实际成果与账目…</p>:<>
   <div className={compact?'e7-dash-hero':'e7-core-metrics'}>
   {!compact&&<section className="e7-card e7-core-stage">
    <h3>当前核心阶段</h3>
    <strong className="e7-core-value">{coreStage?.label??(rule?'等待实际结算':'阶段待批准')}</strong>
    {stageProgress}
   </section>}
   <section className="e7-card e7-balance" data-testid="e7-growth-wallet">
    <h3>可用资源余额（全宇宙）</h3>
    <strong className="e7-amount" data-testid="e7-resource-balance">{walletReady?displayAmount(w?.balance,'尚未结算'):w?.status==='unconfigured'?'规则待确认':'实际账目待同步'}</strong>{walletReady&&rule&&<span> {rule.resourceName}</span>}
    {!compact&&walletReady&&w?.balance&&w.issued&&BigInt(w.issued.numerator)>0n&&<GrowthBar label="可用余额 / 累计实收" value={w.balance} target={w.issued}/>}
    <dl className="e7-values">{compact&&<Value name="累计实收资源" value={walletReady?w?.issued:null}/>}<Value name={'待转化的'+(rule?.energyName??'能量')} value={walletReady?w?.energyStored:null} testId="e7-energy-stored"/><div><dt>转化速度（能量/小时）</dt><dd data-testid="e7-energy-rate">{walletReady?displayAmount(core?.speedPerSecond,'待配置',3600n):'待配置或待记录'}</dd></div></dl>
    {compact&&walletReady&&<><p>核心阶段 <strong>{coreStage?.label??'等待实际结算'}</strong></p>{stageProgress}</>}
    {walletReady&&w?.energyStored&&BigInt(w.energyStored.numerator)===0n&&<p>当前实际能量已耗尽，转化停止。</p>}
    {!compact&&walletReady&&<button type="button" className="e7-text-button" onClick={()=>open('decoration')}>装饰与兑换</button>}
    {walletError&&<p role="alert">{walletError}</p>}
   </section>
   <section className="e7-card e7-core-prosperity">
    <h3>{compact?'近期学习成效':'繁荣与贡献'}</h3>
    <GrowthBar label="当前范围繁荣指数" value={view?.prosperity.value} unit="%" testId="e7-prosperity-chart" valueTestId="e7-prosperity"/>
    {recent===undefined?<p className="e7-muted">本周新增成果待记录</p>:<div className="e7-dash-number">{recent} <small>项本周新增成果</small></div>}
    <dl className="e7-values"><Value name="本周预计成长积分（全宇宙）" value={report?.estimatedCurrentWeekDp} testId="e7-week-dp"/><Value name="累计成长积分（全宇宙）" value={totalLdp} testId="e7-lifetime-ldp"/></dl>
   </section>
   </div>
   {!compact&&view&&<div className="e7-core-actions">
    <TownProgress town={view.town} scopeName={name}/>
    <E7GrowthPlayback events={view.events} actions={actions}/>
   </div>}
   {!compact&&<details className="e7-core-disclosure"><summary>本周贡献构成</summary><ContributionBars summary={report?.sourceSummary}/></details>}
   {view&&<KnowledgeBoard rows={view.knowledge} actions={actions}/>}
   <details className="e7-core-disclosure"><summary>{compact?'资源账本与计算依据':'成长规则与资源账本'}</summary>
    {!compact&&<button type="button" className="e7-text-button" onClick={()=>open('rules')}>查看和编辑成长规则</button>}
    <p className="e7-muted">资源可用于装饰。核心按速率转化有限能量，耗尽即停。成长积分只记录成长，不能消费。</p>
    <p>DP（全宇宙本周预估）{exactAudit(report?.estimatedCurrentWeekDp)}；LDP（全宇宙累计）{exactAudit(totalLdp)}。预估 DP 不纳入累计；已结算周 {exactAudit(w?.weeklyLdp)}，历史折算初始值 {exactAudit(historyLdp)}。</p>
    <p>繁荣原值 {exactAudit(view?.prosperity.value)}%；显示值四舍五入，后台仍使用精确记录。</p>
    {walletReady?<div className="e7-audit">
     <p>余额 {exactAudit(w?.balance)}；累计发放 {exactAudit(w?.issued)}；累计消费 {exactAudit(w?.spent)}；待转化能量 {exactAudit(w?.energyStored)}；每秒速度 {exactAudit(core?.speedPerSecond)}；已转化 {exactAudit(w?.energyConverted)}。</p>
     <p>上次实际结算 {timeLabel(w?.settledAt)}；预计待入账资源 {displayAmount(w?.projectedIncome,'待再次核对')}。核心等级只影响转化速度，同量能量最终产出相同。</p>
     {!compact&&rule&&<details><summary>实际能量批次与产出规则</summary><p>当前批准的新能量每单位最终产出 {exactText(rule.resourcePerEnergy)} {rule.resourceName}。已获得能量保留发放时的实际兑换率。</p>{w?.lots.length?<ul className="e7-event-list">{w.lots.slice(0,20).map(l=><li key={l.lotId}>实际剩余 {exactText(l.remainingEnergy)} / {exactText(l.totalEnergy)} 能量 · 单位最终收益 {exactText(l.resourcePerEnergy)}{l.held?' · 纠错待核对、暂不转化':''}<small>原批准版本 {l.ruleVersion} · {timeLabel(l.earnedAt)}</small></li>)}</ul>:<p>当前无实际发放能量批次。</p>}</details>}
     {(w?.unconfiguredSourceCount??0)>0&&<p className="e7-muted">另有 {w?.unconfiguredSourceCount} 项合格来源未匹配已批准奖励规则。</p>}
     <button type="button" disabled={busy} onClick={()=>void settle()}>核对实际资源到账</button>
    </div>:<p>尚无已确认且匹配当前规则的资源账目。</p>}
   </details>
   {!compact&&view&&m&&<section data-e7-building-detail><details className="e7-core-disclosure"><summary>{externalCivilizationSummary?'建设依据与历史':'实际文明建设'}</summary>
    {!externalCivilizationSummary&&<GrowthBar label="已建主体 / 收录知识" value={m.completedBuildings} target={m.collected}/>}
    <p className="e7-muted">已建与升级按批准阶段及实际证据记录。历史已建 {m.historicalBuildings}；实践 {m.practiceCount} · 有效复习 {m.retentionCount} · 真实确认关系 {m.confirmedRelationCount}。</p>
    <BuildingCounts metrics={m}/>
    {view.settlements.length>0&&<details><summary>实际城镇与街区阶段（{view.settlements.length}）</summary>{view.settlements.map(s=><details key={s.scopeId}><summary>{s.label} · {s.scopeKind==='planet'?'行星':'实际街区'} · {s.town.currentStage?.label??'阶段待配置/待证据'}</summary><TownProgress town={s.town} scopeName={s.label}/><p>实际建设 {label(s.metrics.completedBuildings)} / {s.metrics.collected}；繁荣 {scoreLabel(s.prosperity.value)}</p></details>)}</details>}
   </details></section>}
  </>}
  <dialog ref={dialog} className="e7-dialog" aria-label="成长规则、报告与装饰" onClose={()=>setDialogOpen(false)} data-testid="e7-growth-dialog">
   <div className="e7-head"><h2>认知核心详情</h2><button type="button" onClick={()=>dialog.current?.close()}>关闭</button></div>
   <nav className="e7-tabs"><button aria-pressed={tab==='rules'} onClick={()=>setTab('rules')}>成长规则</button><button aria-pressed={tab==='decoration'} onClick={()=>setTab('decoration')}>装饰与兑换</button><button aria-pressed={tab==='reports'} onClick={()=>setTab('reports')}>成长报告</button></nav>
   {dialogOpen&&(tab==='rules'?(rules?<E7RuleEditor key={rules.revision} access={{...pinned,workspaceId:rules.workspaceId,profileInstanceId:rules.profileInstanceId}} view={rules} onApplied={applyRules}/>:<p role={ruleError?'alert':'status'}>{ruleError||'正在读取实际规则…'}</p>):tab==='decoration'?(w&&view?<E7DecorationPanel access={pinned} wallet={w} knowledge={view.knowledge} onApplied={changed}/>:<p>实际账目与地块尚未取得。</p>):<E7GrowthReports access={pinned} scopeId={scopeId} scopeName={scopeName} galaxyNames={galaxyNames} revision={revision} {...actions} onOpenVerification={actions.onOpenVerification?verifyTarget:undefined}/>)}
  </dialog>
 </section>
}
