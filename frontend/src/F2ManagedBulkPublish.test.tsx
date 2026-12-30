import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {F2ManagedBulkPanel} from './F2ManagedBulkPanel'
import {F2TitleLookup} from './F2TitleLookup'
import type {BulkJob} from './F2ManagedBulkClient'
import type {ManagedStatus} from './F2ManagedIndexClient'
const access={path:'E:/fixture',token:'synthetic',workspaceId:'workspace',profileInstanceId:'profile',language:'en' as const,publishAvailable:true,onBack:vi.fn()}
const generation='11111111-1111-4111-8111-111111111111',newGeneration='22222222-2222-4222-8222-222222222222',jobId='33333333-3333-4333-8333-333333333333'
const approvalReceiptId='44444444-4444-4444-8444-444444444444',publicationReceiptId='55555555-5555-4555-8555-555555555555'
const manifestDigest='a'.repeat(64),scopeToken='b'.repeat(64),freshToken='c'.repeat(64)
const status:ManagedStatus={enabled:true,generation,revision:2,scopeToken,activeCount:1,mode:'managed-snapshots'}
const fresh={...status,generation:newGeneration,revision:3,scopeToken:freshToken,activeCount:3}
const staged:BulkJob={jobId,state:'approved-staged',action:'import',selection:'all',generation,baseRevision:2,entries:3,scanned:3,selected:2,skipped:1,verified:2,sourceBytes:100,stageBytes:70,manifestDigest,approvalReceiptId,authority:false,promotionAvailable:true}
const publishing:BulkJob={...staged,state:'publishing',promotionAvailable:false,publicationProcessed:1,publicationTotal:2}
const published:BulkJob={...publishing,state:'published',authority:true,publishedGeneration:newGeneration,publishedRevision:3,publicationReceiptId,publicationProcessed:2}
const recovery={...publishing,state:'recovery-required',recoveryAvailable:true} as const
const root='/api/v2/managed-index',bulk=root+'/bulk'
const route=(url:string)=>new URL(url,'http://localhost').pathname
const response=(job:unknown)=>Response.json({job})
const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}))
const requestData={path:access.path,workspaceId:access.workspaceId,profileInstanceId:access.profileInstanceId,scopeId:'universe',scopeToken,jobId,generation,expectedRevision:2,manifestDigest}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
test('explicit publication, polls old token, then checks fresh current generation and receipt',async()=>{
 let sent=false,complete=false
 const mock=vi.fn(async(url:string,init:RequestInit)=>{
  if(route(url)===root+'/status')return Response.json(complete?fresh:status)
  if(route(url)===bulk+'/status'){
   expect(new URL(url,'http://localhost').searchParams.get('scopeToken')).toBe(scopeToken)
   if(sent){complete=true;return response(published)}
   return response(staged)
  }
  if(route(url)===bulk+'/publish'){
   expect(JSON.parse(String(init.body))).toEqual(requestData);sent=true;return response(publishing)
  }
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access}/>)
 await screen.findByRole('button',{name:'Publish approved manifest'})
 expect(mock.mock.calls.filter(c=>route(c[0])===bulk+'/publish')).toHaveLength(0)
 click('Publish approved manifest')
 await screen.findByRole('heading',{name:'Preparing and publishing atomically'})
 expect(screen.queryByRole('heading',{name:'Published to current managed index'})).toBeNull()
 await waitFor(()=>expect(screen.getByRole('heading',{name:'Published to current managed index'})).toBeTruthy(),{timeout:4500})
 expect(screen.queryByRole('button',{name:'Cancel candidate job'})).toBeNull()
 expect(mock.mock.calls.filter(c=>route(c[0])===bulk+'/publish')).toHaveLength(1)
 expect(mock.mock.calls.filter(c=>route(c[0])===root+'/status')).toHaveLength(2)
 expect(document.body.innerHTML).not.toContain(scopeToken)
},7000)
test.each([{promotionAvailable:false},{}])('no publication with unavailable candidate or missing capability %j',async override=>{
 const mock=vi.fn(async(url:string)=>route(url)===root+'/status'?Response.json(status):response({...staged,promotionAvailable:false,...override}))
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access} publishAvailable={override.promotionAvailable===false}/>)
 await screen.findByRole('heading',{name:'Approved and staged (not published)'})
 expect(screen.queryByRole('button',{name:'Publish approved manifest'})).toBeNull()
 expect(mock).toHaveBeenCalledTimes(2)
})
test.each([{authority:false},{publishedRevision:5},{publishedGeneration:generation},{publicationReceiptId:'bad'}])('untrusted or historical receipt cannot claim current publication %j',async override=>{
 const mock=vi.fn(async(url:string)=>route(url)===root+'/status'?Response.json(fresh):response({...published,...override}))
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access}/>)
 await waitFor(()=>expect(screen.queryByText(/Historical publication receipt only|Job result unavailable/)).toBeTruthy())
 expect(screen.queryByRole('heading',{name:'Published to current managed index'})).toBeNull()
 expect(mock.mock.calls.every(c=>route(c[0])!==bulk+'/publish')).toBe(true)
})
test('authority true but fresh state mismatch cannot indicate current success',async()=>{
 const mock=vi.fn(async(url:string)=>route(url)===root+'/status'?Response.json(status):response(published))
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access}/>)
 await screen.findByText(/Historical publication receipt only/)
 expect(screen.queryByRole('heading',{name:'Published to current managed index'})).toBeNull()
})
test('paused publication resumes exact original job only on explicit click',async()=>{
 const mock=vi.fn(async(url:string,init:RequestInit)=>{
  if(route(url)===root+'/status')return Response.json(status)
  if(route(url)===bulk+'/status')return response({...publishing,state:'publish-paused'})
  if(route(url)===bulk+'/resume'){expect(JSON.parse(String(init.body))).toEqual(requestData);return response(publishing)}
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access}/>)
 await screen.findByRole('button',{name:'Resume this publication'})
 expect(mock.mock.calls.every(c=>route(c[0])!==bulk+'/resume')).toBe(true)
 click('Resume this publication');await screen.findByRole('heading',{name:'Preparing and publishing atomically'})
 expect(mock.mock.calls.filter(c=>route(c[0])===bulk+'/resume')).toHaveLength(1)
 expect(mock.mock.calls.every(c=>route(c[0])!==bulk+'/publish')).toBe(true)
})
test('recovery bootstrap read-only until explicit recover, exact scoped receipt',async()=>{
 let recovered=false
 const mock=vi.fn(async(url:string,init:RequestInit)=>{
  if(route(url)===root+'/status')return recovered?Response.json(fresh):new Response('{}',{status:409})
  if(route(url)===bulk+'/recovery-scope')return Response.json({scopeToken})
  if(route(url)===bulk+'/status')return response(recovery)
  if(route(url)===bulk+'/resume'){expect(JSON.parse(String(init.body))).toEqual(requestData);recovered=true;return response(published)}
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access}/>)
 await screen.findByRole('button',{name:'Check for interrupted publication'})
 expect(mock).toHaveBeenCalledTimes(1)
 click('Check for interrupted publication');await screen.findByRole('button',{name:'Recover this exact publication'})
 expect(mock.mock.calls.every(c=>route(c[0])!==bulk+'/resume')).toBe(true)
 expect(screen.queryByRole('button',{name:'Cancel candidate job'})).toBeNull()
 expect(screen.queryByRole('button',{name:'Start manifest preparation'})).toBeNull()
 click('Recover this exact publication');await screen.findByRole('heading',{name:'Published to current managed index'})
 expect(mock.mock.calls.filter(c=>route(c[0])===bulk+'/resume')).toHaveLength(1)
})
test('unmatched recovery does not provide recovery action or cancellation',async()=>{
 const mock=vi.fn(async(url:string)=>route(url)===root+'/status'?Response.json(status):response({...recovery,recoveryAvailable:false}))
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access}/>)
 await screen.findByRole('heading',{name:'Recovery verification required'})
 expect(screen.queryByRole('button',{name:'Recover this exact publication'})).toBeNull()
 expect(screen.queryByRole('button',{name:'Cancel candidate job'})).toBeNull()
 expect(screen.queryByRole('button',{name:'Publish approved manifest'})).toBeNull()
 expect(mock).toHaveBeenCalledTimes(2)
})

test('actual nested TitleLookup exposes recovery after initial managed status 409; no writes before explicit action',async()=>{
 let recovered=false
 const mock=vi.fn(async(url:string,init:RequestInit)=>{
  if(route(url)===root+'/status')return recovered?Response.json(fresh):new Response('{}',{status:409})
  if(route(url)===bulk+'/recovery-scope')return Response.json({scopeToken})
  if(route(url)===bulk+'/status')return response(recovery)
  if(route(url)===bulk+'/resume'){expect(JSON.parse(String(init.body))).toEqual(requestData);recovered=true;return response(published)}
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2TitleLookup {...access} name="Synthetic" managedAvailable bulkAvailable activationEpoch={1}/>)
 expect(mock).not.toHaveBeenCalled()
 click('Managed local snapshots (optional)')
 await screen.findByRole('button',{name:'Check for interrupted publication'})
 expect(mock).toHaveBeenCalledTimes(1)
 click('Check for interrupted publication')
 await screen.findByRole('button',{name:'Recover this exact publication'})
 expect(mock.mock.calls.every(c=>route(c[0])!==bulk+'/resume')).toBe(true)
 click('Recover this exact publication')
 await screen.findByRole('heading',{name:'Published to current managed index'})
 expect(mock.mock.calls.filter(c=>route(c[0])===bulk+'/resume')).toHaveLength(1)
})
test('generic 409 recovery entry can only read, cannot mutate if bootstrap rejects',async()=>{
 const mock=vi.fn(async(url:string)=>new Response('{}',{status:409}))
 vi.stubGlobal('fetch',mock);render(<F2TitleLookup {...access} name="Synthetic" managedAvailable bulkAvailable activationEpoch={1}/>)
 click('Managed local snapshots (optional)')
 await screen.findByRole('button',{name:'Check for interrupted publication'})
 click('Check for interrupted publication')
 await screen.findByRole('button',{name:'Reload job'})
 await waitFor(()=>expect(mock).toHaveBeenCalledTimes(2))
 expect(mock.mock.calls.map(c=>route(c[0]))).toEqual([root+'/status',bulk+'/recovery-scope'])
 expect(screen.queryByRole('button',{name:'Recover this exact publication'})).toBeNull()
 expect(screen.queryByRole('button',{name:'Publish approved manifest'})).toBeNull()
})
test('historical publication after scope A-B-A is not cancellable; explicit new start uses fresh managed revision',async()=>{
 const historical={...published,authority:false}
 const later={...fresh,revision:4,scopeToken:'d'.repeat(64)}
 const mock=vi.fn(async(url:string,init:RequestInit)=>{
  if(route(url)===root+'/status')return Response.json(later)
  if(route(url)===bulk+'/status')return response(historical)
  if(route(url)===bulk+'/start'){
   expect(JSON.parse(String(init.body))).toMatchObject({generation:newGeneration,expectedRevision:4,scopeToken:later.scopeToken})
   return response({...staged,jobId:'66666666-6666-4666-8666-666666666666',generation:newGeneration,baseRevision:4,state:'capturing',promotionAvailable:false,approvalReceiptId:undefined,manifestDigest:undefined,entries:0,scanned:0,selected:0,skipped:0,verified:0,sourceBytes:0,stageBytes:0})
  }
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access}/>)
 await screen.findByText(/Historical publication receipt only/)
 expect(screen.queryByRole('heading',{name:'Published to current managed index'})).toBeNull()
 expect(screen.queryByRole('button',{name:'Cancel candidate job'})).toBeNull()
 expect(mock.mock.calls.every(c=>route(c[0])!==bulk+'/start')).toBe(true)
 click('Start manifest preparation')
 await screen.findByRole('heading',{name:'Preparing candidate manifest'})
 expect(mock.mock.calls.filter(c=>route(c[0])===bulk+'/start')).toHaveLength(1)
})

test.each([
 ['start',null,'Start manifest preparation'],
 ['publish',staged,'Publish approved manifest'],
 ['resume',{...publishing,state:'publish-paused'},'Resume this publication'],
] as const)('long storage path %s shows only fixed guidance, no recovery or automatic retry',async(endpoint,job,label)=>{
 const mock=vi.fn(async(url:string)=>{
  if(route(url)===root+'/status')return Response.json(status)
  if(route(url)===bulk+'/status')return response(job)
  if(route(url)===bulk+'/'+endpoint)return Response.json({detail:{code:'managed-bulk-path-too-long',message:'PRIVATE-PATH E:/never-echo',path:'E:/never-echo'}},{status:409})
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access}/>)
 await screen.findByRole('button',{name:label});click(label)
 await screen.findByText(/The bulk storage path is too long. Use a shorter Cognisphere installation or data directory/)
 expect(document.body.textContent).not.toContain('never-echo')
 expect(document.body.textContent).not.toContain('PRIVATE-PATH')
 expect(screen.queryByRole('button',{name:'Check for interrupted publication'})).toBeNull()
 expect(screen.getByRole('button',{name:'Reload job'})).toBeTruthy()
 expect(mock.mock.calls.filter(c=>route(c[0])===bulk+'/'+endpoint)).toHaveLength(1)
 expect(mock).toHaveBeenCalledTimes(3)
})
test.each([
 {status:409,body:{detail:{code:'other-code',message:'managed-bulk-path-too-long E:/never-echo'}}},
 {status:409,body:{detail:'managed-bulk-path-too-long'}},
 {status:403,body:{detail:{code:'managed-bulk-path-too-long',path:'E:/never-echo'}}},
])('only exact nested409 path-limit detail is recognized %#',async fixture=>{
 const mock=vi.fn(async(url:string)=>{
  if(route(url)===root+'/status')return Response.json(status)
  if(route(url)===bulk+'/status')return response(staged)
  if(route(url)===bulk+'/publish')return Response.json(fixture.body,{status:fixture.status})
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access}/>)
 await screen.findByRole('button',{name:'Publish approved manifest'});click('Publish approved manifest')
 await screen.findByText(/Scope, permission or job changed/)
 expect(screen.queryByText(/The bulk storage path is too long/)).toBeNull()
 expect(document.body.textContent).not.toContain('never-echo')
 expect(mock).toHaveBeenCalledTimes(3)
 if(fixture.status===409)expect(screen.getByRole('button',{name:'Check for interrupted publication'})).toBeTruthy()
})
