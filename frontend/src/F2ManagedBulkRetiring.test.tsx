import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen} from '@testing-library/react'
import {F2ManagedBulkPanel} from './F2ManagedBulkPanel'
import {publishBulk,resumeBulk,startBulk,ManagedBulkRetiringError,type BulkJob} from './F2ManagedBulkClient'
import {ManagedHttpError,type ManagedStatus} from './F2ManagedIndexClient'

const access={path:'E:/fixture',token:'synthetic',workspaceId:'workspace',profileInstanceId:'profile'}
const generation='11111111-1111-4111-8111-111111111111',jobId='22222222-2222-4222-8222-222222222222'
const oldToken='b'.repeat(64),freshToken='c'.repeat(64)
const status:ManagedStatus={enabled:true,generation,revision:2,scopeToken:oldToken,activeCount:1,mode:'managed-snapshots'}
const job:BulkJob={jobId,state:'capturing',action:'import',selection:'all',generation,baseRevision:2,entries:0,scanned:0,selected:0,skipped:0,verified:0,sourceBytes:0,stageBytes:0,authority:false,promotionAvailable:false}
const staged:BulkJob={...job,state:'approved-staged',entries:1,scanned:1,selected:1,verified:1,promotionAvailable:true,manifestDigest:'a'.repeat(64),approvalReceiptId:'33333333-3333-4333-8333-333333333333'}
const code='managed-bulk-capture-retiring'
const hostile='PRIVATE-SERVER-MESSAGE E:/never-echo'
const detail={code,message:hostile}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

test.each([
 ['en','Reload job','Start manifest preparation','Check for interrupted publication','The previous capture has not finished yet.'],
 ['zh-CN','重新读取作业','开始准备清单','检查是否存在待核对的发布','上一轮读取还没有结束。'],
] as const)('retiring start in %s requires explicit status reload and separate start',async(language,reload,start,recovery,notice)=>{
 const tokens:string[]=[];let loads=0
 const fetcher=vi.fn(async(url:string,init:RequestInit)=>{
  const path=new URL(url,'http://localhost').pathname
  if(path==='/api/v2/managed-index/status')return Response.json({...status,scopeToken:++loads===1?oldToken:freshToken})
  if(path.endsWith('/bulk/status')){
   expect(new URL(url,'http://localhost').searchParams.get('scopeToken')).toBe(loads===1?oldToken:freshToken)
   return Response.json({job:null})
  }
  if(path.endsWith('/bulk/start')){
   tokens.push(JSON.parse(String(init.body)).scopeToken)
   return tokens.length===1?Response.json({detail},{status:409}):Response.json({job})
  }
  throw Error(path)
 })
 vi.stubGlobal('fetch',fetcher)
 render(<F2ManagedBulkPanel {...access} language={language} publishAvailable onBack={()=>{}}/>)
 fireEvent.click(await screen.findByRole('button',{name:start}))
 await screen.findByText(s=>s.startsWith(notice))
 expect(document.body.textContent).not.toContain(hostile)
 expect(screen.queryByRole('button',{name:recovery})).toBeNull()
 expect(screen.queryByRole('button',{name:start})).toBeNull()
 expect(fetcher).toHaveBeenCalledTimes(3)
 fireEvent.click(screen.getByRole('button',{name:reload}))
 const next=await screen.findByRole('button',{name:start})
 expect(tokens).toEqual([oldToken]);expect(fetcher).toHaveBeenCalledTimes(5)
 fireEvent.click(next)
 await screen.findByRole('heading',{name:language==='en'?'Preparing candidate manifest':'准备候选清单中'})
 expect(tokens).toEqual([oldToken,freshToken])
})

test.each([
 ['publish',409,{detail}],
 ['resume',409,{detail}],
 ['start',409,{detail:{code:code+'-other',message:code}}],
 ['start',409,{code}],
 ['start',403,{detail}],
] as const)('%s mismatch %# remains generic',async(endpoint,httpStatus,body)=>{
 const fetcher=vi.fn(async()=>Response.json(body,{status:httpStatus}))
 vi.stubGlobal('fetch',fetcher)
 const signal=new AbortController().signal
 const op=endpoint==='start'?startBulk(access,status,'import',signal,true):endpoint==='publish'?publishBulk(access,status,staged,signal):resumeBulk(access,status,{...staged,state:'publish-paused',promotionAvailable:false},signal,true)
 const result=await op.catch(e=>e)
 expect(result).toBeInstanceOf(ManagedHttpError);expect(result).not.toBeInstanceOf(ManagedBulkRetiringError)
 expect((result as ManagedHttpError).status).toBe(httpStatus);expect(fetcher).toHaveBeenCalledTimes(1)
})
