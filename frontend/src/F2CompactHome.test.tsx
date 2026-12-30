import {afterEach,beforeEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,act} from '@testing-library/react'
import {V2RWorkbench,type V2RWorkbenchProps} from './V2RWorkbench'
import {F2CompactHome} from './F2CompactHome'

const p={workspace:{name:'My fixture',path:'E:/fixture'},workspaceId:'W',profileInstanceId:'P',token:'local-session-fixture',bodies:[{kind:'星系' as const,id:'G',parent:'',name:'星系甲',x:0,y:0,color:''}],compactAvailable:true,
  onCreate:vi.fn(),onEditBody:vi.fn(),onOpenUniverse:vi.fn(),onExploreDemo:vi.fn(),onCloseWorkspace:vi.fn(),onOpenNotes:vi.fn(),onOpenAssessment:vi.fn()} satisfies V2RWorkbenchProps
const ready=(scope='universe',rev='v1')=>({workspaceId:'W',profileInstanceId:'P',snapshotRevision:rev,scopeId:scope,asOf:'2026-12-27T12:00:00Z',status:'ready',counts:{knowledge:1,uncertain:0,stageCounts:[0,1,0,0,0]},
 sections:{macro:'ready',learning:scope==='universe'?'ready':'unavailable',routes:scope==='universe'?'ready':'unavailable'},learning:{reviewDueCount:2},routeCount:1,
 routes:[{id:'g1',scope:'体系结构',stepCount:2,steps:[{name:'有核验记录',number:1,knowledgeId:'K'},{name:'仅关联笔记',number:2,noteId:'SECRET',details:'/secret'}]}],
 macro:{kind:'nodes',nodes:[{id:'K',name:'独立核验项'}],edges:[],nextPageToken:'next'}})
beforeEach(()=>{vi.spyOn(document,'hidden','get').mockReturnValue(false);window.history.replaceState(null,'','/?view=compact&summaryWorkspace=W&summaryProfile=P')})
afterEach(()=>{cleanup();vi.restoreAllMocks();vi.unstubAllGlobals();vi.useRealTimers();vi.clearAllMocks();window.history.replaceState(null,'','/')})
test('actual workbench route checks capability + workspace + profile without legacy or summary reads',()=>{
 const f=vi.fn();vi.stubGlobal('fetch',f)
 const q=render(<V2RWorkbench {...p} compactAvailable={false}/>);expect(screen.getByText('当前工作区未启用轻量工作台')).toBeTruthy()
 q.rerender(<V2RWorkbench {...p} profileInstanceId="other"/>);expect(screen.getByText('当前工作区未启用轻量工作台')).toBeTruthy()
 q.rerender(<V2RWorkbench {...p} workspaceId="foreign"/>);expect(screen.getByText('当前工作区未启用轻量工作台')).toBeTruthy();expect(f).not.toHaveBeenCalled()
})
test('actual compact home reads only the session-scoped GET; review and route use assessment actions, not notes',async()=>{
 const f=vi.fn().mockResolvedValue(Response.json(ready()));vi.stubGlobal('fetch',f)
 render(<V2RWorkbench {...p}/>);expect(await screen.findByText('有 2 项复习待核验。')).toBeTruthy()
 expect(f).toHaveBeenCalledTimes(1);const [url,init]=f.mock.calls[0];const u=new URL(url,'http://localhost')
 expect(u.pathname).toBe('/api/v2/workbench/summary');expect(Object.fromEntries(u.searchParams)).toEqual({path:'E:/fixture',workspaceId:'W',profileInstanceId:'P',scopeId:'universe'})
 expect(init.headers).toEqual({'X-Session':p.token});expect(url).not.toContain(p.token);expect(init.cache).toBe('no-store')
 fireEvent.click(screen.getByText('今日复习'));expect(p.onOpenAssessment).toHaveBeenCalledWith({reviewQueue:true})
 fireEvent.click(screen.getByText('查看核验'));expect(p.onOpenAssessment).toHaveBeenCalledWith({goalId:'g1',knowledgeId:'K'})
 expect(document.body.innerHTML).not.toContain('/secret');expect(document.body.innerHTML).not.toContain('SECRET');expect(screen.getByText('查找知识').getAttribute('href')).toContain('view=title-index')
})
test('202 is nonblocking; stop cancels retry and no 0 count is invented',async()=>{
 vi.useFakeTimers();const f=vi.fn().mockImplementation(async()=>Response.json({status:'building'},{status:202}));vi.stubGlobal('fetch',f)
 render(<F2CompactHome {...p}/>);await act(async()=>{})
 expect(screen.getByText(/正在整理知识索引/)).toBeTruthy();expect(screen.queryByText(/当前没有到期/)).toBeNull()
 fireEvent.click(screen.getByText('停止等待'));await act(()=>vi.advanceTimersByTimeAsync(10000));expect(f).toHaveBeenCalledTimes(1)
})
test('domain request clears universe values; policy change aborts request, late result is discarded',async()=>{
 let release!:(v:Response)=>void
 const f=vi.fn().mockResolvedValueOnce(Response.json(ready())).mockImplementationOnce(()=>new Promise<Response>(r=>{release=r})).mockResolvedValueOnce(new Response(null,{status:403}));vi.stubGlobal('fetch',f)
 const q=render(<F2CompactHome {...p}/>);await screen.findByText('体系结构')
 fireEvent.change(screen.getByRole('combobox'),{target:{value:'G'}})
 expect(screen.queryByText('体系结构')).toBeNull();expect(new URL(f.mock.calls[1][0],'http://localhost').searchParams.get('scopeId')).toBe('G')
 q.rerender(<F2CompactHome {...p} compactPolicyRevision={1}/>);expect(f.mock.calls[1][1].signal.aborted).toBe(true)
 await screen.findByText('当前权限不允许查看这个范围。');await act(async()=>release(Response.json(ready('G'))))
 expect(screen.queryByText('独立核验项')).toBeNull();expect(screen.queryByText('体系结构')).toBeNull()
})
test('wrong response identity never paints; replacing a session clears visible facts even if in flight',async()=>{
 let release!:(v:Response)=>void;const f=vi.fn().mockResolvedValueOnce(Response.json(ready())).mockImplementationOnce(()=>new Promise<Response>(r=>{release=r}));vi.stubGlobal('fetch',f)
 const q=render(<F2CompactHome {...p}/>);await screen.findByText('体系结构')
 q.rerender(<F2CompactHome {...p} token="replacement"/>);expect(screen.queryByText('体系结构')).toBeNull()
 await act(async()=>release(Response.json({...ready(),profileInstanceId:'other'})))
 await screen.findByText(/轻量摘要暂不可用/);expect(screen.queryByText('体系结构')).toBeNull()
})
test('paging never combines two generations; document/focus transition hides old values',async()=>{
 const f=vi.fn().mockResolvedValueOnce(Response.json(ready())).mockResolvedValueOnce(Response.json(ready('universe','v2'))).mockResolvedValueOnce(Response.json(ready()));vi.stubGlobal('fetch',f)
 render(<F2CompactHome {...p}/>);await screen.findByText('体系结构');fireEvent.click(screen.getByText('下一页'))
 await screen.findByText(/范围或版本已变更/);expect(screen.queryByText('体系结构')).toBeNull()
 fireEvent.click(screen.getByText('重新读取'));await screen.findByText('体系结构');fireEvent(window,new Event('blur'))
 expect(screen.queryByText('体系结构')).toBeNull();await waitFor(()=>expect(screen.getByText('摘要已收起。')).toBeTruthy())
})
test('scoped summary never displays global route or due totals and renders exact empty distinct from unavailable',async()=>{
 const f=vi.fn().mockResolvedValueOnce(Response.json(ready())).mockResolvedValueOnce(Response.json({...ready('G'),counts:{knowledge:0,uncertain:0,stageCounts:[0,0,0,0,0]},macro:{kind:'nodes',nodes:[],edges:[],nextPageToken:null}}));vi.stubGlobal('fetch',f)
 render(<F2CompactHome {...p}/>);await screen.findByText('体系结构');fireEvent.change(screen.getByRole('combobox'),{target:{value:'G'}})
 await screen.findByText('已收录 0 个知识点。');expect(screen.queryByText('体系结构')).toBeNull();expect(screen.queryByText(/有 2 项/)).toBeNull()
})
