import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {Chat} from './Chat'
import type {GuideSettings} from './GuideClient'
const path='C:/c4-isolated',token='test-session'
const profile:GuideSettings={mode:'local',model:'stub',endpoint:'http://127.0.0.1:11434/v1',address:'',configured:true,persistent:false,connection:'ok',nativeTools:'supported',revision:1}
const skill={id:'builtin:domain',name:'课程建域',version:1,builtin:true,instructions:'课程候选',capabilities:['inspect_scope','create_planet','create_knowledge']}
const scope={id:'parent-creation',label:'课程规划',galaxyIds:[],noteIds:[],parentId:null,remainingCalls:12,remainingInputChars:40000,model:'stub',service:profile.endpoint}
const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}))
const change=(name:string,value:string)=>fireEvent.change(screen.getByLabelText(name,{exact:true}),{target:{value}})
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear()})
test('scope without data, ordinary message remains read-only, and native planet/domain proposals have distinct verified task receipts',async()=>{
 const calls:{route:string;body?:any;method:string}[]=[];let draft={revision:0,prompt:'创建 CSAPP 星球',suggestions:[]},grant=false,wrong=false
 const onOpenDomain=vi.fn()
 vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{
  const route=new URL(url,'http://localhost').pathname,body=init?.body&&JSON.parse(String(init.body)),method=init?.method??'GET';calls.push({route,body,method})
  if(route.endsWith('/guide/settings'))return Response.json(profile)
  if(route.endsWith('/guide/state'))return Response.json(draft)
  if(route.endsWith('/guide/draft')){draft={...draft,revision:draft.revision+1,prompt:body.prompt};return Response.json(draft)}
  if(route.endsWith('/guide/skills'))return Response.json({skills:[skill],capabilities:[{id:'create_planet',availableInC4:true},{id:'create_knowledge',availableInC4:true}]})
  if(route.includes('/guide/skills/'))return Response.json(skill)
  if(route.endsWith('/library/policies'))return Response.json({revision:1,default:{read:'allow',send:'allow'},domains:[]})
  if(route.endsWith('/guide/scopes')||route.endsWith('/guide/scopes/'+scope.id))return Response.json({...scope,changeActions:grant?['domain']:[]})
  if(route.endsWith('/changes/scope-grant')){grant=body.allowed;return Response.json({scopeId:scope.id,active:grant,actions:grant?['domain']:[]})}
  if(route.endsWith('/guide/chat')){
   if(body.domainMode){
    const proposalId='candidate-'+body.domainMode
    return Response.json({reply:'候选：'+body.domainMode,skill:{id:skill.id,version:1},followup:true,
      toolReceipt:{callId:'native-domain',tool:'propose_domain',status:'preview-only',confirmationRequired:true,writesPerformed:0,skillId:skill.id,skillVersion:1,proposalId,version:1},
      domainProposal:{proposalId,version:1,mode:wrong?'planet':body.domainMode,origin:'native',scopeId:scope.id}})
   }
   return Response.json({reply:'只读规划讨论',skill:{id:skill.id,version:1},followup:true,toolReceipt:{callId:'native-read',tool:'inspect_scope',status:'preview-only',confirmationRequired:true,writesPerformed:0}})
  }
  if(route.endsWith('/api/usage'))return Response.json('')
  return Response.json([])
 }))
 render(<Chat path={path} token={token} bodies={[]} locate={()=>{}} scopedGuide onOpenDomain={onOpenDomain}/>)
 await screen.findByText('本地兼容服务 · stub')
 click('工具与设置')
 fireEvent.click(screen.getByText('资料、权限与预算',{exact:true}))
 await screen.findByLabelText('任务名称');change('任务名称','课程规划')
 fireEvent.click(screen.getByTestId('v2r-guide-empty-planning'));click('建立资料任务')
 await screen.findByTestId('v2r-guide-current-scope')
 expect(calls.find(c=>c.route.endsWith('/guide/scopes'))?.body).toMatchObject({galaxyIds:[],noteIds:[]})
 fireEvent.click(screen.getByText('Skill 工作流',{exact:true}))
 fireEvent.click(await within(await screen.findByRole('group',{name:'可用 Skills'})).findByRole('button',{name:/课程建域/}))
 fireEvent.click(await screen.findByRole('button',{name:'在对话中 @Skill'}))
 const planet=()=>screen.getByTestId('v2r-guide-propose-planet') as HTMLButtonElement
 const domain=()=>screen.getByTestId('v2r-guide-propose-domain') as HTMLButtonElement
 expect(planet().disabled).toBe(true);expect(domain().disabled).toBe(true)
 fireEvent.click(screen.getByText('建星与建域提案权限',{exact:true}))
 fireEvent.click(screen.getByTestId('v2r-guide-grant-domain'))
 await screen.findByText('已授权当前任务生成建星与建域候选')
 expect(calls.find(c=>c.route.endsWith('/changes/scope-grant'))?.body).toEqual({path,scopeId:scope.id,actions:['domain'],allowed:true})
 click('发送');await screen.findByText(/只读工具回执：inspect_scope/)
 expect(calls.filter(c=>c.route.endsWith('/guide/chat'))[0].body.domainMode).toBeUndefined()
 expect(onOpenDomain).not.toHaveBeenCalled()
 change('消息','仅建立 CSAPP 星球');click('工具与设置');click('在对话中 @Skill');fireEvent.click(planet())
 fireEvent.click(await screen.findByTestId('v2r-guide-open-domain'))
 expect(onOpenDomain).toHaveBeenLastCalledWith({proposalId:'candidate-planet',initialMode:'planet'})
 change('消息','明确组合建域并收录所选知识');click('工具与设置');click('在对话中 @Skill');fireEvent.click(domain())
 const reviews=await screen.findAllByTestId('v2r-guide-open-domain')
 if(reviews.length<2)await screen.findByText(/已生成建域候选，尚未收录/)
 fireEvent.click(screen.getAllByTestId('v2r-guide-open-domain').at(-1)!)
 expect(onOpenDomain).toHaveBeenLastCalledWith({proposalId:'candidate-domain',initialMode:'domain'})
 const chat=calls.filter(c=>c.route.endsWith('/guide/chat'))
 expect(chat.map(c=>c.body.domainMode)).toEqual([undefined,'planet','domain'])
 for(const c of chat.slice(1)){expect(c.body).toMatchObject({path,scopeId:scope.id,skillId:skill.id,skillVersion:1,memories:[]});expect(c.body.proposalMode).toBeUndefined();expect(c.body.materialGrant).toBeUndefined()}
 change('消息','错误回执');click('工具与设置');click('在对话中 @Skill');wrong=true;fireEvent.click(domain())
 await screen.findByText('未取得同一任务的完整原生建域候选回执，草稿保留。')
 expect(screen.getAllByTestId('v2r-guide-open-domain')).toHaveLength(2)
 expect((screen.getByLabelText('消息') as HTMLTextAreaElement).value).toContain('错误回执')
 expect(calls.filter(c=>c.route.includes('/api/v2/domain')||c.route==='/api/bodies')).toHaveLength(0)
})


test('ordinary scoped model JSON remains discussion only, even when it looks like a complete old plan',async()=>{
 const oldCommit=vi.fn(),onOpenDomain=vi.fn(),calls:string[]=[]
 let replies=0
 vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{
   const route=new URL(url,'http://localhost').pathname;calls.push(route)
   if(route.endsWith('/guide/settings'))return Response.json(profile)
   if(route.endsWith('/guide/state'))return Response.json({revision:0,prompt:'',suggestions:[]})
   if(route.endsWith('/guide/draft'))return Response.json({revision:1,prompt:JSON.parse(String(init?.body)).prompt,suggestions:[]})
   if(route.endsWith('/guide/chat'))return Response.json({reply:JSON.stringify({name:'讨论星系',discussion:'候选定义与范围',branches:++replies===1?['概念一','概念二','概念三']:['新一','替换二','新三']})})
   return Response.json([])
 }))
 render(<Chat path={path} token={token} bodies={[]} locate={()=>{}} scopedGuide commit={oldCommit} onOpenDomain={onOpenDomain}/>)
 await screen.findByText('本地兼容服务 · stub')
 change('消息','我想学习人工智能，从注意力机制开始');click('发送')
 const plan=await screen.findByRole('article',{name:'只读讨论方案'})
 expect(plan.textContent).toContain('概念二');expect(screen.queryByRole('button',{name:'确认导入'})).toBeNull()
 change('消息','把刚才第二项换掉');click('发送')
 await within(plan).findByText('替换二')
 expect(plan.textContent).toContain('概念一');expect(plan.textContent).toContain('概念三');expect(plan.textContent).not.toContain('新一')
 expect(oldCommit).not.toHaveBeenCalled();expect(calls).not.toContain('/api/bodies')
 click('打开手工建星预览');expect(onOpenDomain).toHaveBeenCalledWith({initialMode:'planet',initialTitle:'讨论星系'})
 expect(oldCommit).not.toHaveBeenCalled()
})
