import {afterEach,beforeEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {G3VerificationRoute} from './G3VerificationRoute'
import {DisplayContext,translateInterfaceText} from './Display'
import {useState} from 'react'
const target={plotId:'p',knowledgeId:'k',noteId:'n'}
const task={id:'task-1',body_id:'k',source:'外部成果',scope:'真实任务',evidence:'实际合成证明',output:'实验',difficulty:'普通知识学习',core:false,criteria:[{dimension:'实践',standard:'实际测试'}]}
const profile={mode:'local',configured:true,endpoint:'http://127.0.0.1:9090/v1',model:'local-fixture'}
const projectOptions={workspaceId:'w',profileInstanceId:'p',knowledgeOptions:[{knowledgeId:'k',title:'知识A',planetId:'planet1',galaxyId:'g1'}],planetOptions:[{planetId:'planet1',title:'实际星球'}],relationOptions:[],examOptions:[]}
const showModal=HTMLDialogElement.prototype.showModal,close=HTMLDialogElement.prototype.close
beforeEach(()=>{HTMLDialogElement.prototype.showModal=function(){this.open=true};HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new Event('close'))};sessionStorage.clear();localStorage.clear()})
afterEach(()=>{cleanup();vi.unstubAllGlobals();HTMLDialogElement.prototype.showModal=showModal;HTMLDialogElement.prototype.close=close})
function mock({existing=false,valid=true,online=false}:{existing?:boolean;valid?:boolean;online?:boolean}={}){
 const writes:{url:string;body:Record<string,unknown>}[]=[]
 const calls:string[]=[]
 vi.stubGlobal('fetch',async(input:RequestInfo|URL,init?:RequestInit)=>{const url=new URL(String(input),'http://localhost');calls.push(url.pathname);if(init?.method==='POST')writes.push({url:url.pathname,body:JSON.parse(String(init.body))});if(url.pathname==='/api/v2/learning-overview')return Response.json({workspaceId:'w',target:{...target,knowledgeId:valid?'k':'wrong',name:'知识A',verificationTasks:existing?[{id:'task-1'}]:[],nextAction:existing?'open-verification':'create-verification'}})
  if(url.pathname==='/api/v2/learning/projects'){
    if(init?.method==='POST')return Response.json({...projectOptions,project:{id:'project1',title:'实际新项目',revision:1,versions:[],artifacts:[],claims:[],items:[]}})
    return Response.json({...projectOptions,projects:[]})
   }
   if(url.pathname==='/api/v1/tasks')return Response.json(init?.method==='POST'?task:[task]);if(url.pathname==='/api/v2/guide/settings')return Response.json(online?{...profile,mode:'online'}:profile)
  if(url.pathname==='/api/v2/learning/evaluation/tasks/task-1')return Response.json({workspaceId:'w',profileInstanceId:'p',taskId:task.id,criteria:task.criteria,state:{count:0,limit:2,revision:1,current:null,history:[]},provider:{mode:online?'online':'local',model:profile.model,nativeTools:'supported'},scopeTarget:{galaxyIds:['g1'],noteIds:[],eligible:true,reason:null},managed:false,cliProviders:[]});return Response.json({})})
 return {writes,calls}
}
test('new target validates exact server identity and opens only the modern E4 project submission on demand',async()=>{
 const {writes,calls}=mock();render(<G3VerificationRoute path="p" token="t" workspaceId="w" target={target} onDismiss={()=>{}}/>)
 const submit=await screen.findByRole('button',{name:'提交成果'})
 expect(screen.getByText('知识A')).toBeTruthy()
 expect(calls).not.toContain('/api/v2/learning/projects');expect(calls).not.toContain('/api/v1/tasks')
 expect(screen.queryByTestId('v2r-g3-verification-dialog')).toBeNull()
 fireEvent.click(submit);const dialog=await screen.findByTestId('e4-project-dialog')
 await within(dialog).findByText('还没有项目成果记录。')
 expect(within(dialog).getByLabelText('项目名称')).toHaveProperty('value','')
 expect(writes).toHaveLength(0)
})
test('stale or mismatched knowledge target refuses even the task form',async()=>{
 const {writes,calls}=mock({valid:false});render(<G3VerificationRoute path="p" token="t" workspaceId="w" target={target} onDismiss={()=>{}}/>);expect(await screen.findByRole('alert')).toBeTruthy();expect(screen.queryByTestId('v2r-g3-verification-dialog')).toBeNull();expect(screen.queryByTestId('e4-project-dialog')).toBeNull();expect(calls).not.toContain('/api/v1/tasks');expect(calls).not.toContain('/api/v2/learning/projects');expect(writes).toHaveLength(0)
})
test('existing target uses current matching task and requires explicit E3 authorization; localStorage cannot dispatch',async()=>{
 const {writes,calls}=mock({existing:true});localStorage.setItem('ai-address','http://127.0.0.1:8999');render(<G3VerificationRoute path="p" token="t" workspaceId="w" target={{...target,taskId:'task-1'}} onDismiss={()=>{}}/>);const ask=await screen.findByRole('button',{name:'开始独立核验'});expect(ask).toHaveProperty('disabled',true);fireEvent.click(ask);expect(writes).toHaveLength(0);expect(calls).toContain('/api/v2/learning/evaluation/tasks/task-1');expect(calls).not.toContain('/api/v1/tasks/task-1/verification')
})
test('online guide configuration cannot silently become a legacy local model call',async()=>{
 const {writes}=mock({existing:true,online:true});render(<G3VerificationRoute path="p" token="t" workspaceId="w" target={{...target,taskId:'task-1'}} onDismiss={()=>{}}/>);const ask=await screen.findByRole('button',{name:'开始独立核验'});expect(ask).toHaveProperty('disabled',true);fireEvent.click(screen.getByText(/评估服务与任务授权/));expect(await screen.findByText(/明确允许在上述预算内产生在线费用/)).toBeTruthy();expect(writes).toHaveLength(0)
})

test('explicit E4 project creation is scoped, not a V1 task or a mastery write',async()=>{
 const {writes,calls}=mock();render(<G3VerificationRoute path="p" token="t" workspaceId="w" target={target} onDismiss={()=>{}}/>)
 fireEvent.click(await screen.findByRole('button',{name:'提交成果'}));const dialog=await screen.findByTestId('e4-project-dialog')
 await within(dialog).findByText('还没有项目成果记录。')
 fireEvent.change(within(dialog).getByLabelText('项目名称'),{target:{value:'实际新项目'}});expect(writes).toHaveLength(0)
 fireEvent.click(within(dialog).getByRole('button',{name:'创建项目记录'}))
 await waitFor(()=>expect(writes).toHaveLength(1))
 expect(writes[0]).toMatchObject({url:'/api/v2/learning/projects',body:{path:'p',title:'实际新项目',expectedProfileInstanceId:'p'}})
 expect(calls).not.toContain('/api/v1/tasks');expect(calls.filter(x=>x==='/api/v2/learning-overview')).toHaveLength(1)
})

test.each([{lang:'zh-CN',question:'请解释该知识的实际原理',label:'提交实际核验回答'},{lang:'en',question:'Explain how this knowledge works.',label:'Submit answer'}])('one actual plot CTA starts direct evaluation: $lang',async({lang,question,label})=>{
 const prior=document.documentElement.lang;document.documentElement.lang=lang
 const writes:any[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const route=new URL(input,'http://localhost').pathname
  if(route.endsWith('/plots/p'))return Response.json({workspaceId:'w',profileInstanceId:'p',...target,name:'知识A',binding:'a'.repeat(64),canStart:true})
  if(route.endsWith('/plots/p/start')){const data=JSON.parse(String(init?.body));writes.push(data);return Response.json({workspaceId:'w',profileInstanceId:'p',...target,taskId:'direct-task'})}
  if(route.endsWith('/tasks/direct-task'))return Response.json({workspaceId:'w',profileInstanceId:'p',taskId:'direct-task',criteria:[{dimension:'理解',standard:'实际原理'}],state:{count:1,limit:2,revision:1,current:{index:0,question},history:[]},provider:{directEnabled:true,mode:'local',model:'fixture',nativeTools:'supported'},scopeTarget:{galaxyIds:['g1'],noteIds:[],eligible:true,reason:null},managed:true,plotBound:true,cliProviders:[]})
  return Response.json({}, {status:404})
 }))
 function Flow(){const [open,setOpen]=useState(false);return open?<G3VerificationRoute path="p" token="t" workspaceId="w" profileInstanceId="p" target={target} startOnOpen onDismiss={()=>{}}/>:<button onClick={()=>setOpen(true)}>开始核验</button>}
 try{
  render(<DisplayContext.Provider value={s=>translateInterfaceText(lang==='en'?'en':'zh',s)}><Flow/></DisplayContext.Provider>)
  expect(writes.length).toBe(0);fireEvent.click(screen.getByRole('button',{name:'开始核验'}))
  await screen.findByText(question);expect(writes).toHaveLength(1);expect(writes[0]).toMatchObject({questionLanguage:lang,expectedBinding:'a'.repeat(64),expectedProfileInstanceId:'p'});expect(writes[0].grantId).toBeUndefined();expect(writes[0].scopeId).toBeUndefined()
  expect(screen.getByRole('button',{name:label})).toBeTruthy();expect(screen.queryByText(/评估服务与任务授权/)).toBeNull();expect(screen.queryByText(/附上本项已提交/)).toBeNull();expect(screen.queryByTestId('e4-project-dialog')).toBeNull()
 }finally{document.documentElement.lang=prior}
})
