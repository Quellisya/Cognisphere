import {afterEach,expect,test,vi} from 'vitest'
import {act,cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {F2TitleLookup} from './F2TitleLookup'
import {F2ManagedBulkPanel} from './F2ManagedBulkPanel'
import type {ManagedStatus} from './F2ManagedIndexClient'
import type {BulkJob} from './F2ManagedBulkClient'

const access={path:'E:/fixture',token:'synthetic-session',workspaceId:'workspace',profileInstanceId:'profile'}
const props={...access,name:'合成范围',managedAvailable:true,bulkAvailable:true,activationEpoch:1}
const generation='11111111-1111-4111-8111-111111111111',jobId='22222222-2222-4222-8222-222222222222'
const source='33333333-3333-4333-8333-333333333333',managed='44444444-4444-4444-8444-444444444444'
const approval='55555555-5555-4555-8555-555555555555',manifestDigest='a'.repeat(64),scopeToken='b'.repeat(64),sha='c'.repeat(64)
const status:ManagedStatus={enabled:true,generation,revision:2,scopeToken,activeCount:1,mode:'managed-snapshots'}
const capture:BulkJob={jobId,state:'capturing',action:'import',selection:'all',generation,baseRevision:2,entries:0,scanned:0,selected:0,skipped:0,verified:0,sourceBytes:0,stageBytes:0,authority:false,promotionAvailable:false}
const preview:BulkJob={...capture,state:'preview-ready',entries:5,scanned:4,selected:2,skipped:2,sourceBytes:500,stageBytes:300,manifestDigest}
const verifying:BulkJob={...preview,state:'verifying',approvalReceiptId:approval}
const staged:BulkJob={...verifying,state:'approved-staged',verified:2}
const path=(url:string)=>new URL(url,'http://localhost').pathname
const qs=(url:string)=>new URL(url,'http://localhost').searchParams
const data=(init:RequestInit)=>JSON.parse(String(init.body))
const root='/api/v2/managed-index',bulk=root+'/bulk'
const response=(job:unknown)=>Response.json({job})
const items=()=>Response.json({generation,revision:2,items:[],nextCursor:null})
const row={sourceNoteId:source,managedId:managed,title:'合成候选',version:sha,digest:sha,action:'import'}
const manifest=(nextCursor:string|null=null,extra:Record<string,unknown>={})=>Response.json({jobId,manifestDigest,generation,baseRevision:2,items:[row],nextCursor,...extra})
const openManaged=()=>fireEvent.click(screen.getByRole('button',{name:'本机受管快照（可选）'}))
const openBulk=()=>fireEvent.click(screen.getByRole('button',{name:'批量清单准备（候选）'}))
const click=(name:string)=>fireEvent.click(screen.getByRole('button',{name}))
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

test('external and individual mode remain default; absent capability never enters bulk and deliberate view only reads status',async()=>{
 const mock=vi.fn(async (url:string)=>{
  if(path(url)===root+'/status')return Response.json(status)
  if(path(url)===root+'/items')return items()
  if(path(url)===bulk+'/status'){expect(qs(url).get('scopeToken')).toBe(scopeToken);expect(qs(url).get('profileInstanceId')).toBe(access.profileInstanceId);return response(null)}
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock)
 const view=render(<F2TitleLookup {...props} bulkAvailable={false}/>)
 expect(mock).not.toHaveBeenCalled();openManaged();await screen.findByText('当前页没有快照。')
 expect(screen.queryByRole('button',{name:'批量清单准备（候选）'})).toBeNull()
 view.rerender(<F2TitleLookup {...props}/>);openManaged();await screen.findByRole('button',{name:'批量清单准备（候选）'})
 expect(mock.mock.calls.every(c=>path(c[0])!==bulk+'/status')).toBe(true)
 openBulk();await screen.findByRole('button',{name:'开始准备清单'})
 expect(mock.mock.calls.filter(c=>path(c[0])===bulk+'/status')).toHaveLength(1)
 expect(mock.mock.calls.every(c=>![bulk+'/start',bulk+'/approve',root+'/sources'].includes(path(c[0])))).toBe(true)
 expect(screen.queryByRole('button',{name:'预览停用'})).toBeNull()
 expect(screen.getByText(/当前版本没有发布能力/)).toBeTruthy()
 click('返回小批量快照');await screen.findByText('当前页没有快照。')
 expect(mock.mock.calls.filter(c=>path(c[0])===root+'/items')).toHaveLength(3)
})

test('one explicit complete manifest approval; poll staged verification without claiming published result',async()=>{
 let state:BulkJob|null=null
 const mock=vi.fn(async(url:string,init:RequestInit)=>{
  const q=path(url)
  if(q===root+'/status')return Response.json(status)
  if(q===bulk+'/status'){
   expect(qs(url).get('scopeToken')).toBe(scopeToken)
   if(state?.state==='capturing')state=preview
   else if(state?.state==='verifying')state=staged
   return response(state)
  }
  if(q===bulk+'/start'){
   expect(data(init)).toEqual({...{path:access.path,workspaceId:access.workspaceId,profileInstanceId:access.profileInstanceId,scopeId:'universe'},scopeToken,generation,expectedRevision:2,action:'import',selection:'all'})
   state=capture;return response(state)
  }
  if(q===bulk+'/manifest'){
   expect(qs(url).get('jobId')).toBe(jobId);expect(qs(url).get('scopeToken')).toBe(scopeToken);expect(qs(url).get('limit')).toBe('50')
   return qs(url).has('after')?manifest():manifest('next-fixture')
  }
  if(q===bulk+'/approve'){
   expect(data(init)).toMatchObject({scopeToken,jobId,manifestDigest,generation,expectedRevision:2,scopeId:'universe'})
   state=verifying;return response(state)
  }
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access} onBack={vi.fn()}/>)
 await screen.findByRole('button',{name:'开始准备清单'});click('开始准备清单')
 await screen.findByRole('heading',{name:'准备候选清单中'})
 await waitFor(()=>expect(screen.getByRole('heading',{name:'清单待批准'})).toBeTruthy(),{timeout:4500})
 expect(screen.queryByRole('button',{name:'批准完整清单，仅暂存核对'})).toBeNull()
 click('查看暂存清单');await screen.findByRole('button',{name:'下一页清单'})
 click('下一页清单');await screen.findByRole('button',{name:'批准完整清单，仅暂存核对'})
 expect(screen.getByText(/批准针对同一完整清单/)).toBeTruthy()
 expect(mock.mock.calls.filter(c=>path(c[0])===bulk+'/approve')).toHaveLength(0)
 click('批准完整清单，仅暂存核对');await screen.findByRole('heading',{name:'已批准 · 正在核对暂存清单'})
 await waitFor(()=>expect(screen.getByRole('heading',{name:'已批准并暂存（尚未发布）'})).toBeTruthy(),{timeout:4500})
 expect(screen.getByText(/此候选阶段没有发布入口/)).toBeTruthy()
 expect(screen.queryByRole('button',{name:/发布|正式导入/})).toBeNull()
 expect(mock.mock.calls.filter(c=>path(c[0])===bulk+'/approve')).toHaveLength(1)
 expect(mock.mock.calls.filter(c=>path(c[0])===bulk+'/start')).toHaveLength(1)
 expect(document.body.innerHTML).not.toContain(scopeToken);expect(document.body.innerHTML).not.toContain(access.token)
},10000)

test('approved-paused resumes same receipt only on explicit action; no recapture or reapproval',async()=>{
 const paused={...verifying,state:'approved-paused'} as const
 const mock=vi.fn(async(url:string,init:RequestInit)=>{
  const q=path(url)
  if(q===root+'/status')return Response.json(status)
  if(q===bulk+'/status')return response(paused)
  if(q===bulk+'/resume'){
   expect(data(init)).toMatchObject({scopeToken,jobId,manifestDigest,generation,expectedRevision:2})
   return response(staged)
  }
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access} onBack={vi.fn()}/>)
 await screen.findByRole('button',{name:'恢复同一清单核对'})
 expect(mock.mock.calls.every(c=>!String(c[0]).includes('/resume'))).toBe(true)
 click('恢复同一清单核对');await screen.findByRole('heading',{name:'已批准并暂存（尚未发布）'})
 expect(mock.mock.calls.filter(c=>path(c[0])===bulk+'/resume')).toHaveLength(1)
 expect(mock.mock.calls.every(c=>![bulk+'/start',bulk+'/approve'].includes(path(c[0])))).toBe(true)
})

test('cancel stale candidate uses current scoped token, without starting another automatically',async()=>{
 const current={...status,revision:3,scopeToken:'d'.repeat(64)}
 const stale={...preview,state:'stale'} as const
 let state:BulkJob=stale
 const mock=vi.fn(async(url:string,init:RequestInit)=>{
  const q=path(url)
  if(q===root+'/status')return Response.json(current)
  if(q===bulk+'/status')return response(state)
  if(q===bulk+'/cancel'){expect(data(init)).toMatchObject({scopeToken:current.scopeToken,jobId});state={...stale,state:'cancelled'};return response(state)}
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access} onBack={vi.fn()}/>)
 await screen.findByRole('button',{name:'取消候选作业'})
 expect(screen.queryByRole('button',{name:'开始准备清单'})).toBeNull()
 click('取消候选作业');await screen.findByRole('heading',{name:'作业已取消'})
 expect(screen.getByRole('button',{name:'开始准备清单'})).toBeTruthy()
 expect(mock.mock.calls.every(c=>path(c[0])!==bulk+'/start')).toBe(true)
})

test.each([{authority:true},{promotionAvailable:true},{verified:3}])('malformed or authority-claiming job refused %j',async invalid=>{
 const mock=vi.fn(async(url:string)=>path(url)===root+'/status'?Response.json(status):response({...preview,...invalid}))
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access} onBack={vi.fn()}/>)
 await screen.findByText(/无法读取作业结果/)
 expect(screen.queryByRole('button',{name:'批准完整清单，仅暂存核对'})).toBeNull()
 expect(screen.queryByRole('button',{name:'开始准备清单'})).toBeNull()
 expect(mock).toHaveBeenCalledTimes(2)
})

test('wrong generation or manifest digest cannot be approved; no automatic retry',async()=>{
 const mock=vi.fn(async(url:string)=>{
  if(path(url)===root+'/status')return Response.json(status)
  if(path(url)===bulk+'/status')return response(preview)
  if(path(url)===bulk+'/manifest')return manifest(null,{manifestDigest:'e'.repeat(64)})
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access} onBack={vi.fn()}/>)
 await screen.findByRole('button',{name:'查看暂存清单'});click('查看暂存清单')
 await screen.findByText(/无法读取作业结果/)
 expect(screen.queryByText('合成候选')).toBeNull()
 expect(mock.mock.calls.every(c=>path(c[0])!==bulk+'/approve')).toBe(true)
})

test('scope activation switches while old bulk status pending abort and hide old response',async()=>{
 let finish:(r:Response)=>void=()=>{}
 const mock=vi.fn(async(url:string,init:RequestInit)=>{
  if(path(url)===root+'/status')return Response.json(status)
  if(path(url)===root+'/items')return items()
  if(path(url)===bulk+'/status')return new Promise<Response>(resolve=>finish=resolve)
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);const view=render(<F2TitleLookup {...props}/>);openManaged()
 await screen.findByRole('button',{name:'批量清单准备（候选）'});openBulk()
 await waitFor(()=>expect(mock.mock.calls.some(c=>path(c[0])===bulk+'/status')).toBe(true))
 const request=mock.mock.calls.find(c=>path(c[0])===bulk+'/status')!
 view.rerender(<F2TitleLookup {...props} activationEpoch={2}/>)
 expect(request[1].signal?.aborted).toBe(true)
 await act(async()=>{finish(response(staged))})
 expect(screen.queryByRole('heading',{name:'已批准并暂存（尚未发布）'})).toBeNull()
 expect(screen.getByText('按标题快速定位')).toBeTruthy()
})

test('hide stops UI polls without cancelling server; returning only reloads status',async()=>{
 const mock=vi.fn(async(url:string)=>{
  if(path(url)===root+'/status')return Response.json(status)
  if(path(url)===root+'/items')return items()
  if(path(url)===bulk+'/status')return response(capture)
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2TitleLookup {...props}/>);openManaged()
 await screen.findByRole('button',{name:'批量清单准备（候选）'});openBulk()
 await screen.findByRole('heading',{name:'准备候选清单中'})
 fireEvent(window,new Event('blur'));await screen.findByText(/已暂停显示/)
 const before=mock.mock.calls.length
 await new Promise(resolve=>setTimeout(resolve,2000))
 expect(mock.mock.calls).toHaveLength(before)
 fireEvent(window,new Event('focus'));await screen.findByRole('heading',{name:'准备候选清单中'})
 expect(mock.mock.calls.every(c=>![bulk+'/cancel',bulk+'/resume',bulk+'/start',bulk+'/approve'].includes(path(c[0])))).toBe(true)
},7000)

test('an old preview-ready poll cannot downgrade an already approved verification or reoffer approval',async()=>{
 let calls=0
 const mock=vi.fn(async(url:string)=>{
  if(path(url)===root+'/status')return Response.json(status)
  if(path(url)===bulk+'/status'){calls++;return response(calls===1?verifying:preview)}
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access} onBack={vi.fn()}/>)
 await screen.findByRole('heading',{name:'已批准 · 正在核对暂存清单'})
 await waitFor(()=>expect(screen.getByText(/无法读取作业结果/)).toBeTruthy(),{timeout:4500})
 expect(screen.queryByRole('button',{name:'批准完整清单，仅暂存核对'})).toBeNull()
 expect(mock.mock.calls.every(c=>![bulk+'/approve',bulk+'/resume',bulk+'/start'].includes(path(c[0])))).toBe(true)
},7000)

test.each([
 ['failed','作业未完成'],['stale','范围已变化，作业失效'],['cancelled','作业已取消']
] as const)('terminal %s immediately clears manifest titles even unchanged digest',async(state,label)=>{
 let calls=0
 const mock=vi.fn(async(url:string)=>{
  if(path(url)===root+'/status')return Response.json(status)
  if(path(url)===bulk+'/status'){calls++;return response(calls===1?verifying:{...verifying,state})}
  if(path(url)===bulk+'/manifest')return manifest()
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2ManagedBulkPanel {...access} onBack={vi.fn()}/>)
 await screen.findByRole('button',{name:'查看暂存清单'});click('查看暂存清单')
 await screen.findByText(/合成候选 ·/)
 await waitFor(()=>expect(screen.getByRole('heading',{name:label})).toBeTruthy(),{timeout:4500})
 expect(screen.queryByText(/合成候选 ·/)).toBeNull()
 expect(screen.queryByRole('button',{name:'批准完整清单，仅暂存核对'})).toBeNull()
 if(state==='stale'){
   expect((screen.getByRole('button',{name:'取消候选作业'}) as HTMLButtonElement).disabled).toBe(true)
   expect(screen.queryByRole('button',{name:'开始准备清单'})).toBeNull()
 }
 expect(mock.mock.calls.every(c=>![bulk+'/approve',bulk+'/resume',bulk+'/start'].includes(path(c[0])))).toBe(true)
},7000)
