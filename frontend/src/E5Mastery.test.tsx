import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {E5MasteryOverview,E5KnowledgeMasteryPanel} from './E5MasteryOverview'
import {readMastery,type E5Snapshot,type E5Knowledge,type E5Stage} from './E5MasteryClient'
const identity={workspaceId:'w5',profileInstanceId:'p5'},access={path:'C:/synthetic-e5',token:'t',...identity}
const criterion={criterionId:'criterion1',taskId:'task1',criterionIndex:0,dimension:'理解',standard:'实际独立判据',weight:30,reason:'已确认理解维度权重',score:4,receiptId:'receipt1',state:'verified'}
function node(n:number,value:number|null=100):E5Knowledge{
 return {knowledgeId:'k'+n,plotId:'plot'+n,noteId:'note'+n,title:'知识 '+n,planetId:'planet1',weight:value==null?null:n<5?1:2,ruleVersion:value==null?null:'rule1',state:value==null?'pending':'verified',value,criteria:value==null?[]:[{...criterion,criterionId:'c'+n,taskId:'t'+n,receiptId:'r'+n,score:4}],availableCriteria:[{...criterion,criterionId:'c'+n,taskId:'t'+n,receiptId:value==null?null:'r'+n,score:value==null?null:4,state:value==null?'pending':'verified'}],stage:value==null?0:1,historicalStage:value==null?0:1,currentState:value==null?'pending':'unlocked',practiceCount:0,review:{knownUnits:0,overdue:0},risk:'not-recorded'}
}
function stage(id='s1',title='CSAPP 当前阶段',planned=100,collected=60):E5Stage{
 const members=Array.from({length:planned},(_,n)=>({id:'m'+n,kind:'manual' as const,title:'规划 '+n,planetId:'planet1',collected:n<collected,actualKnowledgeId:n<collected?'k'+n:null}))
 return {id,title,revision:1,memberIds:members.map(m=>m.id),members,plannedCount:planned,collectedCount:collected,percent:planned?collected/planned*100:null,status:collected===planned?'completed':'in-progress',history:[]}
}
function snap(fields:Partial<E5Snapshot>={}):E5Snapshot{
 return {...identity,scopeId:'universe',ruleRevision:1,ruleVersion:'rule1',weightVersion:'weight1',mastery:{status:'verified',value:90,ordinary:92.5,exact:{numerator:90,denominator:1},missingWeightIds:[]},coverage:{verified:10,pending:90,total:100,percent:10},exploration:{revision:1,currentStageId:'s1',stages:[stage()]},
  knowledgeRows:Array.from({length:100},(_,n)=>node(n,n<5?100:n<10?85:null)),candidateOptions:Array.from({length:50},(_,n)=>({graphId:'g1',graphVersion:1,candidateId:'ca'+n,title:'候选 '+n,planetId:'planet1',planetIds:['planet1']})),planetOptions:[{planetId:'planet1',title:'CSAPP'}],defaultDimensionWeights:{理解:30,应用:25},ruleHistory:[],...fields}
}
const route=(input:string)=>new URL(input,'http://localhost').pathname
const payload=(init?:RequestInit)=>JSON.parse(String(init?.body??'{}'))
function modal(){Object.defineProperty(HTMLDialogElement.prototype,'showModal',{configurable:true,value:function(this:HTMLDialogElement){this.open=true}});Object.defineProperty(HTMLDialogElement.prototype,'close',{configurable:true,value:function(this:HTMLDialogElement){this.open=false}})}
async function mount(s:E5Snapshot){modal();render(<E5MasteryOverview access={access}/>);await screen.findByText('知识建设与掌握');await waitFor(()=>expect(within(screen.getByTestId('e5-verification-coverage')).getByText(s.coverage.verified+' / '+s.coverage.total+' 个已正式核验；'+s.coverage.pending+' 个待核验')).toBeTruthy())}
afterEach(()=>{cleanup();vi.unstubAllGlobals();vi.restoreAllMocks()})
test('weighted mastery 90, coverage 10/100 and exploration 60/100 are separate; no GPU or write',async()=>{
 const s=snap(),fetcher=vi.fn(async()=>Response.json(s));vi.stubGlobal('fetch',fetcher);await mount(s)
 expect(within(screen.getByTestId('e5-weighted-mastery')).getByText('90%')).toBeTruthy()
 expect(within(screen.getByTestId('e5-verification-coverage')).getByText('10%')).toBeTruthy()
 expect(within(screen.getByTestId('e5-stage-exploration')).getByText('60%')).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'查看掌握与探索详情'}))
 expect(screen.getByText(/未加权平均：92.5%/)).toBeTruthy()
 expect(screen.getByText(/实际未舍入结果：90 \/ 1/)).toBeTruthy()
 expect(fetcher).toHaveBeenCalledTimes(1)
})
test('empty or missing current formal score is not displayed as zero percent mastery',async()=>{
 const s=snap({ruleVersion:null,weightVersion:null,mastery:{status:'pending',value:null,missingWeightIds:[]},coverage:{verified:0,pending:0,total:0,percent:null},exploration:{revision:0,currentStageId:null,stages:[]},knowledgeRows:[]})
 vi.stubGlobal('fetch',vi.fn(async()=>Response.json(s)));await mount(s)
 expect(within(screen.getByTestId('e5-weighted-mastery')).getByText('待核验')).toBeTruthy()
 expect(within(screen.getByTestId('e5-weighted-mastery')).queryByText('0%')).toBeNull()
 expect(within(screen.getByTestId('e5-stage-exploration')).getByText('待规划')).toBeTruthy()
})
test('batch rules show actual preview and one confirm, no score supplied by browser',async()=>{
 let s=snap({ruleVersion:null,weightVersion:null,mastery:{status:'pending',value:null},coverage:{verified:0,pending:2,total:2,percent:0},knowledgeRows:[node(0,null),node(1,null)]});const calls:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=payload(init);calls.push(p);if(p.endsWith('/mastery'))return Response.json(s)
  if(p.endsWith('/rules/preview')){
   expect(d.revision).toBe(1);expect(d.knowledgeRules).toHaveLength(2);expect(d.memberWeights).toHaveLength(2);expect(d.memberWeights.find((x:{knowledgeId:string})=>x.knowledgeId==='k1').weight).toBe('2');expect(JSON.stringify(d)).not.toContain('"score"')
   return Response.json({...identity,revision:1,previewToken:'pv-rules',knowledgeRules:d.knowledgeRules,memberWeights:d.memberWeights,before:{mastery:{value:null},coverage:s.coverage},after:{mastery:{value:90},coverage:{verified:2,total:2}}})
  }
  if(p.endsWith('/rules/confirm')){
   expect(d.previewToken).toBe('pv-rules');expect(d.expectedProfileInstanceId).toBe('p5');expect(d.requestKey).toBeTruthy()
   s={...s,ruleRevision:2,ruleVersion:'rule2',weightVersion:'weight2',mastery:{status:'verified',value:90},coverage:{verified:2,pending:0,total:2,percent:100}};return Response.json(s)
  }
  return Response.json({}, {status:404})
 }))
 await mount(s);fireEvent.click(screen.getByRole('button',{name:'查看掌握与探索详情'}));fireEvent.click(screen.getByRole('button',{name:'评分与权重规则'}))
 fireEvent.click(screen.getByRole('button',{name:'选择当前范围待配置项'}));fireEvent.click(screen.getByRole('button',{name:'填入建议权重（仅草稿）'}))
 fireEvent.change(screen.getByLabelText('汇总权重：知识 1'),{target:{value:'2'}})
 fireEvent.click(screen.getByRole('button',{name:'预览批量评分规则'}));await screen.findByTestId('e5-rule-preview')
 expect(calls.some(p=>p.endsWith('/rules/confirm'))).toBe(false)
 expect(within(screen.getByTestId('e5-weighted-mastery')).getByText('待核验')).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'确认批量评分规则'}))
 await waitFor(()=>expect(within(screen.getByTestId('e5-weighted-mastery')).getByText('90%')).toBeTruthy())
 expect(calls.filter(v=>v.endsWith('/rules/confirm'))).toHaveLength(1)
})
test('50 actual candidate rows enter current denominator only on explicit stage confirmation',async()=>{
 let s=snap();const calls:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=payload(init);calls.push(p);if(p.endsWith('/mastery'))return Response.json(s)
  if(p.endsWith('/stages/preview')){
   expect(d.action).toBe('add-current');expect(d.stageId).toBe('s1');expect(d.members).toHaveLength(50);expect(d.members.every((v:{kind:string;graphId:string;graphVersion:number;planetId:string})=>v.kind==='candidate'&&v.graphId==='g1'&&v.graphVersion===1&&v.planetId==='planet1')).toBe(true)
   return Response.json({...identity,scopeId:'universe',revision:1,previewToken:'pv-stage',action:'add-current',before:stage(),after:stage('s1','CSAPP 当前阶段',150,60),currentStageIdBefore:'s1',currentStageIdAfter:'s1'})
  }
  if(p.endsWith('/stages/confirm')){expect(d.previewToken).toBe('pv-stage');s={...s,exploration:{revision:2,currentStageId:'s1',stages:[stage('s1','CSAPP 当前阶段',150,60)]}};return Response.json(s)}
  return Response.json({}, {status:404})
 }))
 await mount(s);fireEvent.click(screen.getByRole('button',{name:'阶段规划与历史'}))
 fireEvent.change(screen.getByLabelText('规划成员来源'),{target:{value:'candidate'}})
 fireEvent.change(screen.getByLabelText('目标星球'),{target:{value:'planet1'}})
 fireEvent.click(screen.getByRole('button',{name:'加入目标星球全部可选候选（仅草稿）'}))
 fireEvent.click(screen.getByRole('button',{name:'预览阶段变更'}));await screen.findByTestId('e5-stage-preview')
 expect(within(screen.getByTestId('e5-stage-exploration')).getByText('60%')).toBeTruthy()
 expect(calls.some(v=>v.endsWith('/stages/confirm'))).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'确认阶段变更'}))
 await waitFor(()=>expect(within(screen.getByTestId('e5-stage-exploration')).getByText('40%')).toBeTruthy())
 expect(within(screen.getByTestId('e5-weighted-mastery')).getByText('90%')).toBeTruthy()
 expect(within(screen.getByTestId('e5-verification-coverage')).getByText('10%')).toBeTruthy()
})
test('actual knowledge detail exposes stable task and 3D locate only after explicit click; risk separate',async()=>{
 const k={...node(1),review:{knownUnits:3,overdue:2},risk:'overdue',stage:1,historicalStage:3,historicalScore:90}
 const fetcher=vi.fn(async()=>Response.json({...snap({knowledgeRows:[k]}),knowledge:k}));vi.stubGlobal('fetch',fetcher)
 const loc=vi.fn(),verify=vi.fn();render(<E5KnowledgeMasteryPanel access={access} knowledgeId="k1" onLocate={loc} onOpenVerification={verify}/>)
 const detail=await screen.findByTestId('e5-knowledge-detail')
 expect(within(screen.getByTestId('e5-knowledge-scope-metrics')).getByText('90%')).toBeTruthy();expect(within(detail).getByText('复习逾期')).toBeTruthy();expect(within(detail).getByText(/实际核验回执 · r1/)).toBeTruthy()
 expect(within(detail).getByText('历史阶段：扩展设施')).toBeTruthy()
 expect(loc).not.toHaveBeenCalled()
 fireEvent.click(within(detail).getByRole('button',{name:'查看实际核验'}));expect(verify).toHaveBeenCalledWith({plotId:'plot1',knowledgeId:'k1',noteId:'note1',taskId:'t1',criterionIndex:0})
 fireEvent.click(within(detail).getByRole('button',{name:'在三维中定位'}));expect(loc).toHaveBeenCalledWith('planet1','plot1')
 expect(fetcher).toHaveBeenCalledTimes(1)
})
test('cross-workspace snapshot rejected',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>Response.json({...snap(),profileInstanceId:'foreign'})))
 await expect(readMastery(access,'universe')).rejects.toThrow()
})
test('stage thresholds are optional explicit single rule confirmation; only actual event can be replayed',async()=>{
 let s=snap();const calls:string[]=[]
 const actualThresholds=[{stage:2 as const,minimumMastery:'30',reason:'批准主体最低要求'},{stage:3 as const,minimumMastery:'70',reason:'批准扩展最低要求'},{stage:4 as const,minimumMastery:'100',reason:'批准完成最低要求'}]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=payload(init);calls.push(p)
  if(p.endsWith('/mastery'))return Response.json(s)
  if(p.endsWith('/rules/preview')){
   expect(d.knowledgeRules).toEqual([]);expect(d.memberWeights).toEqual([]);expect(d.stageThresholds).toEqual(actualThresholds)
   return Response.json({...identity,revision:1,previewToken:'threshold-pv',knowledgeRules:[],memberWeights:[],before:{mastery:s.mastery,coverage:s.coverage},after:{mastery:s.mastery,coverage:s.coverage},stageRuleBefore:null,stageRuleAfter:{version:'stage-v2',thresholds:actualThresholds},stageChanges:[{knowledgeId:'k0',before:1,after:4}]})
  }
  if(p.endsWith('/rules/confirm')){
   expect(d.previewToken).toBe('threshold-pv')
   const event={id:'event-1',knowledgeId:'k0',plotId:'plot0',before:1,after:4,source:'stage-rules-confirmed',sourceEventId:'rule-confirm1',receiptIds:['r0'],receiptId:'r0'}
   s={...s,ruleRevision:2,stageRule:{version:'stage-v2',thresholds:actualThresholds},knowledgeRows:s.knowledgeRows.map(k=>k.knowledgeId==='k0'?{...k,stage:4,historicalStage:4}:k),stageEvents:[event]};return Response.json(s)
  }
  return Response.json({}, {status:404})
 }))
 await mount(s);fireEvent.click(screen.getByRole('button',{name:'查看掌握与探索详情'}));fireEvent.click(screen.getByRole('button',{name:'评分与权重规则'}))
 expect(screen.getByText('当前未批准阶段 2–4 阈值。')).toBeTruthy()
 fireEvent.click(screen.getByLabelText(/同时确认建设阶段规则/))
 for(const t of actualThresholds){fireEvent.change(screen.getByLabelText('阶段 '+t.stage+' 最低实际掌握度（%）'),{target:{value:t.minimumMastery}});fireEvent.change(screen.getByLabelText('阶段 '+t.stage+' 依据'),{target:{value:t.reason}})}
 fireEvent.click(screen.getByRole('button',{name:'预览批量评分规则'}))
 await screen.findByTestId('e5-rule-preview')
 expect(screen.queryByTestId('e5-actual-stage-events')).toBeNull();expect(calls.some(p=>p.endsWith('/rules/confirm'))).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'确认批量评分规则'}))
 await screen.findByTestId('e5-actual-stage-events');expect(screen.queryByTestId('e5-stage-replay')).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'关闭'}));fireEvent.click(screen.getByRole('button',{name:'播放实际成长反馈'}))
 expect(screen.getByTestId('e5-stage-replay')).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'跳过回放'}));expect(screen.queryByTestId('e5-stage-replay')).toBeNull()
 expect(calls.filter(v=>v.endsWith('/rules/confirm'))).toHaveLength(1)
 expect(within(screen.getByTestId('e5-weighted-mastery')).getByText('90%')).toBeTruthy()
})
test('creating a different stage retains current 60/100 and does not add its members to that denominator',async()=>{
 let s=snap();const calls:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=payload(init);calls.push(p);if(p.endsWith('/mastery'))return Response.json(s)
  if(p.endsWith('/stages/preview')){expect(d.action).toBe('new-stage');expect(d.title).toBe('另一个阶段');expect(d.members).toEqual([{kind:'manual',title:'新增待规划项',planetId:'planet1'}]);return Response.json({...identity,scopeId:'universe',revision:1,previewToken:'new-stage-pv',action:'new-stage',before:null,after:stage('s2','另一个阶段',1,0),currentStageIdBefore:'s1',currentStageIdAfter:'s1'})}
  if(p.endsWith('/stages/confirm')){s={...s,exploration:{revision:2,currentStageId:'s1',stages:[stage(),stage('s2','另一个阶段',1,0)]}};return Response.json(s)}
  return Response.json({}, {status:404})
 }))
 await mount(s);fireEvent.click(screen.getByRole('button',{name:'阶段规划与历史'}))
 fireEvent.change(screen.getByLabelText('规划操作'),{target:{value:'new-stage'}});fireEvent.change(screen.getByLabelText('新阶段名称'),{target:{value:'另一个阶段'}})
 fireEvent.change(screen.getByLabelText('规划成员来源'),{target:{value:'manual'}});fireEvent.change(screen.getByLabelText('待规划知识名称'),{target:{value:'新增待规划项'}});fireEvent.change(screen.getByLabelText('目标星球'),{target:{value:'planet1'}})
 fireEvent.click(screen.getByRole('button',{name:'加入规划草稿'}));fireEvent.click(screen.getByRole('button',{name:'预览阶段变更'}))
 await screen.findByText('原当前阶段及其探索度不改变。');fireEvent.click(screen.getByRole('button',{name:'确认阶段变更'}))
 await waitFor(()=>expect(screen.getByLabelText<HTMLSelectElement>('查看阶段').options.length).toBe(2))
 expect(within(screen.getByTestId('e5-stage-exploration')).getByText('60%')).toBeTruthy()
 expect(calls.filter(v=>v.endsWith('/stages/confirm'))).toHaveLength(1)
})