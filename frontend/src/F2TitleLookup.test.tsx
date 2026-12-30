import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import {F2TitleLookup} from './F2TitleLookup'
import {V2RWorkbench,type V2RWorkbenchProps} from './V2RWorkbench'
const props={path:'E:/synthetic',token:'fixture-session',workspaceId:'ws',name:'合成工作区'}
const one={id:'k',noteId:'n',knowledgeId:'k',title:'同名',version:'v'}
const page=(items:unknown[],cursor:string|null=null)=>Response.json({items,cursor,revision:'rev'})
afterEach(()=>{cleanup();vi.unstubAllGlobals();window.history.replaceState(null,'','/')})
function enter(){fireEvent.change(screen.getByRole('searchbox'),{target:{value:'同名'}});fireEvent.click(screen.getByText('查标题'))}
test('pages by cursor, reauthorizes stable identity and emits scoped reader link',async()=>{
  const requests:RequestInit[]=[]
  vi.stubGlobal('fetch',vi.fn(async (_:string,init:RequestInit)=>{requests.push(init);return requests.length===1?page([one],'page-2'):page([{...one,title:'同名二'}])}))
  render(<F2TitleLookup {...props}/>);enter();fireEvent.click(await screen.findByText('下一页'))
  fireEvent.click(await screen.findByRole('button',{name:/同名二/}))
  expect((await screen.findByRole('link',{name:'查看记录'})).getAttribute('href')).toBe('/?workspace=ws&note=n')
  expect(requests.map(r=>JSON.parse(String(r.body)).mode)).toEqual(['title','title','knowledge'])
  expect(JSON.parse(String(requests[1].body)).cursor).toBe('page-2')
  expect(requests[0].headers).toMatchObject({'X-Session':'fixture-session','X-Workspace':'E%3A%2Fsynthetic'})
})
test('rejects stale pages, hides old rows, explicitly restarts',async()=>{
  const mock=vi.fn().mockResolvedValueOnce(page([one],'old')).mockResolvedValueOnce(new Response(null,{status:409})).mockResolvedValueOnce(page([]));vi.stubGlobal('fetch',mock)
  render(<F2TitleLookup {...props}/>);enter();fireEvent.click(await screen.findByText('下一页'));fireEvent.click(await screen.findByText('回到第一页'))
  expect(await screen.findByText('没有匹配的标题')).toBeTruthy();expect(screen.queryByRole('button',{name:/知识定位/})).toBeNull()
  expect(JSON.parse(mock.mock.calls[2][1].body).cursor).toBeUndefined()
})
test('pending has no candidates, stopping cancels polling',async()=>{
  const mock=vi.fn().mockResolvedValue(Response.json({state:'indexing',retryAfterMs:5000},{status:202}));vi.stubGlobal('fetch',mock)
  render(<F2TitleLookup {...props}/>);enter();await screen.findByText(/正在准备标题索引/)
  fireEvent.click(screen.getByText('停止等待'));expect(screen.queryByText('下一页')).toBeNull();expect((mock.mock.calls[0][1].signal as AbortSignal).aborted).toBe(true)
})
test('direct title route never mounts legacy note/structure/surface fetch or other workspace',async()=>{
  const mock=vi.fn();vi.stubGlobal('fetch',mock)
  const p:V2RWorkbenchProps={workspace:{name:props.name,path:props.path},workspaceId:'ws',token:props.token,bodies:[],onCreate:vi.fn(),onEditBody:vi.fn(),onOpenUniverse:vi.fn(),onExploreDemo:vi.fn(),onCloseWorkspace:vi.fn(),onOpenNotes:vi.fn()}
  window.history.replaceState(null,'','/?view=title-index&catalogWorkspace=ws')
  const rendered=render(<V2RWorkbench {...p}/>);expect(screen.getByText('按标题快速定位')).toBeTruthy()
  rendered.rerender(<V2RWorkbench {...p} workspaceId="other"/>);await waitFor(()=>expect(screen.getByText('当前工作区不能打开这个目录')).toBeTruthy());expect(mock).not.toHaveBeenCalled()
})
