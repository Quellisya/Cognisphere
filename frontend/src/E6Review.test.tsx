import {DisplayContext,translateInterfaceText} from './Display'
import {act,cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {StrictMode} from 'react'
import {E6ReviewPanel} from './E6ReviewPanel'
import {createReviewQuestionIntent} from './ReviewQuestionFocus'
import {E6InitialSelf} from './E6InitialSelf'
import {readReviewQueue,type E6Unit,type E6Queue,type E6Event} from './E6ReviewClient'
const identity={workspaceId:'w6',profileInstanceId:'p6'},access={path:'C:/synthetic-e6',token:'t',...identity}
const scopeTarget={eligible:true,galaxyIds:['g1'],noteIds:[],reason:null}
const skip={mode:'skip',model:'',nativeTools:'untested'}
const configured=[{provider:'codex' as const,models:['fixture-cli'],configured:true,canStart:false,status:'configured-unprobed'},{provider:'claude' as const,models:[],configured:false,canStart:false,status:'isolation_required'}]
const ready=[{provider:'codex',models:['fixture-cli'],enabled:false,canStart:true,status:'probe_passed',actualMcp:null},{provider:'claude',enabled:false,canStart:false,status:'isolation_required',actualMcp:null}]
const unit=(id='u1',due=true):E6Unit=>({id,unitId:id,cycle:id+'-cycle1',revision:1,knowledgeId:id==='u1'?'k1':'k2',taskId:'t-'+id,criterionIndex:0,relationId:null,scopeBodyIds:['k1'],scope:id==='u1'?'高速缓存':'虚拟内存',question:'实际冻结复习问题 '+id,standard:'解释实际边界',dimension:'理解',due:due?'2026-12-26T09:00:00+00:00':'2027-01-03T09:00:00+00:00',stage:1,minutes:2,risk:due?2:0,actualState:due?'due':'stable',prediction:null,scopeTarget,history:[],isDue:due,reviewPaused:false,activeGoalIds:['goal1']})
function queue(units:E6Unit[],fields:Partial<E6Queue>={}):E6Queue{return {...identity,scopeId:'universe',goalId:null,units,due:units.filter(u=>u.isDue).map(u=>u.unitId),future:units.filter(u=>!u.isDue).map(u=>u.unitId),goals:[{id:'goal1',scope:'实际学习目标',effectiveActive:true},{id:'paused',scope:'暂停目标',effectiveActive:false}],regions:[{id:'g1',title:'计算机系统'}],policy:{revision:1,budgetMinutes:12,scopes:{}},trust:[],provider:skip,cliProviders:configured,...fields}}
const wire=(q:E6Queue)=>({...q,due:q.units.filter(u=>q.due.includes(u.unitId)),future:q.units.filter(u=>q.future.includes(u.unitId))})
const route=(input:string)=>new URL(input,'http://localhost').pathname
const data=(init?:RequestInit)=>JSON.parse(String(init?.body??'{}'))
const detail=(u:E6Unit)=>({...identity,unitId:u.unitId,unit:u,provider:skip,cliProviders:configured})
afterEach(()=>{cleanup();vi.unstubAllGlobals();vi.restoreAllMocks()})
async function target(u:E6Unit,props:Partial<React.ComponentProps<typeof E6ReviewPanel>>={}){
 render(<E6ReviewPanel access={access} targetReviewUnitId={u.unitId} {...props}/>)
 await screen.findByText(u.question)
}
async function chooseCli(){
 fireEvent.click(screen.getByText(/评估服务与任务授权/))
 fireEvent.change(screen.getByLabelText('评估执行器'),{target:{value:'cli'}})
 expect(screen.getByRole<HTMLButtonElement>('button',{name:'确认 CLI 评估选择'}).disabled).toBe(true)
 fireEvent.click(screen.getByRole('button',{name:'检测 CLI 评估可用性'}))
 await screen.findByText(/能力预检通过；待实际评估验证/)
 fireEvent.click(screen.getByLabelText(/允许使用所选 CLI 已有订阅额度/));fireEvent.click(screen.getByLabelText(/仅授权当前实际评估范围/))
 fireEvent.click(screen.getByRole('button',{name:'确认 CLI 评估选择'}))
}
test('targeted real due unit does not substitute, pre-answer self assessment remains pending, no fake model score',async()=>{
 let u=unit();const paths:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=data(init);paths.push(p)
  if(p.endsWith('/reviews'))return Response.json(wire(queue([u,unit('u2')])))
  if(p.endsWith('/units/u1'))return Response.json(detail(u))
  if(p.endsWith('/prediction')){expect(d.cycle).toBe('u1-cycle1');expect(d.revision).toBe(1);expect(d.independent).toBe(true);expect(d.expectedProfileInstanceId).toBe('p6')
   u={...u,question:'实际抽查变题',prediction:{independent:true,sampled:true,trusted:false,variant:'actual',provisional:{state:'pending-independent'}}}
   return Response.json({...identity,unitId:'u1',unit:u,prediction:u.prediction})
  }
  return Response.json({}, {status:404})
 }))
 await target(u)
 expect(screen.getByTestId('e6-review-unit').getAttribute('data-unit-id')).toBe('u1')
 expect(screen.queryByText('实际冻结复习问题 u2')).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'自评能独立完成'}));await screen.findByText('实际抽查变题')
 expect(screen.getByText(/已保存答前自评，尚待独立核验/)).toBeTruthy()
 expect(screen.getByRole<HTMLButtonElement>('button',{name:'确认复习评分'}).disabled).toBe(true)
 expect(paths.some(p=>p.endsWith('/turn'))).toBe(false)
})
test('batch preview uses real shared budget and uncovered rows; paused goal is not selectable',async()=>{
 const u=unit(),q=queue([u,unit('u2')]);const calls:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=data(init);calls.push(p)
  if(p.endsWith('/reviews'))return Response.json(wire(q))
  if(p.endsWith('/batch/preview')){expect(d.mode).toBe('scheduled');expect(d.budgetMinutes).toBe(12);return Response.json({...identity,mode:'scheduled',selected:[u],uncovered:[{...q.units[1],reason:'daily-budget-exhausted'}],plannedMinutes:2,remainingMinutes:0,availableBudgetMinutes:2})}
  return Response.json({}, {status:404})
 }))
 render(<E6ReviewPanel access={access}/>);await screen.findByRole('button',{name:'开始预算内复习'})
 const goals=screen.getByLabelText<HTMLSelectElement>('活跃学习目标');expect([...goals.options].find(o=>o.value==='paused')?.disabled).toBe(true)
 fireEvent.click(screen.getByRole('button',{name:'开始预算内复习'}));const batch=await screen.findByTestId('e6-review-batch')
 expect(within(batch).getByText(/选中 1 项.*可用 2 分钟/)).toBeTruthy()
 expect(within(batch).getByText(/未覆盖 1 项/)).toBeTruthy()
 expect(screen.getByTestId('e6-review-unit').getAttribute('data-unit-id')).toBe('u1')
 expect(calls.some(v=>v.endsWith('/turn')||v.includes('/agent/'))).toBe(false)
})
test('CLI-only actual due review verifies readiness, sends one scoped turn, records real receipt and advances exact cycle',async()=>{
 let u=unit();const calls:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=data(init);calls.push(p)
  if(p.endsWith('/reviews'))return Response.json(wire(queue([u])))
  if(p.endsWith('/units/u1'))return Response.json(detail(u))
  if(p.endsWith('/agent/cli/ready'))return Response.json(ready)
  if(p.endsWith('/turn')){
   expect(d.cycle).toBe('u1-cycle1');expect(d.revision).toBe(1);expect(d.answer).toBe('独立实际回答');expect(d.mode).toBe('独立');expect(d.early).toBe(false);expect(d.scopeId).toBeUndefined();expect(d.grantId).toBeUndefined();expect(d.endpoint).toBeUndefined();expect(d.cli).toMatchObject({provider:'codex',model:'fixture-cli',galaxyIds:['g1'],allowPaid:true,allowSubscriptionQuota:true})
   const event:E6Event={result:'独立正确',score:4,confidence:'high',reason:'独立真实依据',mode:'独立',stage:2,days:7,due:'2027-01-02T09:00:00+00:00',next:'u1-cycle2',consumesCycle:true,rewardEligible:true,rewardRecorded:true,early:false,evaluationReceipt:{id:'receipt1'},at:'2026-12-26T09:00:00+00:00'}
   u={...u,cycle:'u1-cycle2',revision:2,isDue:false,stage:2,due:event.due!,actualState:'stable',history:[event]}
   return Response.json({...identity,unitId:'u1',unit:u,event,attemptId:'attempt1',receiptId:'receipt1',authorization:{scopeId:'s-cli',grantId:'g-cli',grantVersion:2},usage:{provider:{mode:'cli',model:'fixture-cli',runnerId:'codex-cli-evaluation-v1'},receiptId:'receipt1',feeCents:null}})
  }
  return Response.json({}, {status:404})
 }))
 await target(u);expect(screen.getByRole<HTMLButtonElement>('button',{name:'确认复习评分'}).disabled).toBe(true)
 await chooseCli()
 fireEvent.change(screen.getByLabelText('复习回答'),{target:{value:'独立实际回答'}})
 fireEvent.click(screen.getByRole('button',{name:'确认复习评分'}))
 await waitFor(()=>expect(screen.getAllByTestId('e6-review-receipt').length).toBeGreaterThan(0))
 const result=screen.getAllByTestId('e6-review-receipt')[0]
 expect(within(result).getByText(/本次实际到期周期已结算/)).toBeTruthy();expect(within(result).getByText('实际复习回执 · receipt1')).toBeTruthy()
 expect(calls.filter(p=>p.endsWith('/turn'))).toHaveLength(1)
 expect(calls.some(p=>p.includes('/agent/grants')||p.includes('/guide/scopes'))).toBe(false)
 await waitFor(()=>expect(screen.getByTestId('e6-review-unit').getAttribute('data-cycle-id')).toBe('u1-cycle2'))
})
test('future review requires explicit early practice and actual result does not consume cycle or reward',async()=>{
 let u=unit('u1',false);const oldDue=u.due
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=data(init)
  if(p.endsWith('/reviews'))return Response.json(wire(queue([u])))
  if(p.endsWith('/units/u1'))return Response.json(detail(u))
  if(p.endsWith('/agent/cli/ready'))return Response.json(ready)
  if(p.endsWith('/turn')){
   expect(d.early).toBe(true);expect(d.cycle).toBe('u1-cycle1')
   const event:E6Event={result:'独立正确',score:3,confidence:'high',reason:'提前实际练习',stage:1,days:null,due:oldDue,next:u.cycle,consumesCycle:false,rewardEligible:false,early:true,evaluationReceipt:{id:'early-r'}}
   u={...u,history:[event]};return Response.json({...identity,unitId:'u1',unit:u,event,attemptId:'early-1',receiptId:'early-r',authorization:{scopeId:'s-cli',grantId:'g-cli',grantVersion:2},usage:{provider:{mode:'cli',model:'fixture-cli',runnerId:'codex-cli-evaluation-v1'},receiptId:'early-r',feeCents:null}})
  }
  return Response.json({}, {status:404})
 }))
 await target(u);expect(screen.getByText(/本项实际未到期/)).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'考前加练（不抵扣）'}));await chooseCli()
 fireEvent.change(screen.getByLabelText('复习回答'),{target:{value:'提前练习实际答案'}});fireEvent.click(screen.getByRole('button',{name:'确认复习评分'}))
 await waitFor(()=>expect(screen.getAllByTestId('e6-review-receipt').length).toBeGreaterThan(0))
 const r=screen.getAllByTestId('e6-review-receipt')[0]
 expect(within(r).getByText(/未抵扣到期周期/)).toBeTruthy();expect(within(r).getByText('没有新的独立复习结算资格。')).toBeTruthy()
 expect(screen.getByTestId('e6-review-unit').getAttribute('data-cycle-id')).toBe('u1-cycle1');expect(within(r).getByText(/2027-01-03/)).toBeTruthy()
})
test('skip records genuine zero-call no-credit event, retains cycle',async()=>{
 let u=unit();const paths:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=data(init);paths.push(p)
  if(p.endsWith('/reviews'))return Response.json(wire(queue([u])))
  if(p.endsWith('/units/u1'))return Response.json(detail(u))
  if(p.endsWith('/turn')){expect(d.action).toBe('skip');expect(d.scopeId).toBeUndefined();expect(d.cli).toBeUndefined();expect(d.answer).toBe('');const event:E6Event={result:'跳过',stage:1,days:null,due:u.due,next:u.cycle,consumesCycle:false,rewardEligible:false};u={...u,history:[event]};return Response.json({...identity,unitId:'u1',unit:u,event,attemptId:'skip1',receiptId:'skip-r'})}
  return Response.json({}, {status:404})
 }))
 await target(u);fireEvent.click(screen.getByRole('button',{name:'暂时跳过本项'}))
 await screen.findByText('实际跳过已记录，未抵扣到期周期。')
 expect(screen.getByTestId('e6-review-unit').getAttribute('data-cycle-id')).toBe('u1-cycle1')
 expect(paths.some(p=>p.includes('/agent/'))).toBe(false)
})
test('first self assessment uses actual task/criterion revision and persists pending without new scores',async()=>{
 let assessment:null|Record<string,unknown>=null;const calls:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=data(init);calls.push(p)
  if(p.endsWith('/initial-self')&&init?.method===undefined||p.endsWith('/initial-self')&&init?.method==='GET')return Response.json({...identity,assessment,revision:3,currentlyVerified:false})
  if(p.endsWith('/initial-self')){expect(d.taskId).toBe('task-real');expect(d.criterionIndex).toBe(2);expect(d.revision).toBe(3);expect(d.independent).toBe(true)
   assessment={taskId:'task-real',criterionIndex:2,criterion:{dimension:'理解',standard:'冻结标准'},independent:true,state:'pending-independent',at:'2026-12-26',formalScoreChanged:false,rewardEligible:false};return Response.json({...identity,assessment})
  }
  return Response.json({}, {status:404})
 }))
 render(<E6InitialSelf access={access} taskId="task-real" criterionIndex={2}/>)
 await screen.findByRole('button',{name:'首次自评能独立完成'});fireEvent.click(screen.getByRole('button',{name:'首次自评能独立完成'}))
 await screen.findByText(/待独立核验。正式分、建筑与贡献未因自评改变。/)
 expect(calls).toHaveLength(2)
})
test('cross-instance queue does not display or mutate other workspace records',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>Response.json({...wire(queue([unit()])),profileInstanceId:'foreign'})))
 await expect(readReviewQueue(access)).rejects.toThrow()
})
test('A0 bilingual review controls keep raw policy and answer mode values and actual question content',async()=>{
 const u=unit(),q=queue([u]);const posts:{p:string;d:Record<string,unknown>}[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=data(init)
  if(init?.method==='POST')posts.push({p,d})
  if(p.endsWith('/reviews'))return Response.json(wire(q))
  if(p.endsWith('/policy'))return Response.json(wire(q))
  if(p.endsWith('/batch/preview'))return Response.json({...identity,mode:'scheduled',selected:[u],uncovered:[],plannedMinutes:2,remainingMinutes:10,availableBudgetMinutes:12})
  return Response.json({}, {status:404})
 }))
 const view=(lang:string)=><DisplayContext.Provider value={s=>translateInterfaceText(lang,s)}><E6ReviewPanel access={access}/></DisplayContext.Provider>
 const {rerender}=render(view('en'))
 await screen.findByRole('button',{name:'Start review within budget'})
 expect(screen.getByText('Due review units')).toBeTruthy()
 expect(screen.getByRole('button',{name:'Reload review records'})).toBeTruthy()
 const intent=screen.getByLabelText<HTMLSelectElement>('Learning intent')
 expect([...intent.options].find(o=>o.value==='核心')?.textContent).toBe('Core')
 fireEvent.change(intent,{target:{value:'核心'}})
 const frequency=screen.getByLabelText<HTMLSelectElement>('Review frequency')
 fireEvent.change(frequency,{target:{value:'低频'}})
 fireEvent.click(screen.getByRole('button',{name:'Save review preferences and budget'}))
 await waitFor(()=>expect(posts.find(x=>x.p.endsWith('/policy'))?.d).toMatchObject({intent:'核心',frequency:'低频',scopeId:'universe'}))
 await screen.findByText(/Review preferences and budget saved/)
 fireEvent.click(screen.getByRole('button',{name:'Start review within budget'}))
 await screen.findByText(u.question)
 expect(screen.getByText(u.standard,{exact:false})).toBeTruthy()
 expect(screen.getByRole('heading',{name:'高速缓存 · 理解'})).toBeTruthy()
 const mode=screen.getByLabelText<HTMLSelectElement>('Answer mode')
 expect([...mode.options].map(o=>[o.value,o.textContent])).toEqual([['独立','Independent'],['提示后','With hints'],['开卷','Open book']])
 fireEvent.change(mode,{target:{value:'提示后'}})
 fireEvent.change(screen.getByRole('textbox',{name:'Review answer'}),{target:{value:'用户原始回答：今日复习'}})
 expect(screen.getByRole<HTMLButtonElement>('button',{name:'Confirm review score'}).disabled).toBe(true)
 expect(screen.getByText(/Assessment service and task authorization/)).toBeTruthy()
 rerender(view('zh-CN'))
 expect(screen.getByRole('button',{name:'开始预算内复习'})).toBeTruthy()
 expect(screen.getByLabelText<HTMLSelectElement>('作答方式').value).toBe('提示后')
 expect(screen.getByLabelText<HTMLTextAreaElement>('复习回答').value).toBe('用户原始回答：今日复习')
 expect(screen.getByText(u.question)).toBeTruthy()
 expect(posts.some(x=>x.p.endsWith('/turn')||x.p.includes('/agent/'))).toBe(false)
})

function installQuestionScrollSpy(){
 const descriptor=Object.getOwnPropertyDescriptor(HTMLElement.prototype,'scrollIntoView'),scroll=vi.fn()
 Object.defineProperty(HTMLElement.prototype,'scrollIntoView',{configurable:true,writable:true,value:scroll})
 return {scroll,restore:()=>{if(descriptor)Object.defineProperty(HTMLElement.prototype,'scrollIntoView',descriptor);else Reflect.deleteProperty(HTMLElement.prototype,'scrollIntoView')}}
}
const questionHeading=()=>screen.getByTestId('e6-review-unit').querySelector<HTMLHeadingElement>('[data-e6-question-focus]')!
test('explicit batch and selection focus the real question once; background locale/queue refresh do not',async()=>{
 const m=installQuestionScrollSpy()
 try{
  const u1=unit(),u2=unit('u2'),q=queue([u1,u2]);const paths:string[]=[]
  vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
   const p=route(input);paths.push(p)
   if(p.endsWith('/reviews'))return Response.json(wire(q))
   if(p.endsWith('/batch/preview'))return Response.json({...identity,mode:'scheduled',selected:[u1,u2],uncovered:[],plannedMinutes:4,remainingMinutes:8,availableBudgetMinutes:12})
   if(p.endsWith('/units/u2'))return Response.json(detail(u2))
   return Response.json({}, {status:404})
  }))
  const view=(lang:string,revision:number)=><DisplayContext.Provider value={s=>translateInterfaceText(lang,s)}><E6ReviewPanel access={access} revision={revision}/></DisplayContext.Provider>
  const {rerender}=render(view('zh-CN',1))
  const start=await screen.findByRole('button',{name:'开始预算内复习'})
  expect(m.scroll).not.toHaveBeenCalled()
  start.focus();fireEvent.click(start);await screen.findByText(u1.question)
  expect(document.activeElement).toBe(questionHeading());expect(questionHeading().getAttribute('tabindex')).toBe('-1')
  expect(m.scroll).toHaveBeenCalledTimes(1)
  const batch=screen.getByTestId('e6-review-batch'),next=within(batch).getByRole('button',{name:'虚拟内存 · 理解'})
  fireEvent.click(within(batch).getByText('实际选中 / 未覆盖单元'));next.focus();fireEvent.click(next)
  await screen.findByText(u2.question)
  expect(document.activeElement).toBe(questionHeading());expect(m.scroll).toHaveBeenCalledTimes(2)
  rerender(view('en',2));await screen.findByRole('heading',{name:'Guide question'})
  await waitFor(()=>expect(paths.filter(p=>p.endsWith('/reviews')).length).toBeGreaterThanOrEqual(2))
  expect(m.scroll).toHaveBeenCalledTimes(2)
  expect(document.activeElement).not.toBe(screen.getByLabelText('Review answer'))
  expect(paths.some(p=>p.endsWith('/turn')||p.includes('/agent/'))).toBe(false)
 }finally{m.restore()}
})
test('manual wheel and changed focus during a deferred batch never steal focus',async()=>{
 const m=installQuestionScrollSpy()
 try{
  const u=unit(),q=queue([u]);let settle:((r:Response)=>void)|undefined
  vi.stubGlobal('fetch',vi.fn(async(input:string)=>{
   const p=route(input)
   if(p.endsWith('/reviews'))return Response.json(wire(q))
   if(p.endsWith('/batch/preview'))return new Promise<Response>(resolve=>{settle=resolve})
   return Response.json({}, {status:404})
  }))
  render(<><button>Other interaction</button><E6ReviewPanel access={access}/></>)
  const start=await screen.findByRole('button',{name:'开始预算内复习'})
  start.focus();fireEvent.click(start);await waitFor(()=>expect(settle).toBeDefined())
  fireEvent.wheel(document.body,{deltaY:130})
  const other=screen.getByRole('button',{name:'Other interaction'});other.focus()
  settle!(Response.json({...identity,mode:'scheduled',selected:[u],uncovered:[],plannedMinutes:2,remainingMinutes:10,availableBudgetMinutes:12}))
  await screen.findByText(u.question)
  expect(document.activeElement).toBe(other);expect(m.scroll).not.toHaveBeenCalled()
 }finally{m.restore()}
})
test('explicit skip that advances to a distinct actual unit focuses it without creating a model call',async()=>{
 const m=installQuestionScrollSpy()
 try{
  const u1=unit(),u2=unit('u2'),q=queue([u1,u2]);const calls:string[]=[]
  vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
   const p=route(input),d=data(init);calls.push(p)
   if(p.endsWith('/reviews'))return Response.json(wire(q))
   if(p.endsWith('/batch/preview'))return Response.json({...identity,mode:'scheduled',selected:[u1,u2],uncovered:[],plannedMinutes:4,remainingMinutes:8,availableBudgetMinutes:12})
   if(p.endsWith('/turn')&&d.action==='skip'){
    expect(d.cycle).toBe(u1.cycle);expect(d.revision).toBe(u1.revision);expect(d.action).toBe('skip');expect(d.answer).toBe('');expect(d.scopeId).toBeUndefined();expect(d.cli).toBeUndefined()
    const event:E6Event={result:'跳过',consumesCycle:false,rewardEligible:false,early:false}
    return Response.json({...identity,unitId:u1.unitId,unit:u1,event,attemptId:'skip-focus',receiptId:'skip-focus-r',usage:{calls:0}})
   }
   return Response.json({}, {status:404})
  }))
  render(<E6ReviewPanel access={access}/>)
  const start=await screen.findByRole('button',{name:'开始预算内复习'});start.focus();fireEvent.click(start)
  await screen.findByText(u1.question);expect(m.scroll).toHaveBeenCalledTimes(1)
  const skip=screen.getByRole('button',{name:'暂时跳过本项'});skip.focus();fireEvent.click(skip)
  await screen.findByText(u2.question)
  expect(document.activeElement).toBe(questionHeading());expect(m.scroll).toHaveBeenCalledTimes(2)
  expect(calls.filter(p=>p.endsWith('/turn'))).toHaveLength(1)
  expect(calls.some(p=>p.includes('/agent/'))).toBe(false)
 }finally{m.restore()}
})
test.each([true,false])('actual %s score only moves focus when accepted and advancing to distinct next unit',async(passed)=>{
 const m=installQuestionScrollSpy()
 try{
  let u1=unit();const u2=unit('u2'),requests:string[]=[]
  vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
   const p=route(input),d=data(init);requests.push(p)
   if(p.endsWith('/reviews'))return Response.json(wire(queue([u1,u2])))
   if(p.endsWith('/batch/preview'))return Response.json({...identity,mode:'scheduled',selected:[u1,u2],uncovered:[],plannedMinutes:4,remainingMinutes:8,availableBudgetMinutes:12})
   if(p.endsWith('/agent/cli/ready'))return Response.json(ready)
   if(p.endsWith('/turn')){
    expect(d.cycle).toBe('u1-cycle1');expect(d.answer).toBe('实际测试回答');expect(d.mode).toBe('独立')
    const event:E6Event={outcome:passed?'independent-correct':'critical-failure',result:passed?'独立正确':'关键失败',score:passed?4:0,critical_error:!passed,consumesCycle:true,rewardEligible:passed,rewardRecorded:passed,reason:'实际测试回执'}
    u1={...u1,isDue:false,cycle:'u1-next',revision:2,history:[event]}
    return Response.json({...identity,unitId:'u1',unit:u1,event,attemptId:'focus-turn',receiptId:'focus-turn-r',authorization:{scopeId:'s-cli',grantId:'g-cli',grantVersion:2},usage:{provider:{mode:'cli',model:'fixture-cli',runnerId:'codex-cli-evaluation-v1'},receiptId:'focus-turn-r',feeCents:null}})
   }
   return Response.json({}, {status:404})
  }))
  render(<E6ReviewPanel access={access}/>)
  const start=await screen.findByRole('button',{name:'开始预算内复习'});start.focus();fireEvent.click(start)
  await screen.findByText(u1.question);expect(m.scroll).toHaveBeenCalledTimes(1)
  await chooseCli()
  fireEvent.change(screen.getByLabelText('复习回答'),{target:{value:'实际测试回答'}})
  const submit=screen.getByRole('button',{name:'确认复习评分'});submit.focus();fireEvent.click(submit)
  await screen.findByText(u2.question)
  expect(screen.getByTestId('e6-review-receipt')).toBeTruthy()
  expect(m.scroll).toHaveBeenCalledTimes(passed?2:1)
  if(passed)expect(document.activeElement).toBe(questionHeading())
  else expect(document.activeElement).not.toBe(questionHeading())
  expect(requests.filter(p=>p.endsWith('/turn'))).toHaveLength(1)
 }finally{m.restore()}
})
test('HTTP assessment failure retains original question and never re-focuses or scrolls',async()=>{
 const m=installQuestionScrollSpy()
 try{
  const u=unit(),q=queue([u]);let turns=0
  vi.stubGlobal('fetch',vi.fn(async(input:string)=>{
   const p=route(input)
   if(p.endsWith('/reviews'))return Response.json(wire(q))
   if(p.endsWith('/batch/preview'))return Response.json({...identity,mode:'scheduled',selected:[u],uncovered:[],plannedMinutes:2,remainingMinutes:10,availableBudgetMinutes:12})
   if(p.endsWith('/agent/cli/ready'))return Response.json(ready)
   if(p.endsWith('/turn')){turns++;return Response.json({detail:'合成评分失败'},{status:409})}
   return Response.json({}, {status:404})
  }))
  render(<E6ReviewPanel access={access}/>)
  const start=await screen.findByRole('button',{name:'开始预算内复习'});start.focus();fireEvent.click(start)
  await screen.findByText(u.question);expect(m.scroll).toHaveBeenCalledTimes(1)
  await chooseCli();fireEvent.change(screen.getByLabelText('复习回答'),{target:{value:'实际测试回答'}})
  const submit=screen.getByRole('button',{name:'确认复习评分'});submit.focus();fireEvent.click(submit)
  await screen.findByRole('alert')
  expect(screen.getByText(u.question)).toBeTruthy();expect(m.scroll).toHaveBeenCalledTimes(1);expect(turns).toBe(1)
 }finally{m.restore()}
})

test('old scope deferred selection cannot focus a remounted review',async()=>{
 const m=installQuestionScrollSpy()
 try{
  const old=unit(),newAccess={...access,path:'D:/synthetic-next-workspace',workspaceId:'other-w',profileInstanceId:'other-p'};let settle:((r:Response)=>void)|undefined
  vi.stubGlobal('fetch',vi.fn(async(input:string)=>{
   const url=new URL(input,'http://localhost'),p=url.pathname
   if(p.endsWith('/reviews')){
    if(url.searchParams.get('path')===newAccess.path)return Response.json({...wire(queue([])),workspaceId:newAccess.workspaceId,profileInstanceId:newAccess.profileInstanceId})
    return Response.json(wire(queue([old])))
   }
   if(p.endsWith('/batch/preview'))return new Promise<Response>(resolve=>{settle=resolve})
   return Response.json({}, {status:404})
  }))
  const {rerender}=render(<E6ReviewPanel access={access}/>)
  const start=await screen.findByRole('button',{name:'开始预算内复习'});start.focus();fireEvent.click(start)
  await waitFor(()=>expect(settle).toBeDefined())
  rerender(<E6ReviewPanel access={newAccess}/>)
  await screen.findByText('无实际到期单元。')
  await act(async()=>{settle!(Response.json({...identity,mode:'scheduled',selected:[old],uncovered:[],plannedMinutes:2,remainingMinutes:10,availableBudgetMinutes:12}));await Promise.resolve()})
  expect(screen.queryByText(old.question)).toBeNull()
  expect(m.scroll).not.toHaveBeenCalled()
 }finally{m.restore()}
})

test('assistive cancellation invalidates pending submit focus even when an authoritative late receipt advances the actual unit',async()=>{
 const m=installQuestionScrollSpy()
 try{
  let u1=unit();const u2=unit('u2'),calls:string[]=[]
  let settle:((r:Response)=>void)|undefined,turnKey:string|undefined
  vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
   const p=route(input),d=data(init);calls.push(p)
   if(p.endsWith('/reviews'))return Response.json(wire(queue([u1,u2])))
   if(p.endsWith('/batch/preview'))return Response.json({...identity,mode:'scheduled',selected:[u1,u2],uncovered:[],plannedMinutes:4,remainingMinutes:8,availableBudgetMinutes:12})
   if(p.endsWith('/agent/cli/ready'))return Response.json(ready)
   if(p.endsWith('/turn')){turnKey=d.requestKey;return new Promise<Response>(resolve=>{settle=resolve})}
   if(p.endsWith('/cancel')){expect(d.requestKey).toBe(turnKey);return Response.json({...identity,unitId:'u1'})}
   return Response.json({}, {status:404})
  }))
  render(<E6ReviewPanel access={access}/>)
  const start=await screen.findByRole('button',{name:'开始预算内复习'});start.focus();fireEvent.click(start)
  await screen.findByText(u1.question);expect(m.scroll).toHaveBeenCalledTimes(1)
  await chooseCli()
  fireEvent.change(screen.getByLabelText('复习回答'),{target:{value:'实际测试回答'}})
  const submit=screen.getByRole('button',{name:'确认复习评分'});submit.focus();fireEvent.click(submit)
  await waitFor(()=>expect(settle).toBeDefined())
  expect(turnKey).toBeTruthy()
  // Deliberately click without pointerdown, keydown or focusin: an assistive
  // activation must cancel focus itself rather than rely on global events.
  fireEvent.click(screen.getByRole('button',{name:'取消本次实际评估'}))
  await screen.findByText('已请求取消实际评分；以最终回执为准。')
  const event:E6Event={outcome:'independent-correct',result:'独立正确',score:4,critical_error:false,consumesCycle:true,rewardEligible:true,rewardRecorded:true,reason:'实际测试回执'}
  u1={...u1,isDue:false,cycle:'u1-next',revision:2,history:[event]}
  await act(async()=>{settle!(Response.json({...identity,unitId:'u1',unit:u1,event,attemptId:'late-turn',receiptId:'late-turn-r',authorization:{scopeId:'s-cli',grantId:'g-cli',grantVersion:2},usage:{provider:{mode:'cli',model:'fixture-cli',runnerId:'codex-cli-evaluation-v1'},receiptId:'late-turn-r',feeCents:null}}))})
  await screen.findByText(u2.question)
  expect(screen.getByTestId('e6-review-receipt')).toBeTruthy()
  expect(m.scroll).toHaveBeenCalledTimes(1);expect(document.activeElement).not.toBe(questionHeading())
  expect(calls.filter(p=>p.endsWith('/turn'))).toHaveLength(1);expect(calls.filter(p=>p.endsWith('/cancel'))).toHaveLength(1)
 }finally{m.restore()}
})
test('a direct-open ticket cannot re-arm under a replacement access token in the same mounted panel',async()=>{
 const m=installQuestionScrollSpy(),origin=document.createElement('button')
 document.body.append(origin);origin.focus()
 const ticket=createReviewQuestionIntent(origin,{deferViewport:true})
 try{
  const old=unit(),fresh={...old,question:'实际新会话复习问题'},updated={...access,token:'t-next'}
  let settle:((r:Response)=>void)|undefined
  const detailTokens:string[]=[]
  vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
   const p=route(input),token=new Headers(init?.headers).get('X-Session')
   if(p.endsWith('/reviews'))return Response.json(wire(queue([token===access.token?old:fresh])))
   if(p.endsWith('/units/u1')){
    detailTokens.push(token??'')
    if(token===access.token)return new Promise<Response>(resolve=>{settle=resolve})
    if(token===updated.token)return Response.json(detail(fresh))
   }
   return Response.json({}, {status:404})
  }))
  const {rerender}=render(<E6ReviewPanel access={access} targetReviewUnitId='u1' openQuestionIntent={ticket}/>)
  await waitFor(()=>expect(settle).toBeDefined())
  expect(ticket.cancelled).toBe(false)
  rerender(<E6ReviewPanel access={updated} targetReviewUnitId='u1' openQuestionIntent={ticket}/>)
  await screen.findByText(fresh.question)
  await act(async()=>{settle!(Response.json(detail(old)))})
  expect(detailTokens).toEqual([access.token,updated.token])
  expect(ticket.cancelled).toBe(true);expect(screen.queryByText(old.question)).toBeNull()
  expect(m.scroll).not.toHaveBeenCalled();expect(document.activeElement).toBe(origin)
 }finally{ticket.cancel();origin.remove();m.restore()}
})
test('same-context StrictMode effect replay still permits the initial direct-open ticket exactly once',async()=>{
 const m=installQuestionScrollSpy(),origin=document.createElement('button')
 document.body.append(origin);origin.focus()
 const ticket=createReviewQuestionIntent(origin,{deferViewport:true})
 try{
  const u=unit();let queues=0
  vi.stubGlobal('fetch',vi.fn(async(input:string)=>{
   const p=route(input)
   if(p.endsWith('/reviews')){queues++;return Response.json(wire(queue([u])))}
   if(p.endsWith('/units/u1'))return Response.json(detail(u))
   return Response.json({}, {status:404})
  }))
  render(<StrictMode><E6ReviewPanel access={access} targetReviewUnitId='u1' openQuestionIntent={ticket}/></StrictMode>)
  await screen.findByText(u.question)
  expect(queues).toBeGreaterThanOrEqual(2)
  expect(document.activeElement).toBe(questionHeading());expect(m.scroll).toHaveBeenCalledTimes(1)
 }finally{ticket.cancel();origin.remove();m.restore()}
})

test.each([false,true])('split score receipt/refresh native reflow reaches next actual unit; stable manual movement=%s',async(manual)=>{
 const m=installQuestionScrollSpy()
 let callbackId=0,tick=3325.2;const frames=new Map<number,FrameRequestCallback>()
 const clock=vi.spyOn(performance,'now').mockImplementation(()=>tick)
 const frame=vi.spyOn(window,'requestAnimationFrame').mockImplementation(cb=>{frames.set(++callbackId,cb);return callbackId})
 const cancelFrame=vi.spyOn(window,'cancelAnimationFrame').mockImplementation(id=>{frames.delete(id)})
 const flushFrames=()=>{const callbacks=[...frames.values()];frames.clear();for(const cb of callbacks)cb(tick)}
 try{
  let u1=unit();const u2=unit('u2')
  let settleTurn:((r:Response)=>void)|undefined,settleRefresh:((r:Response)=>void)|undefined
  vi.stubGlobal('fetch',vi.fn(async(input:string)=>{
   const p=route(input)
   if(p.endsWith('/reviews')){if(!u1.isDue)return new Promise<Response>(resolve=>{settleRefresh=resolve});return Response.json(wire(queue([u1,u2])))}
   if(p.endsWith('/batch/preview'))return Response.json({...identity,mode:'scheduled',selected:[u1,u2],uncovered:[],plannedMinutes:4,remainingMinutes:8,availableBudgetMinutes:12})
   if(p.endsWith('/agent/cli/ready'))return Response.json(ready)
   if(p.endsWith('/turn'))return new Promise<Response>(resolve=>{settleTurn=resolve})
   return Response.json({}, {status:404})
  }))
  render(<E6ReviewPanel access={access}/>)
  const start=await screen.findByRole('button',{name:'开始预算内复习'});start.focus();fireEvent.click(start)
  await screen.findByText(u1.question);expect(m.scroll).toHaveBeenCalledTimes(1)
  await chooseCli();fireEvent.change(screen.getByLabelText('复习回答'),{target:{value:'实际测试回答'}})
  const panel=screen.getByTestId('e6-review-panel'),submit=screen.getByRole('button',{name:'确认复习评分'})
  panel.scrollTop=1088;submit.focus();fireEvent.click(submit)
  await waitFor(()=>expect(settleTurn).toBeDefined())
  expect(frames.size).toBeGreaterThan(0)
  tick=3337.9;panel.scrollTop=1034;act(flushFrames)
  tick=3663.3;const event:E6Event={outcome:'independent-correct',result:'独立正确',score:4,critical_error:false,consumesCycle:true,rewardEligible:true,rewardRecorded:true,reason:'实际测试回执'}
  u1={...u1,isDue:false,cycle:'u1-next',revision:2,history:[event]}
  await act(async()=>{settleTurn!(Response.json({...identity,unitId:'u1',unit:u1,event,attemptId:'split-turn',receiptId:'split-turn-r',authorization:{scopeId:'s-cli',grantId:'g-cli',grantVersion:2},usage:{provider:{mode:'cli',model:'fixture-cli',runnerId:'codex-cli-evaluation-v1'},receiptId:'split-turn-r',feeCents:null}}))})
  await waitFor(()=>expect(settleRefresh).toBeDefined())
  expect(submit.isConnected).toBe(false);expect(panel.querySelector(':scope > article.e6-result')).not.toBeNull()
  expect(frames.size).toBeGreaterThan(0)
  tick=3673;panel.scrollTop=1290;act(flushFrames)
  // No synthetic wheel: raw movement after the owned layout completed must
  // still be detected before the fresh queue / next unit is committed.
  if(manual)panel.scrollTop=1390
  tick=3713.3;await act(async()=>{settleRefresh!(Response.json(wire(queue([u1,u2]))))})
  await screen.findByText(u2.question)
  expect(screen.getByTestId('e6-review-receipt')).toBeTruthy()
  expect(m.scroll).toHaveBeenCalledTimes(manual?1:2)
  if(manual)expect(document.activeElement).not.toBe(questionHeading())
  else expect(document.activeElement).toBe(questionHeading())
  expect(document.activeElement).not.toBe(screen.getByLabelText('复习回答'))
 }finally{clock.mockRestore();frame.mockRestore();cancelFrame.mockRestore();m.restore()}
})

test('direct enabled due review accepts actual answer without user authority controls',async()=>{
 let u=unit();const provider={mode:'local',model:'fixture',nativeTools:'supported',directEnabled:true};let turns=0
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=data(init)
  if(p.endsWith('/reviews'))return Response.json(wire(queue([u],{provider})))
  if(p.endsWith('/units/u1'))return Response.json({...detail(u),provider})
  if(p.endsWith('/turn')){turns++;expect(d.grantId).toBeUndefined();expect(d.scopeId).toBeUndefined();expect(d.early).toBe(false);expect(d.answer).toBe('独立实际回答')
   const event:E6Event={result:'独立正确',score:4,confidence:'high',reason:'独立真实依据',mode:'独立',stage:2,days:7,due:'2027-01-02T09:00:00+00:00',next:'u1-cycle2',consumesCycle:true,rewardEligible:true,rewardRecorded:true,early:false,evaluationReceipt:{id:'receipt1'},at:'2026-12-26T09:00:00+00:00'}
   u={...u,cycle:'u1-cycle2',revision:2,isDue:false,stage:2,due:event.due!,actualState:'stable',history:[event]}
   return Response.json({...identity,unitId:'u1',unit:u,event,attemptId:'attempt1',receiptId:'receipt1',authorization:{scopeId:'internal',grantId:'internal',grantVersion:2}})
  }
  return Response.json({}, {status:404})
 }))
 await target(u);expect(turns).toBe(0);expect(screen.queryByText(/评估服务与任务授权/)).toBeNull()
 fireEvent.change(screen.getByLabelText('复习回答'),{target:{value:'独立实际回答'}})
 fireEvent.click(screen.getByRole('button',{name:'确认复习评分'}))
 await waitFor(()=>expect(screen.getAllByTestId('e6-review-receipt').length).toBeGreaterThan(0))
 expect(turns).toBe(1)
})

test('review uncertain replay retains answer and terminal failure enables new key only on explicit click',async()=>{
 let u=unit();const provider={mode:'local',model:'fixture',nativeTools:'supported',directEnabled:true};const sent:{requestKey:string;answer:string}[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=route(input),d=data(init)
  if(p.endsWith('/reviews'))return Response.json(wire(queue([u],{provider})))
  if(p.endsWith('/units/u1'))return Response.json({...detail(u),provider})
  if(p.endsWith('/turn')){sent.push(d)
   if(sent.length===1)return Response.json({detail:'请求状态未知'},{status:409})
   if(sent.length===2)return Response.json({detail:{code:'review-attempt-failed'}},{status:409})
   const event:E6Event={result:'独立正确',score:4,confidence:'high',reason:'独立真实依据',mode:'独立',stage:2,days:7,due:'2027-01-02T09:00:00+00:00',next:'u1-cycle2',consumesCycle:true,rewardEligible:true,rewardRecorded:true,early:false,evaluationReceipt:{id:'receipt1'},at:'2026-12-26T09:00:00+00:00'}
   u={...u,cycle:'u1-cycle2',revision:2,isDue:false,stage:2,due:event.due!,actualState:'stable',history:[event]}
   return Response.json({...identity,unitId:'u1',unit:u,event,attemptId:'attempt1',receiptId:'receipt1',authorization:{scopeId:'internal',grantId:'internal',grantVersion:2}})
  }
  return Response.json({}, {status:404})
 }))
 await target(u);const answer=screen.getByLabelText<HTMLTextAreaElement>('复习回答');fireEvent.change(answer,{target:{value:'独立实际回答'}})
 fireEvent.click(screen.getByRole('button',{name:'确认复习评分'}));await screen.findByRole('alert');expect(sent).toHaveLength(1);expect(answer.value).toBe('独立实际回答')
 fireEvent.click(screen.getByRole('button',{name:'确认复习评分'}));const retry=await screen.findByRole('button',{name:'重新发起复习评分（可能再次计费）'})
 expect(sent[1].requestKey).toBe(sent[0].requestKey);expect(answer.value).toBe('独立实际回答')
 fireEvent.click(retry);await waitFor(()=>expect(screen.getAllByTestId('e6-review-receipt').length).toBeGreaterThan(0))
 expect(sent).toHaveLength(3);expect(sent[2].requestKey).not.toBe(sent[1].requestKey);expect(sent[2].answer).toBe('独立实际回答')
})
