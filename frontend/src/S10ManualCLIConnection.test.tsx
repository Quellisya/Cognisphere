import {S10ManualEvidence} from './S10ManualEvidence'
import {createRef,useState} from 'react'
import {afterEach,expect,test,vi} from 'vitest'
import {act,cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {S10ExternalAgentPanel,type S10ExternalAgentHandle,type S10ExternalMode} from './S10ExternalAgentPanel'
import {validManualModel,startManualCliTask,cliTaskStatus,nativeSelection,type CliStartInput,type CliNativeSelection} from './S10ExternalAgentClient'
const access={path:'work-fixture',token:'local-session'}
const galaxy={id:'g1',name:'真实星系'},planet={id:'p1',name:'真实星球',galaxyId:'g1'}
const scopeId='scope-external',grantId='grant-external',taskId='task-external',model='fixture-model'
const bearer='A'.repeat(43),url='http://127.0.0.1:43122/mcp'
const instructions={shell:'PowerShell',tokenSetup:'$env:SKY_MCP_TOKEN = [System.Net.NetworkCredential]::new("", (Read-Host "Paste this expiring task token" -AsSecureString)).Password',
 command:"codex --sandbox read-only --ask-for-approval never --model 'fixture-model' -c 'mcp_servers.sky.url=\"http://127.0.0.1:43122/mcp\"' -c 'mcp_servers.sky.bearer_token_env_var=\"SKY_MCP_TOKEN\"'",
 prompt:'Call sky external_task_read first. Use only its allowed sky tools to complete this task. Call external_task_finish after all required tool receipts.',
 cleanup:'Remove-Item Env:SKY_MCP_TOKEN',warning:'Run yourself in a trusted signed-in CLI. Product does not start, inspect or sandbox this process; its local permissions and billing are yours. Do not share the token.'}
const setupResponse={taskId,grantRevision:2,usageUnknown:true,status:'queued',externalSession:true,mcpUrl:url,token:bearer,instructions,providerVerified:false,actualMcp:null,autoLaunch:false}
const stdioTaskId='68fd4a0b-36c6-4861-9ee5-4e73f85cd6fa'
const stdioPython='E:/知识 宇宙/.venv/Scripts/python.exe',stdioAdapter='E:/知识 宇宙/cli_mcp_stdio.py'
const stdioInstructions={...instructions,command:''}
function stdioBinding(input:Record<string,unknown>){
 return {taskId:stdioTaskId,python:stdioPython,adapter:stdioAdapter,requestId:input.requestId,grantId:input.grantId,scopeId:input.scopeId,provider:input.provider,model:input.model,goal:input.goal}
}
const graph={id:'graph-real',goal:'候选图·系统知识',version:1,galaxyIds:[galaxy.id],nodes:[{id:'n1',title:'候选 A'}],edges:[]}
const proposal={proposalId:'c4-real',scopeId,mode:'domain',origin:'native',version:1,status:'preview',title:'审批候选·选中 A',selected:['n1','planet'],items:[],blocking:[],bodiesBefore:[],bodiesAfter:[]}
type Call={url:string;body:Record<string,unknown>;cache?:RequestCache}
function fixture({expiresAfter=600,provider='codex',omitNoStore=false,badSetup,firstStatus='started',inventory,holdFirstStatus,native}:{
 holdFirstStatus?:Promise<void>;inventory?:unknown;native?:CliNativeSelection;expiresAfter?:number;provider?:'codex'|'claude';omitNoStore?:boolean;badSetup?:Record<string,unknown>;firstStatus?:'started'|'completed'|'revoked-or-expired'
}={}){
 const calls:Call[]=[];let requestId='',currentTaskId=taskId,state:string=firstStatus,firstPoll=true
 let discovered=native,selectedInstall:string|undefined,discoveryFailure='missing',holdDiscovery:Promise<void>|undefined
 const grant={id:grantId,scopeId,purpose:'task',transport:provider+'-cli',model,allowPaid:true,state:'active',version:1,expiresAt:Date.now()/1000+expiresAfter,remaining:{calls:1,inputChars:50000,outputTokens:4096,feeCents:null}}
 vi.stubGlobal('fetch',vi.fn(async(path:RequestInfo|URL,init?:RequestInit)=>{
  const call={url:String(path),body:JSON.parse(String(init?.body)),cache:init?.cache};calls.push(call)
  expect(JSON.stringify(call.body)).not.toContain(bearer)
  const pathStr=call.url
  if(pathStr.endsWith('/discover')&&native){
   const current=discovered,problem=discoveryFailure;if(holdDiscovery){const wait=holdDiscovery;holdDiscovery=undefined;await wait}
   if(problem==='error')return Response.json({detail:'failed'},{status:503})
   return Response.json(['codex','claude'].map(p=>p===provider&&current?{provider,installed:true,kind:'native-executable',trusted:true,installId:current.installationId,path:current.path,sha256:current.sha256,signer:current.signer,version:current.version,status:'detected-unconfigured',selected:selectedInstall===current.installationId,canStart:false,actualMcp:null}:{provider:p,installed:false,kind:problem,trusted:false,installId:null,path:null,version:null,status:p===provider?problem:'missing',selected:false,canStart:false,actualMcp:null}))
  }
  if(pathStr.endsWith('/select')&&discovered){const current=discovered;selectedInstall=current.installationId;return Response.json({provider,installed:true,kind:'native-executable',trusted:true,installId:current.installationId,path:current.path,sha256:current.sha256,signer:current.signer,version:current.version,status:'detected-unconfigured',selected:true,ready:false,canStart:false,actualMcp:null})}
  if(pathStr.endsWith('/external/authorize'))return Response.json({...(call.body.installationId&&native?{manualNative:{installationId:native.installationId,workspaceBinding:'c'.repeat(64)}}:{}),scopeId,grantId,grantRevision:1,scope:{id:scopeId,galaxyIds:[galaxy.id],noteIds:[],transport:provider+'-cli',model,parentId:null,active:true},grant,usageUnknown:true,externalSession:true})
  if(pathStr.endsWith('/external/start')){
   requestId=String(call.body.requestId)
   const stdio=call.body.transport==='stdio'?stdioBinding(call.body):undefined
   currentTaskId=stdio?.taskId??taskId
   const manualNative=call.body.installationId&&native?{installationId:native.installationId,path:native.path,sha256:native.sha256,version:native.version,signer:native.signer,workspaceBinding:'c'.repeat(64),taskId:currentTaskId,requestId,grantId,grantRevision:2,scopeId,provider,model,goal:call.body.goal}:undefined
   return Response.json({...setupResponse,...(stdio?{taskId:currentTaskId,stdio,instructions:stdioInstructions}:{}),...(manualNative?{manualNative}:{}),...badSetup},{headers:omitNoStore?{}:{'Cache-Control':'no-store','Pragma':'no-cache'}})
  }
  if(pathStr.endsWith('/status')){
   const responseState=state
   if(firstPoll){firstPoll=false;if(holdFirstStatus)await holdFirstStatus}
   if(responseState==='revoked-or-expired')return Response.json({taskId:currentTaskId,status:responseState,externalSession:true,providerVerified:false,actualMcp:null})
   return Response.json({taskId:currentTaskId,requestId,provider,model,grantRevision:2,type:responseState,status:responseState,cursor:responseState==='started'?1:5,elapsedMs:300,receipts:responseState==='completed'?[{writesPerformed:0,graph}]:[],launchesLeft:0,toolsLeft:4,externalSession:true,providerVerified:false,mcpInventoryObserved:inventory,actualMcp:responseState==='completed'?true:null,autoLaunch:false,usageUnknown:true})
  }
  if(pathStr.endsWith('/cancel')){state='cancelled';return Response.json({taskId:currentTaskId,status:'cancel-requested'})}
  if(pathStr.endsWith('/query'))return Response.json({...grant,version:2,remaining:{...grant.remaining,calls:0}})
  if(pathStr.endsWith('/revoke')){state='revoked-or-expired';return Response.json({...grant,version:3,state:'revoked',remaining:{...grant.remaining,calls:0}})}
  if(pathStr.endsWith('/publish'))return Response.json(graph)
  if(pathStr.endsWith('/preview')||pathStr.endsWith('/activate'))return Response.json(proposal)
  return new Response('unexpected',{status:500})
 }))
 return {calls,setState:(s:string)=>{state=s},setDiscovery:(next:CliNativeSelection|undefined,problem="missing",hold?:Promise<void>)=>{discovered=next;discoveryFailure=problem;holdDiscovery=hold}}
}
function root(){
 const control=createRef<S10ExternalAgentHandle>(),onReadyChange=vi.fn(),onOpenDomain=vi.fn(),onOpenKnowledgeMap=vi.fn()
 let setVisible:(v:boolean)=>void=()=>{},setWorkspace:(v:string)=>void=()=>{},setProfile:(v:string)=>void=()=>{},forceMode:(v:S10ExternalMode)=>void=()=>{}
 function Root(){const [mode,setMode]=useState<S10ExternalMode>('builtin'),[visible,changeVisible]=useState(true),[workspace,changeWorkspace]=useState(access.path),[profile,changeProfile]=useState('profile1');setVisible=changeVisible;setWorkspace=changeWorkspace;setProfile=changeProfile;forceMode=setMode
 return <S10ExternalAgentPanel {...access} path={workspace} workspaceIdentity={profile} visible={visible} ref={control} mode={mode} onModeChange={setMode} galaxyOptions={[galaxy]} planetOptions={[planet]} onReadyChange={onReadyChange} onOpenDomain={onOpenDomain} onOpenKnowledgeMap={onOpenKnowledgeMap}/>}
 render(<Root/>);return {control,onReadyChange,onOpenDomain,onOpenKnowledgeMap,hide:()=>act(()=>setVisible(false)),show:()=>act(()=>setVisible(true)),switchWorkspace:()=>act(()=>setWorkspace('other-workspace')),switchProfile:()=>act(()=>setProfile('profile2')),switchMode:()=>act(()=>forceMode('claude-manual'))}
}
async function permission(mode:S10ExternalMode='codex-manual'){
 fireEvent.change(screen.getByLabelText('工作执行器'),{target:{value:mode}})
 fireEvent.click(screen.getByRole('button',{name:'改用原有 PATH 手动入口'}))
 fireEvent.change(screen.getByLabelText('CLI 模型'),{target:{value:model}})
 fireEvent.click(screen.getByLabelText(galaxy.name))
 fireEvent.click(screen.getByLabelText(/我会在可信目录自行运行/))
 fireEvent.click(screen.getByLabelText(/理解外部使用量与计费/))
 fireEvent.click(screen.getByLabelText(/允许生成并预览候选域/))
 fireEvent.click(screen.getByRole('button',{name:'确认一次临时外接授权'}))
 await screen.findByText(/已取得本次临时外接授权/)
}
async function send(control:React.RefObject<S10ExternalAgentHandle|null>){
 let accepted=false;await act(async()=>{accepted=await control.current!.start('拓展真实知识图')});return accepted
}
afterEach(()=>{cleanup();vi.unstubAllGlobals();vi.useRealTimers()})
test('manual session requires user-run and unknown fee approvals; no auto CLI probe; masked one-time token; real cancel and revoke',async()=>{
 const {calls}=fixture(),r=root(),copy=vi.fn(async(_value:string)=>undefined)
 Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:copy}})
 expect(calls).toEqual([])
 fireEvent.change(screen.getByLabelText('工作执行器'),{target:{value:'codex-manual'}})
 expect(screen.getByLabelText('手动 CLI 连接方式')).toHaveProperty('value','http')
 expect(screen.queryByRole('button',{name:'检测本机 CLI'})).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'改用原有 PATH 手动入口'}))
 fireEvent.change(screen.getByLabelText('CLI 模型'),{target:{value:"foo';calc"}})
 fireEvent.click(screen.getByLabelText(galaxy.name))
 fireEvent.click(screen.getByLabelText(/理解外部使用量与计费/))
 fireEvent.click(screen.getByLabelText(/允许生成并预览候选域/))
 expect((screen.getByRole('button',{name:'确认一次临时外接授权'}) as HTMLButtonElement).disabled).toBe(true)
 fireEvent.change(screen.getByLabelText('CLI 模型'),{target:{value:model}})
 expect((screen.getByRole('button',{name:'确认一次临时外接授权'}) as HTMLButtonElement).disabled).toBe(true)
 fireEvent.click(screen.getByLabelText(/我会在可信目录自行运行/))
 fireEvent.click(screen.getByRole('button',{name:'确认一次临时外接授权'}))
 await screen.findByText(/已取得本次临时外接授权/)
 expect(calls).toHaveLength(1);expect(calls[0].body).toMatchObject({userRunsAgent:true,allowUnknownBilling:true,allowDomainPreview:true,noteIds:[],galaxyIds:['g1']})
 expect(await send(r.control)).toBe(true)
 await screen.findByText(/本地端点已就绪，等待你运行外部 CLI/)
 const panel=screen.getByTestId('v2r-s10-manual-connection')
 expect(panel.textContent).not.toContain(bearer);expect(document.body.innerHTML).not.toContain(bearer);expect(localStorage.length).toBe(0)
 expect(calls.some(c=>c.url.endsWith('/external/start')&&c.body.userRunsAgent===true&&c.body.intent==='拓展真实知识图'&&c.cache==='no-store')).toBe(true)
 expect(calls.find(c=>c.url.endsWith('/external/start'))?.body).not.toHaveProperty('transport')
 expect(calls.every(c=>!/\/ready$|\/discover$|\/cli\/start$/.test(c.url))).toBe(true)
 fireEvent.click(screen.getByRole('button',{name:'复制隐藏输入设置'}));await waitFor(()=>expect(copy).toHaveBeenCalledWith(instructions.tokenSetup))
 fireEvent.click(screen.getByRole('button',{name:'复制一次性任务令牌'}));await screen.findByText(/令牌已复制一次/)
 expect(copy).toHaveBeenCalledWith(bearer)
 expect((screen.getByRole('button',{name:'复制一次性任务令牌'}) as HTMLButtonElement).disabled).toBe(true)
 fireEvent.click(screen.getByRole('button',{name:'复制CLI 连接命令'}));await waitFor(()=>expect(copy).toHaveBeenCalledWith(expect.stringContaining("Get-Command -Name 'codex.exe' -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source --%")))
 expect(copy.mock.calls.filter(([v])=>v===bearer)).toHaveLength(1)
 fireEvent.click(screen.getByRole('button',{name:'取消 CLI 任务'}))
 await screen.findByText(/已取消 · 外部用量未知/)
 expect(screen.queryByRole('button',{name:'复制一次性任务令牌'})).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'撤销 CLI 授权'}));await screen.findByText(/已取得撤销回执/)
 fireEvent.change(screen.getByLabelText('工作执行器'),{target:{value:'builtin'}})
 expect((screen.getByLabelText('工作执行器') as HTMLSelectElement).value).toBe('builtin')
})
test('closing settings destroys un-copied secret; reopening cannot recover or silently start again',async()=>{
 fixture();const r=root(),copy=vi.fn(async(_v:string)=>undefined);Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:copy}})
 await permission();expect(await send(r.control)).toBe(true);await screen.findByText(/本地端点已就绪/)
 r.hide();expect(screen.queryByTestId('v2r-s10-manual-connection')).toBeNull()
 r.show();expect((screen.getByRole('button',{name:'复制一次性任务令牌'}) as HTMLButtonElement).disabled).toBe(true)
 expect(await send(r.control)).toBe(false);expect(copy).not.toHaveBeenCalled()
 r.switchWorkspace();expect(screen.queryByTestId('v2r-s10-manual-connection')).toBeNull()
})
test('actual MCP completion is not provider verification and public candidate requires explicit C4',async()=>{
 const f=fixture(),r=root()
 await permission();expect(await send(r.control)).toBe(true)
 f.setState('completed');fireEvent.click(screen.getByRole('button',{name:'刷新实际任务状态'}))
 await screen.findByText(/已观察到持有任务授权的 MCP 客户端读取任务/)
 expect(screen.queryByRole('button',{name:'复制一次性任务令牌'})).toBeNull()
 expect(screen.getByText(/外部程序身份未核验/)).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:/发布至共享候选图/}));await screen.findByText(/已发布到共享候选图/)
 fireEvent.click(screen.getByText('选择知识点并生成审批预览'));fireEvent.click(screen.getByLabelText('候选 A'))
 fireEvent.change(screen.getByLabelText('收录目标星球'),{target:{value:planet.id}})
 fireEvent.click(screen.getByRole('button',{name:'生成选点收录预览'}));await screen.findByText(/审批候选·选中 A/)
 fireEvent.click(screen.getByRole('button',{name:'启用正式审批候选'}));await screen.findByText(/已启用审批候选/)
 expect(r.onOpenDomain).not.toHaveBeenCalled()
 fireEvent.click(screen.getByRole('button',{name:'进入正式人工审批'}));expect(r.onOpenDomain).toHaveBeenCalledWith({proposalId:proposal.proposalId})
 expect(f.calls.every(c=>!c.url.includes('/confirm'))).toBe(true)
})
test('actual revoke/expiry terminal hides source and cannot be reinterpreted as completion',async()=>{
 const f=fixture(),r=root()
 await permission();expect(await send(r.control)).toBe(true)
 f.setState('revoked-or-expired');fireEvent.click(screen.getByRole('button',{name:'刷新实际任务状态'}))
 await screen.findByText(/授权已撤销或到期 · 外部用量未知/)
 expect(screen.queryByRole('button',{name:'复制一次性任务令牌'})).toBeNull()
 expect(screen.queryByRole('button',{name:/发布至共享候选图/})).toBeNull()
 expect(await send(r.control)).toBe(false)
})
test('unsafe command/model/endpoint/secret or cacheable response fails closed; no status/automatic start',async()=>{
 const input:CliStartInput={requestId:'r',grantId,grantRevision:1,scopeId,provider:'codex',model,goal:'expand',intent:'test',shareTitles:false,allowUnknownBilling:true}
 expect(validManualModel(model)).toBe(true);for(const m of ["evil';calc",' a','a b','a\n',''])expect(validManualModel(m)).toBe(false)
 for(const overrides of [{omitNoStore:true},{badSetup:{mcpUrl:'https://example.org/mcp'}},{badSetup:{instructions:{...instructions,command:instructions.command+'; calc'}}},{badSetup:{instructions:{...instructions,prompt:bearer}}},{badSetup:{autoLaunch:true}}]){
  const f=fixture(overrides);await expect(startManualCliTask(access,input)).rejects.toThrow();expect(f.calls).toHaveLength(1)
 }
})
test('Claude user-run command retains env reference, not token',async()=>{
 const input:CliStartInput={requestId:'r',grantId,grantRevision:1,scopeId,provider:'claude',model,goal:'draft',intent:'test',shareTitles:false,allowUnknownBilling:true}
 const command="claude --model 'fixture-model' --tools '' --permission-mode dontAsk --allowedTools 'mcp__sky__universe_list,mcp__sky__universe_draft_create,mcp__sky__proposal_preview,mcp__sky__external_task_read,mcp__sky__external_task_finish' --strict-mcp-config --mcp-config '"+JSON.stringify({mcpServers:{sky:{type:'http',url,headers:{Authorization:'Bearer ${SKY_MCP_TOKEN}'}}}})+"'"
 const f=fixture({provider:'claude',badSetup:{instructions:{...instructions,command}}})
 const result=await startManualCliTask(access,input)
 expect(result.connection.instructions.command).toContain('Bearer ${SKY_MCP_TOKEN}')
 expect(result.connection.instructions.command).not.toContain(bearer)
 expect(JSON.stringify(result.receipt)).not.toContain(bearer)
 expect(f.calls[0].body.userRunsAgent).toBe(true)
})

test.each(['codex','claude'] as const)('%s explicit stdio selection produces native argv and leaves the bearer masked',async provider=>{
 const f=fixture({provider}),r=root(),copy=vi.fn(async(_value:string)=>undefined)
 Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:copy}})
 await permission(provider==='codex'?'codex-manual':'claude-manual')
 fireEvent.change(screen.getByLabelText('手动 CLI 连接方式'),{target:{value:'stdio'}})
 expect(await send(r.control)).toBe(true)
 await screen.findByText(/本地端点已就绪，等待你运行外部 CLI/)
 expect(f.calls[0].body).not.toHaveProperty('transport')
 expect(f.calls.find(c=>c.url.endsWith('/external/start'))?.body).toMatchObject({transport:'stdio',userRunsAgent:true})
 const panel=screen.getByTestId('v2r-s10-manual-connection')
 expect(panel.textContent).toContain('Python 3.13')
 expect(panel.textContent).not.toContain(bearer)
 fireEvent.click(screen.getByRole('button',{name:'复制CLI 连接命令'}))
 await waitFor(()=>expect(copy).toHaveBeenCalledTimes(1))
 const command=copy.mock.calls[0][0]
 expect(command).toContain(`Get-Command -Name '${provider}.exe'`)
 expect(command).not.toContain(url)
 expect(command).not.toContain(bearer)
 const tail=command.split(' --% ')[1].trimEnd().slice(0,-1).trimEnd()
 const argv=Array.from(tail.matchAll(/"((?:\\"|[^"])*)"/g),match=>match[1].replaceAll('\\"','"'))
 const args=['-I','-B',stdioAdapter,'43122',stdioTaskId]
 if(provider==='codex'){
  expect(argv).toEqual(['--sandbox','read-only','--ask-for-approval','never','--model',model,
   '-c','mcp_servers.sky.command='+JSON.stringify(stdioPython),'-c','mcp_servers.sky.args='+JSON.stringify(args),'-c','mcp_servers.sky.env_vars=["SKY_MCP_TOKEN"]'])
 }else{
  const allowed=['knowledge_query','knowledge_expand','knowledge_graph_list','proposal_preview','external_task_read','external_task_finish'].map(tool=>'mcp__sky__'+tool).join(',')
  expect(argv).toEqual(['--model',model,'--tools','','--permission-mode','dontAsk','--allowedTools',allowed,'--strict-mcp-config','--mcp-config',
   JSON.stringify({mcpServers:{sky:{type:'stdio',command:stdioPython,args}}})])
 }
})

test('stdio requires the exact task binding and safe native Windows paths',async()=>{
 const input:CliStartInput={requestId:'r',grantId,grantRevision:1,scopeId,provider:'codex',model,goal:'expand',intent:'test',shareTitles:false,allowUnknownBilling:true}
 const stdio=stdioBinding(input)
 const wire={...setupResponse,taskId:stdioTaskId,instructions:stdioInstructions,stdio}
 const invalidBindings=Object.fromEntries(Object.keys(stdio).map(key=>[key,{...stdio,[key]:'mismatch'}]))
 const badPaths=['C:/safe/../python.exe','//server/share/python.exe','C:python.exe','C:/%PATH%/python.exe','C:/safe\\python.exe','C:/bad /python.exe','C:/safe/python.exe\n',
  'C:/bad & value/python.exe','C:/bad ` value/python.exe','C:/bad $value/python.exe','C:/bad;value/python.exe',`C:/${bearer}/python.exe`]
 const rejected=[{stdio:undefined},{stdio:{...stdio,extra:'unexpected'}},{instructions},
  {taskId:'not-a-uuid',stdio:{...stdio,taskId:'not-a-uuid'}},...Object.values(invalidBindings).map(binding=>({stdio:binding})),
  ...badPaths.map(python=>({stdio:{...stdio,python}}))]
 for(const invalid of rejected){
  vi.stubGlobal('fetch',vi.fn(async()=>Response.json({...wire,...invalid},{headers:{'Cache-Control':'no-store'}})))
  await expect(startManualCliTask(access,input,'stdio')).rejects.toMatchObject({status:502})
 }
 vi.stubGlobal('fetch',vi.fn(async()=>Response.json({...wire,instructions},{headers:{'Cache-Control':'no-store'}})))
 await expect(startManualCliTask(access,input)).rejects.toMatchObject({status:502})
})


test('manual evidence is opt-in, status-only, redacted, and fails closed on revoke',async()=>{
 const f=fixture({firstStatus:'completed'}),r=root()
 await permission();expect(await send(r.control)).toBe(true)
 await screen.findByText(/已观察到持有任务授权的 MCP 客户端读取任务/)
 expect(screen.queryByRole('textbox',{name:/本次观察快照/})).toBeNull()
 fireEvent.click(screen.getByText('验收回执（可选）'))
 const start=f.calls.length
 fireEvent.click(screen.getByRole('button',{name:'读取脱敏回执'}))
 const field=await screen.findByLabelText('本次观察快照（可复制）') as HTMLTextAreaElement
 expect(f.calls.slice(start).map(x=>x.url)).toEqual(['/api/v2/agent/cli/'+taskId+'/status'])
 expect(JSON.parse(field.value)).toMatchObject({source:'product-status-only',selectedAdapter:'codex',mcpTaskRead:true,candidateGraphReceipts:1,domainPreviewReceipts:0,providerAccount:'not-verified',billing:'unknown',releaseDecision:'none',formalWrite:'not-assessed'})
 for(const secret of [bearer,model,access.token,access.path,scopeId,grantId,taskId,graph.goal,graph.nodes[0].title])expect(field.value).not.toContain(secret)
 f.setState('revoked-or-expired')
 fireEvent.click(screen.getByRole('button',{name:'读取脱敏回执'}))
 await screen.findByText(/未取得当前有效回执/)
 expect(screen.queryByRole('textbox',{name:/本次观察快照/})).toBeNull()
 r.hide();expect(screen.queryByText('验收回执（可选）')).toBeNull()
})

test('manual evidence resets on identity change and ignores a delayed response even if fetch ignores AbortSignal',async()=>{
 const mkInput=(id:string):CliStartInput=>({requestId:id,grantId,grantRevision:2,scopeId,provider:'codex',model,goal:'expand',intent:'synthetic',allowUnknownBilling:true,shareTitles:false})
 const task={taskId,grantRevision:2,usageUnknown:true as const,status:'queued' as const,externalSession:true}
 function reply(requestId:string,candidateCount:number){
  return Response.json({taskId,requestId,provider:'codex',model,grantRevision:2,type:'completed',status:'completed',cursor:5,elapsedMs:300,receipts:Array.from({length:candidateCount},()=>({writesPerformed:0,graph})),launchesLeft:0,toolsLeft:4,externalSession:true,providerVerified:false,autoLaunch:false,actualMcp:true,usageUnknown:true})
 }
 const pending:Array<{signal:AbortSignal;resolve:(response:Response)=>void}>=[]
 vi.stubGlobal('fetch',vi.fn((_url:RequestInfo|URL,init?:RequestInit)=>new Promise<Response>(resolve=>pending.push({signal:init!.signal!,resolve}))))
 const r=render(<S10ManualEvidence access={access} input={mkInput('old')} task={task}/>)
 const read=()=>screen.getByRole('button',{name:'读取脱敏回执'}) as HTMLButtonElement
 fireEvent.click(screen.getByText('验收回执（可选）'));fireEvent.click(read())
 expect(read().disabled).toBe(true);expect(pending.length).toBe(1)
 const nextAccess={path:'new-scope',token:'new-token'}
 r.rerender(<S10ManualEvidence access={nextAccess} input={mkInput('new')} task={task}/>)
 expect(pending[0].signal.aborted).toBe(true)
 expect(screen.queryByLabelText('本次观察快照（可复制）')).toBeNull()
 expect(read().disabled).toBe(false);fireEvent.click(read());expect(read().disabled).toBe(true)
 await act(async()=>{pending[0].resolve(reply('old',2))})
 expect(read().disabled).toBe(true);expect(screen.queryByLabelText('本次观察快照（可复制）')).toBeNull()
 await act(async()=>{pending[1].resolve(reply('new',1))})
 const field=()=>screen.queryByLabelText('本次观察快照（可复制）') as HTMLTextAreaElement|null
 expect(JSON.parse(field()!.value).candidateGraphReceipts).toBe(1)
 r.rerender(<S10ManualEvidence access={{...nextAccess,token:'rotated-token'}} input={mkInput('new')} task={task}/>)
 expect(field()).toBeNull();expect(read().disabled).toBe(false)
 fireEvent.click(read());expect(pending.length).toBe(3)
 r.unmount();expect(pending[2].signal.aborted).toBe(true)
 await act(async()=>{pending[2].resolve(reply('new',2))})
 expect(field()).toBeNull()
})
test('manual evidence does not survive hiding, cancel or explicit revoke on product panel',async()=>{
 const f=fixture(),r=root()
 await permission();expect(await send(r.control)).toBe(true)
 await screen.findByText(/本地端点已就绪，等待你运行外部 CLI/)
 async function observe(){
  fireEvent.click(screen.getByText('验收回执（可选）'))
  fireEvent.click(screen.getByRole('button',{name:'读取脱敏回执'}))
  await screen.findByLabelText('本次观察快照（可复制）')
 }
 await observe();r.hide();expect(screen.queryByLabelText('本次观察快照（可复制）')).toBeNull();r.show()
 await observe()
 fireEvent.click(screen.getByRole('button',{name:'取消 CLI 任务'}))
 await waitFor(()=>expect(screen.queryByText('验收回执（可选）')).toBeNull())
 expect(f.calls.some(c=>c.url.endsWith('/cancel'))).toBe(true)
 expect(screen.queryByLabelText('本次观察快照（可复制）')).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'撤销 CLI 授权'}))
 await waitFor(()=>expect(f.calls.some(c=>c.url.endsWith('/revoke'))).toBe(true))
 expect(screen.queryByLabelText('本次观察快照（可复制）')).toBeNull()
})

test('manual evidence clears on explicit revoke without cancelling first',async()=>{
 const f=fixture(),r=root()
 await permission();expect(await send(r.control)).toBe(true)
 await screen.findByText(/本地端点已就绪，等待你运行外部 CLI/)
 fireEvent.click(screen.getByText('验收回执（可选）'))
 fireEvent.click(screen.getByRole('button',{name:'读取脱敏回执'}))
 await screen.findByLabelText('本次观察快照（可复制）')
 fireEvent.click(screen.getByRole('button',{name:'撤销 CLI 授权'}))
 await waitFor(()=>expect(f.calls.some(c=>c.url.endsWith('/revoke'))).toBe(true))
 expect(screen.queryByText('验收回执（可选）')).toBeNull()
 expect(screen.queryByLabelText('本次观察快照（可复制）')).toBeNull()
})
test('inventory is only a historical observation, hidden on status loss or revocation',async()=>{
 const {setState}=fixture({inventory:true}),r=root()
 await permission();expect(await send(r.control)).toBe(true)
 expect((await screen.findByTestId('v2r-s10-manual-observation')).textContent).toContain('不是实时连接状态')
 await screen.findByText(/已观察到工具清单协商，尚未读取任务/)
 expect(screen.getByText(/事件 1 · 本地端点就绪/)).toBeTruthy()
 expect(screen.queryByText(/实际进程启动/)).toBeNull()
 expect(screen.queryByText(/已观察到真实 MCP 任务读取/)).toBeNull()
 setState('invalid-status')
 fireEvent.click(screen.getByRole('button',{name:'刷新实际任务状态'}))
 // A failed explicit status refresh must also hide stale observations.
 await waitFor(()=>expect(screen.queryByTestId('v2r-s10-manual-observation')).toBeNull(),{timeout:5000})
 setState('revoked-or-expired')
 fireEvent.click(screen.getByRole('button',{name:'刷新实际任务状态'}))
 await screen.findByText(/授权已撤销或到期/)
 expect(screen.queryByTestId('v2r-s10-manual-observation')).toBeNull()
})

test('manual telemetry parser rejects malformed, stale and premature claims; legacy responses still work',async()=>{
 const task={taskId,grantRevision:2,usageUnknown:true as const,status:'queued' as const,externalSession:true}
 const input:CliStartInput={requestId:'request',grantId,grantRevision:1,scopeId,provider:'codex',model,goal:'expand',intent:'test',shareTitles:false,allowUnknownBilling:true}
 const live={taskId,requestId:'request',provider:'codex',model,type:'started',status:'started',cursor:1,elapsedMs:1,grantRevision:2,receipts:[],launchesLeft:0,toolsLeft:1,externalSession:true,providerVerified:false,autoLaunch:false,usageUnknown:true,actualMcp:null}
 const revoked={taskId,status:'revoked-or-expired',externalSession:true,providerVerified:false,actualMcp:null}
 const stub=(response:unknown)=>vi.stubGlobal('fetch',vi.fn(async()=>Response.json(response,{headers:{'Cache-Control':'no-store'}})))
 for(const meta of [undefined,null,true]){stub({...live,mcpInventoryObserved:meta});expect((await cliTaskStatus(access,task,input)).mcpInventoryObserved).toBe(meta)}
 for(const meta of [false,'true']){stub({...live,mcpInventoryObserved:meta});await expect(cliTaskStatus(access,task,input)).rejects.toThrow()}
 for(const meta of [true,false,'true']){stub({...revoked,mcpInventoryObserved:meta});await expect(cliTaskStatus(access,task,input)).rejects.toThrow()}
 stub({...setupResponse,mcpInventoryObserved:true});await expect(startManualCliTask(access,input)).rejects.toThrow()
})

test('late original poll cannot restore revoked manual inventory evidence',async()=>{
 let release!:()=>void
 const gate=new Promise<void>(resolve=>{release=resolve})
 const {setState,calls}=fixture({inventory:true,holdFirstStatus:gate}),r=root()
 await permission();expect(await send(r.control)).toBe(true)
 await waitFor(()=>expect(calls.filter(c=>c.url.endsWith('/status'))).toHaveLength(1))
 setState('revoked-or-expired')
 fireEvent.click(screen.getByRole('button',{name:'刷新实际任务状态'}))
 await screen.findByText(/授权已撤销或到期/)
 await act(async()=>{release();await gate;await new Promise(r=>setTimeout(r,10))})
 expect(screen.getByTestId('v2r-s10-cli-task-status').textContent).toContain('授权已撤销或到期')
 expect(screen.queryByTestId('v2r-s10-manual-observation')).toBeNull()
 expect(screen.queryByText(/已观察到工具清单协商，尚未读取任务/)).toBeNull()
})

test('confirmed unsupported stdio preflight keeps the grant available for explicit HTTP selection',async()=>{
 fixture()
 const r=root()
 await permission()
 const selector=screen.getByLabelText('手动 CLI 连接方式') as HTMLSelectElement
 fireEvent.change(selector,{target:{value:'stdio'}})
 vi.mocked(fetch).mockResolvedValueOnce(Response.json({detail:'stdio_unavailable'},{status:501}))
 expect(await send(r.control)).toBe(false)
 expect(selector.disabled).toBe(false)
 fireEvent.change(selector,{target:{value:'http'}})
 expect(await send(r.control)).toBe(true)
 expect(screen.getByTestId('v2r-s10-manual-connection').textContent).toContain('原有 HTTP')
})

// Metadata-only fixtures: no real executable, signer, user config or model call.
test.each(['codex','claude'] as const)('%s selected native start binds explicit authorization and quotes an absolute path',async provider=>{
 const native:CliNativeSelection={installationId:'a'.repeat(64),provider,path:`C:/Fixture O'Brien/${provider}.exe`,sha256:'b'.repeat(64),version:'2.1.202',signer:provider==='codex'?'CN="OpenAI OpCo, LLC"':'CN="Anthropic, PBC", O="Anthropic, PBC"'}
 const auth={installationId:native.installationId,workspaceBinding:'c'.repeat(64)}
 const input:CliStartInput={requestId:'r',grantId,grantRevision:1,scopeId,provider,model,goal:'expand',intent:'synthetic',shareTitles:false,allowUnknownBilling:true,installationId:native.installationId}
 const stdio=stdioBinding(input),{provider:_,...selected}=native
 const descriptor={...selected,...auth,taskId:stdioTaskId,requestId:input.requestId,grantId,grantRevision:2,scopeId,provider,model,goal:input.goal}
 const setup={...setupResponse,taskId:stdioTaskId,instructions:stdioInstructions,stdio,manualNative:descriptor}
 const mock=(wire:Record<string,unknown>)=>{const fetcher=vi.fn(async()=>Response.json(wire,{headers:{'Cache-Control':'no-store'}}));vi.stubGlobal('fetch',fetcher);return fetcher}
 const fetcher=mock(setup),out=await startManualCliTask(access,input,'stdio',native,auth)
 expect(fetcher).toHaveBeenCalledTimes(1)
 expect(out.connection.native).toEqual(native)
 const command=out.connection.instructions.command
 expect(command).toContain(`$exe='C:/Fixture O''Brien/${provider}.exe'`)
 expect(command).toContain('[IO.DriveType]::Fixed');expect(command).toContain('QueryDosDeviceW');expect(command).toContain('HarddiskVolume');expect(command).toContain('foreach ($segment');expect(command).toContain('Get-AuthenticodeSignature');expect(command).toContain('Get-FileHash');expect(command).toContain(native.sha256)
 expect(command).toContain('& $exe --% ');expect(command).not.toContain('Get-Command');expect(command).not.toContain(bearer)
 if(provider==='claude')expect(command).toContain('"--tools" ""')
 expect(JSON.stringify(out.receipt)).not.toContain(bearer)
 for(const key of Object.keys(descriptor)){
  mock({...setup,manualNative:{...descriptor,[key]:'mismatch'}})
  await expect(startManualCliTask(access,input,'stdio',native,auth)).rejects.toMatchObject({status:502})
 }
 for(const wrong of [undefined,{...descriptor,extra:'unexpected'}]){
  mock({...setup,manualNative:wrong});await expect(startManualCliTask(access,input,'stdio',native,auth)).rejects.toMatchObject({status:502})
 }
 const untouched=mock(setup)
 await expect(startManualCliTask(access,input,'stdio',native,undefined)).rejects.toMatchObject({status:502})
 for(const badPath of ['C:/bad%/x.exe',`C:/unsafe\u2019/${provider}.exe`,`//host/${provider}.exe`,`C:/../${provider}.exe`]){
  await expect(startManualCliTask(access,input,'stdio',{...native,path:badPath},auth)).rejects.toMatchObject({status:502})
 }
 expect(untouched).not.toHaveBeenCalled()
 expect(nativeSelection({provider,installed:true,kind:'native-executable',trusted:true,installId:native.installationId,path:native.path,sha256:native.sha256,signer:native.signer,version:native.version,status:'detected-unconfigured',selected:true,canStart:false,actualMcp:null})).toEqual(native)
})

test('manual panel explicitly discovers and selects a native installation before bound authorization',async()=>{
 const native:CliNativeSelection={installationId:'a'.repeat(64),provider:'codex',path:'C:/Fixture Signed/codex.exe',sha256:'b'.repeat(64),version:'0.180.0',signer:'CN="OpenAI OpCo, LLC"'}
 const f=fixture({native}),r=root()
 fireEvent.change(screen.getByLabelText('工作执行器'),{target:{value:'codex-manual'}})
 expect(f.calls).toEqual([])
 fireEvent.click(screen.getByRole('button',{name:/检测签名原生 CLI/}))
 await screen.findByRole('button',{name:'使用此可信原生安装'});expect(f.calls.map(c=>c.url.split('/').at(-1))).toEqual(['discover'])
 fireEvent.click(screen.getByRole('button',{name:'使用此可信原生安装'}));await screen.findByTestId('v2r-s10-manual-native-selected')
 expect(f.calls[1].body).toMatchObject({installationId:native.installationId,provider:'codex'})
 fireEvent.change(screen.getByLabelText('CLI 模型'),{target:{value:model}})
 fireEvent.click(screen.getByLabelText(galaxy.name))
 fireEvent.click(screen.getByLabelText(/我会在可信目录自行运行/))
 fireEvent.click(screen.getByLabelText(/理解外部使用量与计费/))
 fireEvent.click(screen.getByLabelText(/允许生成并预览候选/))
 fireEvent.click(screen.getByRole('button',{name:'确认一次临时外接授权'}))
 await screen.findByText(/已取得本次临时外接授权/)
 expect(f.calls[2].body).toMatchObject({installationId:native.installationId,userRunsAgent:true})
 expect(await send(r.control)).toBe(true);await screen.findByTestId('v2r-s10-manual-native-path')
 expect(f.calls.find(c=>c.url.endsWith('/external/start'))?.body).toMatchObject({installationId:native.installationId,userRunsAgent:true})
 expect(f.calls.every(c=>!/\/ready$|\/cli\/start$/.test(c.url))).toBe(true)
})

const nativeFixture:CliNativeSelection={installationId:'a'.repeat(64),provider:'codex',path:'C:/Fixture Signed/codex.exe',sha256:'b'.repeat(64),version:'0.180.0',signer:'CN="OpenAI OpCo, LLC"'}
async function chooseNative(){
 fireEvent.change(screen.getByLabelText('工作执行器'),{target:{value:'codex-manual'}})
 fireEvent.click(screen.getByRole('button',{name:/检测签名原生 CLI/}))
 fireEvent.click(await screen.findByRole('button',{name:'使用此可信原生安装'}))
 await screen.findByTestId('v2r-s10-manual-native-selected')
}
function configureManual(){
 fireEvent.change(screen.getByLabelText('CLI 模型'),{target:{value:model}})
 fireEvent.click(screen.getByLabelText(galaxy.name))
 fireEvent.click(screen.getByLabelText(/我会在可信目录自行运行/))
 fireEvent.click(screen.getByLabelText(/理解外部使用量与计费/))
 fireEvent.click(screen.getByLabelText(/允许生成并预览候选域/))
}
const authorizeButton=()=>screen.getByRole('button',{name:'确认一次临时外接授权'}) as HTMLButtonElement
test.each(['changed','missing','ambiguous-installation','error'] as const)('selected native refresh %s cannot silently authorize PATH or consume a start',async problem=>{
 const f=fixture({native:nativeFixture}),r=root();await chooseNative();configureManual();expect(authorizeButton().disabled).toBe(false)
 f.setDiscovery(problem==='changed'?{...nativeFixture,installationId:'d'.repeat(64),sha256:'e'.repeat(64)}:undefined,problem)
 fireEvent.click(screen.getByRole('button',{name:/检测签名原生 CLI/}))
 await screen.findByTestId('v2r-s10-manual-native-invalidated');expect(authorizeButton().disabled).toBe(true)
 fireEvent.click(authorizeButton());expect(await send(r.control)).toBe(false);expect(f.calls.some(c=>/\/external\/(authorize|start)$/.test(c.url))).toBe(false)
 f.setDiscovery(nativeFixture);fireEvent.click(screen.getByRole('button',{name:/检测签名原生 CLI/}))
 await screen.findByRole('button',{name:'使用此可信原生安装'});expect(authorizeButton().disabled).toBe(true)
 if(problem==='changed'){
  fireEvent.click(screen.getByRole('button',{name:'使用此可信原生安装'}));await screen.findByTestId('v2r-s10-manual-native-selected')
  fireEvent.click(authorizeButton());await screen.findByText(/已取得本次临时外接授权/);expect(f.calls.find(c=>c.url.endsWith('/external/authorize'))?.body).toMatchObject({installationId:nativeFixture.installationId})
 }else{
  fireEvent.click(screen.getByRole('button',{name:'改用原有 PATH 手动入口'}));await screen.findByTestId('v2r-s10-manual-legacy-selected')
  fireEvent.click(authorizeButton());await screen.findByText(/已取得本次临时外接授权/);expect(f.calls.find(c=>c.url.endsWith('/external/authorize'))?.body).not.toHaveProperty('installationId')
 }
})
test.each(['profile','workspace','provider'] as const)('pending old native discovery cannot authorize after %s switch',async axis=>{
 const f=fixture({native:nativeFixture}),r=root();await chooseNative()
 let release!:()=>void;const hold=new Promise<void>(resolve=>{release=resolve})
 f.setDiscovery(nativeFixture,'missing',hold);fireEvent.click(screen.getByRole('button',{name:/检测签名原生 CLI/}))
 if(axis==='profile')r.switchProfile();else if(axis==='workspace')r.switchWorkspace();else r.switchMode()
 await act(async()=>{release();await hold});expect(screen.queryByTestId('v2r-s10-manual-native-selected')).toBeNull()
 configureManual();expect(authorizeButton().disabled).toBe(true);fireEvent.click(authorizeButton())
 expect(await send(r.control)).toBe(false);expect(f.calls.some(c=>/\/external\/(authorize|start)$/.test(c.url))).toBe(false)
})
