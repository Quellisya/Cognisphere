import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {afterEach,expect,test,vi} from 'vitest'
import {E4ProjectPanel} from './E4ProjectPanel'
import {E3VerificationPanel} from './E3VerificationPanel'
import {readProject,type E4Project,type E4Artifact,type E4Claim,type E4Item,type E4Version,type E4Options} from './E4ProjectClient'
const identity={workspaceId:'w4',profileInstanceId:'p4'}
const access={path:'C:/synthetic-e4',token:'session',...identity}
const options:E4Options={knowledgeOptions:[{knowledgeId:'k1',title:'真实知识',planetId:'planet1',galaxyId:'g1'},{knowledgeId:'k2',title:'候选知识',planetId:'planet1',galaxyId:'g1'}],planetOptions:[{planetId:'planet1',title:'真实星球'}],relationOptions:[],examOptions:[]}
const artifact:E4Artifact={artifactId:'a1',versionId:'av1',revision:1,kind:'text',role:'evidence',title:'实际证据',digest:'digest1',readStatus:'readable',sourceCurrent:true,withdrawn:false,readRanges:[{part:'text',label:'全文',kind:'text',characters:10,digest:'digest-range'}]}
const version:E4Version={id:'v1',label:'历史项目',purpose:'outcome',classification:'historical',team:true,personalContribution:'本人独立验证部分',deltaDescription:'旧版本',artifactVersionIds:['av1'],createdAt:'2026-12-26'}
const claim:E4Claim={claimId:'c1',artifactVersionId:'av1',locator:{part:'text',offset:0,length:10},conclusionKey:'缓存命中',conditions:'实际边界',statement:'独立证据声明',method:'original',stance:'support',originClaimIds:[],anchorDigest:'hash-anchor',state:'valid-original',rootIds:['c1'],independent:true,valid:true}
const item:E4Item={itemId:'i1',versionId:'v1',taskId:'task1',knowledgeId:'k1',kind:'understanding',criterion:{dimension:'理解',standard:'验证实际成果'},classification:'historical',conclusionKey:'缓存命中',conditions:'实际边界',claimIds:['c1'],verification:{status:'verified',historyCount:1,receiptId:'receipt-1',currentEvidenceRoots:['c1'],formalEligible:true,score:4,assessmentVersion:1,criterionIndex:0}}
const project=(fields:Partial<E4Project>={}):E4Project=>({id:'pr1',title:'合成项目',revision:3,createdAt:'2026-12-26',versions:[version],artifacts:[artifact],claims:[claim],items:[item],...fields})
function envelope(p:E4Project){return {...identity,project:p,...options}}
function list(p:E4Project){return {...identity,projects:[{id:p.id,title:p.title,revision:p.revision,versionCount:p.versions.length,itemCount:p.items.length}],...options}}
const path=(input:string)=>new URL(input,'http://localhost').pathname
const body=(init?:RequestInit)=>JSON.parse(String(init?.body??'{}'))
function polyfill(){Object.defineProperty(HTMLDialogElement.prototype,'showModal',{configurable:true,value:function(this:HTMLDialogElement){this.open=true}});Object.defineProperty(HTMLDialogElement.prototype,'close',{configurable:true,value:function(this:HTMLDialogElement){this.open=false}})}
async function openExisting(p:E4Project,callback?:React.ComponentProps<typeof E4ProjectPanel>['onOpenVerification']){
 polyfill();render(<E4ProjectPanel access={access} onOpenVerification={callback}/>)
 fireEvent.click(screen.getByRole('button',{name:'提交成果'}));await screen.findByText(p.title)
 fireEvent.click(screen.getByRole('button',{name:'查看项目'}));return screen.findByTestId('e4-project-detail')
}
afterEach(()=>{cleanup();vi.unstubAllGlobals();vi.restoreAllMocks()})
test('project opening is explicit, source upload and material version create no score or model request',async()=>{
 let p=project({revision:1,versions:[],artifacts:[],claims:[],items:[]})
 const requests:string[]=[]
 const fetcher=vi.fn(async(input:string,init?:RequestInit)=>{
  const route=path(input),data=body(init);requests.push(route)
  if(route.endsWith('/projects')&&init?.method==='GET')return Response.json(list(p))
  if(route.endsWith('/pr1')&&init?.method==='GET')return Response.json(envelope(p))
  if(route.endsWith('/artifacts')){expect(data.artifact).toMatchObject({kind:'text',role:'material',title:'教材',text:'学习资料原文'});expect(data.revision).toBe(1);expect(data.expectedProfileInstanceId).toBe('p4');p={...p,revision:2,artifacts:[{...artifact,title:'教材',role:'material'}]};return Response.json(envelope(p))}
  if(route.endsWith('/versions')){expect(data.purpose).toBe('material');expect(data.artifactVersionIds).toEqual(['av1']);expect(data.personalContribution).toBe('');p={...p,revision:3,versions:[{...version,label:'教材整理',team:false,purpose:'material',personalContribution:''}]};return Response.json(envelope(p))}
  return Response.json({}, {status:404})
 });vi.stubGlobal('fetch',fetcher);polyfill();render(<E4ProjectPanel access={access}/>)
 expect(fetcher).not.toHaveBeenCalled()
 fireEvent.click(screen.getByRole('button',{name:'提交成果'}));await screen.findByText(p.title)
 fireEvent.click(screen.getByRole('button',{name:'查看项目'}));await screen.findByTestId('e4-project-detail')
 fireEvent.change(screen.getByLabelText('证据用途'),{target:{value:'material'}});fireEvent.change(screen.getByLabelText('证据标题'),{target:{value:'教材'}});fireEvent.change(screen.getByLabelText('证据文字或代码'),{target:{value:'学习资料原文'}})
 fireEvent.click(screen.getByRole('button',{name:'保存证据'}));await screen.findByText('教材')
 fireEvent.click(screen.getByLabelText('教材'));fireEvent.change(screen.getByLabelText('版本名称'),{target:{value:'教材整理'}});fireEvent.change(screen.getByLabelText('用途'),{target:{value:'material'}})
 fireEvent.click(screen.getByRole('button',{name:'保存项目版本'}))
 await screen.findByText('当前版本用途不是学习成果，不创建正式核验项。')
 expect(screen.queryByRole('button',{name:'预览逐项核验'})).toBeNull()
 expect(requests.some(r=>r.includes('/agent/')||r.includes('/evaluation/'))).toBe(false)
})
test('actual source withdrawal is previewed and committed with revision/token; source restoration keeps historical receipt',async()=>{
 let p=project();const requests:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const route=path(input),data=body(init);requests.push(route)
  if(route.endsWith('/projects'))return Response.json(list(p))
  if(route.endsWith('/pr1'))return Response.json(envelope(p))
  if(route.endsWith('/withdraw-preview')){
   expect(data.revision).toBe(p.revision);expect(data.withdrawn).toBe(!p.artifacts[0].withdrawn)
   return Response.json({...identity,projectId:p.id,artifactVersionId:'av1',revision:p.revision,previewToken:'pv',withdrawn:data.withdrawn,affectedItemIds:['i1'],retainedRootIds:[]})
  }
  if(route.endsWith('/withdraw')){
   expect(data.previewToken).toBe('pv');expect(data.revision).toBe(p.revision);expect(data.requestKey).toBeTruthy()
   p={...p,revision:p.revision+1,artifacts:[{...artifact,withdrawn:data.withdrawn,sourceCurrent:!data.withdrawn}],items:[{...item,verification:{...item.verification,status:data.withdrawn?'needs-evidence':'verified',formalEligible:!data.withdrawn,currentEvidenceRoots:data.withdrawn?[]:['c1']}}]}
   return Response.json(envelope(p))
  }
  return Response.json({}, {status:404})
 }))
 const root=await openExisting(p)
 expect(within(root).getByText(/实际核验回执 · receipt-1/)).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'预览撤回来源'}));await screen.findByTestId('e4-source-preview')
 expect(requests.some(v=>v.endsWith('/withdraw'))).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'确认撤回来源'}));await screen.findByText('依据失效 / 待补证')
 expect(screen.getByText(/实际核验回执 · receipt-1/)).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'预览恢复来源'}));await screen.findByTestId('e4-source-preview')
 fireEvent.click(screen.getByRole('button',{name:'确认恢复来源'}));await screen.findByText('有效独立核验')
 expect(requests.filter(v=>v.endsWith('/withdraw'))).toHaveLength(2)
})
test('item creation uses actual preview selection and E3 task id handoff, not a guessed mastery score',async()=>{
 let p=project({items:[]});const requests:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const route=path(input),data=body(init);requests.push(route)
  if(route.endsWith('/projects'))return Response.json(list(p))
  if(route.endsWith('/pr1'))return Response.json(envelope(p))
  if(route.endsWith('/items/preview')){
   expect(data.versionId).toBe('v1');expect(data.items[0]).toMatchObject({knowledgeId:'k1',claimIds:['c1'],conclusionKey:'缓存命中',conditions:'实际边界',criterion:{standard:'真实独立标准'}})
   return Response.json({...identity,projectId:p.id,revision:p.revision,previewToken:'ip',items:[{...data.items[0],selectionId:'sel1',action:'create',status:'pending'}]})
  }
  if(route.endsWith('/items/confirm')){
   expect(data.previewToken).toBe('ip');expect(data.selectedIds).toEqual(['sel1']);p={...p,revision:4,items:[{...item,criterion:{dimension:'理解',standard:'真实独立标准'},verification:{status:'pending',historyCount:0,receiptId:null,currentEvidenceRoots:['c1'],formalEligible:false,criterionIndex:0}}]};return Response.json(envelope(p))
  }
  return Response.json({}, {status:404})
 }))
 const callback=vi.fn();await openExisting(p,callback)
 const items=screen.getByTestId('e4-project-items')
 fireEvent.change(within(items).getByLabelText('关联知识'),{target:{value:'k1'}})
 fireEvent.change(within(items).getByLabelText('独立核验标准'),{target:{value:'真实独立标准'}})
 fireEvent.click(within(items).getByLabelText(/独立证据声明/))
 fireEvent.click(within(items).getByRole('button',{name:'预览逐项核验'}));await screen.findByTestId('e4-item-preview')
 expect(requests.some(v=>v.endsWith('/items/confirm'))).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'确认选中核验项'}));await screen.findByText('待独立核验')
 fireEvent.click(screen.getByRole('button',{name:'开始独立核验'}))
 expect(callback).toHaveBeenCalledWith({taskId:'task1',criterionIndex:0,knowledgeId:'k1'})
 expect(requests.some(v=>v.includes('/evaluation/'))).toBe(false)
})
test('unknown item retains actual pending proof, only attaches matching approved knowledge via preview',async()=>{
 let p=project({items:[{...item,itemId:'u1',knowledgeId:null,candidateTitle:'候选知识',planetId:'planet1',taskId:'tu',verification:{...item.verification,formalEligible:false}}]})
 const requests:string[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const route=path(input),data=body(init);requests.push(route)
  if(route.endsWith('/projects'))return Response.json(list(p))
  if(route.endsWith('/pr1'))return Response.json(envelope(p))
  if(route.endsWith('/attach-preview')){expect(data.knowledgeId).toBe('k2');return Response.json({...identity,projectId:p.id,revision:p.revision,previewToken:'apu',itemId:'u1',knowledgeId:'k2'})}
  if(route.endsWith('/attach-confirm')){expect(data.previewToken).toBe('apu');p={...p,revision:4,items:[{...p.items[0],knowledgeId:'k2',verification:{...p.items[0].verification,formalEligible:true}}]};return Response.json(envelope(p))}
  return Response.json({}, {status:404})
 }));await openExisting(p)
 expect(screen.getByText('未知知识留在候选证据中，尚未收录或计分。')).toBeTruthy();expect(screen.getByText('候选核验通过（非正式掌握）')).toBeTruthy()
 const selector=screen.getByLabelText<HTMLSelectElement>('选择已确认知识');expect([...selector.options].map(x=>x.value)).toEqual(['','k2'])
 fireEvent.change(selector,{target:{value:'k2'}});fireEvent.click(screen.getByRole('button',{name:'绑定已确认知识'}));await screen.findByTestId('e4-attach-preview')
 expect(requests.some(v=>v.endsWith('/attach-confirm'))).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'确认绑定已收录知识'}))
 await waitFor(()=>expect(screen.queryByText('未知知识留在候选证据中，尚未收录或计分。')).toBeNull())
 expect(screen.getByText(/实际核验回执 · receipt-1/)).toBeTruthy()
})
test('workspace mismatch rejects project response before any write',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>Response.json({...envelope(project()),profileInstanceId:'foreign'})))
 await expect(readProject(access,'pr1')).rejects.toThrow()
})
test('E4 project verification reports stale source separately from preserved historical E3 pass',async()=>{
 const record={...identity,taskId:'task-e4',managed:true,scopeTarget:{galaxyIds:['g1'],noteIds:[],eligible:true},provider:{mode:'skip',model:'',nativeTools:'untested'},
 criteria:[{dimension:'应用',standard:'独立实践'}],state:{revision:3,count:1,limit:1,current:null,history:[{index:0,question:'历史真实追问',mode:'独立',answer:'原回答',score:4,passed:true}]},
 projectOutcome:{projectId:'pr1',itemId:'i1',status:'needs-evidence',formalEligible:false,currentEvidenceRoots:[],reason:'实际来源已撤回',nextAction:'supplement-evidence',requiresArtifact:true,artifactAvailable:false,receiptId:'historical-receipt'}}
 const fetcher=vi.fn(async()=>Response.json(record));vi.stubGlobal('fetch',fetcher)
 render(<E3VerificationPanel {...access} taskId="task-e4"/>)
 await screen.findByText('当前项目依据待补证')
 expect(screen.queryByText('全部必要标准已通过')).toBeNull()
 expect(screen.getByText('应用 · 历史曾通过 · 当前待补证')).toBeTruthy()
 expect(screen.getByText('实际项目核验回执 · historical-receipt')).toBeTruthy()
 expect(screen.getByLabelText<HTMLInputElement>(/明确允许本次核验使用项目已授权/).disabled).toBe(true)
 expect(fetcher).toHaveBeenCalledTimes(1)
})