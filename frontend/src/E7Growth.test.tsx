import {useState} from 'react'
import {afterEach,expect,test,vi} from 'vitest'
import {act,cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {E7GrowthOverview} from './E7GrowthOverview'
import {E7RuleEditor} from './E7RuleEditor'
import {E7DecorationPanel} from './E7DecorationPanel'
import {E7GrowthReports} from './E7GrowthReports'
import {exactText,readGrowthWallet,rewardBasis,type E7Exact,type E7Wallet,type E7Rule,type E7RulesView,type E7KnowledgeGrowth} from './E7GrowthClient'
const identity={workspaceId:'workspace-real',profileInstanceId:'profile-real'}
const access={path:'synthetic-workspace',token:'session',...identity}
const date='2026-12-26T12:00:00+00:00',q=(numerator:number|string,denominator:number|string=1):E7Exact=>({numerator,denominator})
const coreStages=[{stageId:0,minLdp:q(0),speedPerSecond:q(1),label:'初始核心'},{stageId:1,minLdp:q(5),speedPerSecond:q(2),label:'生长核心'}]
const catalog=[{itemId:'aurora-trim',appearanceKey:'aurora-trim',kind:'style' as const,label:'极光装饰线',price:q(2)},{itemId:'star-beacon',appearanceKey:'star-beacon',kind:'entity' as const,label:'星光信标',price:q(3)}]
const catalogOptions=catalog.map(({kind,label,appearanceKey})=>({kind,label,appearanceKey}))
const rule:E7Rule={version:'rule-real',revision:1,digest:'digest-real',effectiveAt:date,confirmed:true,resourceName:'星尘',energyName:'记忆能量',resourcePerEnergy:q(3,2),includePriorVerified:false,
 rewards:{E:null,M:{basis:'dp-v1-raw',immediatePerUnit:q(1),energyPerUnit:q(2)},R:null,C:null},stages:coreStages,historical:null,unconvertedCorrectionPolicy:null,townStages:null,prosperity:null,catalog}
const zeroProsperity={status:'unconfigured',value:null,exact:null,components:[],reason:'繁荣度尚未确认'}
const configuredProsperity={status:'configured',value:q(25),exact:q(25),components:[{metric:'practiceCount',weight:q(1),scale:q(4),actual:1,normalized:q(1,4)}],reason:null}
const metrics={collected:2,completedBuildings:1,pendingBuildings:1,constructionBuildings:0,historicalBuildings:1,upgradedBuildings:0,districtCount:1,sourceMissingCount:0,practiceCount:1,retentionCount:1,confirmedRelationCount:1,weightedMastery:q(75)}
const knowledge:E7KnowledgeGrowth={knowledgeId:'knowledge-real',plotId:'plot-real',noteId:'note-real',title:'高速缓存',planetId:'planet-real',planetIds:['planet-real'],stage:0,historicalStage:0,currentState:'pending',mastery:null,practiceCount:1,retentionCount:1,confirmedRelationCount:1,practiceReceiptIds:['practice-r'],reviewCycleIds:['cycle-r'],relationIds:['relation-r'],prosperity:zeroProsperity,nextVerification:{taskId:'task-real',criterionIndex:2},nextReviewUnitId:'review-real',review:{knownUnits:1,due:1,overdue:1,nextDueAt:date}}
const growthEvent={id:'event-real',kind:'building-stage',at:date,knowledgeId:knowledge.knowledgeId,plotId:knowledge.plotId,planetId:knowledge.planetId,title:knowledge.title,taskId:'task-real',receiptIds:['evaluation-real'],before:1,after:2,detail:'真实阶段变化'}
const sourceSummary={eligibleNew:1,eligibleHistorical:0,byKind:Object.fromEntries(Object.entries(rewardBasis).map(([k,basis])=>[k,{basis,count:k==='M'?1:0,rawExact:q(k==='M'?1:0)}])),pendingCount:0,pending:[],fingerprint:'real-source-fingerprint'}
const townState={status:'unconfigured',currentStage:null,nextStage:null,remaining:[],reason:'城镇规则尚未批准'}
const townConfigured={status:'in-progress',currentStage:{stageId:0,label:'初始城镇',minimum:{collected:0}},nextStage:{stageId:1,label:'新城镇',minimum:{collected:3}},remaining:[{metric:'collected',required:3,current:2,remaining:1,status:'missing',nextAction:'确认并收录真实知识'},{metric:'completedBuildings',required:2,current:1,remaining:1,status:'missing',nextAction:'完成独立核验'}],reason:null}
const view=(yes:boolean)=>({...identity,scopeId:'universe',asOf:date,rule:yes?rule:null,metrics:{...metrics,completedBuildings:yes?1:null,upgradedBuildings:yes?0:null},knowledge:[{...knowledge,prosperity:yes?configuredProsperity:zeroProsperity}],stageRuleVersion:yes?'e5-real':null,town:yes?townConfigured:townState,prosperity:yes?configuredProsperity:zeroProsperity,settlements:[],sourceSummary,events:yes?[growthEvent]:[]})
const asset={id:'style-owned',itemId:'aurora-trim',kind:'style' as const,appearanceKey:'aurora-trim',acquiredAt:date,ruleVersion:rule.version}
const entity={id:'entity-owned',itemId:'star-beacon',kind:'entity' as const,appearanceKey:'star-beacon',acquiredAt:date,ruleVersion:rule.version}
function wallet(yes:boolean,balance=q(7)):E7Wallet{return {...identity,status:yes?'ready':'unconfigured',revision:yes?4:0,ruleVersion:yes?rule.version:null,asOf:date,settledAt:yes?date:null,balance:yes?balance:null,issued:yes?q(10):null,spent:yes?q(3):null,energyStored:yes?q(0):null,energyConverted:yes?q(2):null,energyIssued:yes?q(2):null,projectedIncome:yes?q(0):null,core:yes?{status:'ready',currentStage:coreStages[1],nextStage:null,remainingLdp:null,speedPerSecond:q(2)}:null,historicalStage:yes?1:null,weeklyLdp:q(5),initialLdp:yes?q(3,2):null,historicalStatus:yes?'ready':'unconfigured',historicalRuleVersion:yes?'rule-previous':null,historicalIssued:yes?q(1):null,lots:[],galaxyContributions:yes?[{galaxyId:'galaxy-real',immediate:q(4),convertedIncome:q(3),energyIssued:q(2),historicalUnits:1}]:[],catalog:yes?catalog:[],assets:[],placements:[],pendingSourcesCount:0,unconfiguredSourceCount:0,pendingCorrections:[]}}
const viewRules=(yes:boolean):E7RulesView=>({...identity,revision:yes?1:0,rule:yes?rule:null,history:yes?[rule]:[],catalogOptions})
const report=(yes:boolean,period='week')=>yes?{...identity,status:'recorded',period,scopeId:'universe',start:'2026-12-21',endExclusive:'2026-12-28',timezone:'Asia/Shanghai',settledDp:q(0),estimatedCurrentWeekDp:q(2),settledWeeks:[{start:'2026-12-21',revision:2,dp:5,corrections:[{reason:'独立纠错',original:'source-proof'}],priorRevisions:[{revision:1,dp:6}]}],sourceSummary,events:[growthEvent],weeklyLdp:q(5),initialLdp:q(3,2),definition:'实际周结算，不切分周贡献。'}:{...identity,status:'pending',period,scopeId:'universe',start:null,endExclusive:null,timezone:null,settledDp:null,estimatedCurrentWeekDp:null,settledWeeks:[],sourceSummary:null,events:[],definition:'尚未确认工作区结算时区'}
type Call={url:string;route:string;method:string;body:Record<string,unknown>;query:URLSearchParams}
function setup(yes:boolean,override?:(c:Call)=>Response|undefined){
 const calls:Call[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL,init?:RequestInit)=>{const url=new URL(String(input),'http://local.test'),call={url:String(input),method:init?.method??'GET',route:url.pathname,query:url.searchParams,body:init?.body?JSON.parse(String(init.body)):{}}
  calls.push(call);expect(new Headers(init?.headers).get('X-Session')).toBe(access.token)
  const custom=override?.(call);if(custom)return custom
  if(call.route.endsWith('/overview'))return Response.json(view(yes))
  if(call.route.endsWith('/economy/settle'))return Response.json(wallet(yes,q(7)))
  if(call.route.endsWith('/economy'))return Response.json(wallet(yes,q(4)))
  if(call.route.endsWith('/rules'))return Response.json(viewRules(yes))
  if(call.route.endsWith('/rules/preview'))return Response.json({...identity,revision:0,previewToken:'rule-preview',rule:{...rule,confirmed:false,effectiveAt:null},impact:{sourceSummary,proposedEntitlements:{previewOnly:true},warning:'预览不入账'}})
  if(call.route.endsWith('/rules/confirm'))return Response.json(viewRules(true))
  if(call.route.endsWith('/reports'))return Response.json(report(yes,call.query.get('period')??'week'))
  if(call.route.endsWith('/events'))return Response.json({...identity,total:1,nextOffset:null,results:[{id:'core-event',kind:'core-stage',at:date,before:0,after:1}]})
  return new Response('Unexpected',{status:500})
 }))
 return calls
}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
test('unapproved growth never invents available resource, stage, or completion; no settle write',async()=>{
 const calls=setup(false);render(<E7GrowthOverview access={access} compact/>)
 await screen.findByText('规则待确认')
 expect(screen.getByTestId('e7-resource-balance').textContent).toBe('规则待确认')
 expect(screen.getByTestId('e7-energy-stored').textContent).toContain('待配置')
 expect(screen.getByTestId('e7-prosperity').textContent).toContain('待配置')
 expect(screen.getByTestId('e7-week-dp').textContent).toContain('待配置')
 expect(calls.every(c=>c.method==='GET')).toBe(true)
 expect(screen.queryByText('0 星尘')).toBeNull()
})
test('actual wallet auto settles once, finite zero energy, DP/LDP separate and exact task/review actions',async()=>{
 const calls=setup(true),verify=vi.fn(),review=vi.fn()
 render(<E7GrowthOverview access={access} onOpenVerification={verify} onOpenReview={review}/>)
 await waitFor(()=>expect(screen.getByTestId('e7-resource-balance').textContent).toBe('7'))
 expect(screen.getByTestId('e7-energy-stored').textContent).toBe('0')
 expect(screen.getByText('当前实际能量已耗尽，转化停止。')).toBeTruthy()
 expect(screen.getByTestId('e7-week-dp').textContent).toBe('2')
 expect(screen.getByTestId('e7-lifetime-ldp').textContent).toBe('6.5')
 expect(screen.getByTestId('e7-town-progress').textContent).toContain('尚差 1')
 fireEvent.click(screen.getByRole('button',{name:'开始核验'}));expect(verify).toHaveBeenCalledWith({knowledgeId:'knowledge-real',plotId:'plot-real',noteId:'note-real',taskId:'task-real',criterionIndex:2})
 fireEvent.click(screen.getByRole('button',{name:'逾期 1 项 · 继续复习'}));expect(review).toHaveBeenCalledWith({reviewUnitId:'review-real',knowledgeId:'knowledge-real'})
 expect(calls.filter(c=>c.method==='POST').map(c=>c.route)).toEqual(['/api/v2/civilization/economy/settle'])
})
function fillRules(){
 const change=(name:string,value:string)=>fireEvent.change(screen.getByLabelText(name),{target:{value}})
 change('统一资源名称','星尘');change('储存能量名称','记忆能量');change('每单位能量最终产出','1.5')
 change('阶段 0 名称','初始核心');change('阶段 0 最低 LDP','0');change('阶段 0 能量/秒','1')
 change('阶段 1 名称','生长核心');change('阶段 1 最低 LDP','5');change('阶段 1 能量/秒','2')
 fireEvent.click(screen.getByLabelText('独立学习核验'));change('独立学习核验 即时资源/单位','1');change('独立学习核验 能量/单位','2')
}
test('no numerical defaults; preview then one explicit confirmed rule, same revision exact approved',async()=>{
 const calls=setup(false),applied=vi.fn();render(<E7RuleEditor access={access} view={viewRules(false)} onApplied={applied}/>)
 const preview=screen.getByRole('button',{name:'预览完整成长规则'}) as HTMLButtonElement
 expect(preview.disabled).toBe(true);expect((screen.getByLabelText('阶段 1 最低 LDP') as HTMLInputElement).value).toBe('')
 fillRules();expect(preview.disabled).toBe(false);fireEvent.click(preview)
 await screen.findByTestId('e7-growth-rule-preview')
 expect(applied).not.toHaveBeenCalled();expect(calls).toHaveLength(1)
 const draft=calls[0].body.draft as Record<string,unknown>;expect(draft.resourcePerEnergy).toBe('1.5');expect(draft.includePriorVerified).toBe(false)
 expect(draft.rewards).toMatchObject({E:null,R:null,C:null,M:{basis:'dp-v1-raw',immediatePerUnit:'1',energyPerUnit:'2'}})
 fireEvent.click(screen.getByRole('button',{name:'确认整套规则并启用'}));await waitFor(()=>expect(applied).toHaveBeenCalledTimes(1))
 expect(calls[1].body).toMatchObject({revision:0,previewToken:'rule-preview',expectedProfileInstanceId:identity.profileInstanceId})
})
test('rule preview conflict does not fabricate confirmation or emit applied',async()=>{
 const calls=setup(false,c=>c.route.endsWith('/rules/confirm')?new Response('changed',{status:409}):undefined),applied=vi.fn()
 render(<E7RuleEditor access={access} view={viewRules(false)} onApplied={applied}/>);fillRules()
 fireEvent.click(screen.getByRole('button',{name:'预览完整成长规则'}));await screen.findByTestId('e7-growth-rule-preview')
 fireEvent.click(screen.getByRole('button',{name:'确认整套规则并启用'}));await screen.findByRole('alert')
 expect(applied).not.toHaveBeenCalled();expect(calls.length).toBe(2)
})
test('insufficient decoration quote never commits, actual style purchase and repeat apply are separate and free',async()=>{
 let key='',current=wallet(true,q(1)),mode='insufficient'
 const calls=setup(true,c=>{
  if(c.route.endsWith('/redeem/preview')){key=String(c.body.requestKey);const item=catalog.find(x=>x.itemId===c.body.itemId)!;return Response.json({...identity,token:'quote-real',revision:current.revision,ruleVersion:rule.version,itemId:item.itemId,quantity:c.body.quantity,kind:item.kind,appearanceKey:item.appearanceKey,cost:item.price,canConfirm:mode!=='insufficient',alreadyOwned:false})}
  if(c.route.endsWith('/redeem/confirm')){expect(c.body.requestKey).toBe(key);current={...current,revision:5,balance:q(5),assets:[asset,entity]};return Response.json({...identity,receiptId:'redeem-real',revision:5,itemId:asset.itemId,assetIds:[asset.id],cost:q(2),alreadyOwned:false,snapshot:current})}
  if(c.route.endsWith('/assets/place')){const p={id:'placement-real',assetId:c.body.assetId,targetId:c.body.targetId,slot:c.body.slot,position:null};current={...current,revision:current.revision+1,placements:[p] as E7Wallet['placements']};return Response.json({...identity,receiptId:'place-real',revision:current.revision,placement:p,cost:q(0),snapshot:current})}
 })
 let update:(w:E7Wallet)=>void=()=>{}
 function Root(){const [w,setW]=useState(current);update=setW;return <E7DecorationPanel access={access} wallet={w} knowledge={[knowledge]} onApplied={setW}/>}
 render(<Root/>);fireEvent.change(screen.getByLabelText('选择装饰'),{target:{value:'aurora-trim'}});fireEvent.click(screen.getByRole('button',{name:'预览兑换'}))
 await screen.findByText('余额不足；未扣除任何资源。');expect((screen.getByRole('button',{name:'确认兑换'}) as HTMLButtonElement).disabled).toBe(true);expect(calls.length).toBe(1)
 fireEvent.click(screen.getByRole('button',{name:'取消兑换'}));mode='ready';current=wallet(true,q(7));act(()=>update(current))
 fireEvent.click(screen.getByRole('button',{name:'预览兑换'}));await screen.findByText('余额足够，尚未扣除任何资源。');fireEvent.click(screen.getByRole('button',{name:'确认兑换'}));await screen.findByTestId('e7-decoration-receipt')
 expect(screen.getByText(/该样式已拥有，可直接/)).toBeTruthy()
 fireEvent.change(screen.getByLabelText('已拥有外观'),{target:{value:asset.id}});fireEvent.change(screen.getByLabelText('定位实际知识地块'),{target:{value:knowledge.plotId}});fireEvent.click(screen.getByRole('button',{name:'免费应用样式'}))
 await screen.findByText(/已应用到真实地块 · 免费/)
 expect(calls.at(-1)?.body).toMatchObject({assetId:asset.id,targetId:knowledge.plotId,slot:null})
})
test('report month/year and actual revision+stage replay are read-only',async()=>{
 const calls=setup(true);render(<E7GrowthReports access={access}/>)
 await screen.findByText('实际周结算，不切分周贡献。 积分不可消费。')
 fireEvent.click(screen.getByRole('button',{name:'月报'}));await waitFor(()=>expect(calls.at(-1)?.query.get('period')).toBe('month'))
 await screen.findByText('所选范围、本周期真实贡献')
 fireEvent.click(screen.getByRole('button',{name:'年报'}));await waitFor(()=>expect(calls.at(-1)?.query.get('period')).toBe('year'))
 await screen.findByText('所选范围、本周期真实贡献')
 fireEvent.click(screen.getByText(/实际已结算周与纠错修订/));fireEvent.click(screen.getByText(/历史修订版本/))
 expect(screen.getByText(/修订 1 · DP 6/)).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'回放实际成长'}));expect(screen.getByTestId('e7-growth-animation').getAttribute('data-event-id')).toBe('event-real')
 fireEvent.click(screen.getByRole('button',{name:'跳过回放'}));expect(screen.queryByTestId('e7-growth-animation')).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'回放实际成长'}));expect(screen.getByTestId('e7-growth-animation')).toBeTruthy()
 expect(calls.every(c=>c.method==='GET')).toBe(true)
})
test('pending report is explicit, cross-profile/unsafe numeric responses fail closed, large exact ratios preserve precision',async()=>{
 setup(false);render(<E7GrowthReports access={access}/>);await screen.findByText(/尚未配置结算时区/)
 expect(screen.queryByTestId('e7-settled-dp')).toBeNull()
 expect(exactText(q('9007199254740993',10))).toBe('900719925474099.3')
 expect(exactText(q(1,3))).toBe('1/3')
 setup(true,c=>c.route.endsWith('/economy')?Response.json({...wallet(true),profileInstanceId:'stale'}):undefined);await expect(readGrowthWallet(access)).rejects.toThrow()
 setup(true,c=>c.route.endsWith('/economy')?Response.json({...wallet(true),balance:{numerator:9007199254740992,denominator:1}}):undefined);await expect(readGrowthWallet(access)).rejects.toThrow()
})

test('exact minute/hour-derived conversion speeds preserve rational input on preview and reject invalid order',async()=>{
 const calls=setup(false),applied=vi.fn()
 render(<E7RuleEditor access={access} view={viewRules(false)} onApplied={applied}/>)
 fillRules()
 const change=(name:string,value:string)=>fireEvent.change(screen.getByLabelText(name),{target:{value}})
 const preview=screen.getByRole('button',{name:'预览完整成长规则'}) as HTMLButtonElement
 change('阶段 0 能量/秒','1/7200');change('阶段 1 能量/秒','1/3600')
 expect(preview.disabled).toBe(false)
 change('阶段 1 能量/秒','1/0');expect(preview.disabled).toBe(true)
 change('阶段 1 能量/秒','1/10800');expect(preview.disabled).toBe(true)
 change('阶段 1 能量/秒','1/3600');fireEvent.click(preview)
 await screen.findByTestId('e7-growth-rule-preview')
 expect(calls[0].body.draft).toMatchObject({stages:[{speedPerSecond:{numerator:1,denominator:7200}},{speedPerSecond:{numerator:1,denominator:3600}}]})
 expect(applied).not.toHaveBeenCalled()
})
