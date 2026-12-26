import {createRef,useState} from 'react'
import {afterEach,expect,test,vi} from 'vitest'
import {act,cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {S10ExternalAgentPanel,type S10ExternalAgentHandle,type S10ExternalMode} from './S10ExternalAgentPanel'
import {authorizeCli,type CliReady,type CliInstallation} from './S10ExternalAgentClient'
const access={path:'work-fixture',token:'local-session'}
const scopeId='scope-cli',grantId='grant-cli',taskId='task-cli',model='local-codex'
const galaxy={id:'g1',name:'真实星系'}
const planet={id:'p1',name:'真实星球',galaxyId:galaxy.id}
const ready=(yes:boolean):CliReady[]=>[
 {provider:'codex',status:yes?'probe_passed':'isolation_required',canStart:yes,enabled:false,actualMcp:null,models:yes?[model]:undefined},
 {provider:'claude',status:'isolation_required',canStart:false,enabled:false,actualMcp:null}]
const installation:CliInstallation={provider:'codex',installed:true,kind:'store-package',trusted:true,installId:'signed-id',path:'C:\\signed\\codex.exe',version:'1.2.3',status:'detected-unconfigured',actualMcp:null,canStart:false,selected:false}
const missing:CliInstallation={provider:'claude',installed:false,kind:'missing',trusted:false,installId:null,path:null,version:null,status:'missing',actualMcp:null,canStart:false,selected:false}
const grant={id:grantId,scopeId,purpose:'task',transport:'codex-cli',model,allowPaid:true,state:'active',version:1,expiresAt:Date.now()/1000+600,remaining:{calls:1,inputChars:50000,outputTokens:4096,feeCents:null}}
const auth={scopeId,grantId,grantRevision:1,scope:{id:scopeId,galaxyIds:[galaxy.id],noteIds:[],transport:'codex-cli',model,parentId:null,active:true},grant,usageUnknown:true}
const graph={id:'graph-real',goal:'候选图·系统知识',version:1,galaxyIds:[galaxy.id],nodes:[{id:'n1',title:'候选 A'},{id:'n2',title:'候选 B'}],edges:[{id:'edge-real',sourceId:'n1',targetId:'n2',kind:'先修'}]}
const proposal={proposalId:'c4-real',scopeId,mode:'domain',origin:'native',version:1,status:'preview',title:'审批候选·真实收录',selected:['n1','planet'],items:[],blocking:[],bodiesBefore:[],bodiesAfter:[]}
type Call={url:string;body:Record<string,unknown>;session:string|null}
function fixture(yes:boolean,override?:(call:Call)=>Response|undefined){
 const calls:Call[]=[]
 let requestId=''
 vi.stubGlobal('fetch',vi.fn(async(url:RequestInfo|URL,init?:RequestInit)=>{
  expect(init?.method).toBe('POST')
  const call={url:String(url),body:JSON.parse(String(init?.body)),session:new Headers(init?.headers).get('X-Session')}
  calls.push(call)
  const other=override?.(call);if(other)return other
  const u=call.url
  if(u.endsWith('/ready'))return Response.json(ready(yes))
  if(u.endsWith('/discover'))return Response.json([installation,missing])
  if(u.endsWith('/select'))return Response.json({...installation,selected:true,ready:false,required:'isolated'})
  if(u.endsWith('/authorize'))return Response.json(auth)
  if(u.endsWith('/start')){requestId=String(call.body.requestId);return Response.json({taskId,grantRevision:2,usageUnknown:true,status:'queued'})}
  if(u.endsWith('/status'))return Response.json({taskId,requestId,provider:'codex',model,grantRevision:2,type:'completed',status:'completed',cursor:5,elapsedMs:300,receipts:[{writesPerformed:0,graph}],launchesLeft:0,toolsLeft:4})
  if(u.endsWith('/publish'))return Response.json(graph)
  if(u.endsWith('/preview')||u.endsWith('/activate'))return Response.json(proposal)
  if(u.endsWith('/cancel'))return Response.json({taskId,status:'cancel-requested'})
  if(u.endsWith('/revoke'))return Response.json({...grant,version:3,state:'revoked',remaining:{...grant.remaining,calls:0}})
  return new Response('unexpected',{status:500})
 }))
 return calls
}
function setup(callbacks={onOpenDomain:vi.fn(),onOpenKnowledgeMap:vi.fn()}){
 const control=createRef<S10ExternalAgentHandle>(), onReadyChange=vi.fn()
 function Root(){const [mode,setMode]=useState<S10ExternalMode>('builtin');return <S10ExternalAgentPanel {...access} ref={control} mode={mode} onModeChange={setMode} galaxyOptions={[galaxy]} planetOptions={[planet]} onReadyChange={onReadyChange} {...callbacks}/>}
 render(<Root/>);return {control,onReadyChange,...callbacks}
}
async function detect(){
 fireEvent.change(screen.getByLabelText('工作执行器'),{target:{value:'codex'}})
 fireEvent.click(screen.getByRole('button',{name:'检测本机 CLI'}))
 await screen.findByText(/已检测签名可信安装/)
}
async function authorize(){
 fireEvent.click(screen.getByLabelText(galaxy.name))
 fireEvent.click(screen.getByLabelText(/理解外部使用量与计费/))
 fireEvent.click(screen.getByLabelText(/允许生成并预览候选域/))
 fireEvent.click(screen.getByRole('button',{name:'确认独立 CLI 任务授权'}))
 await screen.findByText(/已取得本次独立 CLI 任务授权/)
}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

test('builtin is default and discovery of trusted installation is not permission to run',async()=>{
 const calls=fixture(false),{control,onReadyChange}=setup()
 expect(calls).toEqual([])
 expect((screen.getByLabelText('工作执行器') as HTMLSelectElement).value).toBe('builtin')
 await detect()
 expect(screen.getByTestId('v2r-s10-cli-readiness').textContent).toContain('未配置可信隔离')
 expect(screen.queryByRole('button',{name:'确认独立 CLI 任务授权'})).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'选择可信安装'}))
 await screen.findByText(/已选择签名可信的本机安装/)
 expect(calls.at(-1)?.body).toEqual({path:access.path,provider:'codex',installationId:installation.installId})
 let started:boolean|undefined
 await act(async()=>{started=await control.current?.start('拓展系统知识')})
 expect(started).toBe(false);expect(onReadyChange).not.toHaveBeenCalledWith(true)
 expect(calls.every(c=>!c.url.endsWith('/start')&&!c.url.endsWith('/authorize'))).toBe(true)
 expect(screen.queryByRole('textbox')).toBeNull()
})
test('trusted probe plus explicit dedicated authorization makes one externally submitted intent executable',async()=>{
 const calls=fixture(true),{control,onReadyChange}=setup()
 await detect()
 expect(screen.getByTestId('v2r-s10-cli-readiness').textContent).toContain('尚无实际 MCP 回执')
 expect((screen.getByRole('button',{name:'确认独立 CLI 任务授权'}) as HTMLButtonElement).disabled).toBe(true)
 await authorize()
 expect(onReadyChange).toHaveBeenCalledWith(true)
 const approved=calls.find(c=>c.url.endsWith('/authorize'))!
 expect(approved.body).toMatchObject({path:access.path,provider:'codex',model,goal:'expand',galaxyIds:[galaxy.id],noteIds:[],allowUnknownBilling:true,allowDomainPreview:true})
 expect(calls.some(c=>c.url.endsWith('/start'))).toBe(false)
 let started:boolean|undefined
 await act(async()=>{started=await control.current?.start('请拓展高速缓存的知识网络')})
 expect(started).toBe(true)
 await screen.findByText(/已完成执行/)
 const start=calls.find(c=>c.url.endsWith('/start'))!
 expect(start.body).toMatchObject({grantId,grantRevision:1,scopeId,intent:'请拓展高速缓存的知识网络',shareTitles:false,allowUnknownBilling:true})
 expect(calls.filter(c=>c.url.endsWith('/start'))).toHaveLength(1)
 await act(async()=>{started=await control.current?.start('重复执行')})
 expect(started).toBe(false)
 expect(calls.every(c=>c.session===access.token)).toBe(true)
})
test('candidate publication, actual selection preview and human approval activation remain separate',async()=>{
 const calls=fixture(true),{control,onOpenDomain,onOpenKnowledgeMap}=setup()
 await detect();await authorize()
 await act(async()=>{await control.current?.start('拓展')})
 await screen.findByRole('heading',{name:graph.goal})
 const card=screen.getByRole('heading',{name:graph.goal}).closest('article')!
 expect(onOpenDomain).not.toHaveBeenCalled()
 fireEvent.click(within(card).getByRole('button',{name:/发布至共享候选图/}))
 await screen.findByRole('button',{name:'查看共享拓展图'})
 expect(onOpenKnowledgeMap).not.toHaveBeenCalled()
 fireEvent.click(screen.getByRole('button',{name:'查看共享拓展图'}))
 expect(onOpenKnowledgeMap).toHaveBeenCalledWith({graphId:graph.id,version:graph.version,scopeId})
 const details=within(card).getByText('选择知识点并生成审批预览').closest('details')!
 details.open=true
 fireEvent.click(within(card).getByLabelText('候选 A'))
 fireEvent.change(within(card).getByLabelText('收录目标星球'),{target:{value:planet.id}})
 fireEvent.click(within(card).getByRole('button',{name:'生成选点收录预览'}))
 await screen.findByRole('heading',{name:proposal.title})
 expect(calls.find(c=>c.url.endsWith('/preview'))?.body).toEqual({path:access.path,graphId:graph.id,version:1,selected:['n1'],planetId:planet.id})
 expect(calls.some(c=>c.url.endsWith('/activate'))).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'启用正式审批候选'}))
 await screen.findByRole('button',{name:'进入正式人工审批'})
 expect(onOpenDomain).not.toHaveBeenCalled()
 fireEvent.click(screen.getByRole('button',{name:'进入正式人工审批'}))
 expect(onOpenDomain).toHaveBeenCalledWith({proposalId:proposal.proposalId})
 expect(calls.some(c=>c.url.endsWith('/confirm'))).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'撤销 CLI 授权'}))
 await screen.findByText(/已取得撤销回执/)
 expect(calls.find(c=>c.url.endsWith('/revoke'))?.body.version).toBe(2)
 expect(screen.queryByRole('heading',{name:graph.goal})).toBeNull()
})
test('native grant masquerading as CLI transport is rejected',async()=>{
 fixture(true,c=>c.url.endsWith('/authorize')?Response.json({...auth,grant:{...grant,transport:'native'}}):undefined)
 await expect(authorizeCli(access,{provider:'codex',model,goal:'expand',galaxyIds:[galaxy.id],noteIds:[],allowUnknownBilling:true,allowDomainPreview:true})).rejects.toMatchObject({status:502})
})
