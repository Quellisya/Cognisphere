import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {E6ExamReviewBridge} from './E6ExamReviewBridge'
import type {E6Unit} from './E6ReviewClient'
const identity={workspaceId:'w',profileInstanceId:'p'},access={path:'C:/synthetic-exam',token:'t',...identity}
const candidate={examId:'actual-exam',examRevision:3,itemIndex:4,unitId:'due1',unitRevision:1,cycle:'cycle1',sourceDigest:'a'.repeat(64),criterion:{dimension:'理解',standard:'真实冻结判据'},scopeTarget:{galaxyIds:['g1'],noteIds:['context1']},dueAt:'2026-12-26T00:00:00+00:00'}
const scopeTarget={eligible:true,reason:null,galaxyIds:['g1'],noteIds:[]}
const unit:E6Unit={id:'due1',unitId:'due1',cycle:'cycle1',revision:1,knowledgeId:'k1',scopeBodyIds:['k1'],scope:'真实知识',question:'实际冻结问题',standard:candidate.criterion.standard,dimension:candidate.criterion.dimension,due:candidate.dueAt,stage:1,minutes:2,risk:2,actualState:'due',prediction:null,scopeTarget,history:[],isDue:true}
const provider={mode:'skip',model:'',nativeTools:'untested'},cliProviders=[{provider:'codex',models:['fixture-cli'],configured:true,canStart:false,status:'configured-unprobed'},{provider:'claude',models:[],configured:false,canStart:false,status:'isolation_required'}]
const ready=[{provider:'codex',models:['fixture-cli'],enabled:false,canStart:true,status:'probe_passed',actualMcp:null},{provider:'claude',enabled:false,canStart:false,status:'isolation_required',actualMcp:null}]
const preview=(covered:boolean)=>({...identity,examId:candidate.examId,examRevision:candidate.examRevision,previewOnly:true,requiresIndependentAdjudication:true,dueCount:covered?2:1,coveredCount:covered?1:0,candidates:covered?[candidate]:[],uncovered:[{unitId:'uncovered'}],unavailableItems:[]})
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
test('real exam preview selects exact frozen item; explicit independent declaration and CLI readiness required',async()=>{
 let complete=false;const writes:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{const url=new URL(input,'http://localhost'),p=url.pathname,d=JSON.parse(String(init?.body??'{}'));if(init?.method==='POST')writes.push(p)
  if(p.endsWith('/preview')){expect(url.searchParams.get('revision')).toBe('3');return Response.json(preview(!complete))}
  if(p.endsWith('/units/due1'))return Response.json({...identity,unit,provider,cliProviders})
  if(p.endsWith('/agent/cli/ready'))return Response.json(ready)
  if(p.endsWith('/turn')){
   expect(d.examSource).toEqual({examId:'actual-exam',examRevision:3,itemIndex:4,sourceDigest:candidate.sourceDigest,independent:true,contextNoteIds:['context1']});expect(d.cli.noteIds).toBeUndefined()
   expect(d.answer).toBe('');expect(d.early).toBe(false);expect(d.cycle).toBe('cycle1');expect(d.revision).toBe(1);expect(d.scopeId).toBeUndefined()
   expect(d.cli).toMatchObject({provider:'codex',model:'fixture-cli',galaxyIds:['g1'],allowPaid:true,allowSubscriptionQuota:true})
   complete=true;const event={...identity,result:'独立正确',stage:2,score:4,consumesCycle:true,rewardEligible:true,due:'2027-01-02',examSource:{examId:'actual-exam',examRevision:3,itemIndex:4,sourceDigest:candidate.sourceDigest}}
   return Response.json({...identity,unitId:'due1',unit:{...unit,cycle:'next',revision:2,isDue:false,history:[event]},event,attemptId:'attempt1',receiptId:'receipt1',authorization:{scopeId:'s-cli',grantId:'g-cli'},usage:{provider:{mode:'cli',model:'fixture-cli',runnerId:'codex-cli-evaluation-v1'},receiptId:'receipt1',feeCents:null}})
  }
  return new Response('',{status:404})
 }))
 render(<E6ExamReviewBridge access={access} examId={candidate.examId} revision={candidate.examRevision}/>)
 fireEvent.click(screen.getByRole('button',{name:'预览可覆盖的实际复习'}))
 expect((await screen.findByTestId('e6-exam-review-preview')).textContent).toContain('真实到期 2 项 · 可重新核验 1 项 · 未覆盖 1 项')
 fireEvent.click(screen.getByRole('button',{name:/第 5 题/}))
 const submit=await screen.findByRole<HTMLButtonElement>('button',{name:'重新核验该实际考试证据'});expect(submit.disabled).toBe(true);expect(writes).toEqual([])
 fireEvent.click(screen.getByText(/评估服务与任务授权/));fireEvent.change(screen.getByLabelText('评估执行器'),{target:{value:'cli'}})
 fireEvent.click(screen.getByRole('button',{name:'检测 CLI 评估可用性'}));await screen.findByText(/能力预检通过；待实际评估验证/)
 fireEvent.click(screen.getByLabelText(/允许使用所选 CLI 已有订阅额度/));fireEvent.click(screen.getByLabelText(/仅授权当前实际评估范围/))
 fireEvent.click(screen.getByRole('button',{name:'确认 CLI 评估选择'}));expect(submit.disabled).toBe(true)
 fireEvent.click(screen.getByLabelText(/确认该题为我的独立作答/));expect(submit.disabled).toBe(false)
 fireEvent.click(submit);await waitFor(()=>expect(screen.getByTestId('e6-review-receipt').textContent).toContain('receipt1'))
 expect(writes.filter(p=>p.endsWith('/turn'))).toHaveLength(1);expect(screen.getByTestId('e6-exam-review-preview').textContent).toContain('可重新核验 0 项')
})
test('stale exam mapped cycle refuses selection without mutation',async()=>{
 const writes:string[]=[];vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const p=new URL(input,'http://localhost').pathname;if(init?.method==='POST')writes.push(p)
  if(p.endsWith('/preview'))return Response.json(preview(true))
  if(p.endsWith('/units/due1'))return Response.json({...identity,unit:{...unit,revision:2},provider,cliProviders})
  return new Response('',{status:404})
 }))
 render(<E6ExamReviewBridge access={access} examId={candidate.examId} revision={candidate.examRevision}/>)
 fireEvent.click(screen.getByRole('button',{name:'预览可覆盖的实际复习'}));fireEvent.click(await screen.findByRole('button',{name:/第 5 题/}))
 expect((await screen.findByRole('alert')).textContent).toContain('周期或判据已变化');expect(writes).toEqual([])
})
