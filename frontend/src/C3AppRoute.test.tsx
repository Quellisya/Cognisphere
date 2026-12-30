import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {App,type Session} from './App'
import type {Body} from './BodyEditor'

const galaxy:Body={id:'gal-a',name:'计算机系统',parent:'',kind:'星系',x:12,y:12,color:'#88ccff'}
const appSession:Session={token:'fixture',workspace:{name:'C3 来源测试',path:'C:/fixture-c3'},workspaceId:'workspace',profileInstanceId:'instance',bodies:[galaxy]}
const noteId='canonical-proof',rawPrefix='# 🧠 缓存\n',quote='原始实验证明',body=rawPrefix+quote
const evidence={id:'proof',valid:false,independent:false,withdrawn:true,method:'original',stance:'support',claim:'具体结论',conditions:'现场核验',
 noteId,sourceVersion:'actual-history',currentVersion:'current-separate',sourceOffset:Array.from(rawPrefix).length,offset:900,length:Array.from(quote).length,
 noteTitle:'高速缓存',source:'现场记录',excerpt:''}
afterEach(()=>{cleanup();localStorage.clear();vi.unstubAllGlobals()})
test('workbench opens the common review and returns from a withdrawn source to the same selected relationship and control',async()=>{
 const calls:{pathname:string;method:string}[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const pathname=new URL(input,'http://localhost').pathname,method=init?.method??'GET';calls.push({pathname,method})
  switch(pathname){
  case '/api/v1/notes':return Response.json([])
  case '/api/v1/structure':return Response.json({aliases:{},links:[],revision:0,history:[]})
  case '/api/v2/changes/proposals':return Response.json({proposals:[]})
  case '/api/v2/changes/relations':return Response.json({relations:[{id:'relation-a',node:'note-a',target:'note-b',nodeTitle:'缓存',targetTitle:'局部性',kind:'应用',status:'pending',evidence:[evidence]}]})
  case '/api/v2/changes/read':return Response.json({history:[]})
  case '/api/v2/library/note/'+noteId:return Response.json({note:{id:noteId,expected_version:'current-separate',source:'近期来源',body:'新版本不属于这个证据'},resolvedId:noteId,references:[],versions:[],attachments:[],galaxyIds:['gal-a'],planetIds:[],strict:true,agentReadable:false,shareEligible:false})
  case '/api/v2/library/note/'+noteId+'/version/actual-history':return Response.json({id:noteId,expected_version:'actual-history',source:'历史来源',body})
  default:return new Response(null,{status:404})
  }
 }))
 const rendered=render(<App session={appSession}/>)
 expect(calls.some(call=>call.pathname.includes('/changes/'))).toBe(false)
 fireEvent.click(rendered.container.querySelector('.v2rw-global-menu summary')!)
 const launch=screen.getByTestId('v2r-open-changes');launch.focus();fireEvent.click(launch)
 const drawer=await screen.findByRole('region',{name:'关系与变更审批'})
 fireEvent.click(await within(drawer).findByRole('button',{name:'关系与依据'}))
 fireEvent.click(await within(drawer).findByRole('button',{name:/缓存 → 局部性/}))
 const source=await within(drawer).findByRole('button',{name:/打开原始/});source.focus();fireEvent.click(source)
 expect(drawer.hidden).toBe(true)
 const reader=await screen.findByTestId('v2r-c3-evidence-reader')
 expect((await within(reader).findByTestId('v2r-reader-raw')).querySelector('mark')?.textContent).toBe(quote)
 expect(within(reader).queryByText('新版本不属于这个证据')).toBeNull()
 fireEvent.keyDown(window,{key:'Escape'})
 const shown=await screen.findByRole('region',{name:'关系与变更审批'})
 expect(shown).toBe(drawer)
 expect(within(shown).getByRole('button',{name:/打开原始/})).toBe(source)
 await waitFor(()=>expect(document.activeElement).toBe(source))
 expect(calls.find(r=>r.pathname.endsWith('/version/actual-history'))?.method).toBe('GET')
 // Two authorized D2 read-only warning queries may use POST; no workflow or business mutation is permitted.
 expect(calls.some(r=>r.method!=='GET'&&!['/api/v2/changes/read','/api/v2/maintenance/suggestions/query'].includes(r.pathname))).toBe(false)
})

test('modern note editor routes an explicit relation proposal to the common composer and preserves the unsaved note on return',async()=>{
 const noteA={id:'note-a',body:'# 缓存原笔记',source:'现场记录',expected_version:'version-a'}
 const noteB={id:'note-b',body:'# 局部性已存在',source:'独立来源',expected_version:'version-b'}
 const calls:{pathname:string;method:string;body?:unknown}[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const pathname=new URL(input,'http://localhost').pathname,method=init?.method??'GET';calls.push({pathname,method,body:init?.body&&JSON.parse(String(init.body))})
  switch(pathname){
  case '/api/v1/notes':return Response.json([noteA,noteB])
  case '/api/v1/structure':return Response.json({aliases:{},links:[],revision:0,history:[]})
  case '/api/v2/changes/proposals':return Response.json({proposals:[]})
  case '/api/v2/changes/relations':return Response.json({relations:[]})
  case '/api/v2/changes/read':return Response.json({history:[]})
  case '/api/v2/library/search':return Response.json({results:[noteA,noteB].map(n=>({noteId:n.id,title:n.body.slice(2),source:n.source,excerpt:n.body,version:n.expected_version,kind:'personal',galaxyIds:['gal-a'],planetIds:[],plotIds:[],strict:false,agentReadable:true,shareEligible:true})),omitted:0})
  case '/api/v2/library/note/note-a':return Response.json({note:noteA,resolvedId:noteA.id,references:[],versions:[],attachments:[],galaxyIds:['gal-a'],planetIds:[],strict:false,agentReadable:true,shareEligible:true})
  default:return new Response(null,{status:404})
  }
 }))
 const show=HTMLDialogElement.prototype.showModal,close=HTMLDialogElement.prototype.close
 HTMLDialogElement.prototype.showModal=function(){this.open=true}
 HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new Event('close'))}
 try{
  render(<App session={appSession}/>)
  fireEvent.click(screen.getByRole('tab',{name:'知识库'}))
  fireEvent.click(screen.getByRole('button',{name:'打开笔记档案'}))
  const archive=await screen.findByRole('heading',{name:'列表与笔记'}),drawer=archive.closest('aside')!
  fireEvent.click(await within(drawer).findByRole('button',{name:/缓存原笔记/}))
  fireEvent.click(await screen.findByRole('button',{name:'编辑笔记'}))
  fireEvent.change(await screen.findByLabelText('Markdown 原文'),{target:{value:'# 缓存原笔记\n尚未保存，不参与提案'} })
  fireEvent.click(screen.getByText('联系与合并',{exact:true}))
  fireEvent.change(screen.getByLabelText('目标笔记'),{target:{value:noteB.id}})
  fireEvent.change(screen.getByLabelText('联系类型'),{target:{value:'应用'}})
  fireEvent.click(screen.getByRole('button',{name:'预览建立联系'}))
  const compose=await screen.findByRole('form',{name:'起草关系变更'})
  expect((within(compose).getByLabelText('关系起点') as HTMLSelectElement).value).toBe(noteA.id)
  expect((within(compose).getByLabelText('关系终点') as HTMLSelectElement).value).toBe(noteB.id)
  expect((within(compose).getByLabelText('关系类型') as HTMLSelectElement).value).toBe('应用')
  expect(calls.some(r=>r.pathname==='/api/v1/links'||r.pathname==='/api/v2/changes/preview')).toBe(false)
  fireEvent.click(screen.getByRole('button',{name:'返回笔记档案'}))
  await screen.findByText('发现未保存的本机草稿')
  fireEvent.click(screen.getByRole('button',{name:'恢复草稿'}))
  expect((screen.getByLabelText('Markdown 原文') as HTMLTextAreaElement).value).toContain('尚未保存，不参与提案')
  expect(calls.some(r=>r.pathname==='/api/v1/capture')).toBe(false)
 }finally{HTMLDialogElement.prototype.showModal=show;HTMLDialogElement.prototype.close=close}
})

test('Escape after native approval returns to the same guide, preserves next draft and restores the proposal button focus',async()=>{
 const profile={mode:'local',model:'stub',endpoint:'http://127.0.0.1:11434/v1',address:'',configured:true,persistent:false,connection:'ok',nativeTools:'supported',revision:1}
 const skill={id:'builtin:domain',name:'课程建域',version:1,builtin:true,instructions:'原生关系候选',capabilities:['inspect_scope','create_relation']}
 const parentScope={id:'parent',label:'审批任务',galaxyIds:[galaxy.id],parentId:null,remainingCalls:6,remainingInputChars:50000,model:profile.model,service:profile.endpoint}
 const proposalId='native-plan'
 let plan={proposalId,version:1,status:'preview',title:'实际原生提案',origin:'native',scopeId:parentScope.id,
  expiresAt:Date.now()/1000+180,baseRevision:{star:'1'},selected:['operation-1'],blocking:[],bodiesBefore:[galaxy],bodiesAfter:[galaxy],items:[
   {id:'operation-1',group:'知识关系',kind:'relation',action:'create',reason:'当前验证',dependsOn:[],before:null,after:{node:'a',nodeTitle:'缓存',target:'b',targetTitle:'局部性',kind:'依赖'},allowed:true}
  ]}
 let guideState={revision:0,prompt:'初始消息',suggestions:[]},granted=false,committed=false
 const calls:{pathname:string;method:string;body?:any}[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const pathname=new URL(input,'http://localhost').pathname,method=init?.method??'GET',data=init?.body&&JSON.parse(String(init.body));calls.push({pathname,method,body:data})
  switch(pathname){
  case '/api/session':return Response.json(appSession)
  case '/api/v1/notes':return Response.json([])
  case '/api/v1/structure':return Response.json({aliases:{},links:[],revision:0,history:[]})
  case '/api/v2/guide/settings':return Response.json(profile)
  case '/api/v2/guide/state':return Response.json(guideState)
  case '/api/v2/guide/draft':guideState={...guideState,revision:guideState.revision+1,prompt:data.prompt};return Response.json(guideState)
  case '/api/v2/guide/skills':return Response.json({skills:[skill],capabilities:[{id:'create_relation',availableInC3:true}]})
  case '/api/v2/guide/skills/'+encodeURIComponent(skill.id):return Response.json(skill)
  case '/api/v2/library/policies':return Response.json({revision:1,default:{read:'allow',send:'allow'},domains:[]})
  case '/api/v2/guide/scopes':
  case '/api/v2/guide/scopes/'+parentScope.id:return Response.json({...parentScope,changeActions:granted?['relation']:[]})
  case '/api/v2/changes/scope-grant':granted=data.allowed;return Response.json({scopeId:parentScope.id,active:granted,actions:granted?['relation']:[]})
  case '/api/v2/guide/chat':return Response.json({reply:'原生关系草案',skill:{id:skill.id,version:1},followup:true,
   toolReceipt:{tool:'propose_changes',callId:'first-call',status:'preview-only',confirmationRequired:true,writesPerformed:0,skillId:skill.id,skillVersion:1,proposalId,version:1},proposal:plan})
  case '/api/v2/changes/proposals':return Response.json({proposals:[plan]})
  case '/api/v2/changes/relations':return Response.json({relations:[]})
  case '/api/v2/changes/read':return Response.json({history:committed?[{changeId:'receipt',proposalId,title:plan.title,version:1}]:[]})
  case '/api/v2/changes/'+proposalId+'/confirm':
   committed=true;plan={...plan,status:'committed'}
   return Response.json({changeId:'receipt',proposalId,version:1,bodies:[galaxy],focusId:'',revision:{star:'2'}})
  case '/api/usage':return Response.json('')
  default:return Response.json([])
  }
 }))
 render(<App session={appSession}/>)
 const guideLaunch=screen.getByRole('button',{name:'AI 向导'});guideLaunch.focus();fireEvent.click(guideLaunch)
 fireEvent.click(await screen.findByRole('button',{name:'工具与设置'}))
 await screen.findByText('本地兼容服务 · stub')
 fireEvent.click(screen.getByText('资料、权限与预算',{exact:true}))
 fireEvent.change(await screen.findByLabelText('任务名称'),{target:{value:'审批任务'}})
 fireEvent.click(within(screen.getByTestId('v2r-guide-access')).getByRole('checkbox',{name:'计算机系统'}))
 fireEvent.click(screen.getByRole('button',{name:'建立资料任务'}))
 await screen.findByTestId('v2r-guide-current-scope')
 fireEvent.click(screen.getByText('关系提案权限',{exact:true}))
 fireEvent.click(screen.getByRole('button',{name:'授权本任务生成关系提案'}))
 await screen.findByText('已授权当前任务生成候选')
 fireEvent.click(screen.getByText('Skill 工作流',{exact:true}))
 fireEvent.click(await within(await screen.findByRole('group',{name:'可用 Skills'})).findByRole('button',{name:/课程建域/}))
 fireEvent.click(await screen.findByRole('button',{name:'在对话中 @Skill'}))
 fireEvent.click(await screen.findByRole('button',{name:'生成关系变更提案'}))
 const launch=await screen.findByTestId('v2r-guide-open-proposal')
 const textField=screen.getByLabelText('消息') as HTMLTextAreaElement
 const savedDraft='下一个尚未发送的用户草稿'
 fireEvent.change(textField,{target:{value:savedDraft}})
 launch.focus();fireEvent.click(launch)
 const drawer=await screen.findByRole('region',{name:'关系与变更审批'})
 const confirm=await within(drawer).findByRole('button',{name:'确认所选变更'})
 fireEvent.click(confirm)
 await within(drawer).findByText('所选批次已正式提交。')
 expect(committed).toBe(true)
 fireEvent.keyDown(window,{key:'Escape'})
 await screen.findByRole('button',{name:'收起向导'})
 expect(screen.queryByRole('region',{name:'关系与变更审批'})).toBeNull()
 expect(screen.getByLabelText('消息')).toBe(textField)
 expect(textField.value).toBe(savedDraft)
 expect(screen.getByTestId('v2r-guide-open-proposal')).toBe(launch)
 await waitFor(()=>expect(document.activeElement).toBe(launch))
 expect(calls.filter(r=>r.pathname.endsWith('/guide/chat'))).toHaveLength(1)
 expect(calls.filter(r=>r.pathname.endsWith('/confirm'))).toHaveLength(1)
 fireEvent.keyDown(window,{key:'Escape'})
 await waitFor(()=>expect(document.activeElement).toBe(guideLaunch))
 expect(screen.queryByRole('button',{name:'收起向导'})).toBeNull()
})
