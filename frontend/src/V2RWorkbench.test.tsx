import { afterEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import type { Body } from './BodyEditor'
import { V2RWorkbench, type V2RWorkbenchProps } from './V2RWorkbench'

const workspace = {name:'我的工作台',path:'C:\\隔离测试\\个人宇宙'}
const body = (id: string, name: string, parent = '', kind: Body['kind'] = '天体'):Body =>
  ({id, name, parent, kind, x:25, y:50, color:'#88ccff'})

function props(patch: Partial<V2RWorkbenchProps> = {}): V2RWorkbenchProps {
  return {workspace, token:'isolated-session', bodies:[], onCreate:vi.fn(), onEditBody:vi.fn(),
    onOpenUniverse:vi.fn(), onExploreDemo:vi.fn(), onCloseWorkspace:vi.fn(),
    onOpenNotes:vi.fn(), onOpenToday:vi.fn(), onOpenGraph:vi.fn(), ...patch}
}

function workspaceApi(
  notes: {id: string, body: string, source: string}[] = [],
  structure = {aliases:{},links:[] as {node:string,target:string,kind:string}[]},
) {
  return vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = new URL(input, 'http://127.0.0.1:8787')
    if (url.searchParams.get('path') !== workspace.path || init?.method) throw Error('unscoped or mutable request')
    if (url.pathname === '/api/v1/notes') return Response.json(notes)
    if (url.pathname === '/api/v1/structure') return Response.json(structure)
    if (url.pathname === '/api/v1/goals') return Response.json([])
    if (url.pathname === '/api/v1/echoes') return Response.json({
      due:[],future:0,upcoming:null,intervals:[],states:{},trust:[],
    })
    throw Error('unexpected endpoint ' + url.pathname)
  })
}

const click = (name: string) => fireEvent.click(screen.getByRole('button', {name}))
const entry = (name: string) => screen.getByRole('button', {name})

afterEach(() => {cleanup(); vi.unstubAllGlobals()})

test('empty workspace loads only scoped notes and structure; creation and 3D are explicit', async () => {
  const api = workspaceApi()
  const p = props()
  vi.stubGlobal('fetch',api)
  const {container} = render(<V2RWorkbench {...p}/>)
  await screen.findByText('尚无笔记')
  expect(screen.getByRole('heading',{name:'知识工作台'})).toBeTruthy()
  expect(screen.getByRole('heading',{name:'认知核心'})).toBeTruthy()
  expect(container.querySelector('canvas, [data-management-star-id], [data-note-id]')).toBeNull()
  expect(api.mock.calls).toHaveLength(2)
  expect(p.onOpenUniverse).not.toHaveBeenCalled()
  click('新建星系')
  click('捕获想法')
  click('查看三维宇宙')
  expect(p.onCreate).toHaveBeenCalledWith('星系','')
  expect(p.onOpenNotes).toHaveBeenCalledWith({create:true})
  expect(p.onOpenUniverse).toHaveBeenCalledTimes(1)
})

test('existing hierarchy enters the stable single-star galaxy then planet and satellite; back uses history', async () => {
  vi.stubGlobal('fetch',workspaceApi())
  const galaxy = body('g','计算机系统','','星系'), planet = body('a','CSAPP','g')
  const moon = body('m','Cache Lab','a'), other = body('b','操作系统','g')
  const p = props({bodies:[galaxy,planet,moon,other]})
  const {container,rerender} = render(<V2RWorkbench {...p}/>)
  click('计算机系统')
  expect(container.querySelectorAll('[data-management-star-id]')).toHaveLength(1)
  expect(container.querySelector('[data-management-star-id]')?.getAttribute('data-management-star-id')).toBe('management-star:g')
  expect(entry('管理恒星').getAttribute('aria-expanded')).toBe('false')
  expect(container.querySelector('[data-management-star-detail]')).toBeNull()
  click('管理恒星')
  expect(entry('管理恒星').getAttribute('aria-expanded')).toBe('true')
  const details = container.querySelector('[data-management-star-detail]')!
  expect(details.querySelectorAll('dd').length).toBe(3)
  expect([...details.querySelectorAll('dd')].map(item => item.textContent)).toEqual(['计算机系统','2','1'])
  click('管理恒星')
  expect(container.querySelector('[data-management-star-detail]')).toBeNull()
  expect(p.onOpenUniverse).not.toHaveBeenCalled()
  click('新建行星')
  expect(p.onCreate).toHaveBeenCalledWith('行星','g')
  click('CSAPP')
  expect(screen.getByRole('heading',{name:'CSAPP'})).toBeTruthy()
  click('添加卫星')
  expect(p.onCreate).toHaveBeenCalledWith('卫星','a')
  click('查看三维场景')
  expect(p.onOpenUniverse).toHaveBeenCalledWith('a')
  click('Cache Lab')
  expect(screen.queryByRole('button',{name:'添加卫星'})).toBeNull()
  click('返回上一级')
  expect(screen.getByRole('heading',{name:'CSAPP'})).toBeTruthy()
  rerender(<V2RWorkbench {...p} initialBodyId="b" locateRevision={1}/>)
  await screen.findByRole('heading',{name:'操作系统'})
  click('返回上一级')
  expect(screen.getByRole('heading',{name:'CSAPP'})).toBeTruthy()
})

test('alias and duplicate projections open the same original, in-place reading never enters 3D', async () => {
  const records = [
    {id:'n',body:'# Cache\n只展示原文 <script>不能创建标签</script>',source:'笔记 A'},
    {id:'alias',body:'高速缓存的旧术语',source:'旧名'},
    {id:'other',body:'# 其他知识\n暂存',source:''},
  ]
  const api = workspaceApi(records,{aliases:{alias:'n'},links:[
    {node:'n',target:'p',kind:'投影'}, {node:'n',target:'g',kind:'投影'},
  ]})
  vi.stubGlobal('fetch',api)
  const p = props({bodies:[body('g','计算机','','星系'),body('p','CSAPP','g')]})
  const {container} = render(<V2RWorkbench {...p}/>)
  await screen.findByRole('button',{name:'Cache'})
  click('计算机')
  expect(screen.getAllByRole('button',{name:'Cache'})).toHaveLength(1)
  expect(screen.queryByRole('button',{name:'其他知识'})).toBeNull()
  const box = screen.getByRole('searchbox')
  fireEvent.change(box,{target:{value:'旧术语'}})
  const match = await screen.findByRole('button',{name:'Cache'})
  fireEvent.click(match)
  const article = screen.getByRole('article',{name:'Cache'})
  expect(article.getAttribute('data-entity-id')).toBe('n')
  expect(article.querySelector('pre')?.textContent).toBe(records[0].body)
  expect(article.querySelector('script')).toBeNull()
  expect(container.querySelector('canvas')).toBeNull()
  expect(p.onOpenUniverse).not.toHaveBeenCalled()
  click('编辑笔记')
  expect(p.onOpenNotes).toHaveBeenCalledWith({noteId:'n',bodyId:'g'})
  click('返回笔记列表')
  expect(document.activeElement).toBe(match)
  expect((box as HTMLInputElement).value).toBe('旧术语')
})

test('review uses the existing scoped local queue only after it is opened', async () => {
  const api = workspaceApi()
  vi.stubGlobal('fetch',api)
  const {container} = render(<V2RWorkbench {...props()}/>)
  await screen.findByText('尚无笔记')
  expect(api.mock.calls).toHaveLength(2)
  click('今日复习')
  expect(screen.getByRole('heading',{name:'今日复习'})).toBeTruthy()
  await screen.findByText(/^到期共\s+0/)
  expect(api.mock.calls.map(([url])=>new URL(url,'http://localhost').pathname)).toEqual([
    '/api/v1/notes','/api/v1/structure','/api/v1/echoes','/api/v1/goals',
  ])
  expect(container.querySelector('canvas')).toBeNull()
  click('返回知识工作台')
  expect(document.activeElement).toBe(entry('今日复习'))
})

test('scope changes discard prior note data; errors are not reported as zero and can be retried', async () => {
  const path2 = 'C:\\隔离测试\\另一个宇宙'
  let available = false
  vi.stubGlobal('fetch',vi.fn(async (input: string) => {
    const url = new URL(input,'http://127.0.0.1:8787')
    const isSecond = url.searchParams.get('path') === path2
    if (isSecond && !available) return new Response(null,{status:409})
    return url.pathname.endsWith('/notes') ? Response.json(isSecond ? [] : [{id:'n',body:'唯一笔记',source:''}])
      : Response.json({aliases:{},links:[]})
  }))
  const p = props()
  const {rerender} = render(<V2RWorkbench {...p}/>)
  await screen.findByRole('button',{name:'唯一笔记'})
  rerender(<V2RWorkbench {...p} workspace={{name:'另一个宇宙',path:path2}}/>)
  expect(screen.queryByRole('button',{name:'唯一笔记'})).toBeNull()
  await screen.findByRole('alert')
  expect(screen.queryByText('尚无笔记')).toBeNull()
  available = true
  click('重试读取笔记')
  await screen.findByText('尚无笔记')
  expect(screen.queryByRole('alert')).toBeNull()
})

test('only one page of celestial and note rows is rendered at a time', async () => {
  const notes = Array.from({length:73},(_,i)=>({id:'n'+i,body:'笔记 '+i,source:''}))
  const bodies = Array.from({length:65},(_,i)=>body('g'+i,'星系 '+i,'','星系'))
  vi.stubGlobal('fetch',workspaceApi(notes))
  const {container} = render(<V2RWorkbench {...props({bodies})}/>)
  await waitFor(()=>expect(container.querySelectorAll('[data-note-id]')).toHaveLength(24))
  expect(container.querySelectorAll('[data-celestial-id]')).toHaveLength(24)
  const notePage = within(screen.getByRole('navigation',{name:'笔记分页'}))
  fireEvent.click(notePage.getByRole('button',{name:'下一页'}))
  expect(screen.getByRole('button',{name:'笔记 24'})).toBeTruthy()
  expect(screen.queryByRole('button',{name:'笔记 0'})).toBeNull()
})
