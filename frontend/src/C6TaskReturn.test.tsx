import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {App,type Session} from './App'
import type {C6Task} from './C6MemoryClient'
const {commit}=vi.hoisted(()=>({commit:vi.fn()}))
vi.mock('./C5Flow',()=>({C5Flow:({resumeTaskId}:{resumeTaskId?:string})=><section aria-label="实际嵌套路由测试" data-test-resume-id={resumeTaskId}><button onClick={()=>commit(resumeTaskId)}>完成真实检查点恢复</button></section>}))
afterEach(()=>{cleanup();vi.unstubAllGlobals();localStorage.clear();commit.mockReset()})
test('App Escape returns to the same C6 task, revalidates stable ID/version and disables stale recovery commands while loading',async()=>{
 const id='stable-analysis-task'
 let current:C6Task={id,kind:'analysis',status:'paused',version:5,label:'真实分析候选',origin:'native',candidateCount:1,receiptIds:[],requiresReapproval:true,checkpoint:{remainingBranchIds:['unfinished']}}
 let detailReads=0,hold=false,release:((response:Response)=>void)|undefined
 commit.mockImplementation((actualId:string)=>{expect(actualId).toBe(id);current={...current,version:7,status:'pending',candidateCount:2,checkpoint:null,analysis:{branches:[{id:'unfinished',status:'ready'}]}};hold=true})
 vi.stubGlobal('fetch',vi.fn(async(address:string,init?:RequestInit)=>{
  const url=new URL(address,'http://local')
  if(url.pathname==='/api/v2/journal/tasks')return Response.json([current])
  if(url.pathname==='/api/v2/journal/tasks/analysis/'+id){
   detailReads++
   if(hold){hold=false;return await new Promise<Response>(r=>{release=r})}
   return Response.json(current)
  }
  if(url.pathname==='/api/v1/notes')return Response.json([])
  if(url.pathname==='/api/v1/structure')return Response.json({aliases:{},links:[],revision:0,history:[]})
  if(url.pathname==='/api/v2/journal/settings')return Response.json({name:'fixture',style:'',revision:1,retentionDays:30})
  return new Response(null,{status:404})
 }))
 const session:Session={token:'test',workspace:{path:'C:/local-fixture',name:'fixture'},bodies:[]}
 render(<App session={session}/>)
 fireEvent.click(screen.getByRole('tab',{name:'认知核心'}))
 fireEvent.click(await screen.findByTestId('v2r-c6-open-tasks-core'))
 const drawer=await screen.findByTestId('v2r-c6-journal-drawer')
 const taskRow=await within(drawer).findByRole('button',{name:/真实分析候选/})
 fireEvent.click(taskRow)
 const resume=await within(drawer).findByRole('button',{name:'恢复前重新校验'})
 expect(drawer.querySelector('[data-c6-task-id]')?.getAttribute('data-c6-task-status')).toBe('paused')
 resume.focus()
 const host=drawer.closest<HTMLElement>('.v2r-panel')!
 host.scrollTop=91
 fireEvent.click(resume)
 expect(await screen.findByRole('region',{name:'实际嵌套路由测试'})).toBeTruthy()
 fireEvent.click(screen.getByRole('button',{name:'完成真实检查点恢复'}))
 host.scrollTop=23
 fireEvent.keyDown(window,{key:'Escape'})
 await waitFor(()=>expect(release).toBeTypeOf('function'))
 expect(screen.getByTestId('v2r-c6-journal-drawer')).toBe(drawer)
 expect(drawer.querySelector('[data-c6-task-id]')?.getAttribute('data-c6-task-id')).toBe(id)
 const stale=within(drawer).queryByRole('button',{name:'恢复前重新校验'}) as HTMLButtonElement|null
 expect(stale===null||stale.disabled).toBe(true)
 release!(Response.json(current))
 await waitFor(()=>expect(drawer.querySelector('[data-c6-task-id]')?.getAttribute('data-c6-task-status')).toBe('pending'))
 expect(within(drawer).queryByRole('button',{name:'恢复前重新校验'})).toBeNull()
 expect(within(drawer).getByText(/v7/)).toBeTruthy()
 expect(detailReads).toBeGreaterThanOrEqual(2)
 expect(commit).toHaveBeenCalledTimes(1)
 await waitFor(()=>expect(host.scrollTop).toBe(91))
 expect(document.activeElement).toBe(drawer.querySelector('[data-c6-task-heading]'))
})
