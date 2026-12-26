import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {E1Planner} from './E1Planner'
import {E1GoalPanel} from './E1GoalPanel'
import type {E1Goal,E1Plan} from './E1LearningClient'

const goal:E1Goal={id:'g1',revision:1,state:'active',effectiveActive:true,currentStatus:'pending',types:['实践'],scope:'独立项目实践',deadline:'2031-01-01',outcome:'证明个人实现',dayBudgetMinutes:50,restDays:[],stageRecords:[{id:'s1',title:'实际核验',taskId:'task-evidence',done:false}],conditionMode:'all',conditions:[],evidence:[],assessment:{status:'pending',conditions:[],metrics:{mock:[],official:[],independent:[]}},history:[]}
const today=new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,10)
const plan:E1Plan={version:2,budget:60,rest:[],startup:false,autoReplan:false,tasks:[{id:'task-plan',kind:'manual',title:'提交项目成果',goal:'g1',stageId:'s1',shared:[],day:today,minutes:25,done:false,locked:true},{id:'r1',kind:'review',title:'实际到期复习',goal:'g1',shared:[],day:today,minutes:4,done:false,locked:false,reviewUnitId:'real-review',reviewCycle:'1'}]}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

test('planner uses stable task IDs and real conflicts; manual completion is separate from mastery and review is not manually completed',async()=>{
 const calls:{path:string;data:any}[]=[];let current=plan
 const fetch=vi.fn(async(input:string,init?:RequestInit)=>{const route=new URL(input,'http://localhost').pathname,data=init?.body?JSON.parse(String(init.body)):null;calls.push({path:route,data})
  if(route.endsWith('/goals'))return Response.json({workspaceId:'w',goals:[goal]})
  if(route.endsWith('/plan'))return Response.json(current)
  if(route.endsWith('/plan/preview')){const conflict=data.action==='replan';return Response.json({version:current.version,previewToken:conflict?'blocked':'p',after:conflict?current:{...current,tasks:current.tasks.map(t=>t.id===data.task.id?{...t,...data.task}:t)},changes:[],conflicts:conflict?[{code:'authorization-required',message:'尚未授权实际自动调整'}]:[],canConfirm:!conflict})}
  if(route.endsWith('/plan/confirm')){current={...current,version:3,tasks:current.tasks.map(t=>t.id==='task-plan'?{...t,done:true}:t)};return Response.json({plan:current,receiptId:'receipt'})}
  return Response.json({})
 });vi.stubGlobal('fetch',fetch)
 const assess=vi.fn();render(<E1Planner path="fixture" token="t" workspaceId="w" onOpenAssessment={assess}/>)
 const manual=await screen.findByText('提交项目成果'),row=manual.closest<HTMLElement>('article')!,review=screen.getByText('实际到期复习').closest<HTMLElement>('article')!
 expect(row.getAttribute('data-e1-task-id')).toBe('task-plan');expect(row.getAttribute('data-e1-task-locked')).toBe('true')
 expect(within(review).queryByText('标记计划事项完成')).toBeNull();fireEvent.click(within(review).getByRole('button',{name:'进入实际复习'}));expect(assess).toHaveBeenCalledWith(expect.objectContaining({reviewUnitId:'real-review'}))
 fireEvent.click(screen.getByText('授权内调整未锁定任务与复习'));fireEvent.click(screen.getByTestId('v2r-e1-replan-preview'))
 const blocked=await screen.findByTestId('v2r-e1-plan-diff');expect(within(blocked).getByText('尚未授权实际自动调整')).toBeTruthy();expect((within(blocked).getByTestId('v2r-e1-plan-confirm') as HTMLButtonElement).disabled).toBe(true)
 fireEvent.click(within(blocked).getByRole('button',{name:'取消预览'}));expect(calls.some(c=>c.path.endsWith('/confirm'))).toBe(false)
 fireEvent.click(within(row).getByText('任务操作'));fireEvent.click(within(row).getByRole('button',{name:'标记计划事项完成'}))
 const diff=await screen.findByTestId('v2r-e1-plan-diff');expect(calls.find(c=>c.path.endsWith('/preview')&&c.data.action==='upsert')?.data.task).toMatchObject({id:'task-plan',locked:true,done:true,stageId:'s1'})
 expect(calls.some(c=>c.path.endsWith('/confirm'))).toBe(false);fireEvent.click(within(diff).getByTestId('v2r-e1-plan-confirm'))
 await waitFor(()=>expect(screen.getByText('计划事项已完成')).toBeTruthy());expect(calls.filter(c=>c.path.endsWith('/confirm'))).toHaveLength(1)
})

test('goal interview can be a standalone outcome, remains unconfigured without actual evidence and uses explicit preview then confirm',async()=>{
 let goals:E1Goal[]=[];const calls:{path:string;data:any}[]=[];let actual=goal
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{const route=new URL(input,'http://localhost').pathname,data=init?.body?JSON.parse(String(init.body)):null;calls.push({path:route,data})
  if(route.endsWith('/goals'))return Response.json({workspaceId:'w',goals})
  if(route.endsWith('/goals/preview')){actual={...goal,...data.draft,id:'new-goal',currentStatus:'unconfigured',assessment:{status:'unconfigured',conditions:[],metrics:{mock:[],official:[],independent:[]}}};return Response.json({previewToken:'goal-p',operation:data.operation,before:null,after:actual,impact:{scheduleChanged:false,knowledgeChanged:false,rewardsChanged:false,historyRetained:true},blocking:[]})}
  if(route.endsWith('/goals/confirm')){goals=[actual];return Response.json({changeId:'real-goal-receipt',goal:actual,operation:'create',workspaceId:'w'})}
  return Response.json({})
 }))
 render(<E1GoalPanel path="fixture" token="t" workspaceId="w" initialGoal={{types:['实践'],scope:'独立实现',deadline:'2031-01-01',outcome:'实际证明个人贡献'}}/>);await screen.findByTestId('v2r-e1-goal-interview')
 fireEvent.click(screen.getByRole('button',{name:'下一步：约定证据'}));fireEvent.click(screen.getByTestId('v2r-e1-goal-preview'))
 const preview=await screen.findByTestId('v2r-e1-goal-diff');expect(within(preview).getByText(/未约定达标条件/)).toBeTruthy();expect(calls.find(c=>c.path.endsWith('/preview'))?.data.draft).toMatchObject({scope:'独立实现',conditions:[],stageRecords:[],dayBudgetMinutes:null});expect(calls.some(c=>c.path.endsWith('/confirm'))).toBe(false)
 fireEvent.click(within(preview).getByTestId('v2r-e1-goal-confirm'));await screen.findByText(/实际确认已保存/);expect(screen.getByText('独立实现',{exact:true})).toBeTruthy();expect(calls.filter(c=>c.path.endsWith('/confirm'))).toHaveLength(1)
})
