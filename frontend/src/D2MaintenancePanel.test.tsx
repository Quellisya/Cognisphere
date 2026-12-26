import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {D2MaintenancePanel} from './D2MaintenancePanel'
import {D2GuideSuggestionHint} from './D2GuideSuggestionHint'
import type {D2Job,D2State,D2Suggestion} from './D2MaintenanceClient'

const path='C:/d2-test',token='test-session'
const version='a'.repeat(64)
const makeJob=(revision:number,status:D2Job['status']):D2Job=>({
 id:'real-job-1',mode:'full',status,revision,generation:2,worksetRevision:'index-r1',
 total:10000,cursor:3,processed:3,scanned:2,failed:1,skipped:0,pending:9997,unvisited:9997,batchSize:20,maxItems:100,
 runProcessed:3,modelCalls:0
})
function makeState(job:D2Job|null):D2State{return {
 workspaceId:'ws-actual',settings:{revision:2,autoEnabled:false,periodMinutes:30,batchSize:20,maxItemsPerRun:100,
 localOnly:true,modelCallsAllowed:false,onlineBudget:0},
 index:{revision:'index-r1',total:10000,dirtyCount:2,parsedFiles:2,statFiles:10000,counts:{}},
 job,activeJob:job&&['running','paused','indexing'].includes(job.status)?job:null,jobs:job?[job]:[],
 usage:{modelCalls:0,onlineCalls:0,cost:0}
}}
const actualSuggestion:D2Suggestion={
 id:'real-suggestion',revision:7,kind:'cross-domain-reference',status:'pending',claim:'缓存和矩阵存在待验证联系',
 conditions:'仅在分块前提下',reason:'存在显式引用',sourceRevision:'index-r1',
 endpoints:[{knowledgeId:'a',title:'高速缓存',planetIds:['a-planet']},{knowledgeId:'b',title:'矩阵乘法',planetIds:['b-planet']}],
 evidence:[{noteId:'original-note',sourceVersion:version,offset:3,length:4,independence:'unknown'}],
 canPreview:true,blocking:[]
}
type Call={route:string;body:Record<string,unknown>;session:string|null}
function stub(handler:(route:string,body:Record<string,unknown>)=>Response|Promise<Response>){
 const calls:Call[]=[]
 vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
  const route=new URL(input,'http://localhost').pathname.replace('/api/v2/maintenance','')
  const body=JSON.parse(String(init?.body)) as Record<string,unknown>
  calls.push({route,body,session:new Headers(init?.headers).get('X-Session')})
  return handler(route,body)
 }))
 return calls
}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

it('reads only on open, starts only explicitly, keeps actual scan accounting and versioned pause/resume/cancel in the same task',async()=>{
 let job:D2Job|null=null
 const calls=stub((route)=>{
  if(route==='/state')return Response.json(makeState(job))
  if(route==='/scan/start'){job=makeJob(1,'running');return Response.json(makeState(job))}
  if(route==='/scan/real-job-1/pause'){job=makeJob(2,'paused');return Response.json(makeState(job))}
  if(route==='/scan/real-job-1/resume'){job=makeJob(3,'running');return Response.json(makeState(job))}
  if(route==='/scan/real-job-1/cancel'){job=makeJob(4,'cancelled');return Response.json(makeState(job))}
  return Response.json({detail:'unexpected route'},{status:404})
 })
 render(<D2MaintenancePanel path={path} token={token} workspaceIdentity='instance'/>)
 const start=await screen.findByRole<HTMLButtonElement>('button',{name:'开始全图巡检'})
 await waitFor(()=>expect(start.disabled).toBe(false))
 expect(calls).toEqual([{route:'/state',session:token,body:{path}}])
 fireEvent.click(start)
 const progress=await screen.findByRole<HTMLProgressElement>('progressbar',{name:'已处理节点占总数'})
 expect(progress.value).toBe(3);expect(progress.max).toBe(10000)
 expect(screen.getByText('已扫描')).toBeTruthy();expect(screen.getByText('失败')).toBeTruthy();expect(screen.getByText('跳过')).toBeTruthy()
 const pause=await screen.findByRole<HTMLButtonElement>('button',{name:'暂停巡检'})
 await waitFor(()=>expect(pause.disabled).toBe(false));fireEvent.click(pause)
 const resume=await screen.findByRole<HTMLButtonElement>('button',{name:'重新校验并继续'})
 await waitFor(()=>expect(resume.disabled).toBe(false));fireEvent.click(resume)
 const cancel=await screen.findByRole<HTMLButtonElement>('button',{name:'取消巡检'})
 await waitFor(()=>expect(cancel.disabled).toBe(false));fireEvent.click(cancel)
 expect(calls.some(c=>c.route.endsWith('/cancel'))).toBe(false)
 fireEvent.click(screen.getByRole('button',{name:'确认取消巡检'}))
 expect(await screen.findByRole('heading',{name:'已取消'})).toBeTruthy()
 expect(calls.filter(c=>c.route.includes('/scan/')).map(c=>[c.route,c.body.revision??null])).toEqual([
  ['/scan/start',null],['/scan/real-job-1/pause',1],['/scan/real-job-1/resume',2],['/scan/real-job-1/cancel',3]
 ])
 expect(calls[1].body).toMatchObject({path,mode:'full',requestId:expect.any(String)})
 expect(calls.every(c=>c.session===token&&c.body.path===path)).toBe(true)
})
it('opens the exact shared suggestion and raw evidence pointer; only explicitly attested preview is requested, not confirmation',async()=>{
 const calls=stub((route)=>{
  if(route==='/state')return Response.json(makeState(null))
  if(route==='/suggestions/query')return Response.json({items:[actualSuggestion],nextCursor:null,total:1})
  if(route==='/suggestions/real-suggestion/preview')return Response.json({proposalId:'c3-real-draft',version:1,suggestionId:actualSuggestion.id,suggestionRevision:7,suggestionFingerprint:'fingerprint'})
  return Response.json({detail:'unexpected'},{status:404})
 })
 const evidence=vi.fn(),approval=vi.fn()
 const view=render(<D2MaintenancePanel path={path} token={token} workspaceIdentity='instance' target={{suggestionId:actualSuggestion.id}}
  onOpenEvidence={evidence} onOpenApproval={approval}/>)
 await screen.findByRole('heading',{name:actualSuggestion.claim})
 expect(view.container.querySelector('[data-suggestion-id="real-suggestion"]')?.getAttribute('data-suggestion-revision')).toBe('7')
 expect(calls.find(c=>c.route==='/suggestions/query')?.body).toEqual({path,id:actualSuggestion.id,limit:1})
 fireEvent.click(screen.getByText('原始依据与独立性（1）'))
 fireEvent.click(await screen.findByRole('button',{name:'读取此原始依据'}))
 expect(evidence).toHaveBeenCalledWith('original-note',{version,offset:3,length:4})
 fireEvent.click(screen.getByText('修订结论、检查正式变更'))
 const preview=await screen.findByRole<HTMLButtonElement>('button',{name:'预览正式变更'})
 expect(preview.disabled).toBe(true)
 fireEvent.change(screen.getByLabelText('拟议关系类型'),{target:{value:'应用'}})
 fireEvent.change(screen.getByLabelText('明确选用的原始片段'),{target:{value:'0'}})
 expect(preview.disabled).toBe(true)
 fireEvent.click(screen.getByRole('checkbox',{name:/我已核对/}))
 expect(preview.disabled).toBe(false)
 fireEvent.click(preview)
 await waitFor(()=>expect(approval).toHaveBeenCalledWith('c3-real-draft'))
 expect(calls.find(c=>c.route.endsWith('/preview'))?.body).toEqual({
  path,expectedRevision:7,claim:actualSuggestion.claim,conditions:actualSuggestion.conditions,relationKind:'应用',
  noteId:'original-note',sourceVersion:version,offset:3,length:4,confirmOriginal:true
 })
 expect(calls.some(c=>c.route.includes('/confirm'))).toBe(false)
})
it('stale suggestion action refreshes same ID and cannot re-approve expired evidence',async()=>{
 let item=actualSuggestion
 const calls=stub((route)=>{
  if(route==='/state')return Response.json(makeState(null))
  if(route==='/suggestions/query')return Response.json({items:[item],nextCursor:null,total:1})
  if(route.endsWith('/state')){
   item={...actualSuggestion,revision:8,status:'expired',canPreview:false,blocking:['来源版本已变化']}
   return Response.json({detail:'来源版本已变化'},{status:409})
  }
  return Response.json({detail:'not allowed'},{status:404})
 })
 const view=render(<D2MaintenancePanel path={path} token={token} workspaceIdentity='instance' target={{suggestionId:actualSuggestion.id}} onOpenApproval={vi.fn()}/>)
 const ignore=await screen.findByRole<HTMLButtonElement>('button',{name:'忽略此版本'})
 await waitFor(()=>expect(ignore.disabled).toBe(false))
 fireEvent.click(ignore)
 expect(await screen.findByText('依据已失效')).toBeTruthy()
 expect(view.container.querySelector('[data-suggestion-id="real-suggestion"]')?.getAttribute('data-suggestion-revision')).toBe('8')
 expect(screen.queryByRole('button',{name:'预览正式变更'})).toBeNull()
 expect(calls.filter(c=>c.route.endsWith('/real-suggestion/state'))).toHaveLength(1)
 expect(calls.filter(c=>c.route==='/suggestions/query').every(c=>c.body.id===actualSuggestion.id)).toBe(true)
 expect(calls.some(c=>c.route.endsWith('/preview'))).toBe(false)
})
it('guide hint reads one actual pending suggestion and opens the same ID without starting a scan or surfacing in reading',async()=>{
 const calls=stub(route=>route==='/suggestions/query'?Response.json({items:[actualSuggestion],nextCursor:null,total:1}):Response.json({detail:'unexpected'},{status:404}))
 const open=vi.fn()
 const view=render(<D2GuideSuggestionHint path={path} token={token} enabled={false} onOpen={open}/>)
 expect(calls).toHaveLength(0);expect(screen.queryByRole('button')).toBeNull()
 view.rerender(<D2GuideSuggestionHint path={path} token={token} enabled onOpen={open}/>)
 fireEvent.click(await screen.findByRole('button',{name:'查看建议详情'}))
 expect(open).toHaveBeenCalledWith({suggestionId:actualSuggestion.id,tab:'suggestions'})
 expect(calls).toEqual([{route:'/suggestions/query',body:{path,status:'pending',limit:1},session:token}])
 view.rerender(<D2GuideSuggestionHint path={path} token={token} enabled={false} onOpen={open}/>)
 expect(screen.queryByRole('button')).toBeNull()
})