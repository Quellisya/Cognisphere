import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {E3ExamDesk} from './E3ExamDesk'
import {E3Papers} from './E3Papers'
import {E3VerificationPanel} from './E3VerificationPanel'
import {readExam,examOptions,type E3Attempt} from './E3ExamClient'
import type {AssessmentScopeTarget,AssessmentProvider,AssessmentGrant} from './E3EvaluationClient'
const identity={workspaceId:'w1',profileInstanceId:'p1'}
const access={path:'C:/synthetic',token:'session',...identity}
const target:AssessmentScopeTarget={galaxyIds:['g1'],noteIds:[],eligible:true,reason:null}
const local:AssessmentProvider={mode:'local',model:'fixture',nativeTools:'supported'}
const skip:AssessmentProvider={mode:'skip',model:'',nativeTools:'untested'}
const newAttempt=(kind='单选'):E3Attempt=>({...identity,id:'e1',paper:{id:'e1',scope:'合成核验题',mode:'模拟卷',kind,minutes:30,points:10,total:10,questions:['问题 A B C D'],modules:['排查']},answers:[''],marked:[false],deadline:Date.now()/1000+90,submitted:false,revision:0,scopeTarget:target,assessmentType:'simulation'})
const approved={purpose:'task' as const,scopeId:'scope1',maxCalls:12,maxInputChars:100000,maxOutputTokens:24000,maxFeeCents:null,ttlSeconds:1800,allowPaid:false,capabilities:['learning-eval' as const]}
const grant:AssessmentGrant={scopeId:'scope1',provider:local,target,binding:{approved,receipt:{id:'grant1',version:1,state:'active',scopeId:'scope1',profileRevision:1,expiresAt:Date.now()/1000+1800,remaining:{calls:12,inputChars:100000,outputTokens:24000,feeCents:null}}}}
const methods=(init?:RequestInit)=>init?.method??'GET'
const routes=(input:string)=>new URL(input,'http://localhost').pathname
afterEach(()=>{cleanup();sessionStorage.clear();vi.unstubAllGlobals();vi.restoreAllMocks()})
test('objective exam auto saves with actual revision; explicit submission produces only simulation score',async()=>{
 let current=newAttempt();const writes:Record<string,unknown>[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  if(routes(input)!=='/api/v2/exams/e1'||methods(init)!=='PUT')return Response.json({}, {status:404})
  const data=JSON.parse(String(init?.body));writes.push(data)
  expect(data.path).toBe(access.path);expect(data.expectedProfileInstanceId).toBe("p1");expect(data.revision).toBe(current.revision)
  expect(String(data.requestKey)).toBeTruthy()
  current={...current,answers:data.answers,marked:data.marked,submitted:data.submit,revision:current.revision+1,...(data.submit?{grades:[{score:10,basis:'冻结标准选项 A'}]}:{})}
  return Response.json(current)
 }))
 render(<E3ExamDesk access={access} initial={current} provider={skip} onExit={()=>{}}/>)
 fireEvent.change(screen.getByLabelText('第 1 题回答'),{target:{value:'A'}})
 await screen.findByText('实际草稿已保存',{},{timeout:2000})
 expect(writes).toHaveLength(1);expect(writes[0].submit).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'确认交卷'}))
 await screen.findByText('实际交卷已确认')
 expect(screen.getByText('模拟成绩 · 10/10')).toBeTruthy()
 expect(writes).toHaveLength(2);expect(writes[1].revision).toBe(1)
 expect(screen.queryByRole('button',{name:'预览本题复评'})).toBeNull()
 expect(screen.getByText(/不是正式成绩或掌握度/)).toBeTruthy()
})
test('reopening a draft never replaces authoritative data until explicit user choice',async()=>{
 const current=newAttempt('简答')
 sessionStorage.setItem('v2r.e3.exam.draft:'+JSON.stringify(['w1','p1','e1']),JSON.stringify({answers:['本地未确认答案'],marked:[true],id:'e1',revision:0}))
 const fetcher=vi.fn(async(_input:string,init?:RequestInit)=>{
  const data=JSON.parse(String(init?.body));return Response.json({...current,answers:data.answers,marked:data.marked,revision:1})
 });vi.stubGlobal('fetch',fetcher)
 render(<E3ExamDesk access={access} initial={current} provider={skip} onExit={()=>{}}/>)
 expect(screen.getByText('发现未确认的本地草稿')).toBeTruthy();expect(fetcher).not.toHaveBeenCalled()
 expect(screen.getByLabelText<HTMLTextAreaElement>('第 1 题回答').value).toBe('')
 fireEvent.click(screen.getByRole('button',{name:'恢复本地未确认作答'}))
 expect(screen.getByLabelText<HTMLTextAreaElement>('第 1 题回答').value).toBe('本地未确认答案')
 await screen.findByText('实际草稿已保存',{},{timeout:2000});expect(fetcher).toHaveBeenCalledTimes(1)
})
test('subjective appeal uses preview then exact explicit confirm, retains historical receipt',async()=>{
 let current:E3Attempt={...newAttempt('简答'),answers:['真实回答'],submitted:true,revision:3,grades:[{score:4,basis:'原始独立评分'}]}
 const writes:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const path=routes(input),body=JSON.parse(String(init?.body??'{}'));writes.push(path)
  if(path.endsWith('/appeal/preview')){expect(body.revision).toBe(3);expect(body.grantId).toBe('grant1');return Response.json({...identity,previewId:'candidate',revision:3,index:0,before:current.grades![0],proposed:{score:8,basis:'补证可成立'},reason:'复核依据'})}
  if(path.endsWith('/grants/grant1/query'))return Response.json({...grant.binding.receipt,version:2})
  if(path.endsWith('/appeal/confirm')){expect(body.previewId).toBe('candidate');expect(body.revision).toBe(3);current={...current,revision:4,grades:[{score:8,basis:'补证可成立'}],gradeVersions:[[{score:4,basis:'原始独立评分',receipt:{id:'r-old'}},{score:8,basis:'补证可成立',receipt:{id:'r-new'}}]]};return Response.json(current)}
  return Response.json({}, {status:404})
 }))
 render(<E3ExamDesk access={access} initial={current} provider={local} initialGrant={grant} onExit={()=>{}}/>)
 fireEvent.click(screen.getByText('申诉 / 针对本题复评'))
 fireEvent.change(screen.getByLabelText('申诉理由与独立依据'),{target:{value:'独立补证的具体理由'}})
 fireEvent.click(screen.getByRole('button',{name:'预览本题复评'}))
 await screen.findByTestId('e3-appeal-preview');expect(screen.getByText('当前实际结果 · 4/10 分')).toBeTruthy()
 expect(writes.some(x=>x.endsWith('/appeal/confirm'))).toBe(false)
 await waitFor(()=>expect(screen.getByRole<HTMLButtonElement>('button',{name:'确认本次真实复评'}).disabled).toBe(false))
 fireEvent.click(screen.getByRole('button',{name:'确认本次真实复评'}))
 await screen.findByText('当前实际结果 · 8/10 分')
 expect(screen.getByText('实际评估回执 · r-old')).toBeTruthy();expect(writes.some(x=>x.endsWith('/appeal/confirm'))).toBe(true)
})
test('verification history remains inspectable without a provider and cross-profile response is rejected',async()=>{
 const record={...identity,taskId:'t1',state:{revision:1,count:1,limit:3,current:null,history:[{index:0,question:'冻结问题',mode:'独立',answer:'实际回答',score:2,reason:'证据不足',passed:false}]},criteria:[{dimension:'理解',standard:'冻结标准'}],provider:skip,scopeTarget:target,managed:true}
 const fetcher=vi.fn(async()=>Response.json(record));vi.stubGlobal('fetch',fetcher)
 render(<E3VerificationPanel {...access} taskId="t1"/>)
 await screen.findByText('冻结标准');expect(screen.getByRole<HTMLButtonElement>('button',{name:'补证核验'}).disabled).toBe(true)
 expect(screen.getByText('历次版本与补证')).toBeTruthy();expect(fetcher).toHaveBeenCalledTimes(1)
 vi.stubGlobal('fetch',vi.fn(async()=>Response.json({...newAttempt(),profileInstanceId:'p2'})))
 await expect(readExam(access,'e1')).rejects.toThrow('真实评估回执')
})
test('exam config is on-demand and no native service cannot generate a false paper',async()=>{
 Object.defineProperty(HTMLDialogElement.prototype,'showModal',{configurable:true,value:function(this:HTMLDialogElement){this.open=true}})
 const fixture={...identity,scopes:['合成核验题'],materials:{},materialTargets:{},goals:[],attempts:[],provider:skip,galaxies:[{id:'g1',name:'合成星系'}]}
 const fetcher=vi.fn(async()=>Response.json(fixture));vi.stubGlobal('fetch',fetcher)
 render(<E3Papers access={access}/>)
 expect(fetcher).not.toHaveBeenCalled()
 fireEvent.click(screen.getByRole('button',{name:'配置试卷'}));await screen.findByText('新建模拟评估')
 fireEvent.change(screen.getByLabelText('组卷目标'),{target:{value:'合成核验题'}})
 expect(screen.getByRole<HTMLButtonElement>('button',{name:'生成实际试卷'}).disabled).toBe(true)
 expect(fetcher).toHaveBeenCalledTimes(1)
 vi.stubGlobal('fetch',vi.fn(async()=>Response.json({...fixture,attempts:[{...newAttempt(),paper:{...newAttempt().paper,keys:['A']}}]})))
 await expect(examOptions(access)).rejects.toThrow()
})
const configuredCli=[{provider:'codex' as const,models:['fixture-cli'],configured:true,canStart:false,status:'configured-unprobed'},{provider:'claude' as const,models:[],configured:false,canStart:false,status:'isolation_required'}]
const readyCli=[{provider:'codex' as const,models:['fixture-cli'],canStart:true,status:'probe_passed',actualMcp:null},{provider:'claude' as const,models:[],canStart:false,status:'isolation_required',actualMcp:null}]
function consentCli(){
 fireEvent.click(screen.getByLabelText(/允许使用所选 CLI 已有订阅额度/))
 fireEvent.click(screen.getByLabelText(/仅授权当前实际评估范围/))
 fireEvent.click(screen.getByRole('button',{name:'确认 CLI 评估选择'}))
}
test.each([['zh-CN','interface','zh-CN'],['en','interface','en'],['en','zh-CN','zh-CN'],['zh-CN','en','en']])('CLI-only verification stays disabled before probe; UI %s and choice %s send language %s',async(ui,choice,expected)=>{
 const previousLanguage=document.documentElement.lang;document.documentElement.lang=ui;try{
 const state={revision:0,count:0,limit:3,current:null,history:[]}
 const record={...identity,taskId:'t1',criteria:[{dimension:'理解',standard:'冻结标准'}],provider:skip,scopeTarget:target,managed:true,state,cliProviders:configuredCli}
 const calls:string[]=[]
 const fetcher=vi.fn(async(input:string,init?:RequestInit)=>{
  const path=routes(input);calls.push(path)
  if(path.endsWith('/tasks/t1'))return Response.json(record)
  if(path.endsWith('/agent/cli/ready'))return Response.json([{...readyCli[0],enabled:false},{provider:'claude',enabled:false,status:'isolation_required',canStart:false,actualMcp:null}])
  if(path.endsWith('/turn')){
   const body=JSON.parse(String(init?.body));expect(body.scopeId).toBeUndefined();expect(body.grantId).toBeUndefined();expect(body.cli).toMatchObject({provider:'codex',model:'fixture-cli',galaxyIds:['g1'],allowPaid:true,allowSubscriptionQuota:true})
   expect(body.action).toBe('ask');expect(body.questionLanguage).toBe(expected);expect(body.revision).toBe(0);expect(body.includeArtifact).toBe(false);expect(body.expectedProfileInstanceId).toBe('p1')
   return Response.json({...identity,taskId:'t1',state:{...state,revision:1,count:1,current:{index:0,question:'真实 CLI 核验问题'}},receiptId:'r-cli',usage:{provider:{mode:'cli',model:'fixture-cli',runnerId:'codex-cli-evaluation-v1'},receiptId:'r-cli',billing:'unknown',feeCents:null,calls:1},authorization:{scopeId:'s-cli',grantId:'g-cli',grantVersion:2}})
  }
  return Response.json({}, {status:404})
 });vi.stubGlobal('fetch',fetcher)
 render(<E3VerificationPanel {...access} taskId="t1"/>)
 await screen.findByText('冻结标准')
 fireEvent.click(screen.getByText(/评估服务与任务授权/))
 fireEvent.change(screen.getByLabelText('评估执行器'),{target:{value:'cli'}})
 expect(screen.getByRole<HTMLButtonElement>('button',{name:'开始独立核验'}).disabled).toBe(true)
 expect(screen.getByRole<HTMLButtonElement>('button',{name:'确认 CLI 评估选择'}).disabled).toBe(true)
 fireEvent.click(screen.getByRole('button',{name:'检测 CLI 评估可用性'}))
 await screen.findByText(/能力预检通过；待实际评估验证/)
 consentCli()
 fireEvent.change(screen.getByLabelText('出题语言 / Question language'),{target:{value:choice}})
 expect(calls).not.toContain('/api/v2/guide/scopes')
 expect(calls.filter(v=>v.endsWith('/turn'))).toHaveLength(0)
 fireEvent.click(screen.getByRole('button',{name:'开始独立核验'}))
 await screen.findByText('真实 CLI 核验问题')
 expect(screen.getByText(/实际核验回执：r-cli.*实际外部 CLI/)).toBeTruthy()
 expect(calls.filter(v=>v.endsWith('/turn'))).toHaveLength(1)
 expect(calls.some(v=>v.includes('/agent/grants'))).toBe(false)
 }finally{document.documentElement.lang=previousLanguage}
})
test('CLI-only subjective exam requires once actual authorize then same revision and key for assessment',async()=>{
 const current:E3Attempt={...newAttempt('简答'),submitted:true,revision:4,answers:['真实答卷'],grades:[null]}
 const calls:string[]=[];let authKey=''
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const path=routes(input),body=JSON.parse(String(init?.body??'{}'));calls.push(path)
  if(path.endsWith('/cli/authorize')){
   authKey=body.requestKey;expect(body.phase).toBe('grade');expect(body.examId).toBe('e1');expect(body.index).toBeNull();expect(body.revision).toBe(4)
   expect(body.provider).toBe('codex');expect(body.allowPaid).toBe(true);expect(body.allowSubscriptionQuota).toBe(true);expect(body.galaxyIds).toEqual(['g1'])
   return Response.json({...identity,scopeId:'s-cli',grantId:'g-cli',grantVersion:1,requestKey:authKey,provider:'codex',model:'fixture-cli',feeUnknown:true,maxCalls:1})
  }
  if(path.endsWith('/assess')){
   expect(body.requestKey).toBe(authKey);expect(body.grantId).toBe('g-cli');expect(body.scopeId).toBe('s-cli');expect(body.revision).toBe(4)
   const grade={score:7,basis:'真实 CLI 独立依据'}
   return Response.json({...current,revision:5,grades:[grade],gradeVersions:[[{...grade,receipt:{id:'r-cli-exam',provider:{mode:'cli',provider:'codex',model:'fixture-cli'},feeCents:null,billing:'unknown'}}]]})
  }
  return Response.json({}, {status:404})
 }))
 render(<E3ExamDesk access={access} initial={current} provider={skip} cliProviders={readyCli} onExit={()=>{}}/>)
 expect(screen.getByRole<HTMLButtonElement>('button',{name:'评估尚未核验的主观题'}).disabled).toBe(true)
 fireEvent.click(screen.getByText(/评估服务与任务授权/))
 fireEvent.change(screen.getByLabelText('评估执行器'),{target:{value:'cli'}})
 consentCli()
 expect(calls).toHaveLength(0)
 fireEvent.click(screen.getByRole('button',{name:'评估尚未核验的主观题'}))
 await screen.findByText('当前实际结果 · 7/10 分')
 expect(screen.getByText(/实际评估回执 · r-cli-exam.*费用未知/)).toBeTruthy()
 expect(calls).toEqual(['/api/v2/exams/cli/authorize','/api/v2/exams/e1/assess'])
})
test('CLI appeal preserves original score until actual human confirm, on distinct one-call authorization',async()=>{
 let current:E3Attempt={...newAttempt('简答'),submitted:true,revision:8,answers:['真实答卷'],grades:[{score:4,basis:'原始评分'}]}
 let authKey='';const calls:string[]=[]
 const receipt={id:'r-cli-appeal',provider:{mode:'cli',provider:'codex',model:'fixture-cli'},feeCents:null,billing:'unknown'}
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const path=routes(input),body=JSON.parse(String(init?.body??'{}'));calls.push(path)
  if(path.endsWith('/cli/authorize')){
   authKey=body.requestKey;expect(body.phase).toBe('appeal');expect(body.examId).toBe('e1');expect(body.index).toBe(0);expect(body.objection).toBe('明确异议');expect(body.revision).toBe(8)
   return Response.json({...identity,scopeId:'s-cli',grantId:'g-cli',grantVersion:1,requestKey:authKey,provider:'codex',model:'fixture-cli',feeUnknown:true,maxCalls:1})
  }
  if(path.endsWith('/appeal/preview')){
   expect(body.requestKey).toBe(authKey);expect(body.grantId).toBe('g-cli');expect(body.revision).toBe(8)
   return Response.json({...identity,index:0,revision:8,previewId:'pv-cli',before:current.grades![0],proposed:{score:8,basis:'CLI复核依据'},reason:'真正候选',receipt})
  }
  if(path.endsWith('/appeal/confirm')){
   expect(body.previewId).toBe('pv-cli');expect(body.revision).toBe(8)
   current={...current,revision:9,grades:[{score:8,basis:'CLI复核依据'}],gradeVersions:[[{score:4,basis:'原始评分'},{score:8,basis:'CLI复核依据',receipt}]]};return Response.json(current)
  }
  return Response.json({}, {status:404})
 }))
 render(<E3ExamDesk access={access} initial={current} provider={skip} cliProviders={readyCli} onExit={()=>{}}/>)
 fireEvent.click(screen.getByText(/评估服务与任务授权/));fireEvent.change(screen.getByLabelText('评估执行器'),{target:{value:'cli'}});consentCli()
 fireEvent.click(screen.getByText('申诉 / 针对本题复评'));fireEvent.change(screen.getByLabelText('申诉理由与独立依据'),{target:{value:'明确异议'}})
 fireEvent.click(screen.getByRole('button',{name:'预览本题复评'}))
 await screen.findByTestId('e3-appeal-preview')
 expect(screen.getByText('当前实际结果 · 4/10 分')).toBeTruthy();expect(screen.getByText('实际复评候选回执 · r-cli-appeal')).toBeTruthy()
 expect(calls).toEqual(['/api/v2/exams/cli/authorize','/api/v2/exams/e1/appeal/preview'])
 await waitFor(()=>expect(screen.getByRole<HTMLButtonElement>('button',{name:'确认本次真实复评'}).disabled).toBe(false))
 fireEvent.click(screen.getByRole('button',{name:'确认本次真实复评'}))
 await screen.findByText('当前实际结果 · 8/10 分')
 expect(calls).toEqual(['/api/v2/exams/cli/authorize','/api/v2/exams/e1/appeal/preview','/api/v2/exams/e1/appeal/confirm'])
})
test('direct-enabled learning verification starts from actual task without scope or grant form',async()=>{
 const state={revision:0,count:0,limit:3,current:null,history:[]}
 const record={...identity,taskId:'t1',criteria:[{dimension:'理解',standard:'冻结标准'}],provider:{...local,directEnabled:true},scopeTarget:target,managed:true,state,cliProviders:[]}
 const sent:unknown[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const path=routes(input)
  if(path.endsWith('/tasks/t1'))return Response.json(record)
  if(path.endsWith('/turn')){const body=JSON.parse(String(init?.body));sent.push(body);expect(body).toMatchObject({action:'ask',revision:0});expect(body.grantId).toBeUndefined();expect(body.scopeId).toBeUndefined();return Response.json({...identity,taskId:'t1',state:{...state,revision:1,count:1,current:{index:0,question:'直接核验问题'}},receiptId:'direct-r'})}
  return Response.json({}, {status:404})
 }))
 render(<E3VerificationPanel {...access} taskId="t1"/>)
 await screen.findByText('冻结标准');expect(sent.length).toBe(0)
 expect(screen.queryByText(/评估服务与任务授权/)).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'开始独立核验'}))
 await screen.findByText('直接核验问题');expect(sent.length).toBe(1)
})

test('direct exam starts from plain topic with no tasks, private materials, or technical authorization',async()=>{
 Object.defineProperty(HTMLDialogElement.prototype,'showModal',{configurable:true,value:function(this:HTMLDialogElement){this.open=true}})
 const fixture={...identity,scopes:[],tasks:[],materials:{},materialTargets:{},goals:[],attempts:[],provider:{...local,directEnabled:true},galaxies:[]}
 const calls:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const path=routes(input);calls.push(path)
  if(path.endsWith('/options'))return Response.json(fixture)
  if(path.endsWith('/generate')){
   const b=JSON.parse(String(init?.body));expect(b.scope).toBe('机器学习');expect(b.questionLanguage).toBe('zh-CN');expect(b.materials).toEqual([]);expect(b.goal).toBe('')
   expect(b.scopeId).toBeUndefined();expect(b.grantId).toBeUndefined();expect(b.requestKey).toBeTruthy()
   return Response.json({...identity,...newAttempt().paper,scope:b.scope,questions:['哪项是监督学习？ A. 分类 B. 聚类 C. 随机 D. 无'],generationReceipt:{id:'direct-paper'}})
  }
  return Response.json({}, {status:404})
 }))
 render(<E3Papers access={access}/>)
 fireEvent.click(screen.getByRole('button',{name:'配置试卷'}));await screen.findByText('新建模拟评估')
 expect(screen.queryByText(/评估服务与任务授权/)).toBeNull()
 expect(screen.queryByText(/尚无可授权的实际星系/)).toBeNull()
 fireEvent.change(screen.getByLabelText('组卷目标'),{target:{value:'机器学习'}})
 const button=screen.getByRole<HTMLButtonElement>('button',{name:'生成实际试卷'});expect(button.disabled).toBe(false);fireEvent.click(button)
 await screen.findByText('已生成试卷 · 机器学习')
 expect(calls).toEqual(['/api/v2/exams/options','/api/v2/exams/generate'])
})
test('direct subjective scoring and appeal use semantic request keys with no grant requests',async()=>{
 let current:E3Attempt={...newAttempt('简答'),answers:['独立答卷'],submitted:true,revision:3,grades:[null],scopeTarget:{galaxyIds:[],noteIds:[],eligible:true}}
 const calls:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const path=routes(input),b=JSON.parse(String(init?.body??'{}'));calls.push(path)
  expect(b.scopeId).toBeUndefined();expect(b.grantId).toBeUndefined()
  if(path.endsWith('/assess')){expect(b.requestKey).toBeTruthy();current={...current,revision:4,grades:[{score:6,basis:'真实评分'}]};return Response.json(current)}
  if(path.endsWith('/appeal/preview')){expect(b.requestKey).toBeTruthy();return Response.json({...identity,previewId:'actual',revision:4,index:0,before:current.grades![0],proposed:{score:8,basis:'实际修正'},reason:'复核依据'})}
  if(path.endsWith('/appeal/confirm')){expect(b.previewId).toBe('actual');current={...current,revision:5,grades:[{score:8,basis:'实际修正'}],gradeVersions:[[{score:6,basis:'真实评分'},{score:8,basis:'实际修正'}]]};return Response.json(current)}
  return Response.json({}, {status:404})
 }))
 render(<E3ExamDesk access={access} initial={current} provider={{...local,directEnabled:true}} onExit={()=>{}}/>)
 expect(screen.queryByText(/评估服务与任务授权/)).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'评估尚未核验的主观题'}))
 await screen.findByText('当前实际结果 · 6/10 分')
 fireEvent.click(screen.getByText('申诉 / 针对本题复评'))
 fireEvent.change(screen.getByLabelText('申诉理由与独立依据'),{target:{value:'请检查原题和实际答案'}})
 fireEvent.click(screen.getByRole('button',{name:'预览本题复评'}))
 await screen.findByTestId('e3-appeal-preview')
 expect(screen.getByText('当前实际结果 · 6/10 分')).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'确认本次真实复评'}))
 await screen.findByText('当前实际结果 · 8/10 分')
 expect(calls).toEqual(['/api/v2/exams/e1/assess','/api/v2/exams/e1/appeal/preview','/api/v2/exams/e1/appeal/confirm'])
})
test('direct disabled does not expose fallback authorizations or make an assessment call',()=>{
 const current:E3Attempt={...newAttempt('简答'),answers:['独立答卷'],submitted:true,revision:3,grades:[null]}
 const fetcher=vi.fn();vi.stubGlobal('fetch',fetcher)
 render(<E3ExamDesk access={access} initial={current} provider={{...local,directEnabled:false}} initialGrant={grant} onExit={()=>{}}/>)
 expect(screen.getByText(/在 AI 服务设置启用向导/)).toBeTruthy()
 expect(screen.queryByText(/评估服务与任务授权/)).toBeNull()
 expect(screen.getByRole<HTMLButtonElement>('button',{name:'评估尚未核验的主观题'}).disabled).toBe(true)
 expect(fetcher).not.toHaveBeenCalled()
})

test('terminal direct paper failure can explicitly start a fresh round without changing the topic',async()=>{
 Object.defineProperty(HTMLDialogElement.prototype,'showModal',{configurable:true,value:function(this:HTMLDialogElement){this.open=true}})
 const fixture={...identity,scopes:[],tasks:[],materials:{},materialTargets:{},goals:[],attempts:[],provider:{...local,directEnabled:true},galaxies:[]}
 const requests:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  if(routes(input).endsWith('/options'))return Response.json(fixture)
  const b=JSON.parse(String(init?.body));requests.push(b.requestKey);expect(b.scope).toBe('机器学习');expect(b.grantId).toBeUndefined()
  if(requests.length<=2)return Response.json({detail:{code:'exam-attempt-failed'}},{status:502})
  return Response.json({...identity,...newAttempt().paper,scope:b.scope,generationReceipt:{id:'actual'}})
 }))
 render(<E3Papers access={access}/>)
 fireEvent.click(screen.getByRole('button',{name:'配置试卷'}));await screen.findByText('新建模拟评估')
 fireEvent.change(screen.getByLabelText('组卷目标'),{target:{value:'机器学习'}})
 fireEvent.click(screen.getByRole('button',{name:'生成实际试卷'}));await screen.findByRole('button',{name:'重新发起本次组卷（可能计费）'})
 expect(requests).toHaveLength(1)
 fireEvent.click(screen.getByRole('button',{name:'生成实际试卷'}));await waitFor(()=>expect(requests).toHaveLength(2))
 expect(requests[1]).toBe(requests[0])
 await waitFor(()=>expect(screen.getByRole<HTMLButtonElement>('button',{name:'重新发起本次组卷（可能计费）'}).disabled).toBe(false))
 fireEvent.click(screen.getByRole('button',{name:'重新发起本次组卷（可能计费）'}))
 await screen.findByText('已生成试卷 · 机器学习');expect(requests[2]).not.toBe(requests[1])
})
test('subjective terminal failure preserves frozen answer and explicit fresh request is possible',async()=>{
 const current:E3Attempt={...newAttempt('简答'),submitted:true,revision:3,answers:['实际独立回答'],grades:[null],scopeTarget:{galaxyIds:[],noteIds:[],eligible:true}}
 const keys:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const path=routes(input),b=JSON.parse(String(init?.body??'{}'))
  if(!path.endsWith('/assess'))return Response.json({}, {status:404})
  expect(b.revision).toBe(3);expect(b.grantId).toBeUndefined();keys.push(b.requestKey)
  if(keys.length===1)return Response.json({detail:{code:'exam-attempt-failed'}},{status:502})
  return Response.json({...current,revision:4,grades:[{score:8,basis:'真实评分'}]})
 }))
 render(<E3ExamDesk access={access} initial={current} provider={{...local,directEnabled:true}} onExit={()=>{}}/>)
 fireEvent.click(screen.getByRole('button',{name:'评估尚未核验的主观题'}))
 await screen.findByRole('button',{name:'重新发起本次评估（可能计费）'});expect(keys).toHaveLength(1)
 fireEvent.click(screen.getByRole('button',{name:'重新发起本次评估（可能计费）'}))
 await screen.findByText('当前实际结果 · 8/10 分');expect(keys[0]).not.toBe(keys[1])
})
test('ambiguous request is replayed, not silently or explicitly duplicated before terminal receipt',async()=>{
 const current:E3Attempt={...newAttempt('简答'),submitted:true,revision:3,answers:['实际独立回答'],grades:[null]}
 const keys:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(_input:string,init?:RequestInit)=>{
  keys.push(JSON.parse(String(init?.body)).requestKey)
  if(keys.length===1)return Response.json({detail:'请求仍在进行'},{status:409})
  return Response.json({...current,revision:4,grades:[{score:8,basis:'已有实际回执'}]})
 }))
 render(<E3ExamDesk access={access} initial={current} provider={{...local,directEnabled:true}} onExit={()=>{}}/>)
 fireEvent.click(screen.getByRole('button',{name:'评估尚未核验的主观题'}));await screen.findByRole('alert')
 expect(screen.queryByRole('button',{name:'重新发起本次评估（可能计费）'})).toBeNull()
 fireEvent.click(screen.getByRole('button',{name:'评估尚未核验的主观题'}))
 await screen.findByText('当前实际结果 · 8/10 分');expect(keys[0]).toBe(keys[1])
})

test('verification uncertain result reuses request key and explicit terminal failure enables fresh user retry',async()=>{
 const state={revision:1,count:1,limit:3,current:{index:0,question:'实际冻结问题'},history:[]}
 const record={...identity,taskId:'t1',criteria:[{dimension:'理解',standard:'冻结标准'}],provider:{...local,directEnabled:true},scopeTarget:target,managed:true,state,cliProviders:[]}
 const sent:{requestKey:string;answer:string}[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const path=routes(input)
  if(path.endsWith('/tasks/t1'))return Response.json(record)
  if(path.endsWith('/turn')){const body=JSON.parse(String(init?.body));sent.push(body)
   if(sent.length===1)return Response.json({detail:'请求状态未知'},{status:409})
   if(sent.length===2)return Response.json({detail:{code:'evaluation-attempt-failed'}},{status:409})
   return Response.json({...identity,taskId:'t1',state:{...state,revision:2,current:null,history:[{index:0,question:state.current.question,mode:'独立',answer:body.answer,score:4,reason:'实际依据',passed:true}]},receiptId:'r-retry'})
  }
  return Response.json({}, {status:404})
 }))
 render(<E3VerificationPanel {...access} taskId="t1"/>);await screen.findByText('实际冻结问题')
 const answer=screen.getByLabelText<HTMLTextAreaElement>('本题回答');fireEvent.change(answer,{target:{value:'解释真实依据'}})
 fireEvent.click(screen.getByRole('button',{name:'提交实际核验回答'}));await screen.findByRole('alert')
 expect(answer.value).toBe('解释真实依据');expect(sent.length).toBe(1)
 fireEvent.click(screen.getByRole('button',{name:'提交实际核验回答'}));const retry=await screen.findByRole('button',{name:'重新发起核验（可能再次计费）'})
 expect(sent[1].requestKey).toBe(sent[0].requestKey);expect(answer.value).toBe('解释真实依据')
 fireEvent.click(retry);await screen.findByText('当前通过',{exact:false});expect(sent.length).toBe(3)
 expect(sent[2].requestKey).not.toBe(sent[1].requestKey);expect(sent[2].answer).toBe('解释真实依据')
})
