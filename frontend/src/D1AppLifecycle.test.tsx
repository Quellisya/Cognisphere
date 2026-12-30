import {afterEach,expect,test,vi} from 'vitest'
import {act,cleanup,fireEvent,render,screen} from '@testing-library/react'
import {App,type Session} from './App'
import type {Body} from './BodyEditor'

const mock=vi.hoisted(()=>({receipt:{changeId:'authoritative-write',bodies:[{id:'obsolete-receipt-snapshot'}]}}))
vi.mock('./V2RWorkbench',()=>({V2RWorkbench:({bodies,dashboardRevision,onPlanetLifecycleApplied}:{bodies:Body[];dashboardRevision:number;onPlanetLifecycleApplied?:(receipt:{changeId:string;bodies:Body[]})=>void})=><>
  <output data-testid="lifecycle-bodies">{bodies.map(b=>b.id).join(',')}</output>
  <output data-testid="lifecycle-revision">{dashboardRevision}</output>
  <button onClick={()=>onPlanetLifecycleApplied?.(mock.receipt as {changeId:string;bodies:Body[]})}>提交生命周期回执</button>
</>}))

const body:Body={id:'old-visible',name:'合成星球',kind:'天体',celestial:'行星',parent:'galaxy',x:25,y:45,color:'#88ccff',
  environmentRecipe:{version:1,visualType:'rocky-highland',seed:83227}}
const session:Session={token:'synthetic-account',workspace:{name:'合成工作区',path:'C:\\fixture'},workspaceId:'wk',profileInstanceId:'live-01',bodies:[body]}
afterEach(()=>{cleanup();localStorage.clear();vi.unstubAllGlobals()})

test('the confirmed lifecycle forwards into the scoped GET refresh, never overwrites current bodies with the receipt',async()=>{
  let respond!:(response:Response)=>void
  const request=new Promise<Response>(resolve=>{respond=resolve})
  const fetcher=vi.fn((input:string)=>input==='/api/session'?request:Promise.resolve(new Response(null,{status:404})))
  vi.stubGlobal('fetch',fetcher)
  render(<App session={session}/>)
  fireEvent.click(screen.getByRole('button',{name:'提交生命周期回执'}))
  expect(screen.getByTestId('lifecycle-revision').textContent).toBe('1')
  expect(screen.getByTestId('lifecycle-bodies').textContent).toBe(body.id)
  expect(fetcher).toHaveBeenCalledWith('/api/session',{cache:'no-store'})
  await act(async()=>respond(Response.json({...session,bodies:[{...body,id:'actual-current-body'}]})))
  expect(screen.getByTestId('lifecycle-bodies').textContent).toBe('actual-current-body')
  expect(fetcher.mock.calls.every(([path])=>path!=='/api/bodies')).toBe(true)
})

test('the same path used by a different workspace instance cannot replace the visible bodies',async()=>{
  vi.stubGlobal('fetch',vi.fn(async(input:string)=>input==='/api/session'
    ?Response.json({...session,profileInstanceId:'after-restore',bodies:[{...body,id:'wrong-instance-body'}]})
    :new Response(null,{status:404})))
  render(<App session={session}/>)
  await act(async()=>fireEvent.click(screen.getByRole('button',{name:'提交生命周期回执'})))
  expect(screen.getByTestId('lifecycle-bodies').textContent).toBe(body.id)
})
