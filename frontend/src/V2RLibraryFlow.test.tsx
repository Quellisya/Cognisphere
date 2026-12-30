import {afterEach,expect,test,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {Notes} from './Notes'
import type {LibraryNote} from './V2RLibraryClient'
const path='private-workspace',workspaceId='private-id',token='local-session'
const personal={id:'personal-note',body:'# Cache\nCurrent original',source:'Textbook A',expected_version:'v2'}
const historical={...personal,body:'# Cache\nHistorical original',expected_version:'v1'}
const ai:LibraryNote={id:'ai-note',body:'# Cache\nIndependent assistant',source:'Guide',expected_version:'a1',metadata:{kind:'ai',origin:'guide-reply',candidateTopic:'Cache Lab'}}
const props={workspacePath:path,workspaceId,token,bodies:[],locate:vi.fn()}
function setup(){
  HTMLDialogElement.prototype.showModal=function(){this.open=true}
  HTMLDialogElement.prototype.close=function(){this.open=false;this.dispatchEvent(new Event('close'))}
  vi.stubGlobal('ResizeObserver',class{observe(){} unobserve(){} disconnect(){}})
  const writes:unknown[]=[],searches:unknown[]=[];let current=personal
  const details=(note:LibraryNote)=>({note,resolvedId:note.id,references:note.id===personal.id?[{plotId:'p1',knowledgeId:'k1',planetId:'planet1',name:'缓存',primary:true},{plotId:'p2',knowledgeId:'k2',planetId:'planet2',name:'内存',primary:false}]:[],attachments:note.id===personal.id?[{id:'image-id',source:'figure.png',mediaType:'image/png',digest:'abc',size:123}]:[],versions:note.id===personal.id?[{version:'v1',at:'2026-12-25T00:00:00Z',operation:'capture',current:current.expected_version==='v1'},{version:'v2',at:'2026-12-25T01:00:00Z',operation:'capture',current:current.expected_version==='v2'}]:[],strict:true,agentReadable:false,shareEligible:false,galaxyIds:[],planetIds:[]})
  const api=vi.fn(async(input:string,init?:RequestInit)=>{
    const u=new URL(input,'http://localhost')
    if(u.pathname==='/api/v2/library/search'){
      const body=JSON.parse(String(init?.body));searches.push(body);expect(body.path).toBe(path)
      return Response.json({results:[current,ai].map(note=>({noteId:note.id,title:'Cache',excerpt:note.body,source:note.source,kind:note.id===ai.id?'ai':'personal',version:note.expected_version,strict:true,agentReadable:false,shareEligible:false,galaxyIds:[],planetIds:[],plotIds:[]})),omitted:0})
    }
    if(u.pathname.endsWith('/restore')){const body=JSON.parse(String(init?.body));writes.push(body);expect(body).toEqual({path,version:'v1',expectedVersion:'v2'});expect(new Headers(init?.headers).get('X-Session')).toBe(token);expect(new Headers(init?.headers).get('Idempotency-Key')).toBeTruthy();current=historical;return Response.json(current)}
    if(u.pathname.startsWith('/api/v2/library/note/')){
      expect(u.searchParams.get('path')).toBe(path)
      if(u.pathname.endsWith('/version/v1'))return Response.json(historical)
      if(u.pathname.endsWith('/'+personal.id))return Response.json(details(current))
      if(u.pathname.endsWith('/'+ai.id))return Response.json(details(ai))
    }
    if(u.pathname==='/api/v1/notes')return Response.json([current,ai])
    if(u.pathname==='/api/v1/structure')return Response.json({links:[],aliases:{},revision:1,history:[]})
    if(u.pathname==='/api/v2/neighborhood')return Response.json({evidence:[],reviews:[]})
    if(init?.method&&init.method!=='GET')writes.push({path:u.pathname,body:init.body})
    return new Response(null,{status:404})
  });vi.stubGlobal('fetch',api);return {writes,searches,api}
}
afterEach(()=>{cleanup();sessionStorage.clear();vi.unstubAllGlobals()})
test('C2 actual source search separates same-title notes; reader uses one stable original with version preview and explicit restore',async()=>{
  const {writes,searches,api}=setup(),{container}=render(<Notes {...props}/>)
  const list=await screen.findByRole('group',{name:'笔记列表'})
  await waitFor(()=>expect(list.querySelector('[data-note-id="personal-note"]')).toBeTruthy())
  expect(list.querySelector('[data-note-id="ai-note"]')).toBeNull()
  fireEvent.change(screen.getByRole('searchbox',{name:'搜索知识'}),{target:{value:'Cache'}})
  await waitFor(()=>expect(searches).toHaveLength(1))
  fireEvent.click(screen.getByRole('button',{name:/AI 笔记 1/}))
  expect(list.querySelector('[data-note-id="ai-note"]')).toBeTruthy();expect(list.querySelector('[data-note-id="personal-note"]')).toBeNull()
  fireEvent.click(screen.getByRole('button',{name:/个人笔记 1/}))
  fireEvent.click(list.querySelector('[data-note-id="personal-note"]')!)
  const reader=await screen.findByRole('dialog',{name:'笔记阅读'})
  await within(reader).findByText('Current original')
  expect(reader.querySelector('[data-v2r-library-privacy]')?.getAttribute('data-library-state')).toBe('ready')
  expect(reader.querySelector('[data-strict]')?.getAttribute('data-strict')).toBe('true')
  expect(reader.querySelectorAll('[data-library-plot-id]')).toHaveLength(2)
  expect(reader.querySelector('.v2r-reader-attachments summary')?.textContent).toContain('figure.png')
  expect(api.mock.calls.some(([url])=>String(url).includes('/attachment/'))).toBe(false)
  fireEvent.click(within(reader).getByRole('button',{name:'查看原文'}))
  expect(reader.querySelector('[data-note-markdown-original]')?.textContent).toBe(personal.body)
  const history=reader.querySelector<HTMLDetailsElement>('[data-v2r-note-history]')!;history.open=true
  fireEvent.click(within(history).getByRole('button',{name:'预览版本'}))
  await waitFor(()=>expect(history.querySelector('[data-version-original]')?.textContent).toBe(historical.body))
  expect(writes).toEqual([])
  fireEvent.click(within(history).getByRole('button',{name:'取消版本预览'}));expect(writes).toEqual([])
  fireEvent.click(within(history).getByRole('button',{name:'预览版本'}))
  fireEvent.click(await within(history).findByRole('button',{name:'确认恢复此版本'}))
  await waitFor(()=>expect(reader.querySelector('[data-note-markdown-original]')?.textContent).toBe(historical.body))
  expect(writes).toHaveLength(1);expect(reader.querySelector('[data-v2r-focused-reader]')?.getAttribute('data-entity-id')).toBe(personal.id)
  fireEvent.click(within(reader).getByRole('button',{name:'返回笔记列表'}))
  const root=container.querySelector('[data-v2r-notes]')!
  expect(root.getAttribute('data-selected-note-id')).toBe(personal.id)
  fireEvent.click(screen.getByRole('button',{name:'知识树'}));expect(root.getAttribute('data-selected-note-id')).toBe(personal.id)
  fireEvent.click(screen.getByRole('button',{name:'关系网络'}));expect(root.getAttribute('data-selected-note-id')).toBe(personal.id)
  fireEvent.click(screen.getByRole('button',{name:'列表'}));expect(root.getAttribute('data-selected-note-id')).toBe(personal.id)
  expect(container.querySelector('canvas')).toBeNull()
})
test('unsaved editor body and version restore only from scoped local draft after drawer unmount, without writes',async()=>{
  const {writes}=setup()
  const first=render(<Notes {...props} requested={{noteId:personal.id}}/>)
  const editor=await screen.findByRole('dialog',{name:'笔记编辑'})
  // Native dialog.open becomes true before React commits the requested note identity.
  await waitFor(()=>expect(editor.querySelector('[data-v2r-note-editor]')?.getAttribute('data-note-id')).toBe(personal.id))
  fireEvent.change(within(editor).getByLabelText('Markdown 原文'),{target:{value:personal.body+'\nUnsaved'}})
  first.unmount()
  render(<Notes {...props} requested={{noteId:personal.id}}/>)
  const reopened=await screen.findByRole('dialog',{name:'笔记编辑'})
  await waitFor(()=>expect(reopened.querySelector('[data-v2r-note-editor]')?.getAttribute('data-note-id')).toBe(personal.id))
  fireEvent.click(within(reopened).getByRole('button',{name:'恢复草稿'}))
  expect((within(reopened).getByLabelText('Markdown 原文') as HTMLTextAreaElement).value).toBe(personal.body+'\nUnsaved')
  expect(writes).toEqual([])
})


test('restored workspace copy with same stable note/workspace IDs cannot see original instance draft; original instance still restores',async()=>{
  const {writes}=setup()
  const first=render(<Notes {...props} workspaceInstanceScope="original-instance" requested={{noteId:personal.id}}/>)
  const editor=await screen.findByRole('dialog',{name:'笔记编辑'})
  // Native dialog.open becomes true before React commits the requested note identity.
  await waitFor(()=>expect(editor.querySelector('[data-v2r-note-editor]')?.getAttribute('data-note-id')).toBe(personal.id))
  fireEvent.change(within(editor).getByLabelText('Markdown 原文'),{target:{value:personal.body+'\nOriginal instance draft'}})
  first.unmount()
  const copy=render(<Notes {...props} workspaceInstanceScope="restored-copy-instance" requested={{noteId:personal.id}}/>)
  const copied=await screen.findByRole('dialog',{name:'笔记编辑'})
  await waitFor(()=>expect(copied.querySelector('[data-v2r-note-editor]')?.getAttribute('data-note-id')).toBe(personal.id))
  expect(within(copied).queryByRole('button',{name:'恢复草稿'})).toBeNull()
  expect((within(copied).getByLabelText('Markdown 原文') as HTMLTextAreaElement).value).toBe(personal.body)
  copy.unmount()
  render(<Notes {...props} workspaceInstanceScope="original-instance" requested={{noteId:personal.id}}/>)
  const restored=await screen.findByRole('dialog',{name:'笔记编辑'})
  await waitFor(()=>expect(restored.querySelector('[data-v2r-note-editor]')?.getAttribute('data-note-id')).toBe(personal.id))
  fireEvent.click(within(restored).getByRole('button',{name:'恢复草稿'}))
  expect((within(restored).getByLabelText('Markdown 原文') as HTMLTextAreaElement).value).toBe(personal.body+'\nOriginal instance draft')
  expect(writes).toEqual([])
})
