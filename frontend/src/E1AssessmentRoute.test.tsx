import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {E1AssessmentRoute} from './E1AssessmentRoute'
const plot={id:'plot-current',knowledgeId:'knowledge-current',noteId:'note-current',sourceNoteId:'note-current',noteIds:['note-current'],planetId:'planet-real',name:'实际知识点',sourceMissing:false,status:'pending',stage:0}
const task={id:'task-real',body_id:'knowledge-current',scope:'真实任务',source:'个人证明',evidence:'实际独立证据',output:'真实已提交成果',criteria:[{dimension:'理解',standard:'真实核验标准'}]}
const due={id:'due-target',scope:'目标复习',dimension:'理解',standard:'实际应复习标准',question:'实际复习问题',minutes:2,cycle:'actual-cycle',dates:['2026-12-21'],prediction:null}
const other={...due,id:'due-other',scope:'无关复习'}
const unit=(d:typeof due)=>({...d,unitId:d.id,knowledgeId:d.id===due.id?'knowledge-current':'knowledge-other',taskId:'task-real',criterionIndex:0,scopeBodyIds:['knowledge-current'],revision:0,stage:1,risk:2,actualState:'due',isDue:true,due:'2026-12-21',scopeTarget:{galaxyIds:['g1'],noteIds:[],eligible:true,reason:null},history:[],reviewPaused:false})
const reviewIdentity={workspaceId:'w',profileInstanceId:'p',provider:{mode:'skip',model:'',nativeTools:'untested'},cliProviders:[]}
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
function fixture(navPlot=plot,nextAction='open-verification'){const writes:string[]=[],gets:string[]=[]
 vi.stubGlobal('fetch',async(input:RequestInfo|URL,init?:RequestInit)=>{const url=new URL(String(input),'http://localhost');if(init?.method==='POST'){writes.push(url.pathname);return Response.json({})}gets.push(url.pathname)
  if(url.pathname==='/api/v2/surface/navigation')return Response.json({workspaceId:'w',revision:1,planets:[],plots:[navPlot],links:[],references:[],routes:[]})
  if(url.pathname==='/api/v2/learning-overview')return Response.json({workspaceId:'w',target:{plotId:plot.id,noteId:plot.noteId,knowledgeId:plot.knowledgeId,name:plot.name,state:'pending',qualifiedTaskCount:0,remainingIndependentTasks:1,nextAction,verificationTasks:nextAction==='create-verification'?[]:[{id:task.id,scope:task.scope,criterionCount:1,qualifiedCriteria:0,remainingCriteria:1}]}})
  if(url.pathname==='/api/v1/tasks')return Response.json([task])
  if(url.pathname==='/api/v2/learning/evaluation/tasks/task-real')return Response.json({workspaceId:'w',profileInstanceId:'p',taskId:task.id,criteria:task.criteria,state:{credited:0,count:0,limit:3,revision:0,current:null,history:[]},provider:{mode:'local',model:'isolated',nativeTools:'supported'},scopeTarget:{galaxyIds:['g1'],noteIds:[],eligible:true,reason:null},managed:false,cliProviders:[]})
  if(url.pathname==='/api/v2/guide/settings')return Response.json({mode:'local',configured:true,endpoint:'http://127.0.0.1:9999/v1',model:'isolated'})
  if(url.pathname==='/api/v2/learning/reviews')return Response.json({...reviewIdentity,units:[unit(other),unit(due)],due:[other.id,due.id],future:[],goals:[],regions:[],trust:[],policy:{revision:0,budgetMinutes:12,scopes:{}}})
  if(url.pathname==='/api/v2/learning/reviews/units/'+due.id)return Response.json({...reviewIdentity,unit:unit(due)})
  if(url.pathname==='/api/v1/goals')return Response.json([])
  return new Response('unexpected API',{status:500})
 });return {writes,gets}}
test('actual stable target shows real assessment, task and proof with original note separate',async()=>{
 const {writes,gets}=fixture();render(<E1AssessmentRoute path="fixture" token="t" workspaceId="w" bodies={[]} target={{knowledgeId:plot.knowledgeId,plotId:plot.id,taskId:task.id}} onDismiss={()=>{}}/>)
 expect(await screen.findByText('实际知识点')).toBeTruthy();expect(await screen.findByText('真实任务')).toBeTruthy();expect(await screen.findByText(/真实已提交成果/)).toBeTruthy()
 expect(await screen.findByText('真实核验标准')).toBeTruthy();expect(screen.getByText('实际独立证据')).toBeTruthy();expect(writes).toEqual([]);expect(gets).toContain('/api/v2/learning/evaluation/tasks/task-real');expect(gets).not.toContain('/api/v1/tasks/task-real/verification')
})
test('wrong stable plot is rejected rather than reading another task or synthesizing data',async()=>{
 const {writes,gets}=fixture();render(<E1AssessmentRoute path="fixture" token="t" workspaceId="w" bodies={[]} target={{knowledgeId:plot.knowledgeId,plotId:'wrong-plot',taskId:task.id}} onDismiss={()=>{}}/>)
 expect((await screen.findByRole('alert')).textContent).toContain('实际成果或证据目标不可用');expect(gets).not.toContain('/api/v1/tasks');expect(writes).toEqual([])
})
test('review route selects exact real due unit, no random or unrelated review',async()=>{
 const {writes,gets}=fixture();render(<E1AssessmentRoute path="fixture" token="t" workspaceId="w" bodies={[]} target={{reviewUnitId:due.id}} onDismiss={()=>{}}/>)
 expect(await screen.findByText(due.question)).toBeTruthy();expect(screen.queryByText(other.scope,{selector:'article strong'})).toBeNull();expect(screen.getAllByLabelText('复习回答')).toHaveLength(1);expect(gets).toContain('/api/v2/learning/reviews/units/'+due.id);expect(gets).not.toContain('/api/v1/echoes');expect(writes).toEqual([])
})
test('exam diagnosis lists only currently real links and routes the chosen stable target without generating mastery',async()=>{
 const {writes}=fixture(),open=vi.fn();render(<E1AssessmentRoute path="fixture" token="t" workspaceId="w" bodies={[]} target={{diagnosis:{knowledgeIds:[plot.knowledgeId,'missing-knowledge'],unitIds:[due.id,'missing-unit'],reason:'实际模拟卷诊断'}}} onDismiss={()=>{}} onOpenResourceAssessment={open}/>)
 const knowledge=await screen.findByRole('button',{name:plot.name})
 expect(screen.queryByRole('button',{name:/无关复习/})).toBeNull()
 expect(screen.queryByText('missing-knowledge')).toBeNull()
 fireEvent.click(knowledge);expect(open).toHaveBeenCalledWith({knowledgeId:plot.knowledgeId,plotId:plot.id})
 fireEvent.click(screen.getByRole('button',{name:/目标复习/}));expect(open).toHaveBeenLastCalledWith({reviewUnitId:due.id})
 expect(writes).toEqual([])
})
test('new actual assessment offers one direct E4 submission after the stable plot checks, without redundant old submit or writes',async()=>{
 const {writes,gets}=fixture(plot,'create-verification')
 render(<E1AssessmentRoute path="fixture" token="t" workspaceId="w" bodies={[]} target={{knowledgeId:plot.knowledgeId,plotId:plot.id}} onDismiss={()=>{}}/>)
 expect(await screen.findByRole('button',{name:'提交成果'})).toBeTruthy()
 expect(screen.queryByRole('button',{name:'提交证明并开始实际核验'})).toBeNull()
 expect(gets).not.toContain('/api/v2/learning/projects');expect(writes).toEqual([])
})
