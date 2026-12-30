import {afterEach,describe,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {V2RPlanetLifecycle,type LifecycleBody} from './V2RPlanetLifecycle'

const body=(id:string,name:string,archived?:true):LifecycleBody=>({
 id,name,kind:'天体',celestial:'行星',parent:'galaxy',x:1,y:2,color:'#88ccff',...(archived?{archived}:{})
})
const a=body('archive-A','合成主行星',true), b=body('active-B','合成共享行星')
const impact={children:[],primaryPlots:[{
 knowledgeId:'K',plotId:'P',noteId:'N',name:'合成知识',destinations:[{id:b.id,name:b.name}],
 }],projections:[{id:'p',noteId:'N',planetId:a.id}],notes:[{noteId:'N',version:'hash',references:[],missing:false}],
 relationships:[],relationshipEvidence:[],plans:[],projects:[],evidence:[],deletesOriginalNotes:false,preservesHistory:true}
const target='迁移「合成知识」至'
function open(){
 fireEvent.click(screen.getByText('行星归档与恢复'))
}
afterEach(()=>{cleanup();vi.unstubAllGlobals()})

describe('D1 verified lifecycle UI contract',()=>{
 it('never confirms stale destination or cancelled preview, requires irreversible choice and invokes receipt',async()=>{
  const called:object[]=[]
  const callback=vi.fn()
  vi.stubGlobal('fetch',vi.fn(async (url:string,options:RequestInit)=>{
   const data=JSON.parse(String(options.body));called.push(data)
   const selected=data.destinationByKnowledge?.K===b.id
   if(url.endsWith('preview'))return Response.json({operation:'delete',planet:a,impact,migrations:[],
      blocking:selected?[]:['请选择可写目标'],previewToken:selected?'fresh':'blocked'})
   expect(data).toMatchObject({path:'/isolated',planetId:a.id,operation:'delete',previewToken:'fresh',
      destinationByKnowledge:{K:b.id},confirmPermanent:true})
   return Response.json({changeId:'confirmed-1',operation:'delete',bodies:[b],migrations:[]})
  }))
  render(<V2RPlanetLifecycle bodies={[a,b]} workspacePath="/isolated" token="fixture" initialPlanetId={a.id} onApplied={callback}/>)
  open()
  fireEvent.click(screen.getByRole('button',{name:'预览永久删除'}))
  const region=await screen.findByRole('region',{name:'行星操作影响'})
  const buttons=within(region)
  expect((buttons.getByRole('button',{name:'确认永久删除'}) as HTMLButtonElement).disabled).toBe(true)
  const select=buttons.getByText(target).querySelector('select')
  expect(select).toBeTruthy()
  fireEvent.change(select!,{target:{value:b.id}})
  expect((buttons.getByRole('button',{name:'确认永久删除'}) as HTMLButtonElement).disabled).toBe(true)
  fireEvent.click(buttons.getByRole('button',{name:'取消预览'}))
  expect(called).toHaveLength(1)
  fireEvent.click(screen.getByRole('button',{name:'预览永久删除'}))
  const second=await screen.findByRole('region',{name:'行星操作影响'})
  fireEvent.change(within(second).getByText(target).querySelector('select')!,{target:{value:b.id}})
  fireEvent.click(within(second).getByRole('button',{name:'重新预览迁移影响'}))
  const final=await screen.findByRole('region',{name:'行星操作影响'})
  expect((within(final).getByRole('button',{name:'确认永久删除'}) as HTMLButtonElement).disabled).toBe(true)
  fireEvent.click(within(final).getByRole('checkbox',{name:'我确认永久移除此行星及其入口'}))
  fireEvent.click(within(final).getByRole('button',{name:'确认永久删除'}))
  await waitFor(()=>expect(callback).toHaveBeenCalledWith(expect.objectContaining({changeId:'confirmed-1',bodies:[b]})))
  expect(called).toHaveLength(4)
  expect(screen.queryByText('合成主行星（已归档）')).toBeNull()
 })
 it('invalidates a pending preview across workspace/token transitions',async()=>{
  let resume:(value:Response)=>void=()=>{}
  let pendingSignal:AbortSignal|null|undefined
  vi.stubGlobal('fetch',vi.fn((_url:string,options:RequestInit)=>{
    pendingSignal=options.signal
    return new Promise<Response>(done=>{resume=done})
  }))
  const view=render(<V2RPlanetLifecycle bodies={[a]} workspacePath="/before" token="before" />)
  open()
  fireEvent.click(screen.getByRole('button',{name:'预览恢复'}))
  expect(pendingSignal?.aborted).toBe(false)
  view.rerender(<V2RPlanetLifecycle bodies={[b]} workspacePath="/after" token="after" />)
  expect(pendingSignal?.aborted).toBe(true)
  resume(Response.json({operation:'restore',planet:a,impact,blocking:[],migrations:[],previewToken:'stale'}))
  await waitFor(()=>expect(screen.queryByRole('region',{name:'行星操作影响'})).toBeNull())
  expect(screen.queryByText('合成主行星（已归档）')).toBeNull()
 })
})

