import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {F2TitleLookup} from './F2TitleLookup'
import type {ManagedStatus} from './F2ManagedIndexClient'

const props={path:'E:/synthetic',token:'fixture-token',workspaceId:'workspace',profileInstanceId:'profile',name:'合成工作区',managedAvailable:true}
const source='11111111-1111-4111-8111-111111111111',managed='22222222-2222-4222-8222-222222222222'
const secondSource='33333333-3333-4333-8333-333333333333'
const receipt='44444444-4444-4444-8444-444444444444',generation='55555555-5555-4555-8555-555555555555'
const sha='a'.repeat(64),digest='b'.repeat(64)
const disabled:ManagedStatus={enabled:false,generation:null,revision:0,scopeToken:'d'.repeat(64),activeCount:0,mode:'external-markdown'}
const enabled:ManagedStatus={enabled:true,generation,revision:1,scopeToken:'e'.repeat(64),activeCount:1,mode:'managed-snapshots'}
const item={sourceNoteId:source,managedId:managed,receiptId:receipt,title:'合成快照',version:sha,digest,state:'active'}
const page=(state:ManagedStatus,items:unknown[]=[])=>({generation:state.generation,revision:state.revision,items,nextCursor:null})
const preview=(state:ManagedStatus,action:string,items:unknown[]=[])=>({previewToken:'preview-'+action,action,generation:state.generation,revision:state.revision,expiresInSeconds:90,items,warning:'managed-snapshot-not-live-source'})
const body=(init:RequestInit)=>JSON.parse(String(init.body))
const prefix='/api/v2/managed-index'
const path=(url:string)=>new URL(url,'http://127.0.0.1').pathname
const qs=(url:string)=>new URL(url,'http://127.0.0.1').searchParams
const open=()=>fireEvent.click(screen.getByRole('button',{name:'本机受管快照（可选）'}))
const pick=(name:string)=>fireEvent.click(screen.getByRole('button',{name}))
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

test('default remains external and missing managed capability never offers snapshot mode',()=>{
  const mock=vi.fn();vi.stubGlobal('fetch',mock)
  const view=render(<F2TitleLookup {...props} managedAvailable={false}/>)
  expect(screen.queryByRole('button',{name:'本机受管快照（可选）'})).toBeNull()
  expect(screen.getByText('按标题快速定位')).toBeTruthy();expect(mock).not.toHaveBeenCalled()
  view.rerender(<F2TitleLookup {...props}/>)
  expect(screen.getByText('当前检索原始 Markdown（默认）。')).toBeTruthy()
  expect(mock).not.toHaveBeenCalled()
})

test('enable is opt-in preview then explicit confirmation, cancel never sends confirm or imports',async()=>{
  let state=disabled
  const mock=vi.fn(async (url:string,init:RequestInit)=>{
    expect(init.headers).toMatchObject({'X-Session':props.token})
    if(path(url)===prefix+'/status'){
      expect(qs(url).get('scopeId')).toBe('universe');expect(qs(url).get('profileInstanceId')).toBe(props.profileInstanceId)
      return Response.json(state)
    }
    if(path(url)===prefix+'/preview'){expect(body(init)).toEqual({path:props.path,workspaceId:props.workspaceId,profileInstanceId:props.profileInstanceId,scopeId:'universe',action:'enable',expectedRevision:0,generation:null,scopeToken:'d'.repeat(64)});return Response.json(preview(state,'enable'))}
    if(path(url)===prefix+'/confirm'){expect(body(init).previewToken).toBe('preview-enable');state={...enabled,activeCount:0,scopeToken:'f'.repeat(64)};return Response.json({...state,receiptId:receipt})}
    if(path(url)===prefix+'/items'){expect(qs(url).get('generation')).toBe(generation);expect(qs(url).get('scopeToken')).toBe('f'.repeat(64));return Response.json(page(state))}
    throw Error(url)
  })
  vi.stubGlobal('fetch',mock);render(<F2TitleLookup {...props}/>);open()
  await screen.findByRole('heading',{name:'当前使用原始 Markdown'})
  expect(mock.mock.calls.map(c=>path(c[0]))).toEqual([prefix+'/status'])
  pick('预览启用');await screen.findByRole('heading',{name:'待确认 · 启用本机受管索引'})
  pick('取消预览');expect(mock.mock.calls.map(c=>path(c[0]))).toEqual([prefix+'/status',prefix+'/preview'])
  pick('预览启用');await screen.findByRole('button',{name:'确认启用本机受管索引'})
  pick('确认启用本机受管索引');await screen.findByText('当前页没有快照。')
  expect(mock.mock.calls.map(c=>path(c[0]))).toEqual([prefix+'/status',prefix+'/preview',prefix+'/preview',prefix+'/confirm',prefix+'/items'])
  expect(document.body.innerHTML).not.toContain('fixture-token');expect(document.body.innerHTML).not.toContain('preview-enable');expect(document.body.innerHTML).not.toContain('f'.repeat(64))
})

test('dedicated source scope and stable ID is imported only after confirmation',async()=>{
  let state={...enabled,activeCount:0}
  const mock=vi.fn(async (url:string,init:RequestInit)=>{
    const route=path(url)
    if(route===prefix+'/status')return Response.json(state)
    if(route===prefix+'/items')return Response.json(page(state,state.activeCount?[item]:[]))
    if(route===prefix+'/sources'){
      expect(body(init)).toEqual({path:props.path,workspaceId:props.workspaceId,profileInstanceId:props.profileInstanceId,scopeId:'universe',
        generation,expectedRevision:1,scopeToken:'e'.repeat(64),query:'合成',limit:50})
      return Response.json({generation,revision:1,items:[{sourceNoteId:source,title:'合成原始记录',version:sha,digest,registered:false,selectable:true}],truncated:false})
    }
    if(route===prefix+'/preview'){
      expect(body(init)).toMatchObject({action:'import',sourceNoteIds:[source],expectedRevision:1,generation,scopeToken:'e'.repeat(64)})
      expect(body(init).managedIds).toBeUndefined()
      return Response.json(preview(state,'import',[{sourceNoteId:source,title:'合成原始记录',version:sha,digest,state:'active'}]))
    }
    if(route===prefix+'/confirm'){state={...state,revision:2,activeCount:1};return Response.json({...state,receiptId:receipt})}
    throw Error(url)
  })
  vi.stubGlobal('fetch',mock);render(<F2TitleLookup {...props}/>);open()
  await screen.findByText('当前页没有快照。')
  pick('从原始记录选择');fireEvent.change(screen.getByRole('searchbox'),{target:{value:'合成'}});pick('查找原始记录')
  fireEvent.click(await screen.findByRole('checkbox',{name:'选择原始记录 · 合成原始记录'}))
  expect(mock.mock.calls.filter(c=>path(c[0])===prefix+'/preview')).toHaveLength(0)
  pick('预览登记所选记录');await screen.findByRole('heading',{name:'待确认 · 登记所选原始记录快照'})
  expect(mock.mock.calls.filter(c=>path(c[0])===prefix+'/confirm')).toHaveLength(0)
  pick('确认登记所选原始记录快照');await screen.findByRole('button',{name:'查看快照 · 合成快照'})
  expect(mock.mock.calls.filter(c=>path(c[0])===prefix+'/confirm')).toHaveLength(1)
  expect(mock.mock.calls.every(c=>path(c[0])!=='/api/v2/retrieve')).toBe(true)
})

test('snapshot read uses only managed ID and is erased on scope/policy change; withdrawn cannot read',async()=>{
  let state=enabled
  const withdrawn={...item,managedId:'66666666-6666-4666-8666-666666666666',sourceNoteId:secondSource,title:'已撤回项',state:'withdrawn'}
  const mock=vi.fn(async (url:string,init:RequestInit)=>{
    if(path(url)===prefix+'/status')return Response.json(state)
    if(path(url)===prefix+'/items')return Response.json(page(state,[item,withdrawn]))
    if(path(url)===prefix+'/note/'+managed){expect(qs(url).get('generation')).toBe(generation);expect(qs(url).get('scopeToken')).toBe('e'.repeat(64));return Response.json({...item,body:'合成受管正文',sourceState:'confirmed-managed-snapshot',generation,revision:state.revision})}
    throw Error(url)
  })
  vi.stubGlobal('fetch',mock);const view=render(<F2TitleLookup {...props}/>);open()
  await screen.findByRole('button',{name:'查看快照 · 合成快照'})
  expect((screen.getByRole('button',{name:'查看快照 · 已撤回项'}) as HTMLButtonElement).disabled).toBe(true)
  pick('查看快照 · 合成快照');await screen.findByText('合成受管正文')
  expect(mock.mock.calls.every(c=>!String(c[0]).includes('known-note'))).toBe(true)
  view.rerender(<F2TitleLookup {...props} policyRevision={2}/>)
  expect(screen.queryByText('合成受管正文')).toBeNull()
  expect(screen.getByText('按标题快速定位')).toBeTruthy()
})

test('refresh and withdraw bind managed IDs; failed stale preview hides old titles and never confirms',async()=>{
  const mock=vi.fn(async (url:string,init:RequestInit)=>{
    if(path(url)===prefix+'/status')return Response.json(enabled)
    if(path(url)===prefix+'/items')return Response.json(page(enabled,[item]))
    if(path(url)===prefix+'/preview'){
      expect(body(init).managedIds).toEqual([managed]);expect(body(init).sourceNoteIds).toBeUndefined();expect(body(init).scopeToken).toBe('e'.repeat(64))
      if(body(init).action==='refresh')return Response.json(preview(enabled,'refresh',[item]))
      return new Response(null,{status:409})
    }
    throw Error(url)
  })
  vi.stubGlobal('fetch',mock);render(<F2TitleLookup {...props}/>);open()
  fireEvent.click(await screen.findByRole('checkbox',{name:'选择快照 · 合成快照'}))
  pick('预览刷新所选快照');await screen.findByRole('heading',{name:'待确认 · 刷新所选快照'});pick('取消预览')
  pick('预览撤回所选快照');await screen.findByText('范围、版本或预览已变化，请重新读取状态。')
  expect(screen.queryByRole('button',{name:'查看快照 · 合成快照'})).toBeNull()
  expect(mock.mock.calls.some(c=>path(c[0])===prefix+'/confirm')).toBe(false)
})

test('malformed preview and late old profile response do not disclose contents or permit confirm',async()=>{
  let resolveOld:(v:Response)=>void=()=>{}
  const mock=vi.fn(async (url:string,init:RequestInit)=>{
    if(path(url)===prefix+'/status')return Response.json(enabled)
    if(path(url)===prefix+'/items')return Response.json(page(enabled,[item]))
    if(path(url)===prefix+'/preview')return Response.json(preview(enabled,'refresh',[{...item,managedId:'not-selected'}]))
    if(path(url)===prefix+'/note/'+managed)return new Promise<Response>(resolve=>resolveOld=resolve)
    throw Error(url)
  })
  vi.stubGlobal('fetch',mock);const view=render(<F2TitleLookup {...props}/>);open()
  fireEvent.click(await screen.findByRole('checkbox',{name:'选择快照 · 合成快照'}));pick('预览刷新所选快照')
  await screen.findByText('本机受管索引暂不可用。请重新读取状态；不会自动重试写入。')
  expect(screen.queryByRole('button',{name:'确认刷新所选快照'})).toBeNull()
  pick('重新读取状态');await screen.findByRole('button',{name:'查看快照 · 合成快照'})
  pick('查看快照 · 合成快照')
  await waitFor(()=>expect(mock.mock.calls.some(c=>path(c[0])===prefix+'/note/'+managed)).toBe(true))
  const request=mock.mock.calls.find(c=>path(c[0])===prefix+'/note/'+managed)!
  view.rerender(<F2TitleLookup {...props} activationEpoch={2}/>)
  expect(request[1].signal?.aborted).toBe(true)
  resolveOld(Response.json({...item,body:'OLD PRIVATE BODY',sourceState:'confirmed-managed-snapshot',generation,revision:1}))
  await waitFor(()=>expect(screen.queryByText('OLD PRIVATE BODY')).toBeNull())
  expect(mock.mock.calls.some(c=>path(c[0])===prefix+'/confirm')).toBe(false)
})

test('English mode preserves explicit optional entry and disabled retained-count warning',async()=>{
 const mock=vi.fn(async (url:string)=>{expect(path(url)).toBe(prefix+'/status');return Response.json({...disabled,generation,revision:3,activeCount:2})})
 vi.stubGlobal('fetch',mock);render(<F2TitleLookup {...props} language="en"/>)
 expect(screen.getByText('Searching original Markdown (default).')).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'Managed local snapshots (optional)'}))
 await screen.findByRole('heading',{name:'Original Markdown is in use'})
 expect(screen.getByText(/Registered active snapshots:/)).toBeTruthy()
 expect(screen.getByText(/cannot yet migrate across devices/)).toBeTruthy()
 expect(mock).toHaveBeenCalledTimes(1)
})

test.each([{revision:3,generation},{revision:2,generation:'foreign-generation'}])('rejects malformed confirm receipt %j without retry or old data',async bad=>{
 const mock=vi.fn(async (url:string,init:RequestInit)=>{
  if(path(url)===prefix+'/status')return Response.json(enabled)
  if(path(url)===prefix+'/items')return Response.json(page(enabled,[item]))
  if(path(url)===prefix+'/preview')return Response.json(preview(enabled,'refresh',[item]))
  if(path(url)===prefix+'/confirm'){expect(body(init)).toEqual({path:props.path,workspaceId:props.workspaceId,profileInstanceId:props.profileInstanceId,scopeId:'universe',previewToken:'preview-refresh'});return Response.json({...enabled,...bad,receiptId:receipt})}
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2TitleLookup {...props}/>);open()
 fireEvent.click(await screen.findByRole('checkbox',{name:'选择快照 · 合成快照'}))
 pick('预览刷新所选快照');await screen.findByRole('button',{name:'确认刷新所选快照'});pick('确认刷新所选快照')
 await screen.findByText('本机受管索引暂不可用。请重新读取状态；不会自动重试写入。')
 expect(screen.queryByRole('button',{name:'查看快照 · 合成快照'})).toBeNull()
 expect(mock.mock.calls.filter(c=>path(c[0])===prefix+'/confirm')).toHaveLength(1)
 expect(mock.mock.calls.filter(c=>path(c[0])===prefix+'/items')).toHaveLength(1)
})
test('dedicated sources mark registered/oversize rows nonselectable, duplicate titles and stale response',async()=>{
 let searches=0
 const mock=vi.fn(async (url:string,init:RequestInit)=>{
  if(path(url)===prefix+'/status')return Response.json(enabled)
  if(path(url)===prefix+'/items')return Response.json(page(enabled,[]))
  if(path(url)===prefix+'/sources'){
   expect(body(init).query).toBe('');expect(body(init).scopeToken).toBe('e'.repeat(64))
   searches++
   return Response.json({generation,revision:searches===1?1:2,truncated:true,items:[
    {sourceNoteId:source,title:'同名',version:sha,digest,registered:false,selectable:true},
    {sourceNoteId:secondSource,title:'同名',version:sha,digest,registered:true,selectable:false},
    {sourceNoteId:'77777777-7777-4777-8777-777777777777',title:'过大记录',version:sha,digest,registered:false,selectable:false}]})
  }
  throw Error(url)
 })
 vi.stubGlobal('fetch',mock);render(<F2TitleLookup {...props}/>);open();await screen.findByText('当前页没有快照。')
 pick('从原始记录选择');pick('查找原始记录')
 const a=await screen.findByRole('checkbox',{name:'选择原始记录 · 同名（11111111）'})
 expect((a as HTMLInputElement).disabled).toBe(false)
 expect((screen.getByRole('checkbox',{name:'选择原始记录 · 同名（33333333）'}) as HTMLInputElement).disabled).toBe(true)
 expect((screen.getByRole('checkbox',{name:'选择原始记录 · 过大记录'}) as HTMLInputElement).disabled).toBe(true)
 expect(screen.getByText('匹配项较多，请继续缩小标题范围。')).toBeTruthy()
 pick('查找原始记录');await screen.findByText('本机受管索引暂不可用。请重新读取状态；不会自动重试写入。')
 expect(screen.queryByText(/过大记录/)).toBeNull()
 expect(mock.mock.calls.every(c=>path(c[0])!==prefix+'/preview'&&path(c[0])!=='/api/v2/retrieve')).toBe(true)
})
test('missing scope token is not a valid status',async()=>{
 const {scopeToken,...invalid}=enabled
 const mock=vi.fn(async()=>Response.json(invalid));vi.stubGlobal('fetch',mock)
 render(<F2TitleLookup {...props}/>);open()
 await screen.findByText('本机受管索引暂不可用。请重新读取状态；不会自动重试写入。')
 expect(screen.queryByRole('button',{name:'预览启用'})).toBeNull();expect(mock).toHaveBeenCalledTimes(1)
})
