import {afterEach,beforeEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {G3VerificationRoute} from './G3VerificationRoute'
const target={plotId:'p',knowledgeId:'k',noteId:'n'}
const task={id:'task-1',body_id:'k',source:'外部成果',scope:'真实任务',evidence:'实际合成证明',output:'实验',difficulty:'普通知识学习',core:false,criteria:[{dimension:'实践',standard:'实际测试'}]}
const profile={mode:'local',configured:true,endpoint:'http://127.0.0.1:9090/v1',model:'local-fixture'}
const showModal=HTMLDialogElement.prototype.showModal,close=HTMLDialogElement.prototype.close
beforeEach(()=>{HTMLDialogElement.prototype.showModal=function(){this.open=true};HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new Event('close'))};sessionStorage.clear();localStorage.clear()})
afterEach(()=>{cleanup();vi.unstubAllGlobals();HTMLDialogElement.prototype.showModal=showModal;HTMLDialogElement.prototype.close=close})
function mock({existing=false,valid=true,online=false}:{existing?:boolean;valid?:boolean;online?:boolean}={}){
 const writes:{url:string;body:Record<string,unknown>}[]=[]
 const calls:string[]=[]
 vi.stubGlobal('fetch',async(input:RequestInfo|URL,init?:RequestInit)=>{const url=new URL(String(input),'http://localhost');calls.push(url.pathname);if(init?.method==='POST')writes.push({url:url.pathname,body:JSON.parse(String(init.body))});if(url.pathname==='/api/v2/learning-overview')return Response.json({workspaceId:'w',target:{...target,knowledgeId:valid?'k':'wrong',name:'知识A',verificationTasks:existing?[{id:'task-1'}]:[],nextAction:existing?'open-verification':'create-verification'}})
  if(url.pathname==='/api/v1/tasks')return Response.json(init?.method==='POST'?task:[task]);if(url.pathname==='/api/v2/guide/settings')return Response.json(online?{...profile,mode:'online'}:profile)
  if(url.pathname==='/api/v2/learning/evaluation/tasks/task-1')return Response.json({workspaceId:'w',profileInstanceId:'p',taskId:task.id,criteria:task.criteria,state:{count:0,limit:2,revision:1,current:null,history:[]},provider:{mode:online?'online':'local',model:profile.model,nativeTools:'supported'},scopeTarget:{galaxyIds:['g1'],noteIds:[],eligible:true,reason:null},managed:false,cliProviders:[]});return Response.json({})})
 return {writes,calls}
}
test('new target validates exact server identity and pre-fills only selected knowledge, never saves automatically',async()=>{
 const {writes}=mock(),dismiss=vi.fn();render(<G3VerificationRoute path="p" token="t" workspaceId="w" target={target} onDismiss={dismiss}/>);const dialog=await screen.findByTestId('v2r-g3-verification-dialog');expect(await within(dialog).findByLabelText('核验范围')).toHaveProperty('value','知识A');expect(within(dialog).getByLabelText('成果原文')).toHaveProperty('value','');expect(writes).toHaveLength(0);fireEvent.click(within(dialog).getByRole('button',{name:'返回工作区'}));expect(dismiss).toHaveBeenCalledTimes(1)
})
test('stale or mismatched knowledge target refuses even the task form',async()=>{
 const {writes,calls}=mock({valid:false});render(<G3VerificationRoute path="p" token="t" workspaceId="w" target={target} onDismiss={()=>{}}/>);expect(await screen.findByRole('alert')).toBeTruthy();expect(screen.queryByTestId('v2r-g3-verification-dialog')).toBeNull();expect(calls).not.toContain('/api/v1/tasks');expect(writes).toHaveLength(0)
})
test('existing target uses current matching task and requires explicit E3 authorization; localStorage cannot dispatch',async()=>{
 const {writes,calls}=mock({existing:true});localStorage.setItem('ai-address','http://127.0.0.1:8999');render(<G3VerificationRoute path="p" token="t" workspaceId="w" target={{...target,taskId:'task-1'}} onDismiss={()=>{}}/>);const ask=await screen.findByRole('button',{name:'开始独立核验'});expect(ask).toHaveProperty('disabled',true);fireEvent.click(ask);expect(writes).toHaveLength(0);expect(calls).toContain('/api/v2/learning/evaluation/tasks/task-1');expect(calls).not.toContain('/api/v1/tasks/task-1/verification')
})
test('online guide configuration cannot silently become a legacy local model call',async()=>{
 const {writes}=mock({existing:true,online:true});render(<G3VerificationRoute path="p" token="t" workspaceId="w" target={{...target,taskId:'task-1'}} onDismiss={()=>{}}/>);const ask=await screen.findByRole('button',{name:'开始独立核验'});expect(ask).toHaveProperty('disabled',true);fireEvent.click(screen.getByText(/评估服务与任务授权/));expect(await screen.findByText(/明确允许在上述预算内产生在线费用/)).toBeTruthy();expect(writes).toHaveLength(0)
})

test('explicitly freezing a new proof revalidates the actual target and sends only the user-entered evidence and criteria',async()=>{
 const {writes,calls}=mock();render(<G3VerificationRoute path="p" token="t" workspaceId="w" target={target} onDismiss={()=>{}}/>);const dialog=await screen.findByTestId('v2r-g3-verification-dialog');await within(dialog).findByLabelText('核验范围');fireEvent.change(within(dialog).getByLabelText('成果原文'),{target:{value:'用户实际提交的证据'}});fireEvent.change(within(dialog).getByLabelText('独立产出'),{target:{value:'用户自行完成实验'}});fireEvent.change(within(dialog).getByLabelText('验收标准'),{target:{value:'用户定义标准'}});expect(writes).toHaveLength(0);fireEvent.click(within(dialog).getByRole('button',{name:'确认并冻结'}));await waitFor(()=>expect(writes).toHaveLength(1));expect(writes[0]).toMatchObject({url:'/api/v1/tasks',body:{body_id:'k',evidence:'用户实际提交的证据',output:'用户自行完成实验',criteria:[{standard:'用户定义标准'}]}});expect(calls.filter(x=>x==='/api/v2/learning-overview')).toHaveLength(2)
})
