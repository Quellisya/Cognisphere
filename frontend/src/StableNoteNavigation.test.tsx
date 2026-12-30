import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,within} from '@testing-library/react'
import {App,type Session} from './App'
import {Notes} from './Notes'

const source={id:'source-note',body:'# Draft source\nOriginal [Target](note:target-note)',source:'Local',expected_version:'1'}
const target={id:'target-note',body:'# Renamed target\nExact target paragraph.',source:'Local',expected_version:'2'}
const session:Session={token:'fixture',workspace:{name:'Personal',path:'local-fixture'},workspaceId:'workspace-uuid',bodies:[]}

function mockNotes(){
  const writes:string[]=[]
  vi.stubGlobal('fetch',vi.fn(async(input:string,init?:RequestInit)=>{
    const url=new URL(input,'http://localhost')
    const path=url.searchParams.get('path')
    if(url.pathname==='/api/v1/notes')return path===session.workspace?.path?Response.json([source,target]):new Response(null,{status:409})
    if(url.pathname==='/api/v1/structure')return Response.json({aliases:{},links:[],revision:1,history:[]})
    if(url.pathname.startsWith('/api/v2/library/note/')){const id=decodeURIComponent(url.pathname.split('/').at(-1)??'');const note=[source,target].find(item=>item.id===id);return note&&path===session.workspace?.path?Response.json({note,resolvedId:id,references:[],attachments:[],versions:[],strict:false,agentReadable:true,shareEligible:false,galaxyIds:[],planetIds:[]}):new Response(null,{status:404})}
    if(url.pathname==='/api/v2/neighborhood'){
      const id=url.searchParams.get('entityId')
      const note=[source,target].find(item=>item.id===id)
      return note&&path===session.workspace?.path?Response.json({entityId:id,notes:[note],evidence:[],reviews:[],bodies:[],links:[]}):new Response(null,{status:404})
    }
    if(url.pathname.startsWith('/api/v1/resources/'))return Response.json({items:[]})
    if(url.pathname==='/api/v2/maintenance/suggestions/query'&&init?.method==='POST'){const query=JSON.parse(String(init.body));expect(query.path).toBe(session.workspace?.path);expect(query.status).toBe('pending');expect(['evidence-review','missing-reference']).toContain(query.kind);return Response.json({items:[],nextCursor:null,total:0})}
    if(init?.method&&init.method!=='GET')writes.push(url.pathname)
    return new Response(null,{status:404})
  }))
  return writes
}
afterEach(()=>{cleanup();sessionStorage.clear();vi.unstubAllGlobals();window.history.replaceState(null,'','/')})

test('cold stable link opens exact renamed note and no fabricated back path or GPU',async()=>{
  const writes=mockNotes()
  window.history.replaceState(null,'','/?workspace=workspace-uuid&note=target-note')
  const {container}=render(<App session={session}/>)
  const article=await screen.findByRole('article',{name:'Renamed target'})
  await within(article).findByText('Exact target paragraph.')
  expect(article.textContent).toContain('Exact target paragraph.')
  expect(within(article).getByRole('link',{name:'稳定笔记链接'}).getAttribute('href')).toBe('/?workspace=workspace-uuid&note=target-note')
  expect(screen.queryByRole('button',{name:'返回笔记列表'})).toBeNull()
  expect(screen.queryByRole('button',{name:'返回上一笔记'})).toBeNull()
  expect(container.querySelector('canvas')).toBeNull()
  fireEvent.click(within(article).getByRole('button',{name:'返回知识工作台'}))
  expect(window.location.search).toBe('')
  expect(writes).toEqual([])
})

test('cold link for a different workspace or missing target never guesses or exposes contents',async()=>{
  mockNotes()
  window.history.replaceState(null,'','/?workspace=another-workspace&note=target-note')
  const first=render(<App session={session}/>)
  expect(await screen.findByText('笔记链接不属于当前工作区，或无法验证访问权限。')).toBeTruthy()
  expect(screen.queryByText('Exact target paragraph.')).toBeNull()
  first.unmount()
  window.history.replaceState(null,'','/?workspace=workspace-uuid&note=missing-note')
  render(<App session={session}/>)
  expect(await screen.findByText('笔记链接已失效，或目标已删除/不可访问。')).toBeTruthy()
  expect(screen.queryByRole('heading',{name:'Renamed target'})).toBeNull()
})
test('following an existing note from an unsaved draft preserves text and returns to its actual source',async()=>{
  const writes=mockNotes()
  render(<Notes workspacePath="local-fixture" workspaceId="workspace-uuid" token="fixture" bodies={[]} locate={()=>{}} requested={{noteId:source.id}}/>)
  const dialog=await screen.findByRole('dialog',{name:'笔记编辑'})
  const field=within(dialog).getByLabelText('Markdown 原文') as HTMLTextAreaElement
  const draft=source.body+'\nunsaved change'
  fireEvent.change(field,{target:{value:draft}})
  field.setSelectionRange(3,8)
  fireEvent.click(within(dialog).getByRole('button',{name:'阅读链接 · Target'}))
  const reader=await screen.findByTestId('v2r-draft-reference')
  await within(reader).findByText(/Exact target paragraph\./)
  fireEvent.click(within(reader).getByRole('button',{name:'查看原文'}))
  expect(reader.querySelector('[data-note-markdown-original]')?.textContent).toBe(target.body)
  fireEvent.click(within(reader).getByRole('button',{name:'返回草稿'}))
  const restored=within(dialog).getByLabelText('Markdown 原文') as HTMLTextAreaElement
  expect(restored.value).toBe(draft)
  await vi.waitFor(()=>{expect(restored.selectionStart).toBe(3);expect(restored.selectionEnd).toBe(8)})
  expect(writes).toEqual([])
})
